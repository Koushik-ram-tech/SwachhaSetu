import { expect, test } from "@playwright/test"

const password = "LocalDev-148"

test("supervisor records a disruption and reviews a recovery proposal", async ({ page }, testInfo) => {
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
  await page.getByRole("button", { name: "Approve plan" }).click()
  await expect(page.getByText("Plan approved for this simulated scenario.")).toBeVisible()
  await expect(page.getByTestId("disruption-panel")).toBeVisible()
  await expect(page.getByLabel("Simulated resource")).not.toHaveValue("")
  await page.getByRole("button", { name: "Record disruption" }).click()
  await expect(page.getByText("Disruption recorded")).toBeVisible({ timeout: 20_000 })
  await page.screenshot({ path: `../docs/stage6-screenshots/${testInfo.project.name}-disruption.png`, fullPage: true })
  await page.getByRole("button", { name: "Generate recovery proposal" }).click()
  await expect(page.getByTestId("recovery-summary")).toBeVisible({ timeout: 40_000 })
  await page.screenshot({ path: `../docs/stage6-screenshots/${testInfo.project.name}-recovery.png`, fullPage: true })
})

test("worker does not see a disruption action", async ({ page }) => {
  await page.goto("/sign-in")
  await page.getByLabel("Email").fill("worker@swachhasetu.local")
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page.getByRole("heading", { name: "Worker overview" })).toBeVisible()
  await page.goto("/app/worker/tasks")
  await expect(page.getByRole("heading", { name: "Assigned tasks" })).toBeVisible()
  await expect(page.getByText("Record disruption")).toHaveCount(0)
})
