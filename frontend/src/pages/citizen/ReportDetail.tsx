import { useState } from "react"
import { useParams } from "react-router-dom"
import { post } from "../../lib/api.ts"
import { when } from "../../lib/format.ts"
import type { FeedbackState, Report } from "../../lib/types.ts"
import { sizeLabel, wasteLabel } from "../../lib/waste.ts"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Photo } from "../../ui/Photo.tsx"
import { Badge, Card, ErrorNote, Loading, Notice, Page, reportTone } from "../../ui/ui.tsx"

const STEPS = ["Received", "Accepted", "Cleanup assigned", "Cleaned"]

function stepOf(status: string): number {
  if (status === "resolved") return 3
  if (status === "cleanup_task_created" || status === "linked") return 2
  if (status === "verified") return 1
  return 0
}

export function CitizenReportDetail() {
  const { id } = useParams()
  const report = useApi<Report>(`/complaints/${id}`)
  const feedback = useApi<FeedbackState>(report.data && ["resolved", "cleanup_task_created"].includes(report.data.status) ? `/complaints/${id}/feedback?s=${report.data.status}` : null)
  const [reply, setReply] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [sent, setSent] = useState(false)

  if (report.loading && !report.data) return <Loading />
  if (report.error || !report.data) return <ErrorNote message={report.error ?? "Not found."} onRetry={report.reload} />
  const item = report.data
  const step = stepOf(item.status)
  const closed = item.status === "rejected"

  async function sendReply() {
    if (reply.trim().length < 1) return
    setBusy(true)
    setError(null)
    try {
      await post(`/complaints/${item.id}/clarify`, { message: reply.trim() })
      setSent(true)
      report.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not send.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <Page title={item.reference} subtitle={`Reported ${when(item.submitted_at)}${item.ward_label ? ` · ${item.ward_label}` : ""}`} back={{ to: "/app/citizen/reports", label: "My reports" }}>
      <div className="mx-auto grid w-full max-w-2xl gap-4">
        <Card className="grid gap-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-lg font-extrabold">Status</h2>
            <Badge tone={reportTone(item.status)}>{item.status_title}</Badge>
          </div>
          {closed ? null : (
            <ol className="grid grid-cols-4 gap-2" aria-label="Progress">
              {STEPS.map((label, index) => (
                <li key={label} className="grid gap-1.5">
                  <span className={`h-2 rounded-full ${index <= step ? (step === 3 ? "bg-good" : "bg-brand") : "bg-line"}`} />
                  <span className={`text-xs font-semibold ${index <= step ? "text-ink" : "text-muted"}`}>{label}</span>
                </li>
              ))}
            </ol>
          )}
          <p>{item.citizen_visible_note || item.status_label}</p>
          {closed && item.rejection_reason ? <Notice tone="plain">Reason: {item.rejection_reason}</Notice> : null}
          {wasteLabel(item.waste_stream) || sizeLabel(item.quantity_category) ? (
            <div className="flex flex-wrap gap-1.5">
              {wasteLabel(item.waste_stream) ? <span className="chip">{wasteLabel(item.waste_stream)}</span> : null}
              {sizeLabel(item.quantity_category) ? <span className="chip">{sizeLabel(item.quantity_category)} pile</span> : null}
            </div>
          ) : null}
        </Card>

        {feedback.data && item.status === "resolved" ? (
          <FeedbackCard
            complaintId={item.id}
            state={feedback.data}
            onChanged={(next) => {
              feedback.setData(next)
              report.reload()
            }}
          />
        ) : null}

        {item.status === "needs_clarification" ? (
          <Card className="grid gap-3">
            <h2 className="text-lg font-extrabold">The supervisor asked</h2>
            <Notice tone="warn">{item.clarification_request}</Notice>
            {item.citizen_clarification || sent ? (
              <Notice tone="good">Your reply was sent: “{item.citizen_clarification ?? reply}”. The supervisor will take another look.</Notice>
            ) : (
              <>
                <textarea className="input" rows={3} maxLength={500} value={reply} onChange={(event) => setReply(event.target.value)} placeholder="Type your reply" />
                {error ? <ErrorNote message={error} /> : null}
                <button type="button" className="btn btn-primary w-fit" onClick={() => void sendReply()} disabled={busy || !reply.trim()}>
                  {busy ? "Sending…" : "Send reply"}
                </button>
              </>
            )}
          </Card>
        ) : null}

        <Card className="grid gap-3">
          <h2 className="text-lg font-extrabold">{item.status === "resolved" ? "Before and after" : "Your photo"}</h2>
          {item.status === "resolved" ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="grid gap-1">
                <span className="text-sm font-semibold text-muted">Before</span>
                <Photo path={`/complaints/${item.id}/photograph`} alt="Before cleanup" />
              </div>
              <div className="grid gap-1">
                <span className="text-sm font-semibold text-good">After</span>
                <Photo path={`/complaints/${item.id}/after-photo`} alt="After cleanup" />
              </div>
            </div>
          ) : (
            <Photo path={`/complaints/${item.id}/photograph`} alt="Reported waste" className="max-h-80 w-full rounded-xl object-cover" />
          )}
          {item.description ? <p className="text-muted">“{item.description}”</p> : null}
        </Card>

        <Card className="grid gap-3">
          <h2 className="text-lg font-extrabold">Location</h2>
          <MapView className="h-56" points={[{ id: item.id, lat: item.latitude, lng: item.longitude }]} />
        </Card>
      </div>
    </Page>
  )
}

function FeedbackCard({ complaintId, state, onChanged }: { complaintId: string; state: FeedbackState; onChanged: (state: FeedbackState) => void }) {
  const [mode, setMode] = useState<"ask" | "dirty">("ask")
  const [comment, setComment] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function send(verdict: "clean" | "still_dirty") {
    setBusy(true)
    setError(null)
    try {
      onChanged(await post<FeedbackState>(`/complaints/${complaintId}/feedback`, { verdict, comment: comment.trim() || null }))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not send.")
    } finally {
      setBusy(false)
    }
  }

  if (state.answer === "clean") {
    return (
      <Card className="grid gap-1 border-good/40">
        <p className="font-extrabold text-good">Thanks for confirming 🎉</p>
        <p className="text-sm text-muted">You told us the spot is clean. That helps the crew and the supervisor.</p>
      </Card>
    )
  }
  if (!state.can_answer) return null

  return (
    <Card className="grid gap-3" data-testid="feedback-card">
      <h2 className="text-lg font-extrabold">Is it clean now?</h2>
      <p className="text-sm text-muted">If you pass by the spot, let us know. Your answer goes straight to the supervisor.</p>
      {mode === "ask" ? (
        <div className="grid grid-cols-2 gap-2">
          <button type="button" className="btn btn-good" disabled={busy} onClick={() => void send("clean")}>
            👍 Yes, it's clean
          </button>
          <button type="button" className="btn btn-outline" disabled={busy} onClick={() => setMode("dirty")}>
            Still dirty
          </button>
        </div>
      ) : state.can_reopen ? (
        <div className="grid gap-2">
          <textarea className="input" rows={2} maxLength={500} value={comment} onChange={(event) => setComment(event.target.value)} placeholder="What's still there? (optional)" />
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn btn-primary" disabled={busy} onClick={() => void send("still_dirty")}>
              {busy ? "Sending…" : "Reopen the cleanup"}
            </button>
            <button type="button" className="btn btn-outline" onClick={() => setMode("ask")}>
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <Notice tone="plain">This cleanup can't be reopened from here any more. Please send a new report with a fresh photo.</Notice>
      )}
      {error ? <ErrorNote message={error} /> : null}
    </Card>
  )
}
