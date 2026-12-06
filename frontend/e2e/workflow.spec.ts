import { expect, test, type Browser, type Locator, type Page } from "@playwright/test"
import path from "node:path"

// The whole SwachhaSetu cycle through the real UI, one role at a time.
const PASSWORD = "LocalDev-148"
const BEFORE = path.join(import.meta.dirname, "fixtures/workflow-before.jpg")
const AFTER = path.join(import.meta.dirname, "fixtures/workflow-after.jpg")
const geo = { geolocation: { latitude: 12.9441, longitude: 77.6262 }, permissions: ["geolocation"] }

// Choose the seed test account by name; the Ejipura demonstration team is in the same lists.
async function pick(select: Locator, name: string) {
  const value = await select.locator("option", { hasText: name }).first().getAttribute("value")
  await select.selectOption(value!)
}

async function signIn(browser: Browser, email: string): Promise<Page> {
  const context = await browser.newContext(geo)
  const page = await context.newPage()
  await page.goto("/sign-in")
  await page.getByLabel("Email").fill(email)
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD)
  await page.getByRole("button", { name: "Sign in" }).click()
  await page.waitForURL(/\/app\//)
  return page
}

test("report, assign, clean, collect, approve, and see it cleaned", async ({ browser }) => {
  test.setTimeout(120_000)

  const citizen = await signIn(browser, "citizen@swachhasetu.local")
  await citizen.goto("/app/citizen/report")
  await citizen.setInputFiles('input[type="file"]', BEFORE)
  await citizen.getByRole("button", { name: /Use my location/ }).click()
  await expect(citizen.getByText("Got it.")).toBeVisible()
  await citizen.getByRole("button", { name: /Plastic, paper, cloth/ }).click()
  await citizen.getByRole("button", { name: /^Small/ }).click()
  await citizen.getByRole("button", { name: "Send report" }).click()
  const reference = (await citizen.getByTestId("complaint-reference").textContent())!.trim()

  const supervisor = await signIn(browser, "supervisor@swachhasetu.local")
  await supervisor.goto("/app/supervisor/reports")
  await supervisor.getByPlaceholder("Search by reference").fill(reference)
  await supervisor.getByRole("link", { name: new RegExp(reference) }).click()
  await supervisor.getByRole("button", { name: "Accept and assign cleanup" }).click()
  const dialog = supervisor.getByRole("dialog")
  await expect(dialog.getByTestId("suggestion")).toBeVisible()
  await pick(dialog.getByRole("combobox", { name: /^Cleanup worker/ }), "Dev Worker")
  await dialog.getByText("Needs a vehicle to take the waste away").click()
  await pick(dialog.getByRole("combobox", { name: /^Driver/ }), "Dev Driver")
  await expect(dialog.getByRole("combobox", { name: /^Vehicle/ })).not.toHaveValue("")
  await dialog.getByRole("button", { name: "Assign cleanup" }).click()
  await supervisor.waitForURL(/\/jobs\//)

  const worker = await signIn(browser, "worker@swachhasetu.local")
  await worker.getByRole("link", { name: new RegExp(reference) }).first().click()
  await worker.getByRole("button", { name: "I'm starting this cleanup" }).click()
  await worker.getByRole("button", { name: /Finished: add after photo/ }).click()
  await worker.setInputFiles('input[type="file"]', AFTER)
  await worker.getByRole("button", { name: "Send for approval" }).click()
  await expect(worker.getByText("Sent. Your supervisor will check")).toBeVisible()

  // Approval waits for the pickup.
  await supervisor.reload()
  await expect(supervisor.getByRole("button", { name: "Approve" })).toBeDisabled()
  await expect(supervisor.getByText("The driver has not collected the waste yet.", { exact: false })).toBeVisible()

  const driver = await signIn(browser, "driver@swachhasetu.local")
  const stop = driver.locator(".card", { hasText: reference })
  await expect(driver.getByRole("link", { name: /Start route in Google Maps/ })).toHaveAttribute("href", /google\.com\/maps\/dir/)
  await stop.getByRole("button", { name: /Collected/ }).click()
  await stop.getByLabel("Where was it handed over?").fill("Ward transfer point")
  await stop.getByRole("button", { name: "Save unloading" }).click()
  await expect(stop).toHaveCount(0)

  await supervisor.reload()
  await supervisor.getByRole("button", { name: "Approve" }).click()
  await expect(supervisor.getByText(/Approved/).first()).toBeVisible()

  await citizen.goto("/app/citizen/reports")
  await citizen.getByRole("link", { name: new RegExp(reference) }).click()
  await citizen.waitForURL(/\/app\/citizen\/reports\/.+/)
  await expect(citizen.getByRole("heading", { name: reference })).toBeVisible()
  await expect(citizen.getByText("Before and after")).toBeVisible()
  await expect(citizen.getByText("The spot has been cleaned.", { exact: false })).toBeVisible()
  await citizen.getByTestId("feedback-card").getByRole("button", { name: /Yes, it's clean/ }).click()
  await expect(citizen.getByText("Thanks for confirming")).toBeVisible()
})

test("administrator adds a staff member and sees them listed", async ({ browser }) => {
  const admin = await signIn(browser, "administrator@swachhasetu.local")
  const email = `e2e.worker.${Date.now()}@swachhasetu.local`
  await admin.goto("/app/administrator/people")
  await admin.getByRole("button", { name: "Add staff member" }).click()
  const dialog = admin.getByRole("dialog")
  await dialog.getByLabel("Full name").fill("E2E Worker")
  await dialog.getByLabel("Email (used to sign in)").fill(email)
  await dialog.getByLabel("Temporary password").fill(PASSWORD)
  await dialog.getByRole("button", { name: "Create account" }).click()
  await expect(dialog).toHaveCount(0)
  // Accounts made by the automated tests are kept under "Test", out of the operational list.
  await admin.goto("/app/administrator/people?view=test")
  await expect(admin.getByText("E2E Worker").first()).toBeVisible()

  await admin.goto("/app/administrator/vehicles")
  await expect(admin.getByRole("heading", { name: "Vehicles" })).toBeVisible()
})

test("day screens: supervisor day board, worker and driver check-in, admin areas", async ({ browser }) => {
  const supervisor = await signIn(browser, "supervisor@swachhasetu.local")
  await supervisor.goto("/app/supervisor")
  await expect(supervisor.getByTestId("day-board")).toBeVisible()

  const worker = await signIn(browser, "worker@swachhasetu.local")
  await worker.goto("/app/worker")
  await expect(worker.getByTestId("duty-day")).toBeVisible()

  const driver = await signIn(browser, "driver@swachhasetu.local")
  await driver.goto("/app/driver")
  await expect(driver.getByTestId("duty-day")).toBeVisible()

  const admin = await signIn(browser, "administrator@swachhasetu.local")
  await admin.goto("/app/administrator/areas")
  await expect(admin.getByRole("heading", { level: 1 })).toBeVisible()
  await admin.getByRole("tab", { name: "Facilities" }).click()
  await admin.getByRole("button", { name: "Community-mapped" }).click()
  await expect(admin.getByText(/Dry Waste/i).first()).toBeVisible()
  await admin.goto("/app/administrator/reference")
  await expect(admin.getByText(/369 wards/)).toBeVisible()
  await expect(admin.getByTestId("reference-sources").getByRole("link").first()).toBeVisible()
})

test("administrator overview and Setu AI standard report", async ({ browser }) => {
  const admin = await signIn(browser, "administrator@swachhasetu.local")
  await expect(admin.getByTestId("overview-today")).toBeVisible()
  await expect(admin.getByTestId("overview-registered")).toBeVisible()
  await expect(admin.getByTestId("overview-tests")).toBeVisible()

  const supervisor = await signIn(browser, "supervisor@swachhasetu.local")
  await supervisor.goto("/app/supervisor/assistant")
  await expect(supervisor.getByTestId("agent-status")).toBeVisible()
  await supervisor.getByRole("button", { name: "Today's operations report" }).click()
  const result = supervisor.getByTestId("agent-result").first()
  await expect(result.getByRole("heading", { name: "Daily operations report" })).toBeVisible()
  await expect(result.getByRole("button", { name: "Download" })).toBeVisible()
})
