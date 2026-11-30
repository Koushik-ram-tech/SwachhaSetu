import { useState } from "react"
import type { FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"
import { useAuth } from "../auth/useAuth.ts"
import { homePath } from "../auth/types.ts"

export function RegisterPage() {
  const auth = useAuth()
  const navigate = useNavigate()
  const [displayName, setDisplayName] = useState("")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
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
    <section className="mx-auto w-full max-w-md rounded-3xl bg-white p-6 shadow-sm">
      <h1 className="font-display text-4xl text-forest">Register</h1>
      <p className="mt-2 text-sm leading-6">
        This creates a citizen account only. Supervisor, worker, driver, and administrator
        access is assigned in the local database, not from this form.
      </p>
      <form className="mt-6 grid gap-4" onSubmit={(event) => void onSubmit(event)} noValidate>
        <label className="grid gap-1 text-sm">
          Name
          <input
            className="rounded-xl border border-forest/20 px-3 py-2"
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
          />
        </label>
        <label className="grid gap-1 text-sm">
          Email
          <input
            className="rounded-xl border border-forest/20 px-3 py-2"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
        <label className="grid gap-1 text-sm">
          Password
          <input
            className="rounded-xl border border-forest/20 px-3 py-2"
            type="password"
            autoComplete="new-password"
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
          {pending ? "Creating the account…" : "Create citizen account"}
        </button>
      </form>
      <p className="mt-4 text-sm">
        Already registered? <Link to="/sign-in">Sign in</Link>
      </p>
    </section>
  )
}
