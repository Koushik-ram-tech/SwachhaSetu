import { useEffect, useMemo, useState } from "react"
import type { ReactNode } from "react"
import { ThemeState, type ThemeChoice } from "./context.ts"

const STORAGE_KEY = "swachhasetu.theme"

function systemTheme(): "light" | "dark" {
  if (typeof window === "undefined" || !window.matchMedia) return "light"
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"
}

function readChoice(): ThemeChoice {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === "light" || stored === "dark" || stored === "system") return stored
  } catch {
    /* private mode */
  }
  return "light"
}

function apply(choice: ThemeChoice) {
  const resolved = choice === "system" ? systemTheme() : choice
  document.documentElement.dataset.theme = resolved
  document.documentElement.dataset.themeChoice = choice
  document.documentElement.style.colorScheme = resolved
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [choice, setChoice] = useState<ThemeChoice>(readChoice)

  useEffect(() => {
    apply(choice)
    try {
      localStorage.setItem(STORAGE_KEY, choice)
    } catch {
      /* private mode */
    }
    if (choice !== "system" || !window.matchMedia) return
    const media = window.matchMedia("(prefers-color-scheme: dark)")
    const onChange = () => apply("system")
    media.addEventListener("change", onChange)
    return () => media.removeEventListener("change", onChange)
  }, [choice])

  const value = useMemo(
    () => ({
      choice,
      resolved: choice === "system" ? systemTheme() : choice,
      setChoice,
    }),
    [choice],
  )
  return <ThemeState value={value}>{children}</ThemeState>
}
