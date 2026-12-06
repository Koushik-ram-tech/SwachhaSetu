import { useState } from "react"
import { post } from "../../lib/api.ts"
import { when } from "../../lib/format.ts"
import { useApi } from "../../lib/useApi.ts"
import { Badge, Card, Empty, ErrorNote, Field, Loading, Notice, Page } from "../../ui/ui.tsx"

type MyVehicle = {
  id: string
  registration: string
  type_label: string
  status: string
  notes: string | null
  issues: { id: string; description: string; status: string; created_at: string }[]
}

export function DriverVehicle() {
  const vehicle = useApi<MyVehicle | null>("/driver/vehicle")
  const [text, setText] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [sent, setSent] = useState<string | null>(null)

  async function report() {
    if (text.trim().length < 3) return setError("Describe the problem.")
    setBusy(true)
    setError(null)
    try {
      const result = await post<{ jobs_needing_reassignment: number }>("/driver/vehicle/issue", { description: text.trim() })
      setSent(
        result.jobs_needing_reassignment
          ? `Reported. Your supervisor will move your ${result.jobs_needing_reassignment} pending pickup${result.jobs_needing_reassignment > 1 ? "s" : ""} to another vehicle.`
          : "Reported. Your supervisor has been told.",
      )
      setText("")
      vehicle.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not report.")
    } finally {
      setBusy(false)
    }
  }

  if (vehicle.loading && vehicle.data === null) return <Loading />
  if (vehicle.error) return <ErrorNote message={vehicle.error} onRetry={vehicle.reload} />
  const v = vehicle.data
  if (!v) return <Page title="My vehicle"><Empty title="No vehicle assigned">Ask your supervisor or administrator to assign one to you.</Empty></Page>

  return (
    <Page title="My vehicle">
      <div className="mx-auto grid w-full max-w-2xl gap-4">
        <Card className="flex items-center justify-between gap-3">
          <div className="grid gap-0.5">
            <span className="text-2xl font-extrabold">{v.registration}</span>
            <span className="text-muted">{v.type_label}</span>
          </div>
          <Badge tone={v.status === "available" ? "good" : "bad"}>{v.status === "available" ? "Working" : "Under repair"}</Badge>
        </Card>

        <Card className="grid gap-3">
          <h2 className="text-lg font-extrabold">Report a problem</h2>
          <div className="flex flex-wrap gap-2">
            {["Flat tyre", "Engine won't start", "Brake problem", "Fuel needed", "Accident"].map((reason) => (
              <button key={reason} type="button" className="tab" aria-selected={text === reason} onClick={() => setText(reason)}>
                {reason}
              </button>
            ))}
          </div>
          <Field label="What happened?">
            <textarea className="input" rows={2} maxLength={500} value={text} onChange={(event) => setText(event.target.value)} />
          </Field>
          {error ? <ErrorNote message={error} /> : null}
          {sent ? <Notice tone="good">{sent}</Notice> : null}
          <button type="button" className="btn btn-danger btn-big" onClick={() => void report()} disabled={busy}>
            {busy ? "Sending…" : "Report problem"}
          </button>
        </Card>

        {v.issues.length > 0 ? (
          <Card className="grid gap-2">
            <h2 className="text-lg font-extrabold">Recent problems</h2>
            {v.issues.map((issue) => (
              <div key={issue.id} className="flex items-center justify-between gap-3 border-t border-line pt-2 text-sm">
                <span>{issue.description}</span>
                <span className="shrink-0 text-muted">
                  {issue.status === "open" ? "Open" : "Fixed"} · {when(issue.created_at)}
                </span>
              </div>
            ))}
          </Card>
        ) : null}
      </div>
    </Page>
  )
}
