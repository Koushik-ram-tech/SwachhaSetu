import { useState } from "react"
import type { FormEvent } from "react"
import { useAuth } from "../auth/useAuth.ts"
import { roleLabel } from "../auth/types.ts"

export function ProfilePage() {
  const auth = useAuth()
  const [name, setName] = useState(auth.account?.displayName ?? "")
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage(null)
    setError(null)
    const trimmed = name.trim()
    if (trimmed.length < 1 || trimmed.length > 80) {
      setError("Use 1 to 80 characters.")
      return
    }
    setPending(true)
    try {
      await auth.updateDisplayName(trimmed)
      setMessage("Saved.")
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The name could not be saved.")
    } finally {
      setPending(false)
    }
  }

  return (
    <section className="max-w-xl rounded-3xl bg-white p-6">
      <h1 className="font-display text-4xl text-forest">Profile</h1>
      <p className="mt-2 text-sm text-teal">{auth.account?.email}</p>
      <p className="mt-4 text-sm">
        Role: {auth.account?.roles.map((role) => roleLabel(role)).join(", ")}
      </p>
      <form className="mt-6 grid gap-3" onSubmit={(event) => void onSubmit(event)}>
        <label className="grid gap-1 text-sm">
          Display name
          <input
            className="rounded-xl border border-forest/20 px-3 py-2"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        {error ? (
          <p className="text-sm text-alert" role="alert">
            {error}
          </p>
        ) : null}
        {message ? (
          <p className="text-sm text-forest" role="status">
            {message}
          </p>
        ) : null}
        <button
          className="w-fit rounded-full bg-teal px-4 py-2 text-white disabled:opacity-60"
          disabled={pending}
          type="submit"
        >
          {pending ? "Saving…" : "Save name"}
        </button>
      </form>
    </section>
  )
}
