import { expect, test } from "@playwright/test"

const password = "LocalDev-148"

const accounts = [
  ["citizen@swachhasetu.local", "Citizen overview", "/app/supervisor"],
  ["supervisor@swachhasetu.local", "Supervisor overview", "/app/administrator"],
  ["worker@swachhasetu.local", "Worker overview", "/app/driver"],
  ["driver@swachhasetu.local", "Driver overview", "/app/worker"],
  ["administrator@swachhasetu.local", "Administrator overview", "/app/citizen"],
] as const

test("shows the academic identity", async ({ page }, testInfo) => {
  await page.goto("/")
  await expect(
    page.getByRole("heading", { name: "Connecting citizens. Creating cleaner cities." }),
  ).toBeVisible()
  await expect(page.getByText("ಸ್ವಚ್ಛ ಸೇತು").first()).toBeVisible()
  await expect(page.getByText("Academic prototype", { exact: true })).toBeVisible()
  await expect(page.getByText("Simulation notice", { exact: true })).toBeVisible()
  await page.screenshot({
    path: `../docs/stage1-screenshots/${testInfo.project.name}-landing.png`,
    fullPage: true,
  })
})

test("keeps each seeded role inside its own workspace", async ({ page }, testInfo) => {
  for (const [email, heading, forbidden] of accounts) {
    await page.goto("/sign-in")
    await page.getByLabel("Email").fill(email)
    await page.getByLabel("Password").fill(password)
    await page.getByRole("button", { name: "Sign in" }).click()
    await expect(page.getByRole("heading", { name: heading })).toBeVisible()
    if (testInfo.project.name === "desktop" && email.startsWith("citizen")) {
      await page.screenshot({
        path: "../docs/stage1-screenshots/desktop-citizen.png",
        fullPage: true,
      })
    }
    await page.goto(forbidden)
    await expect(page.getByRole("heading", { name: "That area is outside your role" })).toBeVisible()
  }
})

test("registers only a citizen", async ({ page }) => {
  const email = `stage1-ui-${Date.now()}@swachhasetu.local`
  await page.goto("/register")
  await expect(page.getByText("This creates a citizen account only.")).toBeVisible()
  await page.getByLabel("Name").fill("Browser Citizen")
  await page.getByLabel("Email").fill(email)
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Create citizen account" }).click()
  await expect(page.getByRole("heading", { name: "Citizen overview" })).toBeVisible()
  await expect(page.getByText("No ward is assigned to this account.")).toBeVisible()
  await page.goto("/app/administrator")
  await expect(page.getByRole("heading", { name: "That area is outside your role" })).toBeVisible()
})
