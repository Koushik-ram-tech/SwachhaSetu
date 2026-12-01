import { useEffect, useState } from "react"
import type { FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import { ComplaintPhoto } from "../components/ComplaintPhoto.tsx"
import { api, ApiError } from "../lib/api.ts"
import type { Complaint } from "../lib/complaints.ts"

export function CitizenComplaintsPage() {
  const [rows, setRows] = useState<Complaint[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api<Complaint[]>("/complaints")
      .then(setRows)
      .catch((caught: unknown) => setError(caught instanceof Error ? caught.message : "Complaints could not be loaded."))
  }, [])

  return (
    <section className="mx-auto grid max-w-lg gap-4">
      <div>
        <p className="app-page-kicker">Citizen</p>
        <h1 className="app-page-title">My complaints</h1>
        <p className="app-page-lead">Only reports you submitted appear here. Status times are not estimated cleanup times.</p>
      </div>
      {error ? (
        <p className="rounded-xl border border-alert/30 bg-red-50 px-3 py-2 text-sm text-alert" role="alert">
          {error}
        </p>
      ) : null}
      {!rows && !error ? <p className="text-sm text-teal">Loading your reports…</p> : null}
      {rows && rows.length === 0 ? (
        <article className="surface p-5">
          <p>No reports are stored for this account.</p>
          <Link className="btn btn-primary mt-3 inline-flex" to="/app/citizen/report">
            Report waste
          </Link>
        </article>
      ) : null}
      {rows?.map((row) => (
        <Link key={row.id} to={`/app/citizen/complaints/${row.id}`} className="surface grid gap-3 p-5">
          <ComplaintPhoto complaintId={row.id} alt="" className="h-28 w-full rounded-2xl object-cover" />
          <p className="text-xs font-semibold uppercase tracking-wide text-amber">{row.reference}</p>
          <h2 className="text-lg text-forest">{row.status_label}</h2>
          <p className="text-sm text-teal">{row.submitted_at ? new Date(row.submitted_at).toLocaleString() : ""}</p>
        </Link>
      ))}
    </section>
  )
}

export function CitizenComplaintDetailPage() {
  const { complaintId } = useParams()
  const [row, setRow] = useState<Complaint | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState("")
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!complaintId) return
    api<Complaint>(`/complaints/${complaintId}`)
      .then(setRow)
      .catch((caught: unknown) => setError(caught instanceof Error ? caught.message : "That report is not available."))
  }, [complaintId])

  async function sendClarification(event: FormEvent) {
    event.preventDefault()
    if (!complaintId || busy) return
    setBusy(true)
    setError(null)
    try {
      const updated = await api<Complaint>(`/complaints/${complaintId}/clarify`, {
        method: "POST",
        body: JSON.stringify({ message }),
      })
      setRow(updated)
      setMessage("")
    } catch (caught: unknown) {
      setError(caught instanceof ApiError ? caught.message : "The clarification could not be saved.")
    } finally {
      setBusy(false)
    }
  }

  if (error && !row) {
    return (
      <section className="mx-auto grid max-w-lg gap-4">
        <h1 className="app-page-title">My complaints</h1>
        <p role="alert">{error}</p>
      </section>
    )
  }
  if (!row) return <p className="text-sm text-teal">Loading this report…</p>

  return (
    <section className="mx-auto grid max-w-lg gap-4">
      <div>
        <p className="app-page-kicker">{row.reference}</p>
        <h1 className="app-page-title">Complaint status</h1>
        <p className="app-page-lead" data-testid="complaint-status">
          {row.status_label}
        </p>
      </div>
      <ComplaintPhoto complaintId={row.id} alt="Your submitted photograph" />
      <article className="surface grid gap-2 p-5 text-sm">
        <p>
          {row.latitude.toFixed(6)}, {row.longitude.toFixed(6)}
        </p>
        <p className="text-teal">{row.location_note}</p>
        {row.description ? <p>{row.description}</p> : null}
        {row.citizen_visible_note ? <p>{row.citizen_visible_note}</p> : null}
        {row.clarification_request ? <p>Requested: {row.clarification_request}</p> : null}
        {row.rejection_reason ? <p>Reason: {row.rejection_reason}</p> : null}
      </article>
      <article className="surface grid gap-2 p-5">
        <h2 className="text-lg text-forest">Status history</h2>
        <ol className="grid gap-2 text-sm">
          {(row.history ?? []).map((item, index) => (
            <li key={`${item.to_status}-${index}`}>
              <p className="font-medium">{item.label}</p>
              {item.citizen_visible_note ? <p className="text-teal">{item.citizen_visible_note}</p> : null}
              <p className="text-xs text-teal">{item.created_at ? new Date(item.created_at).toLocaleString() : ""}</p>
            </li>
          ))}
        </ol>
      </article>
      {row.status === "needs_clarification" ? (
        <form className="surface grid gap-3 p-5" onSubmit={sendClarification}>
          <label className="grid gap-1 text-sm">
            Add information
            <textarea rows={3} value={message} onChange={(event) => setMessage(event.target.value)} required />
          </label>
          {error ? <p role="alert">{error}</p> : null}
          <button className="btn btn-primary" disabled={busy}>
            Send clarification
          </button>
        </form>
      ) : null}
      <Link className="text-sm text-teal" to="/app/citizen/complaints">
        All of my complaints
      </Link>
    </section>
  )
}
