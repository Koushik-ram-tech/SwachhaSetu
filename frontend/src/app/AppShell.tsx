import { useEffect, useMemo, useRef, useState } from "react"
import { Link, NavLink, Outlet, useLocation } from "react-router-dom"
import { LiveOrb } from "../brand/live-orb.tsx"
import { useAuth } from "../auth/useAuth.ts"
import { roleLabel, type AppRole } from "../auth/types.ts"
import { ThemeToggle } from "../components/ThemeToggle.tsx"
import { Notices } from "../components/Notices.tsx"
import { navigation, type NavItem } from "../nav.ts"
import "./app-shell.css"

const GROUPS: Record<AppRole, { label: string; match: (item: NavItem) => boolean }[]> = {
  citizen: [],
  worker: [],
  driver: [],
  supervisor: [
    { label: "Overview", match: (item) => item.to.endsWith("/supervisor") || item.to.endsWith("/profile") },
    { label: "Operations", match: (item) => /workforce|fleet|tasks|blocks|facilities/.test(item.to) },
    { label: "Planning", match: (item) => /planner|recovery/.test(item.to) },
    { label: "Data", match: (item) => /provenance|complaints|analytics/.test(item.to) },
  ],
  administrator: [
    { label: "Overview", match: (item) => item.to.endsWith("/administrator") || item.to.endsWith("/profile") },
    { label: "Data", match: (item) => /datasets|provenance|experiments/.test(item.to) },
    { label: "Admin", match: (item) => /users|configuration|audit/.test(item.to) },
  ],
}

export function RoleShell({ role }: { role: AppRole }) {
  const auth = useAuth()
  const location = useLocation()
  const items = navigation[role]
  const field = role === "citizen" || role === "worker" || role === "driver"
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("swachhasetu.navCollapsed") === "1")
  const [drawer, setDrawer] = useState(false)
  const [menu, setMenu] = useState(false)
  const menuRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    setDrawer(false)
    setMenu(false)
  }, [location.pathname])

  useEffect(() => {
    localStorage.setItem("swachhasetu.navCollapsed", collapsed ? "1" : "0")
  }, [collapsed])

  useEffect(() => {
    if (!menu) return
    const on = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) setMenu(false)
    }
    document.addEventListener("mousedown", on)
    return () => document.removeEventListener("mousedown", on)
  }, [menu])

  const current = items.find((item) => item.to === location.pathname) ?? items[0]
  const grouped = useMemo(() => {
    const groups = GROUPS[role]
    if (groups.length === 0) return [{ label: "", items }]
    return groups
      .map((group) => ({ label: group.label, items: items.filter(group.match) }))
      .filter((group) => group.items.length > 0)
  }, [items, role])

  const links = (opts?: { compact?: boolean }) =>
    grouped.map((group) => (
      <div key={group.label || "main"}>
        {group.label ? <p className="app-rail-group">{group.label}</p> : null}
        {group.items.map((item) => (
          <NavLink key={item.to} to={item.to} end={item.to === `/app/${role}`}>
            <span aria-hidden="true">{mark(item)}</span>
            <span className={opts?.compact ? "app-rail-label" : undefined}>
              {item.label}
              {item.planned ? <span className="sr-only">, planned</span> : null}
            </span>
          </NavLink>
        ))}
      </div>
    ))

  const strip = items.map((item) => (
    <NavLink key={item.to} to={item.to} end={item.to === `/app/${role}`}>
      {item.label}
    </NavLink>
  ))

  return (
    <div className={"app-shell " + (field ? "app-shell--field" : "app-shell--ops")}>
      {!field ? (
        <aside className="app-rail" data-collapsed={collapsed || undefined} aria-label="Workspace">
          <div className="app-rail-head">
            <LiveOrb size={28} blink={false} />
            <div className="app-rail-word">
              <p className="text-sm font-semibold leading-none">SwachhaSetu</p>
              <p className="mt-1 text-xs text-[#EADCC7]">{roleLabel(role)}</p>
            </div>
          </div>
          <nav className="app-rail-nav">{links({ compact: true })}</nav>
          <button type="button" className="mx-3 mb-4 rounded-lg px-3 py-2 text-left text-xs text-[#CDBA96]" onClick={() => setCollapsed((v) => !v)}>
            {collapsed ? "Expand" : "Collapse"}
          </button>
        </aside>
      ) : (
        <aside className="app-rail hidden lg:flex" aria-label="Workspace">
          <div className="app-rail-head">
            <LiveOrb size={28} blink={false} />
            <div>
              <p className="text-sm font-semibold leading-none">SwachhaSetu</p>
              <p className="mt-1 text-xs text-[#EADCC7]">{roleLabel(role)}</p>
            </div>
          </div>
          <nav className="app-rail-nav">{links()}</nav>
        </aside>
      )}

      {drawer ? (
        <div className="app-drawer lg:hidden" role="dialog" aria-label="Menu">
          <button type="button" className="absolute inset-0" aria-label="Close menu" onClick={() => setDrawer(false)} />
          <div className="app-drawer-panel">
            <div className="app-rail-head">
              <LiveOrb size={28} blink={false} />
              <div>
                <p className="text-sm font-semibold">SwachhaSetu</p>
                <p className="mt-1 text-xs text-[#EADCC7]">{roleLabel(role)}</p>
              </div>
            </div>
            <nav className="app-rail-nav">{links()}</nav>
          </div>
        </div>
      ) : null}

      <div className="app-main">
        <header className="app-top">
          <div className="flex min-w-0 items-center gap-2">
            {field ? null : (
              <button type="button" className="app-burger grid h-10 w-10 place-items-center rounded-xl border border-forest/15 lg:hidden" aria-label="Open menu" onClick={() => setDrawer(true)}>
                ☰
              </button>
            )}
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-forest">{current?.label ?? roleLabel(role)}</p>
              <p className="hidden truncate text-xs text-teal sm:block">{auth.account?.displayName}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <div className="app-menu" ref={menuRef}>
              <button type="button" className="min-h-10 rounded-full border border-forest/15 px-3 text-sm font-semibold" aria-expanded={menu} onClick={() => setMenu((v) => !v)}>
                Account
              </button>
              {menu ? (
                <div className="app-menu-list">
                  <p className="px-2 py-1 text-xs text-teal">{auth.account?.email}</p>
                  <Link to={`/app/${role}/profile`} onClick={() => setMenu(false)}>
                    Profile
                  </Link>
                  <button type="button" onClick={() => void auth.signOut()}>
                    Sign out
                  </button>
                </div>
              ) : null}
            </div>
          </div>
        </header>
        {!field ? (
          <nav className="app-strip lg:hidden" aria-label="Workspace">
            {strip}
          </nav>
        ) : null}
        <div className="app-body">
          <Notices />
          <Outlet />
        </div>
        {field ? (
          <nav className="app-bottom lg:hidden" aria-label="Workspace">
            {items.slice(0, 5).map((item) => (
              <NavLink key={item.to} to={item.to} end={item.to === `/app/${role}`}>
                <span>{mark(item)}</span>
                {item.label}
              </NavLink>
            ))}
          </nav>
        ) : null}
      </div>
    </div>
  )
}

function mark(item: NavItem) {
  if (item.to.includes("planner")) return "◎"
  if (item.to.includes("workforce")) return "☰"
  if (item.to.includes("fleet")) return "▷"
  if (item.to.includes("facilit")) return "▣"
  if (item.to.includes("task")) return "▣"
  if (item.to.includes("report")) return "+"
  if (item.to.includes("complaint")) return "◦"
  if (item.to.includes("profile")) return "○"
  if (item.to.includes("dataset")) return "▤"
  return "·"
}
