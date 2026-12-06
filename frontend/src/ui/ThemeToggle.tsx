import { cycleTheme, useTheme } from "../theme/theme.ts"

const LABEL = { light: "Light theme", dark: "Dark theme", system: "Match device" } as const

export function ThemeToggle({ className = "" }: { className?: string }) {
  const theme = useTheme()
  return (
    <button
      type="button"
      onClick={cycleTheme}
      className={`grid h-10 w-10 place-items-center rounded-full border transition-colors ${className}`}
      aria-label={`${LABEL[theme.choice]}. Change theme.`}
      title={LABEL[theme.choice]}
    >
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {theme.choice === "dark" ? (
          <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
        ) : theme.choice === "system" ? (
          <>
            <rect x="3" y="4" width="18" height="12" rx="2" />
            <path d="M8 20h8M12 16v4" />
          </>
        ) : (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
          </>
        )}
      </svg>
    </button>
  )
}
