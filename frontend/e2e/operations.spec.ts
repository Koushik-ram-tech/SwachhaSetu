import { expect, test } from "@playwright/test"

const password = "LocalDev-148"

test("supervisor manages a simulated day from stored records", async ({ page }, testInfo) => {
  const code = `browser-${testInfo.project.name}-${Date.now()}`
  await page.goto("/sign-in")
  await page.getByLabel("Email").fill("supervisor@swachhasetu.local")
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page.getByRole("heading", { name: "Supervisor overview" })).toBeVisible()
  await page.getByLabel("Scenario identifier").fill(code)
  await page.getByLabel("Scenario identifier").press("Enter")
  await expect(page.getByText("Simulated day stored. Historical records were left unchanged.")).toBeVisible()
  await expect(page.getByText(`Selected scenario ${code}`)).toBeVisible()
  await expect(page.getByTestId("absent_workers")).toHaveText("0")
  await expect(page.getByTestId("available_compactors")).toHaveText("1")
  await page.screenshot({
    path: `../docs/stage2-screenshots/${testInfo.project.name}-overview.png`,
    fullPage: true,
  })

  await page.getByRole("link", { name: "Workforce" }).click()
  await expect(page.getByRole("heading", { name: "Workforce" })).toBeVisible()
  await page.getByRole("button", { name: "Mark Simulated pourakarmika 1 absent" }).click()
  await expect(page.getByText("Attendance saved for Simulated pourakarmika 1.")).toBeVisible()

  await page.getByRole("link", { name: "Fleet" }).click()
  await expect(page.getByText("SIM-CP-01", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "Release crew from SIM-CP-01" }).click()
  await expect(page.getByText("Crew released from SIM-CP-01.")).toBeVisible()
  await page.getByRole("button", { name: "Mark SIM-CP-01 unavailable" }).click()
  await expect(page.getByText("Availability saved for SIM-CP-01.")).toBeVisible()
  await page.screenshot({
    path: `../docs/stage2-screenshots/${testInfo.project.name}-fleet.png`,
    fullPage: true,
  })

  await page.getByRole("link", { name: "Collection tasks" }).click()
  await expect(page.getByRole("cell", { name: /household_collection/ }).first()).toBeVisible()
  await page.getByRole("link", { name: "Provenance" }).click()
  await expect(page.getByText("households_summary_versus_block_sum")).toBeVisible()
  await expect(page.getByText("unresolved").first()).toBeVisible()
  await page.screenshot({
    path: `../docs/stage2-screenshots/${testInfo.project.name}-provenance.png`,
    fullPage: true,
  })

  await page.getByRole("link", { name: "Overview" }).click()
  await expect(page.getByText(`Selected scenario ${code}`)).toBeVisible()
  await expect(page.getByTestId("absent_workers")).toHaveText("1")
  await expect(page.getByTestId("available_compactors")).toHaveText("0")
})
