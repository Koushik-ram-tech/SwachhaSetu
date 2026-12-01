import { use } from "react"
import { ThemeState } from "./context.ts"

export function useTheme() {
  return use(ThemeState)
}
