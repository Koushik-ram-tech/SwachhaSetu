import { Suspense, useEffect, useRef, useState } from "react"
import { Link, NavLink, Outlet, useLocation } from "react-router-dom"
import { useAuth } from "../auth/useAuth.ts"
import { roleLabel, type AppRole } from "../auth/types.ts"
import { Logo } from "./Logo.tsx"
import { ThemeToggle } from "./ThemeToggle.tsx"
import { Loading } from "./ui.tsx"

type Icon = "home" | "plus" | "list" | "check" | "team" | "route" | "truck" | "people" | "today" | "spark"

type NavItem = { label: string; to: string; icon: Icon }

const NAV: Record<AppRole, NavItem[]> = {
  citizen: [
    { label: "Home", to: "/app/citizen", icon: "home" },
    { label: "Report waste", to: "/app/citizen/report", icon: "plus" },
    { label: "My reports", to: "/app/citizen/reports", icon: "list" },
  ],
  supervisor: [
    { label: "Today", to: "/app/supervisor", icon: "today" },
    { label: "Reports", to: "/app/supervisor/reports", icon: "list" },
    { label: "Cleanups", to: "/app/supervisor/jobs", icon: "check" },
    { label: "Team", to: "/app/supervisor/team", icon: "team" },
    { label: "Setu AI", to: "/app/supervisor/assistant", icon: "spark" },
  ],
  worker: [{ label: "My jobs", to: "/app/worker", icon: "check" }],
  driver: [
    { label: "My route", to: "/app/driver", icon: "route" },
    { label: "My vehicle", to: "/app/driver/vehicle", icon: "truck" },
  ],
  administrator: [
    { label: "Overview", to: "/app/administrator", icon: "home" },
    { label: "People", to: "/app/administrator/people", icon: "people" },
    { label: "Vehicles", to: "/app/administrator/vehicles", icon: "truck" },
    { label: "Areas", to: "/app/administrator/areas", icon: "list" },
    { label: "Reference", to: "/app/administrator/reference", icon: "today" },
    { label: "Setu AI", to: "/app/administrator/assistant", icon: "spark" },
  ],
}

const PATHS: Record<Icon, string> = {
  home: "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z",
  plus: "M12 5v14M5 12h14",
  list: "M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01",
  check: "M9 11l3 3 8-8M20 12v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9",
  team: "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8",
  route: "M6 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM18 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM6 15V9a4 4 0 0 1 4-4h6M18 9v6a4 4 0 0 1-4 4H8",
  truck: "M1 4h14v12H1zM15 9h4l3 3v4h-7M5.5 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM18.5 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
  people: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM19 8v6M22 11h-6",
  today: "M3 5h18v16H3zM16 3v4M8 3v4M3 10h18",
  spark: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z",
}

function NavIcon({ name, size = 20 }: { name: Icon; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  )
}

function initial(name?: string | null) {
  return (name ?? "?").trim().charAt(0).toUpperCase() || "?"
}

export function Shell({ role }: { role: AppRole }) {
  const auth = useAuth()
  const location = useLocation()
  const items = NAV[role]
  const [menu, setMenu] = useState(false)
  const railMenuRef = useRef<HTMLDivElement | null>(null)
  const topMenuRef = useRef<HTMLDivElement | null>(null)
  const [path, setPath] = useState(location.pathname)

  if (path !== location.pathname) {
    setPath(location.pathname)
    setMenu(false)
  }

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [location.pathname])

  useEffect(() => {
    if (!menu) return
    const close = (event: MouseEvent) => {
      const target = event.target as Node
      if (!railMenuRef.current?.contains(target) && !topMenuRef.current?.contains(target)) setMenu(false)
    }
    const key = (event: KeyboardEvent) => event.key === "Escape" && setMenu(false)
    document.addEventListener("mousedown", close)
    document.addEventListener("keydown", key)
    return () => {
      document.removeEventListener("mousedown", close)
      document.removeEventListener("keydown", key)
    }
  }, [menu])

  const name = auth.account?.displayName
  const otherRoles = (auth.account?.roles ?? []).filter((item) => item !== role)

  const accountMenu = menu ? (
    <div className="modal-sheet absolute right-0 bottom-auto z-[700] mt-2 grid w-64 gap-1 rounded-2xl border border-line bg-card p-2 text-ink shadow-xl lg:bottom-full lg:left-0 lg:right-auto lg:mb-2">
      <div className="px-2.5 py-2">
        <p className="truncate font-bold">{name}</p>
        <p className="truncate text-xs text-muted">{auth.account?.email}</p>
        <p className="mt-1.5 w-fit rounded-full bg-gold/15 px-2 py-0.5 text-xs font-bold text-gold-text">{roleLabel(role)}</p>
      </div>
      <Link className="rounded-lg px-2.5 py-2 text-sm font-semibold hover:bg-soft" to={`/app/${role}/profile`}>
        My profile
      </Link>
      <Link className="rounded-lg px-2.5 py-2 text-sm font-semibold hover:bg-soft" to={`/how-it-works?role=${role}`}>
        Help: how my role works
      </Link>
      {otherRoles.map((other) => (
        <Link key={other} className="rounded-lg px-2.5 py-2 text-sm font-semibold hover:bg-soft" to={`/app/${other}`}>
          Switch to {roleLabel(other)}
        </Link>
      ))}
      <button type="button" className="rounded-lg px-2.5 py-2 text-left text-sm font-semibold text-bad hover:bg-bad-bg" onClick={() => void auth.signOut()}>
        Sign out
      </button>
    </div>
  ) : null

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[16.5rem_1fr]">
      {/* Desktop rail */}
      <aside className="sticky top-0 hidden h-screen flex-col bg-rail px-3 py-5 text-ivory lg:flex">
        <Link to={items[0].to} aria-label="SwachhaSetu home" className="px-2">
          <Logo tone="light" size={38} />
        </Link>
        <p className="mt-7 px-3 text-[0.68rem] font-bold uppercase tracking-[0.14em] text-champagne/70">{roleLabel(role)}</p>
        <nav className="mt-2 grid gap-1 pl-3" aria-label="Main">
          {items.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === items[0].to} className={({ isActive }) => `rail-link ${isActive ? "active" : ""}`}>
              <NavIcon name={item.icon} />
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto grid gap-3">
          <div className="flex items-center justify-between rounded-xl bg-rail-2 px-3 py-2.5 text-xs text-ivory/70">
            <span>Theme</span>
            <ThemeToggle className="h-8 w-8 border-ivory/15 text-ivory hover:bg-ivory/10" />
          </div>
          <div className="relative" ref={railMenuRef}>
            <button
              type="button"
              className="flex w-full items-center gap-3 rounded-xl px-2 py-2 text-left transition-colors hover:bg-ivory/5"
              aria-expanded={menu}
              aria-label="Account menu"
              onClick={() => setMenu((value) => !value)}
            >
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-champagne font-extrabold text-rail">{initial(name)}</span>
              <span className="grid min-w-0">
                <span className="truncate text-sm font-bold">{name}</span>
                <span className="truncate text-xs text-ivory/55">{auth.account?.email}</span>
              </span>
            </button>
            {accountMenu}
          </div>
        </div>
      </aside>

      <div className="min-w-0">
        {/* Mobile and tablet top bar */}
        <header className="sticky top-0 z-[500] border-b border-line bg-paper/85 backdrop-blur-lg lg:hidden">
          <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4">
            <Link to={items[0].to} aria-label="SwachhaSetu home">
              <Logo size={32} />
            </Link>
            <nav className="hidden items-center gap-1 md:flex" aria-label="Main">
              {items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === items[0].to}
                  className={({ isActive }) => `rounded-full px-3.5 py-2 text-sm font-bold transition-colors ${isActive ? "bg-brand text-onbrand" : "text-muted hover:bg-soft hover:text-ink"}`}
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
            <div className="flex items-center gap-2">
              <ThemeToggle className="border-line text-ink hover:bg-soft" />
              <div className="relative" ref={topMenuRef}>
                <button
                  type="button"
                  className="grid h-10 w-10 place-items-center rounded-full bg-brand font-extrabold text-onbrand"
                  aria-expanded={menu}
                  aria-label="Account menu"
                  onClick={() => setMenu((value) => !value)}
                >
                  {initial(name)}
                </button>
                {accountMenu}
              </div>
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-6xl px-4 pt-6 pb-28 sm:pt-8 md:pb-12 lg:px-10 lg:pt-10">
          <Suspense fallback={<Loading />}>
            <Outlet />
          </Suspense>
        </main>
      </div>

      {items.length > 1 ? (
        <nav
          className="fixed inset-x-0 bottom-0 z-[500] grid border-t border-line bg-card/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-lg md:hidden"
          style={{ gridTemplateColumns: `repeat(${items.length}, 1fr)` }}
          aria-label="Main"
        >
          {items.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === items[0].to} className={({ isActive }) => `tabbar-link ${isActive ? "active" : ""}`}>
              <span className="pill">
                <NavIcon name={item.icon} size={21} />
              </span>
              {item.label}
            </NavLink>
          ))}
        </nav>
      ) : null}
    </div>
  )
}
