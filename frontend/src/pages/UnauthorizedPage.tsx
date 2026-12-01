import { Link, useLocation } from "react-router-dom"

export function UnauthorizedPage() {
  const location = useLocation()
  const home = (location.state as { home?: string } | null)?.home
  return (
    <section className="mx-auto max-w-xl px-5 py-16">
      <p className="text-sm font-semibold uppercase tracking-[0.16em] text-alert">Not allowed</p>
      <h1 className="mt-2 font-display text-5xl text-forest">That area is outside your role</h1>
      <p className="mt-4 leading-relaxed">
        The signed-in account cannot open this workspace. Ask a local administrator if the
        assignment is wrong. This page does not change roles by itself.
      </p>
      <div className="mt-6 flex gap-3">
        {home ? (
          <Link to={home} className="btn btn-primary">
            Back to your workspace
          </Link>
        ) : (
          <Link to="/sign-in" className="btn btn-primary">
            Sign in
          </Link>
        )}
      </div>
    </section>
  )
}
