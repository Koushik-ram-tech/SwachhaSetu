import { expect, test } from "@playwright/test"
import { openSupervisorComplaint, signIn, signOut, submitSimulatedComplaint } from "./complaint-flow.ts"

test("citizen reports waste and a supervisor creates one cleanup task", async ({ page, browser }, testInfo) => {
  test.setTimeout(120_000)
  const created = await submitSimulatedComplaint(page, testInfo)
  await expect(page.getByText("Photograph analysis, if enabled, continues after this confirmation.")).toBeVisible()
  await page.screenshot({
    path: `../docs/stage4-screenshots/${testInfo.project.name}-citizen-submit.png`,
    fullPage: true,
  })
  await page.getByRole("link", { name: "Open this complaint" }).click()
  await expect(page).toHaveURL(new RegExp(`/app/citizen/complaints/${created.id}`))
  await expect(page.getByTestId("complaint-status")).toContainText("has not reviewed")
  await page.screenshot({
    path: `../docs/stage4-screenshots/${testInfo.project.name}-citizen-status.png`,
    fullPage: true,
  })

  await signOut(page)
  await signIn(page, "supervisor@swachhasetu.local")
  await expect(page.getByRole("heading", { name: "Supervisor overview" })).toBeVisible()
  await openSupervisorComplaint(page, created.id)
  await expect(page.getByText(created.marker)).toBeVisible()
  await page.screenshot({
    path: `../docs/stage4-screenshots/${testInfo.project.name}-supervisor-review.png`,
    fullPage: true,
  })
  await page.getByTestId("verify-complaint").click()
  await expect(page.getByText("Saved.")).toBeVisible({ timeout: 20_000 })
  await expect(page.getByTestId("create-cleanup-task")).toBeEnabled()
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

  await signOut(page)
  await signIn(page, "citizen@swachhasetu.local")
  await page.goto(`/app/citizen/complaints/${created.id}`)
  await expect(page.getByTestId("complaint-status")).toContainText("verified cleanup task")
  await page.screenshot({
    path: `../docs/stage4-screenshots/${testInfo.project.name}-citizen-updated.png`,
    fullPage: true,
  })

  const denied = await browser.newPage()
  await signIn(denied, "worker@swachhasetu.local")
  await expect(denied.getByRole("heading", { name: "Worker overview" })).toBeVisible()
  await denied.goto("/app/supervisor/complaints")
  await expect(denied.getByRole("heading", { name: "That area is outside your role" })).toBeVisible()
  await denied.goto(`/app/supervisor/complaints/${created.id}`)
  await expect(denied.getByRole("heading", { name: "That area is outside your role" })).toBeVisible()
  await denied.close()
})
