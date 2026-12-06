import { expect, test } from "@playwright/test"
import { openSupervisorComplaint, signIn, signOut, submitSimulatedComplaint } from "./complaint-flow.ts"

test("supervisor reviews duplicate candidates without blocking verification", async ({ page, browser }, testInfo) => {
  test.setTimeout(180_000)
  const first = await submitSimulatedComplaint(page, testInfo)
  await page.goto("/app/citizen/report")
  const second = await submitSimulatedComplaint(page, testInfo)
  await signOut(page)
  await signIn(page, "supervisor@swachhasetu.local")
  await openSupervisorComplaint(page, first.id)
  await expect(page.getByRole("heading", { name: "Verify complaint" })).toBeVisible()
  await expect(page.getByTestId("duplicate-review")).toBeVisible()
  await page.getByRole("button", { name: "Refresh suggestions" }).click()
  await expect(page.getByText(second.reference)).toBeVisible({ timeout: 20_000 })
  await page.getByRole("button", { name: "Compare photographs" }).first().click()
  await expect(page.getByTestId("duplicate-comparison")).toBeVisible()
  await page.screenshot({
    path: `../docs/stage7-screenshots/${testInfo.project.name}-duplicate-compare.png`,
    fullPage: true,
  })
  await page.getByRole("button", { name: "Confirm same incident" }).first().click()
  await expect(page.getByText("Earlier decisions")).toBeVisible({ timeout: 20_000 })
  await page.screenshot({
    path: `../docs/stage7-screenshots/${testInfo.project.name}-duplicate-confirmed.png`,
    fullPage: true,
  })

  await signOut(page)
  await signIn(page, "citizen@swachhasetu.local")
  await page.goto(`/app/citizen/complaints/${second.id}`)
  await expect(page.getByTestId("complaint-status")).toContainText("linked to an existing cleanup requirement")

  const denied = await browser.newPage()
  await signIn(denied, "worker@swachhasetu.local")
  await denied.goto(`/app/supervisor/complaints/${first.id}`)
  await expect(denied.getByRole("heading", { name: "That area is outside your role" })).toBeVisible()
  await denied.close()
})
