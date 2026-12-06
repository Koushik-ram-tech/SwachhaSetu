import { expect, test } from "@playwright/test"
import { openSupervisorComplaint, signIn, signOut, submitSimulatedComplaint } from "./complaint-flow.ts"

test("citizen sees analysis status without waiting at submit", async ({ page }, testInfo) => {
  test.setTimeout(120_000)
  const created = await submitSimulatedComplaint(page, testInfo)
  await expect(page.getByText("Photograph analysis, if enabled, continues after this confirmation.")).toBeVisible()
  await page.getByRole("link", { name: "Open this complaint" }).click()
  await expect(page).toHaveURL(new RegExp(`/app/citizen/complaints/${created.id}`))
  await expect(page.getByTestId("analysis-status")).toBeVisible()
  await expect(page.getByTestId("toggle-uncertain")).toHaveCount(0)
  await page.screenshot({
    path: `../docs/stage5-screenshots/${testInfo.project.name}-citizen-analysis.png`,
    fullPage: true,
  })
})

test("supervisor review shows analysis panel and keeps verification independent", async ({ page }, testInfo) => {
  test.setTimeout(120_000)
  const created = await submitSimulatedComplaint(page, testInfo)
  await signOut(page)
  await signIn(page, "supervisor@swachhasetu.local")
  await expect(page.getByRole("heading", { name: "Supervisor overview" })).toBeVisible()
  await openSupervisorComplaint(page, created.id)
  await expect(page.getByText(created.marker)).toBeVisible()
  await expect(page.getByRole("button", { name: "Hide boxes" })).toBeVisible()
  await expect(page.getByText("Advisory boxes do not set quantity, urgency, staffing, vehicles, or plan approval.")).toBeVisible()
  await expect(page.getByTestId("verify-complaint")).toBeVisible()
  await page.screenshot({
    path: `../docs/stage5-screenshots/${testInfo.project.name}-supervisor-analysis.png`,
    fullPage: true,
  })
})
