/* Homepage. The layout language (framed page, circuit board, floating device, satin
   feature cards) is adapted from the MIT-licensed Maroon Fintech landing template in
   design-references/. All copy and the live numbers describe SwachhaSetu itself. */
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react"
import type { CSSProperties, PointerEvent as PointerEv } from "react"
import { Link, Navigate } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { homePath } from "../../auth/types.ts"
import { LiveOrb } from "../../brand/live-orb.tsx"
import { SetuPulse } from "../../brand/SetuPulse.tsx"
import { apiBaseUrl } from "../../lib/supabase.ts"
import { cycleTheme, useTheme } from "../../theme/theme.ts"
import { useCountUp } from "../../ui/ui.tsx"
import { PHOTOS, type PhotoKey } from "../../content/photos.ts"
import { CollectionTruck, MiniCompactor, MiniTipper, VEHICLE_ROUTES } from "./landing/vehicles.tsx"
import "./landing/landing.css"

type Pulse = { reports: number; cleaned: number; cleaned_this_week: number; cleanups_underway: number; crew_on_duty: number; vehicles_ready: number }

const LIGHT = {
  frame: "#14353F",
  paper: "#F8F5EF",
  ink: "#102126",
  muted: "#526168",
  brand: "#14353F",
  night: "#102126",
  card: "#1B3037",
  cream: "#F8F5EF",
  glow: "#B18A50",
  satDark: "#102126",
  satMid: "#1B3037",
  satLight: "#EADCC7",
}

const DARK = {
  frame: "#0a1417",
  paper: "#172c33",
  ink: "#F3F0E9",
  muted: "#B7C5C8",
  brand: "#14353F",
  night: "#0f1f24",
  card: "#102126",
  cream: "#F3F0E9",
  glow: "#CDBA96",
  satDark: "#0f1f24",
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

const CHIPS: { label: string; x: number; y: number; traces: number[]; glyph: string; copy: string }[] = [
  { label: "Citizens", glyph: "◉", x: 126, y: 236, traces: [0, 2], copy: "Snap a photo, drop a pin, send. Under a minute." },
  { label: "Workers", glyph: "☰", x: 148, y: 470, traces: [1, 5], copy: "Get the job, open directions, upload the after photo." },
  { label: "Drivers", glyph: "▷", x: 54, y: 356, traces: [4], copy: "Pickups arrive in the shortest order, one tap to Google Maps." },
  { label: "Supervisors", glyph: "✓", x: 126, y: 640, traces: [3], copy: "Accept, assign and approve, all from one list." },
  { label: "Citizens", glyph: "··", x: 200, y: 142, traces: [0, 2], copy: "Follow every report until the spot is cleaned." },
  { label: "Admins", glyph: "◦", x: 410, y: 160, traces: [1, 5], copy: "Add staff and vehicles in seconds." },
]

const STEPS = [
  { n: "01", title: "Report", detail: "Photo and a pin on the map.", who: "Citizen" },
  { n: "02", title: "Accept", detail: "Checked and assigned.", who: "Supervisor" },
  { n: "03", title: "Clean", detail: "After photo uploaded.", who: "Worker" },
  { n: "04", title: "Collect", detail: "Picked up on the route.", who: "Driver" },
  { n: "05", title: "Resolved", detail: "You see before and after.", who: "Citizen" },
]

const ROLES = [
  { role: "Citizen", line: "Report waste, follow it, see it cleaned.", screens: ["Home", "Report waste", "My reports"] },
  { role: "Supervisor", line: "One list of what needs you today.", screens: ["Today", "Reports", "Cleanups", "Team"] },
  { role: "Worker", line: "Your jobs, directions, one photo to finish.", screens: ["My jobs"] },
  { role: "Driver", line: "Pickups in the best order, straight to Maps.", screens: ["My route", "My vehicle"] },
  { role: "Administrator", line: "People and vehicles, nothing more.", screens: ["Overview", "People", "Vehicles"] },
]

function centers() {
  return [...CHIPS.map((c) => ({ x: c.x, y: c.y })), ...CHIPS.map((c) => ({ x: 1440 - c.x, y: c.y }))]
}

function usePulse() {
  const [pulse, setPulse] = useState<Pulse | null>(null)
  useEffect(() => {
    let alive = true
    const load = () =>
      fetch(`${apiBaseUrl.replace(/\/$/, "")}/public/pulse`)
        .then((response) => (response.ok ? response.json() : null))
        .then((value: Pulse | null) => alive && value && setPulse(value))
        .catch(() => undefined)
    void load()
    const timer = window.setInterval(load, 30_000)
    return () => {
      alive = false
      window.clearInterval(timer)
    }
  }, [])
  return pulse
}

export function Landing() {
  const auth = useAuth()
  if (auth.status === "ready" && auth.account) return <Navigate to={homePath(auth.account.roles)} replace />
  return <LandingPage />
}

function LandingPage() {
  const uid = useId().replace(/:/g, "")
  const theme = useTheme()
  const pal = theme.resolved === "dark" ? DARK : LIGHT
  const reduced = useReducedMotion()
  const live = usePulse()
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
  const [heroInView, setHeroInView] = useState(true)
  const closeMenu = useCallback(() => setMenuOpen(false), [])
  useDismiss(menuOpen, closeMenu, menuBoxRef)
  const animationsOff = reduced || !heroInView

  const statement = "SwachhaSetu {mark} connects the people who spot waste with the people who clear it, so every report ends with a cleaner street."
  const tokens = useMemo(() => statement.replace(/\{mark\}/g, " {mark} ").split(/\s+/).filter(Boolean), [])
  const chipCenters = useMemo(() => centers(), [])
  const hot = hotChip >= 0 ? CHIPS[hotChip % CHIPS.length] : null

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
    chipCenters.forEach((c, i) => {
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

  const scrollTo = (section: string) => {
    setMenuOpen(false)
    rootRef.current?.querySelector(`[data-sec="${section}"]`)?.scrollIntoView({ behavior: reduced ? "auto" : "smooth" })
  }

  const rootStyle = {
    "--mfl-frame": pal.frame,
    "--mfl-paper": pal.paper,
    "--mfl-ink": pal.ink,
    "--mfl-muted": pal.muted,
    "--mfl-brand": pal.brand,
    "--mfl-night": pal.night,
    "--mfl-card": pal.card,
    "--mfl-cream": pal.cream,
    "--mfl-device": "#EADCC7",
    "--mfl-glow": pal.glow,
    "--mfl-sat-dark": pal.satDark,
    "--mfl-sat-mid": pal.satMid,
    "--mfl-sat-light": pal.satLight,
  } as CSSProperties

  const menu: [string, string][] = [
    ["How it works", "#about"],
    ["Live city pulse", "#pulse"],
    ["Roles and guide", "/how-it-works"],
    ["Live map", "/map"],
    ["Waste guide", "/guide"],
    ["About", "/about"],
    ["Sign in", "/sign-in"],
    ["Create account", "/register"],
  ]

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
                {menu.map(([label, href], i) => (
                  <li key={label} style={{ animationDelay: i * 40 + "ms" }}>
                    {href.startsWith("#") ? (
                      <a
                        href={href}
                        onClick={(e) => {
                          e.preventDefault()
                          scrollTo(href.slice(1))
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
                Bengaluru · <span lang="kn">ಸ್ವಚ್ಛ ಸೇತು</span>
              </div>
            </div>
          ) : null}
        </div>
        <div className="mfl-nav-r">
          <button type="button" className="mfl-theme" aria-label={`Theme: ${theme.choice}. Change theme.`} onClick={cycleTheme}>
            {theme.choice === "dark" ? "☾" : theme.choice === "system" ? "◐" : "☼"}
          </button>
          <Link className="mfl-btn mfl-btn--brand mfl-btn--sm" to="/sign-in">
            Sign in
          </Link>
          <Link className="mfl-btn mfl-btn--white mfl-btn--sm" to="/register">
            Get started
          </Link>
        </div>
      </nav>

      <header
        ref={heroRef}
        id="top"
        className="mfl-hero"
        style={{ minHeight: "calc(100svh - 14px)" }}
        onPointerMove={onHeroMove}
        onPointerLeave={onHeroLeave}
        data-testid="setu-hero"
      >
        <div className="mfl-circuit-wrap" ref={svgWrapRef}>
          <CircuitBoard uid={uid} reduced={reduced} hot={hotChip} pulse={pulse} onChip={setHotChip} onChipClick={press} />
        </div>
        <button type="button" className="mfl-float-tile" aria-label="Send a pulse" onClick={press}>
          <span style={{ transform: "rotate(" + spin * 60 + "deg)" }}>
            <LiveOrb size={24} />
          </span>
        </button>
        <div className="mfl-hero-head">
          <p className="mfl-backer mfl-in" style={{ animationDelay: "60ms" }}>
            <span className="mfl-live" /> Live across Bengaluru
            <span className="mfl-backer-mark" aria-hidden="true">
              ಸ
            </span>
            <b lang="kn">ಸ್ವಚ್ಛ ಸೇತು</b>
          </p>
          <h1 className="mfl-h1" aria-label="See waste. Get it cleaned.">
            <span className="mfl-line mfl-in">See waste.</span>
            <span className="mfl-line mfl-in">
              <span className="mfl-mute">Get it</span> cleaned.
            </span>
          </h1>
          <p className="mfl-sub mfl-in" style={{ animationDelay: "260ms", maxWidth: 440 }}>
            Report it in a minute. Follow it until the spot is clean, with a before and after photo.
          </p>
          <div className="mfl-cta-row mfl-in" style={{ animationDelay: "340ms" }}>
            <Link className="mfl-btn mfl-btn--brand" to="/register">
              Report waste →
            </Link>
            <button type="button" className="mfl-btn mfl-btn--white" onClick={() => scrollTo("about")}>
              How it works
            </button>
          </div>
        </div>

        <div className="mfl-stage">
          {hot ? (
            <p className="mfl-node-note">
              <b>{hot.label}.</b> {hot.copy}
            </p>
          ) : null}
          <div className="mfl-rings" key={pulse} aria-hidden="true">
            <i />
            <i />
            <i />
          </div>
          <div className="mfl-device" ref={deviceRef} data-testid="setu-pulse">
            <button
              type="button"
              className="mfl-device-btn"
              aria-label="See how a report travels"
              onClick={() => {
                press()
                scrollTo("about")
              }}
            >
              <span className="mfl-device-float">
                <CollectionTruck uid={uid} pulse={pulse} />
              </span>
            </button>
            <span className="mfl-device-shadow" aria-hidden="true" />
            <span className="mfl-callout">
              <span className="mfl-live" />
              {live ? `${live.cleaned_this_week} spot${live.cleaned_this_week === 1 ? "" : "s"} cleaned this week` : "Connecting…"}
            </span>
            <p className="mfl-truck-hint">Tap the truck</p>
          </div>
          <div className="mfl-hero-foot" />
        </div>
      </header>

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
          <ol className="ss-flow mfl-rise" aria-label="A report's journey">
            {STEPS.map((step, index) => (
              <li key={step.n} style={{ animationDelay: `${index * 0.5}s` }}>
                <span className="ss-flow-n">{step.n}</span>
                <b>{step.title}</b>
                <span>{step.detail}</span>
                <em>{step.who}</em>
              </li>
            ))}
          </ol>
        </section>

        <section className="ss-ground" data-sec="ground" aria-labelledby={uid + "-ground"}>
          <div className="ss-ground-head">
            <p className="mfl-badge mfl-rise">On the ground</p>
            <h2 className="mfl-h2 mfl-rise" id={uid + "-ground"}>
              <span className="mfl-line">Real streets.</span>
              <span className="mfl-line mfl-mute">Real crews.</span>
            </h2>
            <p className="mfl-feat-sub mfl-rise">
              Researchers from IISc recorded 452 unauthorised dump sites in and around Bengaluru. In the core city they were small and short-lived:
              exactly what a quick report and a quick crew can fix.{" "}
              <a href="https://doi.org/10.5276/jswtm/2021.362" target="_blank" rel="noreferrer" className="ss-cite">
                Source
              </a>
            </p>
          </div>
          <div className="ss-ground-grid">
            {GROUND.map((item, index) => (
              <GroundCard key={item.photo} index={index} {...item} />
            ))}
          </div>
        </section>

        <section className="ss-pulse-sec" data-sec="pulse" aria-labelledby={uid + "-pulse"}>
          <div className="ss-pulse-copy">
            <p className="mfl-badge mfl-rise">
              <span className="mfl-live" /> Live city pulse
            </p>
            <h2 className="mfl-h2 mfl-rise" id={uid + "-pulse"}>
              <span className="mfl-line">Real reports.</span>
              <span className="mfl-line mfl-mute">Real cleanups.</span>
            </h2>
            <p className="mfl-feat-sub mfl-rise">These numbers come straight from the system and refresh on their own.</p>
            <div className="mfl-stats ss-live-stats">
              <LiveNumber value={live?.reports} label="Reports received" />
              <LiveNumber value={live?.cleaned} label="Spots cleaned" />
              <LiveNumber value={live?.cleanups_underway} label="Cleanups underway" />
              <LiveNumber value={live?.crew_on_duty} label="Crew on duty" />
            </div>
            <Link to="/map" className="mfl-btn mfl-btn--cream ss-map-link mfl-rise">
              Open the live map →
            </Link>
          </div>
          <div className="ss-pulse-art mfl-rise">
            <SetuPulse className="on-dark" />
          </div>
        </section>

        <section className="mfl-feat" data-sec="features" aria-labelledby={uid + "-feat"} ref={satinRef} onPointerMove={onSatinMove}>
          <div className="mfl-feat-bg" aria-hidden="true">
            <Satin uid={uid} />
            <span className="mfl-feat-light" />
          </div>
          <div className="mfl-feat-in">
            <p className="mfl-badge mfl-rise">Built for clarity</p>
            <h2 className="mfl-h2 mfl-rise" id={uid + "-feat"}>
              <span className="mfl-line">Nothing to learn.</span>
              <span className="mfl-line mfl-mute">Everything to see.</span>
            </h2>
            <p className="mfl-feat-sub mfl-rise">Every report shows exactly where it is. Every cleanup ends with proof.</p>
            <div className="mfl-fcards">
              <article className="mfl-fcard mfl-rise">
                <div className="mfl-fmedia">
                  <Satin uid={uid} variant={1} />
                  <span className="mfl-flare" aria-hidden="true" />
                  <Tracker />
                </div>
                <h3>Follow your report</h3>
                <p>Four clear steps, from received to cleaned. Tap a step to see what happens.</p>
              </article>
              <article className="mfl-fcard mfl-rise">
                <div className="mfl-fmedia">
                  <Satin uid={uid} variant={2} />
                  <span className="mfl-flare mfl-flare--r" aria-hidden="true" />
                  <BeforeAfter />
                </div>
                <h3>Proof, not promises</h3>
                <p>A report closes only when a supervisor approves the worker's after photo.</p>
              </article>
            </div>
          </div>
        </section>

        <section className="mfl-split" data-sec="roles" aria-labelledby={uid + "-roles"}>
          <p className="mfl-badge mfl-rise">For every role</p>
          <h2 className="mfl-h2 mfl-rise" id={uid + "-roles"}>
            <span className="mfl-line">Five roles.</span>
            <span className="mfl-line mfl-mute">One simple screen each.</span>
          </h2>
          <div className="ss-roles">
            {ROLES.map((item, index) => (
              <article key={item.role} className="ss-role mfl-rise" style={{ transitionDelay: `${index * 60}ms` }}>
                <span className="ss-role-orb">
                  <LiveOrb size={34} interactive />
                </span>
                <h3>{item.role}</h3>
                <p>{item.line}</p>
                <ul>
                  {item.screens.map((screen) => (
                    <li key={screen}>{screen}</li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </section>

        <section className="ss-guide" aria-labelledby={uid + "-guide"}>
          <div className="ss-guide-photo mfl-rise">
            <PhotoWithCredit name="bins" />
          </div>
          <div className="ss-guide-copy">
            <p className="mfl-badge mfl-rise">Waste guide</p>
            <h2 className="mfl-h2 mfl-rise" id={uid + "-guide"}>
              <span className="mfl-line">Four bins,</span>
              <span className="mfl-line mfl-mute">not one.</span>
            </h2>
            <p className="mfl-feat-sub mfl-rise">
              The Solid Waste Management Rules, 2026 ask every home to keep wet, dry, sanitary and special care waste apart. Less mixing means less
              ends up on the roadside.
            </p>
            <ul className="ss-streams mfl-rise">
              <li style={{ "--c": "#2f8f5b" } as CSSProperties}>Wet</li>
              <li style={{ "--c": "#2f6fb0" } as CSSProperties}>Dry</li>
              <li style={{ "--c": "#b0476f" } as CSSProperties}>Sanitary</li>
              <li style={{ "--c": "#c98a1b" } as CSSProperties}>Special care</li>
            </ul>
            <Link to="/guide" className="mfl-btn mfl-btn--cream mfl-rise">
              Read the guide →
            </Link>
          </div>
        </section>

        <section className="mfl-cta" data-sec="contact" aria-labelledby={uid + "-cta"}>
          <div className="mfl-cta-mark mfl-rise" aria-hidden="true">
            <LiveOrb size={44} interactive />
          </div>
          <h2 className="mfl-h2 mfl-rise" id={uid + "-cta"}>
            <span className="mfl-line">Seen some waste today?</span>
            <span className="mfl-line mfl-mute">It takes a minute.</span>
          </h2>
          <div className="mfl-cta-row mfl-rise">
            <Link className="mfl-btn mfl-btn--cream" to="/register">
              Create a free account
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
                  <LiveOrb size={28} interactive />
                </span>
                SwachhaSetu
              </span>
              <p>Connecting citizens. Creating cleaner cities.</p>
              <p>An independent academic project. Not a government service, and it does not file official complaints.</p>
            </div>
            <div className="mfl-foot-col">
              <p>Explore</p>
              <ul>
                <li>
                  <a href="#about" onClick={(e) => (e.preventDefault(), scrollTo("about"))}>
                    How it works
                  </a>
                </li>
                <li>
                  <a href="#pulse" onClick={(e) => (e.preventDefault(), scrollTo("pulse"))}>
                    Live city pulse
                  </a>
                </li>
                <li>
                  <a href="#roles" onClick={(e) => (e.preventDefault(), scrollTo("roles"))}>
                    For every role
                  </a>
                </li>
                <li>
                  <Link to="/how-it-works">Roles and guide</Link>
                </li>
                <li>
                  <Link to="/map">Live map</Link>
                </li>
                <li>
                  <Link to="/guide">Waste guide</Link>
                </li>
                <li>
                  <Link to="/about">About</Link>
                </li>
              </ul>
            </div>
            <div className="mfl-foot-col">
              <p>Account</p>
              <ul>
                <li>
                  <Link to="/register">Create account</Link>
                </li>
                <li>
                  <Link to="/sign-in">Sign in</Link>
                </li>
              </ul>
            </div>
            <div className="mfl-foot-col">
              <p>Maps</p>
              <ul>
                <li>OpenStreetMap</li>
                <li>Directions by Google Maps</li>
                <li>
                  <Link to="/about#credits">Photo credits</Link>
                </li>
              </ul>
            </div>
          </div>
          <p className="mfl-wordmark" aria-hidden="true">
            Swachha<span>Setu</span>
          </p>
          <div className="mfl-foot-bot">
            <span lang="kn">ಸ್ವಚ್ಛ ಸೇತು</span>
            <span>Made for a cleaner Bengaluru.</span>
          </div>
        </footer>
      </main>
    </div>
  )
}

const GROUND: { photo: PhotoKey; step: string; title: string; text: string }[] = [
  { photo: "mixedWaste", step: "01", title: "You see it", text: "Mixed waste on a footpath. One photo and a pin is the whole report." },
  { photo: "crewVehicle", step: "02", title: "A crew goes", text: "A worker in safety gear, with a vehicle when the pile is big." },
  { photo: "sweeper", step: "03", title: "The spot is clear", text: "The after photo is checked before you're told it's done." },
]

function PhotoWithCredit({ name }: { name: PhotoKey }) {
  const photo = PHOTOS[name]
  return (
    <figure className="ss-photo">
      <img src={photo.src} alt={photo.alt} loading="lazy" decoding="async" />
      <figcaption>
        <a href={photo.source} target="_blank" rel="noreferrer">
          {photo.author}
        </a>{" "}
        ·{" "}
        <a href={photo.licenseUrl} target="_blank" rel="noreferrer license">
          {photo.license}
        </a>
      </figcaption>
    </figure>
  )
}

function GroundCard({ photo, step, title, text, index }: { photo: PhotoKey; step: string; title: string; text: string; index: number }) {
  return (
    <article className="ss-ground-card mfl-rise" style={{ transitionDelay: `${index * 90}ms` }}>
      <PhotoWithCredit name={photo} />
      <div className="ss-ground-body">
        <span className="ss-ground-step">{step}</span>
        <h3>{title}</h3>
        <p>{text}</p>
      </div>
    </article>
  )
}

function LiveNumber({ value, label }: { value: number | undefined; label: string }) {
  const shown = useCountUp(value ?? 0, 1200)
  return (
    <div className="mfl-statnum mfl-rise">
      <p className="mfl-statnum-v">{value === undefined ? "—" : shown.toLocaleString("en-IN")}</p>
      <p className="mfl-statnum-l">{label}</p>
    </div>
  )
}

function MenuArrow() {
  return (
    <svg className="mfl-svg" viewBox="0 0 12 12" width={12} height={12} aria-hidden="true">
      <path d="M3 9L9 3M4 3H9V8" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
    </svg>
  )
}

const TRACK = [
  { label: "Received", note: "Your photo and pin arrived.", time: "9:10 am" },
  { label: "Accepted", note: "A supervisor checked it.", time: "9:32 am" },
  { label: "Assigned", note: "A worker is on the way.", time: "9:40 am" },
  { label: "Cleaned", note: "After photo approved.", time: "12:15 pm" },
]

function Tracker() {
  const [step, setStep] = useState(3)
  const reduced = useReducedMotion()
  const [auto, setAuto] = useState(true)
  useEffect(() => {
    if (!auto || reduced) return
    const timer = window.setInterval(() => setStep((s) => (s + 1) % TRACK.length), 1800)
    return () => window.clearInterval(timer)
  }, [auto, reduced])
  const cur = TRACK[step]
  return (
    <div className="mfl-panel ss-tracker">
      <div className="mfl-panel-row">
        <div>
          <p className="mfl-panel-k">Report SS-1042</p>
          <p className="mfl-wallet-total" key={step}>
            {cur.label}
          </p>
          <p className="mfl-wallet-g">{cur.note}</p>
        </div>
        <span className={"ss-tracker-badge" + (step === 3 ? " is-done" : "")}>{cur.time}</span>
      </div>
      <div className="ss-tracker-bar" aria-hidden="true">
        {TRACK.map((item, index) => (
          <i key={item.label} className={index <= step ? (step === 3 ? "is-done" : "is-on") : ""} />
        ))}
      </div>
      <div className="mfl-wallet-grid">
        {TRACK.map((item, index) => (
          <button
            key={item.label}
            type="button"
            className={"mfl-wtile" + (index === step ? " is-sel" : "")}
            aria-pressed={index === step}
            onClick={() => {
              setAuto(false)
              setStep(index)
            }}
          >
            <span className="mfl-cur">{item.label}</span>
            <em className={index <= step ? "" : "is-off"}>{index <= step ? "Done" : "Next"}</em>
          </button>
        ))}
      </div>
    </div>
  )
}

function BeforeAfter() {
  const [split, setSplit] = useState(55)
  return (
    <div className="mfl-panel ss-ba">
      <div className="mfl-panel-row">
        <p className="mfl-panel-k">Before and after</p>
        <p className="mfl-panel-k">Drag</p>
      </div>
      <div className="ss-ba-frame">
        <BaScene clean={false} />
        <div className="ss-ba-after" style={{ clipPath: `inset(0 0 0 ${split}%)` }}>
          <BaScene clean />
        </div>
        <span className="ss-ba-line" style={{ left: `${split}%` }} aria-hidden="true" />
        <span className="ss-ba-tag" style={{ left: 8 }}>
          Before
        </span>
        <span className="ss-ba-tag is-after" style={{ right: 8 }}>
          After
        </span>
        <input type="range" min={5} max={95} value={split} onChange={(event) => setSplit(Number(event.target.value))} aria-label="Compare before and after" />
      </div>
    </div>
  )
}

function BaScene({ clean }: { clean: boolean }) {
  return (
    <svg viewBox="0 0 260 140" className="mfl-svg" width="100%" height="100%" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="260" height="140" fill={clean ? "#e7efe6" : "#e9e1d2"} />
      <rect y="92" width="260" height="48" fill={clean ? "#c9d3cb" : "#cfc4b2"} />
      <rect x="0" y="86" width="260" height="8" fill={clean ? "#b4c0b7" : "#bdb09b"} />
      <rect x="18" y="30" width="56" height="56" rx="3" fill={clean ? "#d4ddd5" : "#d8ccb8"} />
      <rect x="90" y="18" width="70" height="68" rx="3" fill={clean ? "#dbe3dc" : "#ddd2bf"} />
      <rect x="176" y="38" width="66" height="48" rx="3" fill={clean ? "#d4ddd5" : "#d8ccb8"} />
      <circle cx="230" cy="40" r="16" fill={clean ? "#5e8b6a" : "#8a7d63"} opacity=".6" />
      <rect x="228" y="54" width="4" height="34" fill="#6b5a44" />
      {clean ? (
        <g>
          <circle cx="130" cy="112" r="10" fill="#7bd389" opacity=".35" />
          <path d="M124 112l4 4 8-9" stroke="#2e7d4f" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        </g>
      ) : (
        <g>
          <ellipse cx="128" cy="114" rx="48" ry="12" fill="#6f5f4a" opacity=".35" />
          <rect x="92" y="100" width="20" height="14" rx="3" fill="#47555b" />
          <rect x="108" y="96" width="24" height="18" rx="4" fill="#2d3a3f" />
          <circle cx="140" cy="108" r="9" fill="#5a6a52" />
          <rect x="146" y="104" width="18" height="12" rx="2" fill="#b18a50" />
          <rect x="120" y="110" width="12" height="7" rx="1" fill="#e2d6c2" transform="rotate(-12 126 113)" />
          <circle cx="160" cy="116" r="4" fill="#9a8a73" />
        </g>
      )}
    </svg>
  )
}

function CircuitBoard({
  uid,
  reduced,
  hot,
  pulse,
  onChip,
  onChipClick,
}: {
  uid: string
  reduced: boolean
  hot: number
  pulse: number
  onChip: (index: number) => void
  onChipClick: () => void
}) {
  const g = uid + "-pulse"
  const hotRes = hot >= 0 ? CHIPS[hot % CHIPS.length] : null
  const half = (side: number) => (
    <g transform={side ? "translate(1440 0) scale(-1 1)" : undefined}>
      {TRACES.map((d, i) => (
        <path key={"t" + i} d={d} className={"mfl-trace" + (hotRes && hotRes.traces.includes(i) ? " is-hot" : "")} />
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
      {CHIPS.map((c, i) => {
        const index = i + side * CHIPS.length
        const on = hot === index
        return (
          <g
            key={"c" + i}
            className={"mfl-chip" + (on ? " is-hot" : "")}
            transform={"translate(" + c.x + " " + c.y + ")"}
            role="button"
            tabIndex={0}
            aria-label={c.label + ". " + c.copy}
            onPointerEnter={() => onChip(index)}
            onPointerLeave={() => onChip(-1)}
            onFocus={() => onChip(index)}
            onBlur={() => onChip(-1)}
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
      {!reduced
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
  const stop = (offset: string, color: string, opacity: number) => <stop offset={offset} style={{ stopColor: "var(--mfl-sat-" + color + ")", stopOpacity: opacity }} />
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
          <path d="M-120 620C160 520 360 420 620 250S1020 20 1320 -60L1320 110C1040 170 820 330 600 470S160 720 -120 800Z" fill={"url(#" + p + "-band)"} filter={"url(#" + p + "-b1)"} />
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

function useReducedMotion() {
  const [reduced, setReduced] = useState(() => Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches))
  useEffect(() => {
    if (!window.matchMedia) return
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)")
    const on = () => setReduced(mq.matches)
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
