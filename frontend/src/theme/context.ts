import { createContext } from "react"

export type ThemeChoice = "light" | "dark" | "system"

export type ThemeValue = {
  choice: ThemeChoice
  resolved: "light" | "dark"
  setChoice: (choice: ThemeChoice) => void
}

export const ThemeState = createContext<ThemeValue>({
  choice: "system",
  resolved: "light",
  setChoice: () => undefined,
})
