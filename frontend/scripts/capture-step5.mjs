import { chromium } from "@playwright/test"
import { mkdirSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const root = join(dirname(fileURLToPath(import.meta.url)), "../../docs/stage3.3-screenshots")
mkdirSync(root, { recursive: true })
const password = "LocalDev-148"

async function shot(page, name) {
  await page.screenshot({ path: join(root, name), fullPage: true })
}

async function signIn(page, email) {
  await page.goto("http://127.0.0.1:5173/sign-in")
  await page.getByLabel("Email").fill(email)
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
}

async function setTheme(page, choice) {
  await page.evaluate((value) => {
    localStorage.setItem("swachhasetu.theme", value)
    document.documentElement.dataset.theme = value === "system" ? "light" : value
    document.documentElement.dataset.themeChoice = value
  }, choice)
  await page.reload()
}

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })

await page.goto("http://127.0.0.1:5173/sign-in")
await setTheme(page, "light")
await shot(page, "signin-desktop-light.png")
await page.goto("http://127.0.0.1:5173/register")
await shot(page, "register-desktop-light.png")

await signIn(page, "supervisor@swachhasetu.local")
await page.getByRole("heading", { name: "Supervisor overview" }).waitFor()
await shot(page, "supervisor-overview-desktop-light.png")
await page.getByRole("link", { name: "Workforce" }).click()
await page.getByRole("heading", { name: "Workforce" }).waitFor()
await shot(page, "supervisor-workforce-desktop-light.png")
await page.getByRole("link", { name: "Fleet" }).click()
await page.getByRole("heading", { name: "Fleet" }).waitFor()
await shot(page, "supervisor-fleet-desktop-light.png")
await page.getByRole("link", { name: "Route planner" }).click()
await page.getByRole("heading", { name: "Route planner" }).waitFor()
await shot(page, "supervisor-planner-desktop-light.png")
await setTheme(page, "dark")
await page.getByRole("heading", { name: "Route planner" }).waitFor()
await shot(page, "supervisor-planner-desktop-dark.png")
await page.getByRole("link", { name: "Overview" }).click()
await page.getByRole("heading", { name: "Supervisor overview" }).waitFor()
await shot(page, "supervisor-overview-desktop-dark.png")
await page.getByRole("button", { name: "Account" }).click()
await page.getByRole("button", { name: "Sign out" }).click()

await setTheme(page, "light")
await signIn(page, "citizen@swachhasetu.local")
await page.getByRole("heading", { name: "Citizen overview" }).waitFor()
await shot(page, "citizen-overview-desktop-light.png")
await page.getByRole("button", { name: "Account" }).click()
await page.getByRole("button", { name: "Sign out" }).click()

await signIn(page, "worker@swachhasetu.local")
await page.getByRole("heading", { name: "Worker overview" }).waitFor()
await shot(page, "worker-overview-desktop-light.png")
await page.getByRole("button", { name: "Account" }).click()
await page.getByRole("button", { name: "Sign out" }).click()

await signIn(page, "driver@swachhasetu.local")
await page.getByRole("heading", { name: "Driver overview" }).waitFor()
await shot(page, "driver-overview-desktop-light.png")
await page.getByRole("button", { name: "Account" }).click()
await page.getByRole("button", { name: "Sign out" }).click()

await signIn(page, "administrator@swachhasetu.local")
await page.getByRole("heading", { name: "Administrator overview" }).waitFor()
await shot(page, "administrator-overview-desktop-light.png")
await page.getByRole("link", { name: "Dataset management" }).click()
await page.getByRole("heading", { name: "Dataset management" }).waitFor()
await shot(page, "administrator-datasets-desktop-light.png")
await page.getByRole("button", { name: "Account" }).click()
await page.getByRole("button", { name: "Sign out" }).click()

await page.setViewportSize({ width: 390, height: 844 })
await setTheme(page, "light")
await signIn(page, "citizen@swachhasetu.local")
await page.getByRole("heading", { name: "Citizen overview" }).waitFor()
await shot(page, "citizen-overview-mobile-light.png")
await page.getByRole("button", { name: "Account" }).click()
await page.getByRole("button", { name: "Sign out" }).click()

await signIn(page, "supervisor@swachhasetu.local")
await page.getByRole("heading", { name: "Supervisor overview" }).waitFor()
await shot(page, "supervisor-overview-mobile-light.png")
await page.getByRole("link", { name: "Route planner" }).click()
await page.getByRole("heading", { name: "Route planner" }).waitFor()
await shot(page, "supervisor-planner-mobile-light.png")

await browser.close()
console.log("wrote", root)
