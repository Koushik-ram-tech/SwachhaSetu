/* Adapted from the MIT-licensed Maroon Fintech landing (Kedhareswer Naidu).
   Original preview remains at /__reference. Finance copy, wallets and stats are not used. */
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react"
import type { CSSProperties, PointerEvent as PointerEv } from "react"
import { Link } from "react-router-dom"
import { useAuth } from "../auth/useAuth.ts"
import { homePath } from "../auth/types.ts"
import { apiBaseUrl } from "../lib/supabase.ts"
import { useTheme } from "../theme/useTheme.ts"
import type { ThemeChoice } from "../theme/context.ts"
import { LiveOrb } from "../brand/live-orb.tsx"
import { CollectionRouteDemo } from "./collection-route-demo.tsx"
import { CollectionTruck, MiniCompactor, MiniTipper, VEHICLE_ROUTES } from "./setu-vehicles.tsx"
import "./home-mfl.css"

const LIGHT = {
  frame: "#14353F",
  paper: "#F8F5EF",
  ink: "#102126",
  muted: "#526168",
  brand: "#14353F",
  night: "#102126",
  card: "#1B3037",
  cream: "#F8F5EF",
  device: "#EADCC7",
  glow: "#B18A50",
  satDark: "#102126",
  satMid: "#1B3037",
  satLight: "#EADCC7",
}

const DARK = {
  frame: "#0c181c",
  paper: "#1B3037",
  ink: "#F3F0E9",
  muted: "#B7C5C8",
  brand: "#14353F",
  night: "#102126",
  card: "#102126",
  cream: "#F3F0E9",
  device: "#EADCC7",
  glow: "#CDBA96",
  satDark: "#102126",
  satMid: "#30464D",
  satLight: "#CDBA96",
}

const TRACES = [
  "M0 236H96M156 236H232Q252 236 252 256V336Q252 356 272 356H430Q450 356 450 376V560Q450 580 470 580H600",
  "M0 470H118M178 470H300Q320 470 320 490V640Q320 660 340 660H612",
  "M84 0V122Q84 142 104 142H170",
  "M0 640H96M156 640H200Q220 640 220 660V760Q220 780 240 780H560",
  "M0 356H24M84 356H160",
  "M330 0V140Q330 160 350 160H380",
]

const RESOURCES: { id: string; label: string; x: number; y: number; traces: number[]; glyph: string; copy: string }[] = [
  { id: "citizens", label: "Citizens", glyph: "◉", x: 126, y: 236, traces: [0, 2], copy: "Citizens report waste concerns after signing in. This is not a municipal filing." },
  { id: "workforce", label: "Workforce", glyph: "☰", x: 148, y: 470, traces: [1, 5], copy: "Sanitation teams are planned with the day’s vehicles, not after them." },
  { id: "fleet", label: "Fleet", glyph: "▷", x: 54, y: 356, traces: [4], copy: "Collection vehicles are assigned on simulated routes." },
  { id: "facilities", label: "Facilities", glyph: "▣", x: 126, y: 640, traces: [3], copy: "Transfer points and processing sites close the collection loop." },
  { id: "citizens", label: "Citizens", glyph: "··", x: 200, y: 142, traces: [0, 2], copy: "Citizens report waste concerns after signing in. This is not a municipal filing." },
  { id: "workforce", label: "Workforce", glyph: "◦", x: 410, y: 160, traces: [1, 5], copy: "Sanitation teams are planned with the day’s vehicles, not after them." },
]

function chipCenters() {
  return [...RESOURCES.map((c) => ({ x: c.x, y: c.y })), ...RESOURCES.map((c) => ({ x: 1440 - c.x, y: c.y }))]
}

export function HomeLanding() {
  const uid = useId().replace(/:/g, "")
  const theme = useTheme()
  const auth = useAuth()
  const pal = theme.resolved === "dark" ? DARK : LIGHT
  const reduced = useReducedMotion()
  const rootRef = useRef<HTMLDivElement | null>(null)
  const heroRef = useRef<HTMLElement | null>(null)
  const svgWrapRef = useRef<HTMLDivElement | null>(null)
  const deviceRef = useRef<HTMLDivElement | null>(null)
  const statementRef = useRef<HTMLParagraphElement | null>(null)
  const satinRef = useRef<HTMLElement | null>(null)
  const menuBoxRef = useRef<HTMLDivElement | null>(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  const [hotChip, setHotChip] = useState(-1)
  const [pulse, setPulse] = useState(0)
  const [spin, setSpin] = useState(0)
  const [lit, setLit] = useState(0)
  const [health, setHealth] = useState<"checking" | "ok" | "down">("checking")
  const [motionPaused, setMotionPaused] = useState(false)
  const [heroInView, setHeroInView] = useState(true)
  const [pageHidden, setPageHidden] = useState(false)
  const [routeOpen, setRouteOpen] = useState(false)
  const routeRef = useRef<HTMLDivElement | null>(null)
  const closeMenu = useCallback(() => setMenuOpen(false), [])
  useDismiss(menuOpen, closeMenu, menuBoxRef)
  const animationsOff = reduced || motionPaused || !heroInView || pageHidden

  const statement = "SwachhaSetu {mark} connects citizens, sanitation teams and collection data so a ward can plan a cleaner day together."
  const tokens = useMemo(() => statement.replace(/\{mark\}/g, " {mark} ").split(/\s+/).filter(Boolean), [])
  const centers = useMemo(() => chipCenters(), [])
  const hot = hotChip >= 0 ? RESOURCES[hotChip % RESOURCES.length] : null
  const account = auth.status === "ready" ? auth.account : null
  const primaryTo = account ? homePath(account.roles) : "/register"
  const primaryLabel = account ? "Open workspace" : "Get started"
  const canOpenPlanner = Boolean(account?.roles.includes("supervisor"))
  const plannerTo = canOpenPlanner ? "/app/supervisor/planner" : "/sign-in"
  const plannerLabel = canOpenPlanner ? "Open Route Planner" : "Sign in for Route Planner"

  useEffect(() => {
    const controller = new AbortController()
    fetch(`${apiBaseUrl.replace(/\/$/, "")}/health`, { signal: controller.signal })
      .then((response) => setHealth(response.ok ? "ok" : "down"))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return
        setHealth("down")
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    let raf = 0
    const tick = () => {
      raf = 0
      const root = rootRef.current
      if (!root) return
      setScrolled(root.getBoundingClientRect().top < -40)
      const st = statementRef.current
      if (st) {
        const r = st.getBoundingClientRect()
        const vh = window.innerHeight || 800
        const start = vh * 0.85
        const end = vh * 0.55
        const prog = Math.min(1, Math.max(0, (start - r.top) / (start - end + r.height)))
        setLit(reduced ? tokens.length : Math.round(prog * tokens.length))
      }
    }
    const on = () => {
      if (!raf) raf = requestAnimationFrame(tick)
    }
    on()
    window.addEventListener("scroll", on, { passive: true })
    window.addEventListener("resize", on)
    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener("scroll", on)
      window.removeEventListener("resize", on)
    }
  }, [tokens.length, reduced])

  useEffect(() => {
    const onVis = () => setPageHidden(document.hidden)
    onVis()
    document.addEventListener("visibilitychange", onVis)
    return () => document.removeEventListener("visibilitychange", onVis)
  }, [])

  useEffect(() => {
    const hero = heroRef.current
    if (!hero || typeof IntersectionObserver === "undefined") return
    const io = new IntersectionObserver((es) => setHeroInView(es.some((x) => x.isIntersecting)), { threshold: 0.12 })
    io.observe(hero)
    return () => io.disconnect()
  }, [])

  useEffect(() => {
    const svg = svgWrapRef.current?.querySelector("svg") as SVGSVGElement | null
    if (!svg?.pauseAnimations || !svg.unpauseAnimations) return
    if (animationsOff) svg.pauseAnimations()
    else svg.unpauseAnimations()
  }, [animationsOff, pulse])

  useEffect(() => {
    const root = rootRef.current
    if (!root || reduced || typeof IntersectionObserver === "undefined") return
    const vh = window.innerHeight || 800
    const below = Array.from(root.querySelectorAll(".mfl-rise")).filter((n) => n.getBoundingClientRect().top > vh)
    below.forEach((n) => n.classList.add("mfl-pre"))
    const io = new IntersectionObserver(
      (es) =>
        es.forEach((x) => {
          if (x.isIntersecting) {
            x.target.classList.remove("mfl-pre")
            io.unobserve(x.target)
          }
        }),
      { threshold: 0.15, rootMargin: "0px 0px -40px 0px" },
    )
    below.forEach((n) => io.observe(n))
    return () => {
      io.disconnect()
      below.forEach((n) => n.classList.remove("mfl-pre"))
    }
  }, [reduced])

  const onHeroMove = (e: PointerEv<HTMLElement>) => {
    const dev = deviceRef.current
    const hero = heroRef.current
    if (dev && hero && !reduced && e.pointerType !== "touch") {
      const r = hero.getBoundingClientRect()
      const nx = (e.clientX - r.left) / r.width - 0.5
      const ny = (e.clientY - r.top) / r.height - 0.5
      dev.style.setProperty("--mfl-rx", (-ny * 18).toFixed(2) + "deg")
      dev.style.setProperty("--mfl-ry", (nx * 24).toFixed(2) + "deg")
    }
    const box = svgWrapRef.current
    if (!box) return
    const b = box.getBoundingClientRect()
    const s = Math.max(b.width / 1440, b.height / 900)
    const vx = (e.clientX - b.left - (b.width - 1440 * s) / 2) / s
    const vy = (e.clientY - b.top - (b.height - 900 * s) / 2) / s
    let best = -1
    let bestD = 90
    centers.forEach((c, i) => {
      const d = Math.hypot(c.x - vx, c.y - vy)
      if (d < bestD) {
        bestD = d
        best = i
      }
    })
    if (best !== hotChip) setHotChip(best)
  }

  const onHeroLeave = () => {
    setHotChip(-1)
    deviceRef.current?.style.setProperty("--mfl-rx", "0deg")
    deviceRef.current?.style.setProperty("--mfl-ry", "0deg")
  }

  const onSatinMove = (e: PointerEv<HTMLElement>) => {
    const el = satinRef.current
    if (!el || reduced) return
    const r = el.getBoundingClientRect()
    el.style.setProperty("--mfl-sx", ((e.clientX - r.left) / r.width) * 100 + "%")
    el.style.setProperty("--mfl-sy", ((e.clientY - r.top) / r.height) * 100 + "%")
  }

  const press = () => {
    setPulse((p) => p + 1)
    setSpin((s) => s + 1)
  }

  const exploreRoute = () => {
    press()
    setRouteOpen(true)
  }

  useEffect(() => {
    if (!routeOpen) return
    const node = routeRef.current?.querySelector("[data-testid='collection-route']")
    node?.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" })
  }, [routeOpen, reduced])

  const healthText =
    health === "checking"
      ? "Checking the local API…"
      : health === "ok"
        ? "The local API health check answered."
        : "The local API is not answering. Start it before using protected routes."

  const rootStyle = {
    "--mfl-frame": pal.frame,
    "--mfl-paper": pal.paper,
    "--mfl-ink": pal.ink,
    "--mfl-muted": pal.muted,
    "--mfl-brand": pal.brand,
    "--mfl-night": pal.night,
    "--mfl-card": pal.card,
    "--mfl-cream": pal.cream,
    "--mfl-device": pal.device,
    "--mfl-glow": pal.glow,
    "--mfl-sat-dark": pal.satDark,
    "--mfl-sat-mid": pal.satMid,
    "--mfl-sat-light": pal.satLight,
  } as CSSProperties

  return (
    <div ref={rootRef} className="mfl-root" style={rootStyle} data-scrolled={scrolled || undefined} data-motion={animationsOff ? "paused" : "on"}>
      <nav className="mfl-nav" aria-label="Main">
        <div className="mfl-nav-l" ref={menuBoxRef}>
          <div className="mfl-logo-pill">
            <a href="#top" className="mfl-logo" onClick={(e) => (e.preventDefault(), rootRef.current?.scrollIntoView({ behavior: reduced ? "auto" : "smooth" }))}>
              <span className="mfl-logo-mark" aria-hidden="true">
                <LiveOrb size={32} interactive />
              </span>
              <span>SwachhaSetu</span>
            </a>
            <button
              type="button"
              className={"mfl-burger" + (menuOpen ? " is-open" : "")}
              aria-label={menuOpen ? "Close menu" : "Open menu"}
              aria-expanded={menuOpen}
              aria-controls={uid + "-menu"}
              onClick={() => setMenuOpen((o) => !o)}
            >
              <i />
              <i />
            </button>
          </div>
          {menuOpen ? (
            <div className="mfl-dropdown" id={uid + "-menu"}>
              <ul>
                {[
                  ["Home", "/"],
                  ["How it works", "#about"],
                  ["About", "/about"],
                  ["For citizens", "#citizens"],
                  ["For teams", "#teams"],
                  ...(account ? [[primaryLabel, primaryTo]] : [["Sign in", "/sign-in"], ["Register", "/register"]]),
                ].map(([label, href], i) => (
                  <li key={label + href} style={{ animationDelay: i * 40 + "ms" }}>
                    {href.startsWith("#") ? (
                      <a
                        href={href}
                        onClick={(e) => {
                          e.preventDefault()
                          setMenuOpen(false)
                          rootRef.current?.querySelector('[data-sec="' + href.slice(1) + '"]')?.scrollIntoView({ behavior: reduced ? "auto" : "smooth" })
                        }}
                      >
                        <span className="mfl-dd-n">0{i + 1}</span>
                        {label}
                        <MenuArrow />
                      </a>
                    ) : (
                      <Link to={href} onClick={() => setMenuOpen(false)}>
                        <span className="mfl-dd-n">0{i + 1}</span>
                        {label}
                        <MenuArrow />
                      </Link>
                    )}
                  </li>
                ))}
              </ul>
              <div className="mfl-dd-foot">
                <span className="mfl-live" />
                Academic prototype · not a municipal service
              </div>
            </div>
          ) : null}
        </div>
        <div className="mfl-nav-r">
          <ThemeIcon />
          {account ? (
            <Link className="mfl-btn mfl-btn--white mfl-btn--sm" to={primaryTo}>
              Open workspace
            </Link>
          ) : (
            <>
              <Link className="mfl-btn mfl-btn--brand mfl-btn--sm" to="/sign-in">
                Sign in
              </Link>
              <Link className="mfl-btn mfl-btn--white mfl-btn--sm" to="/register">
                Get started
              </Link>
            </>
          )}
        </div>
      </nav>

      <header
        ref={heroRef}
        id="top"
        className="mfl-hero"
        style={{ minHeight: "calc(100svh - 14px)" }}
        onPointerMove={onHeroMove}
        onPointerLeave={onHeroLeave}
        onPointerUp={(e) => {
          if (hotChip < 0) return
          const target = e.target as HTMLElement
          if (target.closest("a, .mfl-device-btn, .mfl-float-tile, .mfl-nav")) return
          press()
        }}
        data-testid="setu-hero"
      >
        <div className="mfl-circuit-wrap" ref={svgWrapRef}>
          <CircuitBoard
            uid={uid}
            reduced={reduced}
            hot={hotChip}
            pulse={pulse}
            showVehicles={!reduced}
            onChip={setHotChip}
            onChipClick={press}
          />
        </div>
        <button type="button" className="mfl-float-tile" aria-label="Send a pulse through SetuPulse" onClick={press}>
          <span style={{ transform: "rotate(" + spin * 60 + "deg)" }}>
            <LiveOrb size={22} />
          </span>
        </button>
        <div className="mfl-hero-head">
          <p className="mfl-backer mfl-in" style={{ animationDelay: "60ms" }}>
            Independent study
            <span className="mfl-backer-mark" aria-hidden="true">
              ಸ
            </span>
            <b lang="kn">ಸ್ವಚ್ಛ ಸೇತು</b>
          </p>
          <h1 className="mfl-h1" aria-label="Smarter collection. Cleaner communities.">
            <span className="mfl-line mfl-in">Smarter collection. </span>
            <span className="mfl-line mfl-in">Cleaner communities.</span>
          </h1>
          <p className="mfl-sub mfl-in" style={{ animationDelay: "260ms", maxWidth: 420 }}>
            Connecting citizens, sanitation teams and data for a cleaner Bengaluru.
          </p>
          <div className="mfl-cta-row mfl-in" style={{ animationDelay: "340ms" }}>
            <Link className="mfl-btn mfl-btn--brand" to={primaryTo}>
              {primaryLabel}
            </Link>
            <Link className="mfl-btn mfl-btn--white" to="/about">
              Explore SwachhaSetu
            </Link>
          </div>
        </div>

        <div className="mfl-stage">
          {hot ? <p className="mfl-node-note">{hot.label}: {hot.copy}</p> : null}
          <div className="mfl-rings" key={pulse} aria-hidden="true">
            <i />
            <i />
            <i />
          </div>
          <div className="mfl-device" ref={deviceRef} data-testid="setu-pulse">
            <button type="button" className="mfl-device-btn" aria-label="Explore a collection route" onClick={exploreRoute} data-testid="setu-bridge">
              <span className="mfl-device-float">
                <CollectionTruck uid={uid} pulse={pulse} />
              </span>
            </button>
            <span className="mfl-device-shadow" aria-hidden="true" />
            <span className="mfl-callout">
              <span className="mfl-live" />
              {pulse ? "Pulse sent" : "Explore a collection route"}
            </span>
            <p className="mfl-truck-hint">Click or tap the truck</p>
          </div>
          <div className="mfl-hero-foot">
            <div className="mfl-info mfl-in" style={{ animationDelay: "480ms" }}>
              {!reduced ? (
                <button type="button" className="mfl-motion" onClick={() => setMotionPaused((p) => !p)}>
                  {motionPaused ? "Play motion" : "Pause motion"}
                </button>
              ) : null}
            </div>
          </div>
        </div>
      </header>

      <div ref={routeRef}>
        <CollectionRouteDemo
          open={routeOpen}
          reduced={reduced}
          plannerTo={plannerTo}
          plannerLabel={plannerLabel}
          onClose={() => setRouteOpen(false)}
        />
      </div>

      <main className="mfl-night">
        <section className="mfl-about" data-sec="about" aria-labelledby={uid + "-about"}>
          <p className="mfl-badge mfl-rise" id={uid + "-about"}>
            How it works
          </p>
          <p className="mfl-statement" ref={statementRef}>
            {tokens.map((w, i) => {
              const on = i < lit
              if (w === "{mark}")
                return (
                  <span key={i} className={"mfl-trio" + (on ? " is-on" : "")} aria-hidden="true">
                    <i>
                      <LiveOrb size={16} />
                    </i>
                    <i>
                      <LiveOrb size={16} />
                    </i>
                    <i>
                      <LiveOrb size={16} />
                    </i>{" "}
                  </span>
                )
              return (
                <span key={i} className={"mfl-w" + (on ? " is-on" : "")}>
                  {w}{" "}
                </span>
              )
            })}
          </p>
          <div className="mfl-stats">
            <div className="mfl-statnum mfl-rise">
              <p className="mfl-statnum-v">Citizens</p>
              <p className="mfl-statnum-l">Register here, then photograph a concern from the citizen workspace.</p>
            </div>
            <div className="mfl-statnum mfl-rise">
              <p className="mfl-statnum-v">Teams</p>
              <p className="mfl-statnum-l">Workforce, fleet and facilities are planned together.</p>
            </div>
            <div className="mfl-statnum mfl-rise">
              <p className="mfl-statnum-v">Routes</p>
              <p className="mfl-statnum-l">A simulated road-following plan a person can inspect.</p>
            </div>
          </div>
          <div className="mfl-steps">
            <Step n="01" title="Report" state="Available" detail="A citizen photograph and location." />
            <Step n="02" title="Verify" state="Available" detail="A supervisor reviews the concern." />
            <Step n="03" title="Plan" state="Available" detail="A simulated route for the selected day." />
            <Step n="04" title="Collect" state="Available" detail="Workforce, fleet and facilities on that day." />
            <Step n="05" title="Resolve" state="Planned" detail="Status back to the citizen." />
          </div>
        </section>

        <section className="mfl-feat" data-sec="features" aria-labelledby={uid + "-feat"} ref={satinRef} onPointerMove={onSatinMove}>
          <div className="mfl-feat-bg" aria-hidden="true">
            <Satin uid={uid} />
            <span className="mfl-feat-light" />
          </div>
          <div className="mfl-feat-in">
            <p className="mfl-badge mfl-rise">Capabilities</p>
            <h2 className="mfl-h2 mfl-rise" id={uid + "-feat"}>
              <span className="mfl-line">Tools for a</span>
              <span className="mfl-line mfl-mute">coordinated collection day</span>
            </h2>
            <p className="mfl-feat-sub mfl-rise">Workforce, fleet, facilities and route plans for one simulated scenario. No invented city totals.</p>
            <div className="mfl-fcards">
              <article className="mfl-fcard mfl-rise">
                <div className="mfl-fmedia">
                  <Satin uid={uid} variant={1} />
                  <span className="mfl-flare" aria-hidden="true" />
                  <DayBoard />
                </div>
                <h3>Keep the day in one place</h3>
                <p>Supervisors review who is present, which vehicles are free, and which tasks are waiting.</p>
              </article>
              <article className="mfl-fcard mfl-rise">
                <div className="mfl-fmedia">
                  <Satin uid={uid} variant={2} />
                  <span className="mfl-flare mfl-flare--r" aria-hidden="true" />
                  <CheckGrid />
                </div>
                <h3>Inspect a simulated plan</h3>
                <p>Generate, review and approve a plan. It is not sent to municipal staff.</p>
              </article>
            </div>
          </div>
        </section>

        <section className="mfl-split" data-sec="citizens" aria-labelledby={uid + "-citizens"}>
          <p className="mfl-badge mfl-rise">For citizens</p>
          <h2 className="mfl-h2 mfl-rise" id={uid + "-citizens"}>
            <span className="mfl-line">Open an account.</span>
            <span className="mfl-line mfl-mute">Reporting comes later.</span>
          </h2>
          <p className="mfl-feat-sub mfl-rise">Registration creates a citizen. Photograph upload, location, and complaint history are not stored yet.</p>
          <div className="mfl-cta-row mfl-rise">
            <Link className="mfl-btn mfl-btn--cream" to="/register">
              Create citizen account
            </Link>
            <Link className="mfl-btn mfl-btn--ghost" to="/about">
              How it works
            </Link>
          </div>
        </section>

        <section className="mfl-split" data-sec="teams" aria-labelledby={uid + "-teams"}>
          <p className="mfl-badge mfl-rise">For teams</p>
          <h2 className="mfl-h2 mfl-rise" id={uid + "-teams"}>
            <span className="mfl-line">Plan people and vehicles</span>
            <span className="mfl-line mfl-mute">on the same day.</span>
          </h2>
          <p className="mfl-feat-sub mfl-rise">Assigned local accounts reach workforce, fleet, facilities and the route planner. Roles stay separate.</p>
          <div className="mfl-cta-row mfl-rise">
            <Link className="mfl-btn mfl-btn--cream" to="/sign-in">
              Sign in
            </Link>
            <Link className="mfl-btn mfl-btn--ghost" to="/about">
              About the prototype
            </Link>
          </div>
        </section>

        <section className="mfl-cta" data-sec="contact" aria-labelledby={uid + "-cta"}>
          <div className="mfl-cta-mark mfl-rise" aria-hidden="true">
            <LiveOrb size={40} />
          </div>
          <h2 className="mfl-h2 mfl-rise" id={uid + "-cta"}>
            <span className="mfl-line">Start with an account.</span>
            <span className="mfl-line mfl-mute">Stay in your own role.</span>
          </h2>
          <p className="mfl-feat-sub mfl-rise">Registration creates a citizen. Teams sign in with an assigned local account.</p>
          <div className="mfl-cta-row mfl-rise">
            <Link className="mfl-btn mfl-btn--cream" to="/register">
              Create citizen account
            </Link>
            <Link className="mfl-btn mfl-btn--ghost" to="/sign-in">
              Sign in
            </Link>
          </div>
        </section>

        <footer className="mfl-foot">
          <div className="mfl-foot-top">
            <div className="mfl-foot-brand">
              <span className="mfl-logo">
                <span className="mfl-logo-mark">
                  <LiveOrb size={26} />
                </span>
                SwachhaSetu
              </span>
              <p>
                <strong>Academic prototype</strong>
                . Independent study. Not a BBMP, BSWML, or GBA system, and it does not accept official complaints.
              </p>
              <p>
                <strong>Simulation notice</strong>
                . Workers, vehicles, facilities, and task counts on an operations page are simulated. Historical extracts are not today’s roster.
              </p>
            </div>
            <div className="mfl-foot-col">
              <p>Product</p>
              <ul>
                <li>
                  <a href="#about" onClick={(e) => (e.preventDefault(), rootRef.current?.querySelector('[data-sec="about"]')?.scrollIntoView({ behavior: reduced ? "auto" : "smooth" }))}>
                    How it works
                  </a>
                </li>
                <li>
                  <Link to="/about">About</Link>
                </li>
                <li>
                  <Link to="/register">For citizens</Link>
                </li>
                <li>
                  <Link to="/sign-in">For teams</Link>
                </li>
              </ul>
            </div>
            <div className="mfl-foot-col">
              <p>Status</p>
              <ul>
                <li>
                  <h2 style={{ fontSize: 14, fontWeight: 500 }}>Not built yet</h2>
                </li>
                <li>Complaint reporting, photographs, and disruption recovery.</li>
                <li role="status">{healthText}</li>
              </ul>
            </div>
          </div>
          <p className="mfl-wordmark" aria-hidden="true">
            SwachhaSetu
          </p>
          <div className="mfl-foot-bot">
            <span>Connecting citizens. Creating cleaner cities.</span>
            <span>SetuPulse is an illustration, not a live city feed.</span>
          </div>
        </footer>
      </main>
    </div>
  )
}

function Step({ n, title, state, detail }: { n: string; title: string; state: string; detail: string }) {
  return (
    <p className="mfl-step mfl-rise">
      <b>
        {n} {title}
      </b>
      <span>{detail}</span>
      <em>{state}</em>
    </p>
  )
}

function MenuArrow() {
  return (
    <svg className="mfl-svg" viewBox="0 0 12 12" width={12} height={12} aria-hidden="true">
      <path d="M3 9L9 3M4 3H9V8" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
    </svg>
  )
}

function DayBoard() {
  const tiles = [
    { label: "Workforce", state: "Available", detail: "Attendance for the selected day." },
    { label: "Fleet", state: "Available", detail: "Vehicles on the simulated roster." },
    { label: "Facilities", state: "Available", detail: "Transfer and processing sites." },
    { label: "Reports", state: "Planned", detail: "Citizen photographs are not stored yet." },
  ]
  const [sel, setSel] = useState(0)
  const cur = tiles[sel] ?? tiles[0]
  return (
    <div className="mfl-panel mfl-wallet">
      <div className="mfl-panel-row">
        <div>
          <p className="mfl-panel-k">Day board</p>
          <p className="mfl-wallet-total" key={sel}>
            {cur.label}
          </p>
          <p className="mfl-wallet-g">{cur.state}</p>
        </div>
      </div>
      <p className="mfl-panel-k" style={{ marginTop: 8 }}>
        {cur.detail}
      </p>
      <div className="mfl-wallet-grid">
        {tiles.map((w, i) => (
          <button key={w.label} type="button" className={"mfl-wtile" + (i === sel ? " is-sel" : "")} aria-pressed={i === sel} onClick={() => setSel(i)}>
            <span className="mfl-cur">{w.label}</span>
            <em className={w.state === "Planned" ? "is-off" : ""}>{w.state}</em>
          </button>
        ))}
      </div>
    </div>
  )
}

function CheckGrid() {
  const cols = ["Ready", "Graph", "Check", "Approve"]
  const rows = [
    [3, 4, 3, 2],
    [2, 4, 4, 2],
    [3, 3, 4, 1],
    [1, 4, 3, 2],
    [2, 3, 2, 0],
  ]
  const [tip, setTip] = useState<null | { c: number; r: number }>(null)
  return (
    <div className="mfl-panel mfl-spend" onPointerLeave={() => setTip(null)}>
      <div className="mfl-panel-row">
        <p className="mfl-panel-k">Planner checks</p>
      </div>
      <p className="mfl-panel-k" style={{ marginTop: 4 }}>
        Illustration of inspection steps. Not a city reading.
      </p>
      <div className="mfl-heat" style={{ gridTemplateColumns: "repeat(4, 1fr)", marginTop: 12 }}>
        {cols.map((name, ci) => (
          <div className="mfl-heat-col" key={name}>
            {rows.map((row, ri) => {
              const lv = row[ci] ?? 0
              const on = tip && tip.c === ci && tip.r === ri
              return (
                <button
                  key={ri}
                  type="button"
                  className={"mfl-cell lv" + lv + (on ? " is-on" : "")}
                  aria-label={name + " check " + (ri + 1)}
                  onPointerEnter={() => setTip({ c: ci, r: ri })}
                  onFocus={() => setTip({ c: ci, r: ri })}
                  onBlur={() => setTip(null)}
                  style={{ animationDelay: (ci * 5 + ri) * 14 + "ms" }}
                />
              )
            })}
            <span className="mfl-heat-m">{name}</span>
          </div>
        ))}
      </div>
      <p className="mfl-heat-tip" aria-live="polite">
        {tip ? (
          <>
            <b>{cols[tip.c]}</b> · step {tip.r + 1} · illustration
          </>
        ) : (
          "Hover a cell. This is not municipal telemetry."
        )}
      </p>
    </div>
  )
}

function CircuitBoard({
  uid,
  reduced,
  hot,
  pulse,
  showVehicles,
  onChip,
  onChipClick,
}: {
  uid: string
  reduced: boolean
  hot: number
  pulse: number
  showVehicles: boolean
  onChip: (index: number) => void
  onChipClick: () => void
}) {
  const g = uid + "-pulse"
  const hotRes = hot >= 0 ? RESOURCES[hot % RESOURCES.length] : null
  const half = (side: number) => (
    <g transform={side ? "translate(1440 0) scale(-1 1)" : undefined}>
      {TRACES.map((d, i) => (
        <path
          key={"t" + i}
          d={d}
          className={"mfl-trace" + (hotRes && hotRes.traces.includes(i) ? " is-hot" : "")}
        />
      ))}
      {!reduced &&
        TRACES.map((d, i) => (
          <path
            key={"p" + i}
            d={d}
            pathLength={1000}
            className={"mfl-pulse" + (hotRes && hotRes.traces.includes(i) ? " is-hot" : "")}
            stroke={"url(#" + g + ")"}
            style={{ animationDelay: -((i * 1.7 + side * 2.3) % 6) + "s", animationDuration: 5 + ((i + side) % 3) + "s" }}
          />
        ))}
      {RESOURCES.map((c, i) => {
        const index = i + side * RESOURCES.length
        const on = hot === index
        return (
          <g
            key={"c" + i}
            className={"mfl-chip" + (on ? " is-hot" : "")}
            transform={"translate(" + c.x + " " + c.y + ")"}
            role="button"
            tabIndex={0}
            data-testid={"setu-chip-" + c.id + (side ? "-r" : "")}
            aria-label={c.label + ". " + c.copy}
            onPointerEnter={() => onChip(index)}
            onPointerLeave={() => onChip(-1)}
            onClick={(e) => {
              e.stopPropagation()
              onChip(index)
              onChipClick()
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault()
                onChip(index)
                onChipClick()
              }
            }}
          >
            <rect x="-28" y="-16" width="56" height="32" rx="8" />
            <text x="0" y="4.5" textAnchor="middle" className="mfl-chip-label" transform={side ? "scale(-1 1)" : undefined}>
              {c.glyph}
            </text>
          </g>
        )
      })}
    </g>
  )
  return (
    <svg className="mfl-svg mfl-circuit" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice">
      <defs>
        <linearGradient id={g} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="var(--mfl-brand)" stopOpacity="0" />
          <stop offset=".7" stopColor="var(--mfl-glow)" stopOpacity=".55" />
          <stop offset="1" stopColor="var(--mfl-glow)" stopOpacity=".9" />
        </linearGradient>
        {VEHICLE_ROUTES.map((route) => (
          <path key={route.id} id={uid + "-" + route.id} d={route.d} fill="none" />
        ))}
      </defs>
      {half(0)}
      {half(1)}
      {showVehicles
        ? VEHICLE_ROUTES.map((route) => (
            <g
              key={route.id}
              className={"mfl-run-veh" + (route.desktopOnly ? " mfl-run-veh--desk" : "") + (hotRes && hotRes.traces.includes(route.trace) ? " is-hot" : "")}
              data-pulse={pulse || undefined}
            >
              <animateMotion dur={route.dur} begin={route.begin} rotate="auto" repeatCount="indefinite" calcMode="linear">
                <mpath href={"#" + uid + "-" + route.id} />
              </animateMotion>
              {route.kind === "tipper" ? <MiniTipper /> : <MiniCompactor />}
            </g>
          ))
        : null}
    </svg>
  )
}

function Satin({ uid, variant = 0 }: { uid: string; variant?: number }) {
  const p = uid + "-satin" + variant
  const flip = variant % 2 === 1
  const stop = (offset: string, color: string, opacity: number) => (
    <stop offset={offset} style={{ stopColor: "var(--mfl-sat-" + color + ")", stopOpacity: opacity }} />
  )
  const ink = (color: string) => ({ stroke: "var(--mfl-sat-" + color + ")" })
  return (
    <svg className="mfl-svg mfl-satin" viewBox="0 0 1200 700" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <defs>
        <radialGradient id={p + "-sun"} cx="0.9" cy="0.08" r="0.55">
          {stop("0", "light", 1)}
          {stop(".35", "mid", 0.6)}
          {stop("1", "dark", 0)}
        </radialGradient>
        <linearGradient id={p + "-band"} x1="0" y1="1" x2="1" y2="0">
          {stop("0", "dark", 0)}
          {stop(".3", "mid", 0.7)}
          {stop(".55", "light", 0.95)}
          {stop(".75", "mid", 0.6)}
          {stop("1", "dark", 0)}
        </linearGradient>
        <linearGradient id={p + "-edge"} x1="0" y1="0" x2="1" y2="0">
          {stop("0", "light", 0.95)}
          {stop(".5", "mid", 0.45)}
          {stop("1", "dark", 0)}
        </linearGradient>
        <filter id={p + "-b1"} x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="26" />
        </filter>
        <filter id={p + "-b2"} x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="9" />
        </filter>
        <filter id={p + "-b3"} x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="3" />
        </filter>
      </defs>
      <g transform={flip ? "translate(1200 0) scale(-1 1)" : undefined}>
        <rect width="1200" height="700" style={{ fill: "var(--mfl-sat-dark)" }} />
        <rect width="1200" height="700" fill={"url(#" + p + "-sun)"} />
        <g className="mfl-satin-a">
          <path
            d="M-120 620C160 520 360 420 620 250S1020 20 1320 -60L1320 110C1040 170 820 330 600 470S160 720 -120 800Z"
            fill={"url(#" + p + "-band)"}
            filter={"url(#" + p + "-b1)"}
          />
          <path d="M-60 700C240 560 470 430 700 270S1080 60 1300 0" fill="none" style={ink("light")} strokeOpacity=".6" strokeWidth="7" filter={"url(#" + p + "-b3)"} />
          <path d="M-80 760C230 620 470 500 720 340S1080 130 1310 70" fill="none" stroke="#000" strokeOpacity=".5" strokeWidth="36" filter={"url(#" + p + "-b2)"} />
        </g>
        <g className="mfl-satin-b">
          <path d="M-60 120C40 220 90 380 60 560S20 700 40 760L-60 760Z" fill={"url(#" + p + "-edge)"} filter={"url(#" + p + "-b1)"} />
          <path d="M-20 160C60 260 90 420 64 600" fill="none" style={ink("light")} strokeOpacity=".6" strokeWidth="5" filter={"url(#" + p + "-b3)"} />
        </g>
        <g className="mfl-satin-c">
          <path d="M1240 300C1150 400 1090 520 1080 720L1240 720Z" style={{ fill: "var(--mfl-sat-light)" }} fillOpacity=".5" filter={"url(#" + p + "-b1)"} />
          <path d="M1210 340C1140 430 1100 540 1094 720" fill="none" style={ink("light")} strokeOpacity=".45" strokeWidth="4" filter={"url(#" + p + "-b3)"} />
        </g>
        <rect width="1200" height="700" fill="#000" fillOpacity=".14" />
      </g>
    </svg>
  )
}

function ThemeIcon() {
  const theme = useTheme()
  const order: ThemeChoice[] = ["light", "dark", "system"]
  const label = { light: "Light theme", dark: "Dark theme", system: "System theme" }
  return (
    <button
      type="button"
      className="mfl-theme"
      aria-label={`${label[theme.choice]}. Switch theme.`}
      onClick={() => theme.setChoice(order[(order.indexOf(theme.choice) + 1) % order.length] ?? "light")}
    >
      {theme.choice === "dark" ? "☾" : theme.choice === "system" ? "◐" : "☼"}
    </button>
  )
}

function useReducedMotion() {
  const [reduced, setReduced] = useState(false)
  useEffect(() => {
    if (!window.matchMedia) return
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)")
    const on = () => setReduced(mq.matches)
    on()
    mq.addEventListener("change", on)
    return () => mq.removeEventListener("change", on)
  }, [])
  return reduced
}

function useDismiss(open: boolean, close: () => void, boxRef: { current: HTMLElement | null }) {
  useEffect(() => {
    if (!open) return
    const down = (e: Event) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) close()
    }
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") close()
    }
    document.addEventListener("pointerdown", down)
    document.addEventListener("keydown", key)
    return () => {
      document.removeEventListener("pointerdown", down)
      document.removeEventListener("keydown", key)
    }
  }, [open, close, boxRef])
}
