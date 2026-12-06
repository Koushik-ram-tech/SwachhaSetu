import { useEffect, useRef, useState, type ReactNode } from "react"
import { Link } from "react-router-dom"
import { LiveOrb } from "../brand/live-orb.tsx"

export function Page({
  title,
  subtitle,
  back,
  actions,
  children,
}: {
  title: string
  subtitle?: ReactNode
  back?: { to: string; label: string }
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="page-in mx-auto grid w-full max-w-5xl gap-5">
      <header className="grid gap-2">
        {back ? (
          <Link to={back.to} className="group flex w-fit items-center gap-1.5 text-sm font-semibold text-muted hover:text-ink">
            <span className="transition-transform group-hover:-translate-x-0.5">←</span> {back.label}
          </Link>
        ) : null}
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="grid gap-1">
            <h1 className="text-[1.75rem] font-extrabold sm:text-[2.1rem]">{title}</h1>
            {subtitle ? <p className="text-muted">{subtitle}</p> : null}
          </div>
          {actions ? <div className="flex flex-wrap gap-2">{actions}</div> : null}
        </div>
      </header>
      {children}
    </section>
  )
}

/** Dark petroleum welcome banner with a live orb, used on each role's home screen. */
export function Hero({
  eyebrow,
  title,
  text,
  children,
  orb = true,
}: {
  eyebrow?: string
  title: ReactNode
  text?: ReactNode
  children?: ReactNode
  orb?: boolean
}) {
  return (
    <div className="hero-banner p-5 sm:p-7">
      <div className="flex items-start justify-between gap-4">
        <div className="grid min-w-0 gap-2">
          {eyebrow ? (
            <p className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.14em] text-champagne">
              <span className="live-dot" style={{ background: "#7bd389", color: "#7bd389" }} />
              {eyebrow}
            </p>
          ) : null}
          <h2 className="text-2xl font-extrabold leading-tight sm:text-[2rem]">{title}</h2>
          {text ? <p className="max-w-xl text-ivory/75">{text}</p> : null}
        </div>
        {orb ? (
          <span className="hidden shrink-0 sm:block">
            <LiveOrb size={84} interactive />
          </span>
        ) : null}
      </div>
      {children ? <div className="mt-5">{children}</div> : null}
    </div>
  )
}

export function Card({ children, className = "", ...rest }: { children: ReactNode; className?: string; "data-testid"?: string }) {
  return (
    <div className={`card p-4 sm:p-5 ${className}`} {...rest}>
      {children}
    </div>
  )
}

export type Tone = "good" | "warn" | "bad" | "info" | "plain"

export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={`badge tone-${tone}`}>{children}</span>
}

export function reportTone(status: string): Tone {
  if (status === "resolved") return "good"
  if (status === "rejected") return "plain"
  if (status === "needs_clarification") return "warn"
  if (status === "cleanup_task_created" || status === "verified") return "info"
  if (status === "linked") return "plain"
  return "warn"
}

export function jobTone(status: string): Tone {
  if (status === "completed") return "good"
  if (status === "awaiting_review") return "info"
  if (status === "needs_reassignment") return "bad"
  if (status === "in_progress") return "warn"
  return "plain"
}

export function Loading({ label = "Loading…", rows = 3 }: { label?: string; rows?: number }) {
  return (
    <div className="grid gap-3 py-2" role="status" aria-label={label}>
      <span className="sr-only">{label}</span>
      <div className="skeleton h-9 w-56" />
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="skeleton h-20" style={{ opacity: 1 - index * 0.2 }} />
      ))}
    </div>
  )
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-bad-bg px-4 py-3 text-sm text-bad" role="alert">
      <span>{message}</span>
      {onRetry ? (
        <button type="button" className="font-bold underline" onClick={onRetry}>
          Try again
        </button>
      ) : null}
    </div>
  )
}

export function Notice({ tone = "info", children }: { tone?: Tone; children: ReactNode }) {
  return <div className={`rounded-xl px-4 py-3 text-sm tone-${tone}`}>{children}</div>
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="card grid justify-items-center gap-3 px-6 py-12 text-center">
      <LiveOrb size={56} interactive />
      <p className="text-lg font-extrabold">{title}</p>
      {children ? <div className="max-w-sm text-muted">{children}</div> : null}
    </div>
  )
}

export function Tabs<T extends string>({
  value,
  onChange,
  options,
}: {
  value: T
  onChange: (value: T) => void
  options: { value: T; label: string; count?: number }[]
}) {
  return (
    <div className="tabs" role="tablist">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="tab"
          className="tab"
          aria-selected={value === option.value}
          onClick={() => onChange(option.value)}
        >
          {option.label}
          {option.count ? <span className="ml-1.5 rounded-full bg-gold/20 px-1.5 text-[0.72rem] text-gold-text">{option.count}</span> : null}
        </button>
      ))}
    </div>
  )
}

/** Counts up to `value` once, quickly. Respects reduced motion. */
export function useCountUp(value: number, duration = 700) {
  const [shown, setShown] = useState(value)
  const from = useRef(0)
  useEffect(() => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
    const start = from.current
    from.current = value
    if (reduce || start === value) {
      setShown(value)
      return
    }
    let raf = 0
    const began = performance.now()
    const step = (now: number) => {
      const t = Math.min(1, (now - began) / duration)
      const eased = 1 - Math.pow(1 - t, 3)
      setShown(Math.round(start + (value - start) * eased))
      if (t < 1) raf = requestAnimationFrame(step)
    }
    raf = requestAnimationFrame(step)
    return () => cancelAnimationFrame(raf)
  }, [value, duration])
  return shown
}

const STAT_ACCENT: Record<Tone, string> = {
  good: "bg-good",
  warn: "bg-warn",
  bad: "bg-bad",
  info: "bg-info",
  plain: "bg-gold",
}

export function Stat({ label, value, to, tone = "plain" }: { label: string; value: number; to?: string; tone?: Tone }) {
  const shown = useCountUp(value)
  const alert = tone === "bad" && value > 0
  const body = (
    <div className={`card relative grid h-full gap-1 overflow-hidden p-4 ${to ? "card-link" : ""}`}>
      <span className={`absolute inset-x-0 top-0 h-1 ${STAT_ACCENT[tone]} ${value > 0 ? "opacity-80" : "opacity-25"}`} aria-hidden="true" />
      <span className={`text-[2rem] leading-none font-extrabold tabular-nums ${alert ? "text-bad" : ""}`}>{shown}</span>
      <span className="text-sm font-semibold text-muted">{label}</span>
      {to ? <span className="arrow absolute right-4 bottom-4 text-muted">→</span> : null}
    </div>
  )
  return to ? (
    <Link to={to} className="block h-full">
      {body}
    </Link>
  ) : (
    body
  )
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="label">
      {label}
      {children}
      {hint ? <span className="hint">{hint}</span> : null}
    </label>
  )
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const closeRef = useRef(onClose)
  useEffect(() => {
    closeRef.current = onClose
  }, [onClose])
  useEffect(() => {
    const key = (event: KeyboardEvent) => event.key === "Escape" && closeRef.current()
    document.addEventListener("keydown", key)
    const overflow = document.body.style.overflow
    document.body.style.overflow = "hidden"
    return () => {
      document.removeEventListener("keydown", key)
      document.body.style.overflow = overflow
    }
  }, [])
  return (
    <div className="modal-backdrop fixed inset-0 z-[1000] grid place-items-end bg-black/45 backdrop-blur-[2px] sm:place-items-center" role="dialog" aria-modal="true" aria-label={title}>
      <button type="button" className="absolute inset-0 cursor-default" aria-label="Close" onClick={onClose} />
      <div className="modal-sheet relative z-10 max-h-[92vh] w-full overflow-y-auto rounded-t-3xl border border-line bg-card p-5 shadow-2xl sm:max-w-lg sm:rounded-3xl sm:p-6">
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 className="text-xl font-extrabold">{title}</h2>
          <button type="button" className="grid h-9 w-9 place-items-center rounded-full text-xl text-muted hover:bg-soft" onClick={onClose} aria-label="Close">
            ×
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}
