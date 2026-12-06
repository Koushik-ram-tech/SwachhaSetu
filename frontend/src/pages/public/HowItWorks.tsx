import { useEffect, useState } from "react"
import type { CSSProperties } from "react"
import { Link, useSearchParams } from "react-router-dom"
import { LiveOrb } from "../../brand/live-orb.tsx"
import { JOURNEY, ROLE_GUIDES, type RoleGuide } from "../../content/roles.ts"
import { PublicLayout } from "./PublicLayout.tsx"
import "./how-it-works.css"

const COLORS: Record<RoleGuide["id"], string> = {
  citizen: "#b18a50",
  supervisor: "#2f6f86",
  worker: "#2f8f5b",
  driver: "#4a62b8",
  administrator: "#8a4f7d",
}

const ICONS: Record<RoleGuide["id"], string> = {
  citizen: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  supervisor: "M9 11l3 3 8-8M20 12v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9",
  worker: "M4 13c.4-4.6 3.4-7.6 8-7.6s7.6 3 8 7.6M3 13h18M9 21v-4.5h6V21",
  driver: "M1 4h14v12H1zM15 9h4l3 3v4h-7M5.5 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM18.5 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
  administrator: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z",
}

const JOURNEY_ROLE: Record<string, RoleGuide["id"]> = {
  Citizen: "citizen",
  Supervisor: "supervisor",
  Worker: "worker",
  Driver: "driver",
}

function RoleIcon({ id, size = 22 }: { id: RoleGuide["id"]; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={ICONS[id]} />
    </svg>
  )
}

/** The six-step loop, with a highlight that walks round it. */
function Journey() {
  const [active, setActive] = useState(0)
  const [paused, setPaused] = useState(false)
  useEffect(() => {
    if (paused || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return
    const timer = window.setInterval(() => setActive((value) => (value + 1) % JOURNEY.length), 2200)
    return () => window.clearInterval(timer)
  }, [paused])

  return (
    <ol className="hiw-journey" onPointerEnter={() => setPaused(true)} onPointerLeave={() => setPaused(false)} aria-label="How one report travels">
      {JOURNEY.map((step, index) => {
        const role = JOURNEY_ROLE[step.who]
        return (
          <li
            key={index}
            className={index === active ? "is-on" : index < active ? "is-done" : ""}
            style={{ "--c": COLORS[role] } as CSSProperties}
            onClick={() => setActive(index)}
          >
            <span className="hiw-j-dot">
              <RoleIcon id={role} size={18} />
            </span>
            <span className="hiw-j-n">Step {index + 1}</span>
            <b>{step.who}</b>
            <span className="hiw-j-text">{step.text}</span>
          </li>
        )
      })}
    </ol>
  )
}

export function HowItWorks() {
  const [params, setParams] = useSearchParams()
  const chosen = ROLE_GUIDES.find((role) => role.id === params.get("role")) ?? ROLE_GUIDES[0]
  const color = COLORS[chosen.id]

  return (
    <PublicLayout>
      <section className="hiw-hero">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 py-14 sm:px-6 sm:py-20">
          <div className="grid justify-items-center gap-4 text-center">
            <span className="hiw-orb">
              <LiveOrb size={72} interactive />
            </span>
            <p className="text-sm font-bold tracking-wide text-champagne uppercase">How it works</p>
            <h1 className="max-w-3xl text-4xl leading-tight font-extrabold tracking-tight text-ivory sm:text-6xl">
              Five roles. <span className="text-champagne">One simple loop.</span>
            </h1>
            <p className="max-w-2xl text-lg text-ivory/75">
              Every report follows the same six steps, from a citizen's photo to a clean street. Each person only sees the screens they need.
            </p>
          </div>
          <Journey />
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-8 px-4 py-14 sm:px-6" aria-labelledby="roles-heading">
        <div className="grid gap-2">
          <h2 id="roles-heading" className="text-3xl font-extrabold tracking-tight sm:text-4xl">
            Pick a role to see what they do
          </h2>
          <p className="text-muted">Responsibilities, screens and the step-by-step workflow for each person.</p>
        </div>

        <div className="hiw-picker" role="tablist" aria-label="Roles">
          {ROLE_GUIDES.map((role) => (
            <button
              key={role.id}
              type="button"
              role="tab"
              aria-selected={role.id === chosen.id}
              className="hiw-pick"
              style={{ "--c": COLORS[role.id] } as CSSProperties}
              onClick={() => setParams({ role: role.id }, { replace: true, preventScrollReset: true })}
            >
              <span className="hiw-pick-icon">
                <RoleIcon id={role.id} />
              </span>
              <span className="grid text-left">
                <b>{role.name}</b>
                <small>{role.tagline}</small>
              </span>
            </button>
          ))}
        </div>

        <div key={chosen.id} className="hiw-panel page-in" style={{ "--c": color } as CSSProperties} role="tabpanel" aria-label={chosen.name}>
          <aside className="hiw-card">
            <span className="hiw-card-icon">
              <RoleIcon id={chosen.id} size={30} />
            </span>
            <h3 className="text-3xl font-extrabold tracking-tight">{chosen.name}</h3>
            <p className="text-lg">{chosen.tagline}</p>
            <dl className="grid gap-3 text-sm">
              <div>
                <dt className="font-bold text-muted">Who</dt>
                <dd>{chosen.who}</dd>
              </div>
              <div>
                <dt className="font-bold text-muted">Account</dt>
                <dd>{chosen.getsAccount}</dd>
              </div>
              <div>
                <dt className="font-bold text-muted">Screens</dt>
                <dd className="mt-1 flex flex-wrap gap-1.5">
                  {chosen.screens.map((screen) => (
                    <span key={screen} className="hiw-screen">
                      {screen}
                    </span>
                  ))}
                </dd>
              </div>
            </dl>
            {chosen.id === "citizen" ? (
              <Link to="/register" className="btn btn-primary mt-2 w-fit">
                Create an account <span className="arrow">→</span>
              </Link>
            ) : null}
          </aside>

          <div className="grid content-start gap-6">
            <div className="grid gap-3">
              <h4 className="text-xl font-extrabold">Workflow</h4>
              <ol className="hiw-steps">
                {chosen.steps.map((step, index) => (
                  <li key={step.title} style={{ animationDelay: `${index * 70}ms` }}>
                    <span className="hiw-step-n">{index + 1}</span>
                    <div>
                      <b>{step.title}</b>
                      <p>{step.text}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="card grid content-start gap-2 p-5">
                <h4 className="font-extrabold">Responsibilities</h4>
                <ul className="hiw-list hiw-list--do">
                  {chosen.responsibilities.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
              <div className="card grid content-start gap-2 p-5">
                <h4 className="font-extrabold">Not their job</h4>
                <ul className="hiw-list hiw-list--dont">
                  {chosen.cannot.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 pb-16 sm:px-6">
        <div className="card grid gap-4 p-6 sm:grid-cols-[1fr_auto] sm:items-center sm:p-8">
          <div className="grid gap-1">
            <p className="text-xl font-extrabold">Working with SwachhaSetu?</p>
            <p className="text-muted">Citizens can sign up now. Staff accounts are created by the administrator.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to="/sign-in" className="btn btn-outline">
              Sign in
            </Link>
            <Link to="/register" className="btn btn-primary">
              Report waste <span className="arrow">→</span>
            </Link>
          </div>
        </div>
      </section>
    </PublicLayout>
  )
}
