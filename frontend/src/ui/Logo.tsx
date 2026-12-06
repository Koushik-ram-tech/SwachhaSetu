import { LiveOrb } from "../brand/live-orb.tsx"

/** SwachhaSetu mark: the LiveOrb plus the wordmark. The orb watches the pointer when `live` is on. */
export function Logo({
  compact = false,
  live = true,
  size = 34,
  tone = "auto",
}: {
  compact?: boolean
  live?: boolean
  size?: number
  tone?: "auto" | "light"
}) {
  return (
    <span className="inline-flex items-center gap-2">
      <LiveOrb size={size} interactive={live} blink={live} />
      {compact ? null : (
        <span className="grid leading-none">
          <span className={`text-[1.08rem] font-extrabold tracking-tight ${tone === "light" ? "text-ivory" : ""}`}>SwachhaSetu</span>
          <span lang="kn" className={`mt-1 text-[0.68rem] ${tone === "light" ? "text-champagne/80" : "text-muted"}`}>
            ಸ್ವಚ್ಛ ಸೇತು
          </span>
        </span>
      )}
    </span>
  )
}
