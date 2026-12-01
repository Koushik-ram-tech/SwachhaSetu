import { useEffect, useId, useRef, useState } from "react"
import type { KeyboardEvent } from "react"
import { Link } from "react-router-dom"
import { MiniCompactor, MiniTipper } from "./setu-vehicles.tsx"

/** Deterministic illustrative routes. Not a solver output, not GPS, not municipal records. */
export type RouteKind = "primary" | "secondary"

type Stop = {
  id: string
  title: string
  purpose: string
  at: number
}

type DemoRoute = {
  kind: RouteKind
  label: string
  vehicle: "tipper" | "compactor"
  durationMs: number
  path: string
  stops: Stop[]
}

export const PRIMARY_ROUTE: DemoRoute = {
  kind: "primary",
  label: "Primary collection",
  vehicle: "tipper",
  durationMs: 16000,
  path: "M72 248C118 248 148 214 176 176C208 132 236 108 292 104C352 98 402 128 448 156C502 188 548 204 628 198",
  stops: [
    { id: "depot", title: "Depot", purpose: "The auto-tipper starts the day at its depot.", at: 0 },
    { id: "collect-a", title: "Collection A", purpose: "First street stop. Waste is loaded onto the auto-tipper.", at: 0.28 },
    { id: "collect-b", title: "Collection B", purpose: "Second street stop on the same primary assignment.", at: 0.55 },
    { id: "transfer", title: "Transfer facility", purpose: "The auto-tipper unloads collected waste for secondary haul.", at: 1 },
  ],
}

export const SECONDARY_ROUTE: DemoRoute = {
  kind: "secondary",
  label: "Secondary transportation",
  vehicle: "compactor",
  durationMs: 14000,
  path: "M96 210C176 214 248 198 318 168C392 134 468 108 612 96",
  stops: [
    { id: "receive", title: "Transfer facility", purpose: "The compactor receives waste accumulated from primary collection.", at: 0 },
    { id: "load", title: "Load", purpose: "Accumulated waste is loaded for the haul.", at: 0.42 },
    { id: "process", title: "Processing facility", purpose: "The load is delivered. The transportation assignment ends here.", at: 1 },
  ],
}

type Props = {
  open: boolean
  reduced: boolean
  plannerTo: string
  plannerLabel: string
  onClose: () => void
}

export function CollectionRouteDemo({ open, reduced, plannerTo, plannerLabel, onClose }: Props) {
  const uid = useId().replace(/:/g, "")
  const pathRef = useRef<SVGPathElement | null>(null)
  const sectionRef = useRef<HTMLElement | null>(null)
  const [kind, setKind] = useState<RouteKind>("primary")
  const [progress, setProgress] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [inView, setInView] = useState(true)
  const [hidden, setHidden] = useState(false)
  const [pose, setPose] = useState({ x: 72, y: 248, a: 0 })
  const [stopPts, setStopPts] = useState<{ id: string; x: number; y: number }[]>([])
  const route = kind === "primary" ? PRIMARY_ROUTE : SECONDARY_ROUTE
  const current = nearestStop(route, progress)
  const animate = open && playing && !reduced && inView && !hidden

  useEffect(() => {
    const onVis = () => setHidden(document.hidden)
    onVis()
    document.addEventListener("visibilitychange", onVis)
    return () => document.removeEventListener("visibilitychange", onVis)
  }, [])

  useEffect(() => {
    const el = sectionRef.current
    if (!el || typeof IntersectionObserver === "undefined") return
    const io = new IntersectionObserver((es) => setInView(es.some((x) => x.isIntersecting)), { threshold: 0.08 })
    io.observe(el)
    return () => io.disconnect()
  }, [open])

  useEffect(() => {
    setProgress(0)
    setPlaying(open && !reduced)
  }, [kind, open, reduced])

  useEffect(() => {
    const path = pathRef.current
    if (!path) return
    applyPose(path, progress, setPose)
    setStopPts(route.stops.map((stop) => {
      const pt = path.getPointAtLength(stop.at * path.getTotalLength())
      return { id: stop.id, x: pt.x, y: pt.y }
    }))
  }, [progress, route.path, route.stops, open])

  useEffect(() => {
    if (!animate) return
    const path = pathRef.current
    if (!path) return
    let frame = 0
    let last = performance.now()
    const tick = (now: number) => {
      const dt = Math.min(48, now - last)
      last = now
      setProgress((p) => {
        const next = p + dt / route.durationMs
        if (next >= 1) {
          setPlaying(false)
          return 1
        }
        return next
      })
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [animate, route.durationMs])

  const chooseStop = (stop: Stop) => {
    setPlaying(false)
    setProgress(stop.at)
  }

  const onKeyStop = (event: KeyboardEvent<HTMLButtonElement>, stop: Stop) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault()
      chooseStop(stop)
    }
  }

  if (!open) return null

  return (
    <section
      ref={sectionRef}
      className="mfl-route"
      data-sec="collection-route"
      data-testid="collection-route"
      aria-labelledby={uid + "-route"}
    >
      <div className="mfl-route-in">
        <p className="mfl-badge mfl-badge--light">Collection route</p>
        <div className="mfl-route-head">
          <h2 className="mfl-h2" id={uid + "-route"} style={{ marginTop: 14 }}>
            <span className="mfl-line">Explore a collection route</span>
          </h2>
          <button type="button" className="mfl-btn mfl-btn--ghost mfl-btn--sm" onClick={onClose}>
            Close
          </button>
        </div>
        <p className="mfl-feat-sub">
          Illustrative walkthrough of primary collection and secondary haul. Not live tracking and not a solver result.
        </p>

        <div className="mfl-route-tabs" role="tablist" aria-label="Vehicle workflow">
          <button
            type="button"
            role="tab"
            aria-selected={kind === "primary"}
            className={"mfl-route-tab" + (kind === "primary" ? " is-on" : "")}
            onClick={() => setKind("primary")}
          >
            Auto-tipper
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={kind === "secondary"}
            className={"mfl-route-tab" + (kind === "secondary" ? " is-on" : "")}
            onClick={() => setKind("secondary")}
          >
            Compactor
          </button>
        </div>

        <div className="mfl-route-board">
          <svg className="mfl-svg mfl-route-map" viewBox="0 0 720 320" role="img" aria-label={route.label + ". " + current.title}>
            <rect x="0" y="0" width="720" height="320" rx="10" fill="var(--mfl-paper)" />
            <path d="M24 40h80M616 40h80M24 280h80M616 280h80" stroke="var(--mfl-ink)" strokeOpacity=".08" strokeWidth="1.2" />
            <path d={route.path} fill="none" stroke="var(--mfl-ink)" strokeOpacity=".14" strokeWidth="10" strokeLinecap="round" />
            <path
              ref={pathRef}
              d={route.path}
              fill="none"
              stroke="var(--mfl-glow)"
              strokeOpacity=".55"
              strokeWidth="2.4"
              strokeLinecap="round"
              pathLength={1000}
              strokeDasharray={`${Math.max(8, progress * 1000)} 1000`}
            />
            {stopPts.map((pt) => {
              const on = current.id === pt.id
              return (
                <g key={pt.id} transform={`translate(${pt.x} ${pt.y})`}>
                  <circle r={on ? 9 : 6} fill={on ? "var(--mfl-brand)" : "var(--mfl-paper)"} stroke="var(--mfl-brand)" strokeWidth="1.6" />
                </g>
              )
            })}
            <g transform={`translate(${pose.x} ${pose.y}) rotate(${pose.a})`}>
              {route.vehicle === "tipper" ? <MiniTipper /> : <MiniCompactor />}
            </g>
          </svg>

          <div className="mfl-route-side">
            <p className="mfl-route-k">{route.label}</p>
            <p className="mfl-route-now">{current.title}</p>
            <p className="mfl-route-why">{current.purpose}</p>
            <ol className="mfl-route-stops">
              {route.stops.map((stop) => (
                <li key={stop.id}>
                  <button
                    type="button"
                    className={"mfl-route-stop" + (current.id === stop.id ? " is-on" : "")}
                    aria-current={current.id === stop.id ? "step" : undefined}
                    onClick={() => chooseStop(stop)}
                    onKeyDown={(e) => onKeyStop(e, stop)}
                  >
                    <b>{stop.title}</b>
                    <span>{stop.purpose}</span>
                  </button>
                </li>
              ))}
            </ol>
            <div className="mfl-route-progress" aria-hidden="true">
              <i style={{ width: `${Math.round(progress * 100)}%` }} />
            </div>
            <p className="mfl-route-pct">{Math.round(progress * 100)}% of this assignment</p>
            <div className="mfl-cta-row" style={{ justifyContent: "flex-start", marginTop: 14 }}>
              {reduced ? null : (
                <>
                  <button
                    type="button"
                    className="mfl-btn mfl-btn--brand mfl-btn--sm"
                    onClick={() => {
                      if (progress >= 1) {
                        setProgress(0)
                        setPlaying(true)
                        return
                      }
                      setPlaying((p) => !p)
                    }}
                  >
                    {playing ? "Pause route" : "Play route"}
                  </button>
                  <button
                    type="button"
                    className="mfl-btn mfl-btn--white mfl-btn--sm"
                    onClick={() => {
                      setProgress(0)
                      setPlaying(!reduced)
                    }}
                  >
                    Restart
                  </button>
                </>
              )}
              <Link className="mfl-btn mfl-btn--white mfl-btn--sm" to={plannerTo}>
                {plannerLabel}
              </Link>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

function nearestStop(route: DemoRoute, progress: number): Stop {
  let current = route.stops[0]
  for (const stop of route.stops) {
    if (progress + 0.02 >= stop.at) current = stop
  }
  return current
}

function applyPose(path: SVGPathElement, progress: number, setPose: (p: { x: number; y: number; a: number }) => void) {
  const len = path.getTotalLength()
  const t = Math.min(1, Math.max(0, progress))
  const a = path.getPointAtLength(t * len)
  const b = path.getPointAtLength(Math.min(len, t * len + 6))
  const angle = (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI
  setPose({ x: a.x, y: a.y, a: angle })
}
