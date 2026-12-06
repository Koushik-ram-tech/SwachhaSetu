import { useState } from "react"
import type { FormEvent } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { homePath } from "../../auth/types.ts"
import { ErrorNote, Field, Notice } from "../../ui/ui.tsx"
import { AuthLayout } from "./AuthLayout.tsx"

// Accounts from supabase/seed.sql. Shown only by the local development server, never in a production build.
const DEMO_PASSWORD = "LocalDev-148"
const DEMO_ACCOUNTS = [
  { label: "Citizen", email: "citizen@swachhasetu.local" },
  { label: "Supervisor", email: "supervisor@swachhasetu.local" },
  { label: "Worker", email: "worker@swachhasetu.local" },
  { label: "Driver", email: "driver@swachhasetu.local" },
  { label: "Administrator", email: "administrator@swachhasetu.local" },
]
// Fictional Ejipura demonstration team (backend/app/ops/demo_setup.py). Not real municipal staff.
const EJIPURA_TEAM = [
  { label: "Supervisor, Ejipura", email: "lakshmi.narasimhaiah@demo.swachhasetu.local" },
  { label: "Supervisor, NGV", email: "ravi.gowda@demo.swachhasetu.local" },
  { label: "Pourakarmika", email: "manjula.venkatesh@demo.swachhasetu.local" },
  { label: "Pourakarmika 2", email: "shivamma.krishnappa@demo.swachhasetu.local" },
  { label: "Auto-tipper driver", email: "suresh.babu@demo.swachhasetu.local" },
  { label: "Standby driver", email: "kiran.kumar@demo.swachhasetu.local" },
  { label: "Citizen", email: "kavitha.rao@demo.swachhasetu.local" },
]

export function SignIn() {
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const state = location.state as { reason?: string; from?: string } | null
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [show, setShow] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (!email.trim() || !password) {
      setError("Enter your email and password.")
      return
    }
    await go(email, password)
  }

  async function go(address: string, secret: string) {
    setBusy(true)
    setError(null)
    try {
      const account = await auth.signIn(address, secret)
      const home = homePath(account.roles)
      const from = state?.from && account.roles.some((role) => state.from?.startsWith(`/app/${role}`)) ? state.from : home
      navigate(from, { replace: true })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Sign-in failed.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout title="Welcome back" subtitle="Sign in to report waste or open your work for today.">
      <form className="grid gap-4" onSubmit={(event) => void onSubmit(event)} noValidate>
        {state?.reason === "session" ? <Notice>Please sign in to continue.</Notice> : null}
        <Field label="Email">
          <input className="input" type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} />
        </Field>
        <div className="label">
          <label htmlFor="sign-in-password">Password</label>
          <div className="flex gap-2">
            <input
              id="sign-in-password"
              className="input"
              type={show ? "text" : "password"}
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <button type="button" className="btn btn-outline" onClick={() => setShow((value) => !value)}>
              {show ? "Hide" : "Show"}
            </button>
          </div>
        </div>
        {error ? <ErrorNote message={error} /> : null}
        <button className="btn btn-primary btn-big" type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="text-center text-sm text-muted">
          New here?{" "}
          <Link to="/register" className="font-bold text-ink underline">
            Create an account
          </Link>
        </p>
        <p className="text-center text-xs text-muted">Staff accounts are created by the administrator.</p>
        {import.meta.env.DEV ? (
          <div className="grid gap-2 rounded-2xl border border-dashed border-line p-3" data-testid="demo-accounts">
            <p className="text-xs font-bold text-muted">Ejipura demonstration team (fictional):</p>
            <div className="flex flex-wrap gap-1.5">
              {EJIPURA_TEAM.map((demo) => (
                <button
                  key={demo.email}
                  type="button"
                  className="chip cursor-pointer hover:bg-sand"
                  disabled={busy}
                  onClick={() => {
                    setEmail(demo.email)
                    setPassword(DEMO_PASSWORD)
                    void go(demo.email, DEMO_PASSWORD)
                  }}
                >
                  {demo.label}
                </button>
              ))}
            </div>
            <p className="text-xs font-bold text-muted">Local test accounts:</p>
            <div className="flex flex-wrap gap-1.5">
              {DEMO_ACCOUNTS.map((demo) => (
                <button
                  key={demo.email}
                  type="button"
                  className="chip cursor-pointer hover:bg-sand"
                  disabled={busy}
                  onClick={() => {
                    setEmail(demo.email)
                    setPassword(DEMO_PASSWORD)
                    void go(demo.email, DEMO_PASSWORD)
                  }}
                >
                  {demo.label}
                </button>
              ))}
            </div>
          </div>
        ) : null}
      </form>
    </AuthLayout>
  )
}
