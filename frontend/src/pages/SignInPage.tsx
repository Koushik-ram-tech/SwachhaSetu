import { useState } from "react"
import type { FormEvent } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../auth/useAuth.ts"
import { homePath } from "../auth/types.ts"
import { LiveOrb } from "../brand/live-orb.tsx"

export function SignInPage() {
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const reason = (location.state as { reason?: string } | null)?.reason
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [show, setShow] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    if (!email.trim() || !password) {
      setError("Enter the email and password for a local account.")
      return
    }
    setPending(true)
    try {
      const account = await auth.signIn(email, password)
      navigate(homePath(account.roles), { replace: true })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Sign-in failed.")
    } finally {
      setPending(false)
    }
  }

  return (
    <section className="auth-stage">
      <div className="max-w-sm">
        <LiveOrb size={84} interactive />
        <p className="mt-6 text-sm font-semibold text-amber">For teams</p>
        <p className="mt-3 text-4xl text-forest">Pick up the day you were assigned.</p>
        <p className="mt-3 text-teal">Supervisors, workers, drivers, and administrators each see only their own workspace.</p>
      </div>
      <div className="surface p-6 sm:p-8">
        <h1 className="text-4xl text-forest">Sign in</h1>
        <p className="mt-2 text-sm text-teal">Local development accounts are listed in the README. They are not municipal accounts.</p>
        {reason === "session" ? (
          <p className="mt-4 rounded-2xl bg-mint px-3 py-2 text-sm" role="status">
            Your session has ended. Sign in again.
          </p>
        ) : null}
        <form className="mt-6 grid gap-4" onSubmit={(event) => void onSubmit(event)} noValidate>
          <label className="grid gap-1 text-sm">
            Email
            <input autoComplete="username" inputMode="email" value={email} onChange={(event) => setEmail(event.target.value)} />
          </label>
          <div className="grid gap-1 text-sm">
            <label htmlFor="sign-in-password">Password</label>
            <span className="flex gap-2">
              <input
                id="sign-in-password"
                className="min-w-0 flex-1"
                type={show ? "text" : "password"}
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <button type="button" className="btn btn-line px-3" onClick={() => setShow((v) => !v)} aria-controls="sign-in-password">
                {show ? "Hide" : "Show"}
              </button>
            </span>
          </div>
          {error ? (
            <p className="text-sm text-alert" role="alert">
              {error}
            </p>
          ) : null}
          <button className="btn btn-primary disabled:opacity-60" disabled={pending} type="submit">
            {pending ? "Signing in…" : "Sign in"}
          </button>
        </form>
        <p className="mt-4 text-sm">
          Need a citizen account?{" "}
          <Link to="/register" className="font-semibold text-forest">
            Register
          </Link>
        </p>
      </div>
    </section>
  )
}
