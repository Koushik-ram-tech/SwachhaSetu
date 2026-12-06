import { useState } from "react"
import { useAuth } from "../auth/useAuth.ts"
import { roleLabel } from "../auth/types.ts"
import { supabase } from "../lib/supabase.ts"
import { Card, ErrorNote, Field, Notice, Page } from "../ui/ui.tsx"

export function Profile() {
  const auth = useAuth()
  const [name, setName] = useState(auth.account?.displayName ?? "")
  const [password, setPassword] = useState("")
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function saveName() {
    if (name.trim().length < 2) return setError("Enter your name.")
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      await auth.updateDisplayName(name)
      setMessage("Name saved.")
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save.")
    } finally {
      setBusy(false)
    }
  }

  async function savePassword() {
    if (password.length < 8) return setError("Use at least 8 characters.")
    setBusy(true)
    setError(null)
    setMessage(null)
    const result = await supabase.auth.updateUser({ password })
    setBusy(false)
    if (result.error) setError("Could not change the password. Try a different one.")
    else {
      setPassword("")
      setMessage("Password changed.")
    }
  }

  return (
    <Page title="My profile">
      <div className="mx-auto grid w-full max-w-lg gap-4">
        <Card className="grid gap-1">
          <p className="text-sm text-muted">Signed in as</p>
          <p className="font-bold">{auth.account?.email}</p>
          <p className="text-sm font-semibold text-gold">{auth.account?.roles.map(roleLabel).join(", ")}</p>
        </Card>
        {message ? <Notice tone="good">{message}</Notice> : null}
        {error ? <ErrorNote message={error} /> : null}
        <Card className="grid gap-3">
          <Field label="Your name">
            <input className="input" value={name} onChange={(event) => setName(event.target.value)} />
          </Field>
          <button type="button" className="btn btn-primary w-fit" onClick={() => void saveName()} disabled={busy}>
            Save name
          </button>
        </Card>
        <Card className="grid gap-3">
          <Field label="New password" hint="At least 8 characters.">
            <input className="input" type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} />
          </Field>
          <button type="button" className="btn btn-outline w-fit" onClick={() => void savePassword()} disabled={busy}>
            Change password
          </button>
        </Card>
        <button type="button" className="btn btn-danger" onClick={() => void auth.signOut()}>
          Sign out
        </button>
      </div>
    </Page>
  )
}
