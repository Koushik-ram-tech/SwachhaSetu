import { NavLink, Outlet } from "react-router-dom"
import type { AppRole } from "../auth/types.ts"
import { roleLabel } from "../auth/types.ts"
import { useAuth } from "../auth/useAuth.ts"
import { navigation } from "../nav.ts"
import { Logo } from "./Logo.tsx"
import { Notices } from "./Notices.tsx"

export function RoleShell({ role }: { role: AppRole }) {
  const auth = useAuth()
  const items = navigation[role]
  return (
    <div className="flex h-svh flex-col overflow-hidden md:grid md:grid-cols-[16rem_1fr]">
      <aside className="shrink-0 border-b border-forest/10 bg-forest text-mint md:min-h-0 md:overflow-y-auto md:border-b-0 md:border-r">
        <div className="flex items-center gap-3 px-4 py-4">
          <Logo className="h-9 w-9" />
          <div>
            <p className="font-display text-lg leading-none text-white">SwachhaSetu</p>
            <p className="mt-1 text-xs uppercase tracking-wide text-mint">{roleLabel(role)}</p>
          </div>
        </div>
        <nav className="flex gap-2 overflow-x-auto px-3 pb-4 md:grid md:px-3" aria-label="Workspace">
          {items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === `/app/${role}`}
              className={({ isActive }) =>
                `shrink-0 rounded-full px-3 py-2 text-sm md:rounded-xl ${
                  isActive ? "bg-white text-forest" : "text-mint"
                }`
              }
            >
              {item.label}
              {item.planned ? <span className="sr-only">, planned</span> : null}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="flex min-h-0 flex-1 flex-col">
        <header className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-forest/10 bg-white px-4 py-3">
          <p className="text-sm text-teal">
            {auth.account?.displayName} · {auth.account?.email}
          </p>
          <button
            className="rounded-full border border-forest/20 px-3 py-2 text-sm text-forest"
            onClick={() => void auth.signOut()}
            type="button"
          >
            Sign out
          </button>
        </header>
        <main className="grid min-h-0 flex-1 content-start gap-4 overflow-y-auto px-4 py-4">
          <Notices />
          <Outlet />
        </main>
      </div>
    </div>
  )
}
