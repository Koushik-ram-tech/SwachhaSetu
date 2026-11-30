import { Link, useLocation } from "react-router-dom"

export function UnauthorizedPage() {
  const location = useLocation()
  const home = (location.state as { home?: string } | null)?.home
  return (
    <section className="max-w-xl">
      <p className="text-sm font-semibold uppercase tracking-[0.16em] text-alert">Not allowed</p>
      <h1 className="mt-2 font-display text-5xl text-forest">That area is outside your role</h1>
      <p className="mt-4 leading-relaxed">
        The signed-in account cannot open this workspace. Ask a local administrator if the
        assignment is wrong. This page does not change roles by itself.
      </p>
      <div className="mt-6 flex gap-3">
        {home ? (
          <Link to={home} className="rounded-full bg-forest px-4 py-2 text-white">
            Back to your workspace
          </Link>
        ) : (
          <Link to="/sign-in" className="rounded-full bg-forest px-4 py-2 text-white">
            Sign in
          </Link>
        )}
      </div>
    </section>
  )
}
