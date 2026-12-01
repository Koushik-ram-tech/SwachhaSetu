import { useState } from "react"
import type { FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"
import { useAuth } from "../auth/useAuth.ts"
import { homePath } from "../auth/types.ts"
import { LiveOrb } from "../brand/live-orb.tsx"

export function RegisterPage() {
  const auth = useAuth()
  const navigate = useNavigate()
  const [displayName, setDisplayName] = useState("")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [show, setShow] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    if (displayName.trim().length < 1 || displayName.trim().length > 80) {
      setError("Enter a name of 1 to 80 characters.")
      return
    }
    if (!email.includes("@")) {
      setError("Enter an email address.")
      return
    }
    if (password.length < 8) {
      setError("Use at least 8 characters.")
      return
    }
    setPending(true)
    try {
      const account = await auth.register(email, password, displayName)
      navigate(homePath(account.roles), { replace: true })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Registration failed.")
    } finally {
      setPending(false)
    }
  }

  return (
    <section className="auth-stage">
      <div className="max-w-sm">
        <LiveOrb size={84} interactive />
        <p className="mt-6 text-sm font-semibold text-amber">For citizens</p>
        <p className="mt-3 text-4xl text-forest">Create your account in one step.</p>
        <p className="mt-3 text-teal">You can return later to see your profile. Reporting is not open yet.</p>
      </div>
      <div className="surface p-6 sm:p-8">
        <h1 className="text-4xl text-forest">Register</h1>
        <p className="mt-2 text-sm leading-6">
          This creates a citizen account only. Supervisor, worker, driver, and administrator access is assigned in the local
          database, not from this form.
        </p>
        <form className="mt-6 grid gap-4" onSubmit={(event) => void onSubmit(event)} noValidate>
          <label className="grid gap-1 text-sm">
            Name
            <input value={displayName} onChange={(event) => setDisplayName(event.target.value)} />
          </label>
          <label className="grid gap-1 text-sm">
            Email
            <input autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} />
          </label>
          <div className="grid gap-1 text-sm">
            <label htmlFor="register-password">Password</label>
            <span className="flex gap-2">
              <input
                id="register-password"
                className="min-w-0 flex-1"
                type={show ? "text" : "password"}
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <button type="button" className="btn btn-line px-3" onClick={() => setShow((v) => !v)} aria-controls="register-password">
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
            {pending ? "Creating the account…" : "Create citizen account"}
          </button>
        </form>
        <p className="mt-4 text-sm">
          Already registered?{" "}
          <Link to="/sign-in" className="font-semibold text-forest">
            Sign in
          </Link>
        </p>
      </div>
    </section>
  )
}
