import { expect, test } from "@playwright/test"
import { openSupervisorComplaint, signIn, signOut, submitSimulatedComplaint } from "./complaint-flow.ts"

const widths = [320, 390, 768, 1024, 1440, 1920]

test("analysis panel remains usable across locked widths", async ({ page }, testInfo) => {
  test.setTimeout(120_000)
  await page.setViewportSize({ width: 1280, height: 800 })
  const created = await submitSimulatedComplaint(page, testInfo)
  await signOut(page)
  await signIn(page, "supervisor@swachhasetu.local")
  await openSupervisorComplaint(page, created.id)
  await expect(page.getByText(created.marker)).toBeVisible()
  for (const width of widths) {
    await page.setViewportSize({ width, height: width < 768 ? 720 : 900 })
    await expect(page.getByRole("heading", { name: "Verify complaint" })).toBeVisible()
    await expect(page.getByTestId("analysis-status")).toBeVisible()
    await page.screenshot({
      path: `../docs/stage5-screenshots/${testInfo.project.name}-w${width}.png`,
      fullPage: true,
    })
  }
})
