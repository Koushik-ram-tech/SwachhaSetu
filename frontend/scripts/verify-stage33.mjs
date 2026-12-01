import { chromium } from "@playwright/test"
import { mkdirSync, writeFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const out = join(dirname(fileURLToPath(import.meta.url)), "../../docs/stage3.3-screenshots/final")
mkdirSync(out, { recursive: true })
const password = "LocalDev-148"
const widths = [320, 390, 768, 1024, 1440, 1920]
const height = 900

async function overflow(page) {
  return page.evaluate(() => {
    const root = document.documentElement
    const dx = Math.round(root.scrollWidth - root.clientWidth)
    const offenders = [...document.querySelectorAll("body *")]
      .filter((el) => el instanceof HTMLElement)
      .filter((el) => el.scrollWidth > el.clientWidth + 8)
      .slice(0, 8)
      .map((el) => ({
        tag: el.tagName.toLowerCase(),
        cls: (el.className || "").toString().slice(0, 80),
        sw: el.scrollWidth,
        cw: el.clientWidth,
      }))
    return { dx, offenders }
  })
}

async function signIn(page, email) {
  await page.goto("http://127.0.0.1:5173/sign-in")
  await page.getByLabel("Email").fill(email)
  await page.getByLabel("Password").fill(password)
  await page.getByRole("button", { name: "Sign in" }).click()
}

const report = []
const browser = await chromium.launch()
const page = await browser.newPage()
page.on("console", (msg) => {
  if (msg.type() === "error") report.push({ consoleError: msg.text() })
})

async function capture(name, theme) {
  await page.evaluate((value) => {
    localStorage.setItem("swachhasetu.theme", value)
    document.documentElement.dataset.theme = value
    document.documentElement.dataset.themeChoice = value
  }, theme)
  await page.reload({ waitUntil: "networkidle" })
  const shot = `${name}-${theme}.png`
  await page.screenshot({ path: join(out, shot), fullPage: true })
  const measure = await overflow(page)
  report.push({ name, theme, width: page.viewportSize()?.width, ...measure, shot })
}

for (const width of widths) {
  await page.setViewportSize({ width, height: width <= 390 ? 720 : height })
  await page.goto("http://127.0.0.1:5173/")
  await capture(`home-${width}`, "light")
  if (width === 390 || width === 1440) await capture(`home-${width}`, "dark")
  await page.goto("http://127.0.0.1:5173/sign-in")
  await capture(`signin-${width}`, "light")
}

await page.setViewportSize({ width: 390, height: 844 })
await page.evaluate(() => {
  localStorage.setItem("swachhasetu.theme", "light")
  document.documentElement.dataset.theme = "light"
})
await signIn(page, "citizen@swachhasetu.local")
await page.getByRole("heading", { name: "Citizen overview" }).waitFor()
await capture("citizen-390", "light")
await page.getByRole("button", { name: "Account" }).click()
await page.getByRole("button", { name: "Sign out" }).click()

await signIn(page, "worker@swachhasetu.local")
await page.getByRole("heading", { name: "Worker overview" }).waitFor()
await capture("worker-390", "light")
await page.getByRole("button", { name: "Account" }).click()
await page.getByRole("button", { name: "Sign out" }).click()

await signIn(page, "driver@swachhasetu.local")
await page.getByRole("heading", { name: "Driver overview" }).waitFor()
await capture("driver-390", "light")
await page.getByRole("button", { name: "Account" }).click()
await page.getByRole("button", { name: "Sign out" }).click()

for (const width of [320, 768, 1024, 1440, 1920]) {
  await page.setViewportSize({ width, height: width <= 320 ? 720 : height })
  await signIn(page, "supervisor@swachhasetu.local")
  await page.getByRole("heading", { name: "Supervisor overview" }).waitFor({ timeout: 15000 })
  await page.getByText("Selected scenario", { timeout: 15000 }).waitFor().catch(() => {})
  await capture(`supervisor-overview-${width}`, "light")
  if (width === 1440) await capture(`supervisor-overview-${width}`, "dark")
  await page.getByRole("link", { name: "Workforce" }).click()
  await page.getByRole("heading", { name: "Workforce" }).waitFor()
  await capture(`supervisor-workforce-${width}`, "light")
  await page.getByRole("link", { name: "Route planner" }).click()
  await page.getByRole("heading", { name: "Route planner" }).waitFor()
  await capture(`supervisor-planner-${width}`, width === 1440 ? "dark" : "light")
  await page.getByRole("button", { name: "Account" }).click()
  await page.getByRole("button", { name: "Sign out" }).click()
}

await page.setViewportSize({ width: 1440, height: 900 })
await signIn(page, "administrator@swachhasetu.local")
await page.getByRole("heading", { name: "Administrator overview" }).waitFor()
await capture("administrator-1440", "light")
await page.getByRole("link", { name: "Dataset management" }).click()
await page.getByRole("heading", { name: "Dataset management" }).waitFor()
await capture("administrator-datasets-1440", "light")

await browser.close()
writeFileSync(join(out, "overflow-report.json"), JSON.stringify(report, null, 2))
const interesting = report.filter((row) => row.dx > 8 || row.consoleError)
console.log(JSON.stringify(interesting.length ? interesting : report.slice(0, 12), null, 2))
console.log("overflow rows", report.filter((row) => row.dx > 8).length, "of", report.length)
