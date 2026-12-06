import { expect, test } from "@playwright/test"
import { openSupervisorComplaint, signIn, signOut, submitSimulatedComplaint } from "./complaint-flow.ts"

const widths = [320, 390, 768, 1024, 1440, 1920]

test("duplicate review remains usable across locked widths", async ({ page }, testInfo) => {
  test.setTimeout(180_000)
  await page.setViewportSize({ width: 1280, height: 800 })
  const created = await submitSimulatedComplaint(page, testInfo)
  await signOut(page)
  await signIn(page, "supervisor@swachhasetu.local")
  await openSupervisorComplaint(page, created.id)
  await expect(page.getByRole("heading", { name: "Verify complaint" })).toBeVisible()
  await expect(page.getByTestId("duplicate-review")).toBeVisible()
  for (const width of widths) {
    await page.setViewportSize({ width, height: width < 768 ? 720 : 900 })
    await expect(page.getByRole("heading", { name: "Verify complaint" })).toBeVisible()
    await expect(page.getByTestId("duplicate-review")).toBeVisible()
    await page.screenshot({
      path: `../docs/stage7-screenshots/${testInfo.project.name}-w${width}.png`,
      fullPage: true,
    })
  }
})
