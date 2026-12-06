import { expect, test } from "@playwright/test"

const password = "LocalDev-148"
const widths = [320, 390, 768, 1024, 1440, 1920]

test("recovery panel remains usable across required widths", async ({ page }, testInfo) => {
  test.setTimeout(90_000)
  await page.goto("/sign-in")
  await page.getByLabel("Email").fill("supervisor@swachhasetu.local")
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page.getByRole("heading", { name: "Supervisor overview" })).toBeVisible()
  await page.getByRole("link", { name: "Route planner" }).click()
  await page.getByRole("button", { name: "Create recovery demonstration" }).click()
  await expect(page.getByRole("heading", { name: "Route planner" })).toBeVisible()
  await page.getByRole("button", { name: "Generate plan" }).click()
  await expect(page.getByText("Optimization finished. The result is a simulated plan, not a dispatch to municipal staff.")).toBeVisible({ timeout: 40_000 })
  await expect(page.getByTestId("disruption-panel")).toBeVisible()
  for (const width of widths) {
    await page.setViewportSize({ width, height: 800 })
    await expect(page.getByRole("button", { name: "Record disruption" })).toBeVisible()
    await page.screenshot({ path: `../docs/stage6-screenshots/${testInfo.project.name}-${width}.png`, fullPage: true })
  }
})
