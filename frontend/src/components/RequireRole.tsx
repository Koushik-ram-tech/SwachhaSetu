import { Navigate, Outlet, useLocation } from "react-router-dom"
import type { AppRole } from "../auth/types.ts"
import { homePath } from "../auth/types.ts"
import { useAuth } from "../auth/useAuth.ts"

export function RequireRole({ role }: { role: AppRole }) {
  const auth = useAuth()
  const location = useLocation()

  if (auth.status === "loading") {
    return (
      <p className="px-4 py-10 text-teal" role="status">
        Checking your session…
      </p>
    )
  }
  if (auth.status === "error") {
    return (
      <section className="mx-auto max-w-lg px-4 py-10">
        <h1 className="font-display text-3xl text-forest">Account unavailable</h1>
        <p className="mt-3">{auth.error}</p>
        <button
          className="mt-6 rounded-full bg-forest px-4 py-2 text-white"
          onClick={() => void auth.signOut()}
          type="button"
        >
          Sign out
        </button>
      </section>
    )
  }
  if (!auth.account) {
    return <Navigate to="/sign-in" replace state={{ from: location.pathname, reason: "session" }} />
  }
  if (!auth.account.roles.includes(role)) {
    return <Navigate to="/unauthorized" replace state={{ role, home: homePath(auth.account.roles) }} />
  }
  return <Outlet />
}
