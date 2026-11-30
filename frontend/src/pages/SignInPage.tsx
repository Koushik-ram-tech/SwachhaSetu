import { useState } from "react"
import type { FormEvent } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../auth/useAuth.ts"
import { homePath } from "../auth/types.ts"

export function SignInPage() {
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const reason = (location.state as { reason?: string } | null)?.reason
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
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
    <section className="mx-auto w-full max-w-md rounded-3xl bg-white p-6 shadow-sm">
      <h1 className="font-display text-4xl text-forest">Sign in</h1>
      <p className="mt-2 text-sm text-teal">
        Local development accounts are listed in the README. They are not municipal accounts.
      </p>
      {reason === "session" ? (
        <p className="mt-4 rounded-2xl bg-mint px-3 py-2 text-sm" role="status">
          Your session has ended. Sign in again.
        </p>
      ) : null}
      <form className="mt-6 grid gap-4" onSubmit={(event) => void onSubmit(event)} noValidate>
        <label className="grid gap-1 text-sm">
          Email
          <input
            className="rounded-xl border border-forest/20 px-3 py-2"
            autoComplete="username"
            inputMode="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
        <label className="grid gap-1 text-sm">
          Password
          <input
            className="rounded-xl border border-forest/20 px-3 py-2"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        {error ? (
          <p className="text-sm text-alert" role="alert">
            {error}
          </p>
        ) : null}
        <button
          className="rounded-full bg-forest px-4 py-3 text-white disabled:opacity-60"
          disabled={pending}
          type="submit"
        >
          {pending ? "Signing in…" : "Sign in"}
        </button>
      </form>
      <p className="mt-4 text-sm">
        Need a citizen account? <Link to="/register">Register</Link>
      </p>
    </section>
  )
}
