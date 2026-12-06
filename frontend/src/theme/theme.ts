import { useSyncExternalStore } from "react"

export type ThemeChoice = "light" | "dark" | "system"
export type Resolved = "light" | "dark"

const KEY = "swachhasetu.theme"
const listeners = new Set<() => void>()
const media = typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null

function read(): ThemeChoice {
  try {
    const stored = localStorage.getItem(KEY)
    if (stored === "light" || stored === "dark" || stored === "system") return stored
  } catch {
    /* private mode */
  }
  return "light"
}

let choice: ThemeChoice = typeof window === "undefined" ? "light" : read()

function resolve(value: ThemeChoice): Resolved {
  return value === "system" ? (media?.matches ? "dark" : "light") : value
}

function apply() {
  const resolved = resolve(choice)
  const root = document.documentElement
  root.dataset.theme = resolved
  root.style.colorScheme = resolved
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", resolved === "dark" ? "#0f1f24" : "#f8f5ef")
}

let snapshot = `${choice}:${typeof window === "undefined" ? "light" : resolve(choice)}`

function emit() {
  snapshot = `${choice}:${resolve(choice)}`
  apply()
  listeners.forEach((listener) => listener())
}

media?.addEventListener("change", () => {
  if (choice === "system") emit()
})

export function setTheme(next: ThemeChoice) {
  choice = next
  try {
    localStorage.setItem(KEY, next)
  } catch {
    /* private mode */
  }
  emit()
}

export function cycleTheme() {
  const order: ThemeChoice[] = ["light", "dark", "system"]
  setTheme(order[(order.indexOf(choice) + 1) % order.length] ?? "light")
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function useTheme(): { choice: ThemeChoice; resolved: Resolved } {
  const value = useSyncExternalStore(subscribe, () => snapshot, () => "light:light")
  const [c, r] = value.split(":") as [ThemeChoice, Resolved]
  return { choice: c, resolved: r }
}
