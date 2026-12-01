import { useTheme } from "../theme/useTheme.ts"
import type { ThemeChoice } from "../theme/context.ts"

const order: ThemeChoice[] = ["light", "dark", "system"]
const label: Record<ThemeChoice, string> = {
  light: "Light theme",
  dark: "Dark theme",
  system: "System theme",
}

export function ThemeToggle() {
  const theme = useTheme()
  function next() {
    const index = order.indexOf(theme.choice)
    theme.setChoice(order[(index + 1) % order.length] ?? "light")
  }
  return (
    <button
      className="grid h-10 w-10 place-items-center rounded-full border border-forest/15 text-forest"
      type="button"
      onClick={next}
      aria-label={`${label[theme.choice]}. Switch theme.`}
    >
      {theme.choice === "dark" ? <Moon /> : theme.choice === "system" ? <SystemMark /> : <Sun />}
    </button>
  )
}

function Sun() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
      <circle cx="9" cy="9" r="3" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M9 1.5v2M9 14.5v2M1.5 9h2M14.5 9h2M3.4 3.4l1.4 1.4M13.2 13.2l1.4 1.4M14.6 3.4l-1.4 1.4M4.8 13.2l-1.4 1.4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  )
}

function Moon() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
      <path d="M12.5 2.2a6.2 6.2 0 1 0 3.3 10.8A6.5 6.5 0 0 1 12.5 2.2Z" fill="none" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  )
}

function SystemMark() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
      <rect x="2" y="3" width="14" height="10" rx="1.5" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M7 15.5h4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  )
}
