import { expect, type Page, type TestInfo } from "@playwright/test"
import path from "node:path"

export const password = "LocalDev-148"
const photo = path.join(import.meta.dirname, "fixtures", "simulated-waste.jpg")

export async function signOut(page: Page) {
  await page.getByRole("button", { name: "Account" }).click()
  await page.getByRole("button", { name: "Sign out" }).click()
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible()
}

export async function signIn(page: Page, email: string) {
  await page.goto("/sign-in")
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible()
  await page.getByLabel("Email").fill(email)
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page).toHaveURL(/\/app\//)
}

export async function submitSimulatedComplaint(page: Page, testInfo: TestInfo) {
  const marker = `e2e-${testInfo.project.name}-${testInfo.testId}`
  await signIn(page, "citizen@swachhasetu.local")
  await page.getByRole("link", { name: "Report waste" }).first().click()
  await expect(page.getByRole("heading", { name: "Report waste" })).toBeVisible()
  await page.getByLabel("Optional description").fill(`Simulated isolated report ${marker}.`)
  await page.locator('input[type="file"]').setInputFiles(photo)
  await expect(page.getByRole("img", { name: "Selected waste photograph preview" })).toBeVisible()
  const map = page.locator(".leaflet-container")
  await expect(map).toBeVisible()
  await map.click({ position: { x: 120, y: 120 } })
  await expect(page.getByTestId("selected-coordinates")).toBeVisible()
  await page.getByRole("button", { name: "Submit report" }).click()
  await expect(page.getByTestId("complaint-reference")).toBeVisible({ timeout: 20_000 })
  const reference = (await page.getByTestId("complaint-reference").textContent())?.trim() ?? ""
  expect(reference.startsWith("SS-")).toBeTruthy()
  const href = await page.getByRole("link", { name: "Open this complaint" }).getAttribute("href")
  expect(href).toBeTruthy()
  const id = href!.split("/").filter(Boolean).pop() ?? ""
  expect(id.length).toBeGreaterThan(8)
  return { reference, id, marker }
}

export async function openSupervisorComplaint(page: Page, complaintId: string) {
  await page.goto(`/app/supervisor/complaints/${complaintId}`)
  await expect(page.getByRole("heading", { name: "Verify complaint" })).toBeVisible()
  await expect(page.getByTestId("analysis-status")).toBeVisible()
}
