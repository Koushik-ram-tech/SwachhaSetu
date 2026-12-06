import { defineConfig, devices } from "@playwright/test"

const baseURL = process.env.E2E_BASE_URL ?? "http://127.0.0.1:5173"

export default defineConfig({
  testDir: "./e2e",
  // Older specs cover screens retired in decision D39. They stay for the record.
  testMatch: ["workflow.spec.ts"],
  fullyParallel: false,
  // Shared local API/database. Do not raise this without isolated fixtures per worker.
  workers: 1,
  retries: 0,
  use: {
    baseURL,
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 5173",
    url: baseURL,
    reuseExistingServer: true,
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 5"] } },
  ],
})
