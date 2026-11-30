import { Link, NavLink, Outlet } from "react-router-dom"
import { useAuth } from "../auth/useAuth.ts"
import { homePath } from "../auth/types.ts"
import { Logo } from "./Logo.tsx"
import { Notices } from "./Notices.tsx"

const links = [
  ["/", "Home"],
  ["/about", "About"],
] as const

export function PublicLayout() {
  const auth = useAuth()
  return (
    <div className="min-h-svh">
      <header className="border-b border-forest/10 bg-white/80">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-4">
          <Link to="/" className="flex items-center gap-3">
            <Logo />
            <span>
              <span className="block font-display text-xl leading-none text-forest">SwachhaSetu</span>
              <span className="mt-1 block text-sm text-teal" lang="kn">
                ಸ್ವಚ್ಛ ಸೇತು
              </span>
            </span>
          </Link>
          <nav className="ml-auto flex flex-wrap items-center gap-2 text-sm" aria-label="Public">
            {links.map(([to, label]) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `rounded-full px-3 py-2 ${isActive ? "bg-mint text-forest" : "text-ink"}`
                }
              >
                {label}
              </NavLink>
            ))}
            {auth.status === "ready" && auth.account ? (
              <Link
                to={homePath(auth.account.roles)}
                className="rounded-full bg-forest px-3 py-2 text-white"
              >
                Open workspace
              </Link>
            ) : (
              <Link to="/sign-in" className="rounded-full bg-forest px-3 py-2 text-white">
                Sign in
              </Link>
            )}
          </nav>
        </div>
      </header>
      <main className="mx-auto grid max-w-6xl gap-6 px-4 py-8">
        <Notices />
        <Outlet />
      </main>
    </div>
  )
}
