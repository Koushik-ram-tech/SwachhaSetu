import { Link, NavLink, Outlet } from "react-router-dom"
import { useAuth } from "../auth/useAuth.ts"
import { homePath } from "../auth/types.ts"
import { BrandLogo } from "../brand/live-orb.tsx"
import { ThemeToggle } from "./ThemeToggle.tsx"

const links = [
  ["/", "Home"],
  ["/about", "How it works"],
  ["/register", "For citizens"],
  ["/sign-in", "For teams"],
] as const

export function PublicLayout() {
  const auth = useAuth()
  const workspace = auth.status === "ready" && auth.account ? homePath(auth.account.roles) : "/sign-in"
  const action = auth.status === "ready" && auth.account ? "Open workspace" : "Get started"
  return (
    <div className="min-h-svh">
      <header className="sticky top-0 z-30 overflow-x-clip border-b border-forest/10 bg-paper/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 min-w-0 max-w-6xl items-center gap-2 px-3 sm:gap-4 sm:px-5">
          <Link to="/" className="flex min-w-0 items-center gap-2">
            <BrandLogo size={32} interactive />
            <span className="truncate text-[1.05rem] font-semibold tracking-tight text-forest">SwachhaSetu</span>
          </Link>
          <nav className="ml-auto hidden items-center gap-1 text-sm lg:flex" aria-label="Public">
            {links.map(([to, label]) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `rounded-full px-3 py-2 ${isActive ? "text-forest underline decoration-amber decoration-2 underline-offset-[10px]" : "text-teal"}`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex shrink-0 items-center gap-1.5 lg:ml-2">
            <ThemeToggle />
            <Link to={workspace} className="btn btn-primary px-3 text-sm">
              {action}
            </Link>
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-4 pb-3 lg:hidden" aria-label="Public">
          {links.map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `shrink-0 rounded-full px-3 py-2 text-sm ${isActive ? "bg-white text-forest" : "text-teal"}`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
      </header>
      <Outlet />
    </div>
  )
}
