import { useState } from "react"
import type { FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { ErrorNote, Field, Notice } from "../../ui/ui.tsx"
import { AuthLayout } from "./AuthLayout.tsx"

export function Register() {
  const auth = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState("")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [checkEmail, setCheckEmail] = useState(false)

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (name.trim().length < 2) return setError("Enter your name.")
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) return setError("Enter a valid email address.")
    if (password.length < 8) return setError("Use at least 8 characters for the password.")
    setBusy(true)
    try {
      const result = await auth.register(email, password, name)
      if (result.status === "pending_confirmation") setCheckEmail(true)
      else navigate("/app/citizen", { replace: true })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Registration failed.")
    } finally {
      setBusy(false)
    }
  }

  if (checkEmail) {
    return (
      <AuthLayout title="Check your email" subtitle="One last step.">
        <div className="grid gap-4">
          <Notice tone="good">We sent a confirmation link to {email}. Open it, then sign in.</Notice>
          <Link to="/sign-in" className="btn btn-primary">
            Go to sign in
          </Link>
        </div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Create your account" subtitle="It takes less than a minute. Then you can report waste.">
      <form className="grid gap-4" onSubmit={(event) => void onSubmit(event)} noValidate>
        <Field label="Your name">
          <input className="input" autoComplete="name" value={name} onChange={(event) => setName(event.target.value)} />
        </Field>
        <Field label="Email">
          <input className="input" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} />
        </Field>
        <Field label="Password" hint="At least 8 characters.">
          <input className="input" type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} />
        </Field>
        {error ? <ErrorNote message={error} /> : null}
        <button className="btn btn-primary btn-big" type="submit" disabled={busy}>
          {busy ? "Creating account…" : "Create account"}
        </button>
        <p className="text-center text-sm text-muted">
          Already registered?{" "}
          <Link to="/sign-in" className="font-bold text-ink underline">
            Sign in
          </Link>
        </p>
      </form>
    </AuthLayout>
  )
}
