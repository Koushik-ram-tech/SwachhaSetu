import { expect, test } from "@playwright/test"

const password = "LocalDev-148"

test("supervisor runs and approves a hand-checked plan", async ({ page }, testInfo) => {
  await page.goto("/sign-in")
  await page.getByLabel("Email").fill("supervisor@swachhasetu.local")
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page.getByRole("heading", { name: "Supervisor overview" })).toBeVisible()
  await page.getByRole("link", { name: "Route planner" }).click()
  await expect(page.getByRole("heading", { name: "Route planner" })).toBeVisible()
  await page.getByRole("button", { name: "Run hand-checked benchmark" }).click()
  await expect(page.getByText("Optimization finished. The result is a simulated plan, not a dispatch to municipal staff.")).toBeVisible({ timeout: 30_000 })
  await expect(page.getByRole("cell", { name: "feasible", exact: true }).first()).toBeVisible()
  await expect(page.getByRole("cell", { name: "AT1", exact: true }).first()).toBeVisible()
  await expect(page.getByText("synthetic_hand_checked", { exact: false }).first()).toBeVisible()
  await page.screenshot({
    path: `../docs/stage3-screenshots/${testInfo.project.name}-planner.png`,
    fullPage: true,
  })
  await page.getByRole("button", { name: "Approve plan" }).click()
  await expect(page.getByText("Plan approved for this simulated scenario.")).toBeVisible()
})

test("a citizen cannot open the route planner", async ({ page }) => {
  await page.goto("/sign-in")
  await page.getByLabel("Email").fill("citizen@swachhasetu.local")
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page.getByRole("heading", { name: "Citizen overview" })).toBeVisible()
  await page.goto("/app/supervisor/planner")
  await expect(page.getByRole("heading", { name: "That area is outside your role" })).toBeVisible()
})
