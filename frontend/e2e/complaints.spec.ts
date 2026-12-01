import { expect, test } from "@playwright/test"
import path from "node:path"

const password = "LocalDev-148"
const photo = path.join(import.meta.dirname, "fixtures", "simulated-waste.jpg")

test("citizen reports waste and a supervisor creates one cleanup task", async ({ page, browser }, testInfo) => {
  test.setTimeout(120_000)
  await page.goto("/sign-in")
  await page.getByLabel("Email").fill("citizen@swachhasetu.local")
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page.getByRole("heading", { name: "Citizen overview" })).toBeVisible()
  await page.getByRole("link", { name: "Report waste" }).first().click()
  await expect(page.getByRole("heading", { name: "Report waste" })).toBeVisible()
  await page.locator('input[type="file"]').setInputFiles(photo)
  await expect(page.getByRole("img", { name: "Selected waste photograph preview" })).toBeVisible()
  const map = page.locator(".leaflet-container")
  await expect(map).toBeVisible()
  await map.click({ position: { x: 120, y: 120 } })
  await expect(page.getByTestId("selected-coordinates")).toBeVisible()
  await page.getByRole("button", { name: "Submit report" }).click()
  await expect(page.getByTestId("complaint-reference")).toBeVisible()
  const reference = (await page.getByTestId("complaint-reference").textContent())?.trim() ?? ""
  expect(reference.startsWith("SS-")).toBeTruthy()
  await page.screenshot({
    path: `../docs/stage4-screenshots/${testInfo.project.name}-citizen-submit.png`,
    fullPage: true,
  })
  await page.getByRole("link", { name: "Open this complaint" }).click()
  await expect(page.getByTestId("complaint-status")).toContainText("has not reviewed")
  await page.screenshot({
    path: `../docs/stage4-screenshots/${testInfo.project.name}-citizen-status.png`,
    fullPage: true,
  })

  await page.getByRole("button", { name: "Account" }).click()
  await page.getByRole("button", { name: "Sign out" }).click()
  await page.goto("/sign-in")
  await page.getByLabel("Email").fill("supervisor@swachhasetu.local")
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page.getByRole("heading", { name: "Supervisor overview" })).toBeVisible()
  const code = `c4-${testInfo.project.name}-${Date.now()}`
  await page.getByLabel("Scenario identifier").fill(code)
  await page.getByLabel("Scenario identifier").press("Enter")
  await expect(page.getByText("Simulated day stored. Historical records were left unchanged.")).toBeVisible()
  await page.getByRole("link", { name: "Complaints" }).first().click()
  await expect(page.getByRole("heading", { name: "Complaints" })).toBeVisible()
  await page.getByRole("link", { name: new RegExp(reference) }).click()
  await expect(page.getByRole("heading", { name: "Verify complaint" })).toBeVisible()
  await page.screenshot({
    path: `../docs/stage4-screenshots/${testInfo.project.name}-supervisor-review.png`,
    fullPage: true,
  })
  await page.getByTestId("verify-complaint").click()
  await expect(page.getByText("Saved.")).toBeVisible()
  await page.getByTestId("create-cleanup-task").click()
  await expect(page.getByTestId("cleanup-task-id")).toBeVisible()
  const taskId = await page.getByTestId("cleanup-task-id").textContent()
  await page.getByTestId("create-cleanup-task").click()
  await expect(page.getByText("A cleanup task already exists for this complaint.")).toBeVisible()
  await expect(page.getByTestId("cleanup-task-id")).toHaveText(taskId ?? "")
  await page.screenshot({
    path: `../docs/stage4-screenshots/${testInfo.project.name}-supervisor-task.png`,
    fullPage: true,
  })

  await page.getByRole("button", { name: "Account" }).click()
  await page.getByRole("button", { name: "Sign out" }).click()
  await page.goto("/sign-in")
  await page.getByLabel("Email").fill("citizen@swachhasetu.local")
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await page.getByRole("link", { name: "My complaints" }).first().click()
  await page.getByRole("link", { name: new RegExp(reference) }).click()
  await expect(page.getByTestId("complaint-status")).toContainText("verified cleanup task")
  await page.screenshot({
    path: `../docs/stage4-screenshots/${testInfo.project.name}-citizen-updated.png`,
    fullPage: true,
  })

  const denied = await browser.newPage()
  await denied.goto("/sign-in")
  await denied.getByLabel("Email").fill("worker@swachhasetu.local")
  await denied.getByLabel("Password").fill(password)
  await denied.getByRole("button", { name: "Sign in" }).click()
  await expect(denied.getByRole("heading", { name: "Worker overview" })).toBeVisible()
  await denied.goto("/app/supervisor/complaints")
  await expect(denied.getByRole("heading", { name: "That area is outside your role" })).toBeVisible()
  await denied.close()
})
