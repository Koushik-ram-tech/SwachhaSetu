import { useState } from "react"
import { post } from "../../lib/api.ts"
import { when } from "../../lib/format.ts"
import { useApi } from "../../lib/useApi.ts"
import { Badge, Card, ErrorNote } from "../../ui/ui.tsx"

type Day = {
  duties: { run_id: string; kind: string; title: string; ward_name: string | null; assignee_name: string | null; registration: string | null; status: string; covering: boolean }[]
  uncovered: { run_id: string; title: string; kind: string; ward_name: string | null; reason: string; suggestion: { id: string; name: string; reason: string } | null }[]
  crew: { id: string; name: string; designation: string | null; role: string; checked_in_at: string | null; on_duty_now: boolean; ppe_confirmed: boolean; registration: string | null }[]
  vehicles: { id: string; registration: string; status: string; driver_name: string | null; readiness: string; open_issues: number }[]
  unassigned_reports: number
}

const READINESS: Record<string, { label: string; tone: "good" | "warn" | "bad" | "plain" }> = {
  ready: { label: "Ready", tone: "good" },
  no_helper: { label: "No helper", tone: "warn" },
  not_ready: { label: "Not ready", tone: "bad" },
  not_checked_in: { label: "Not checked in", tone: "plain" },
  under_repair: { label: "Under repair", tone: "bad" },
}
const DUTY: Record<string, string> = { scheduled: "To do", in_progress: "Doing now", done: "Done", blocked: "Handed back" }
const KIND: Record<string, string> = { sweeping: "Sweeping", collection: "Collection", transfer: "Transfer" }

/** Routine work for the supervisor's wards: who is here, what is uncovered, which vehicles can go. */
export function DayBoard() {
  const day = useApi<Day>("/supervisor/day")
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const d = day.data

  async function cover(runId: string, personId: string) {
    setBusy(runId)
    setError(null)
    try {
      await post(`/duty-runs/${runId}/reassign`, { assignee_id: personId })
      day.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not reassign.")
    } finally {
      setBusy(null)
    }
  }

  if (!d) return day.error ? <ErrorNote message={day.error} onRetry={day.reload} /> : null
  const done = d.duties.filter((duty) => duty.status === "done").length
  const here = d.crew.filter((person) => person.on_duty_now)

  return (
    <div className="grid gap-4" data-testid="day-board">
      {d.uncovered.length ? (
        <Card className="grid gap-2">
          <h2 className="text-lg font-extrabold">Uncovered routine work</h2>
          {d.uncovered.map((gap) => (
            <div key={gap.run_id} className="grid gap-2 rounded-xl border border-line p-3" data-testid="uncovered">
              <span className="font-bold">
                {gap.title} <span className="font-normal text-muted">· {KIND[gap.kind] ?? gap.kind}{gap.ward_name ? ` · ${gap.ward_name}` : ""}</span>
              </span>
              <span className="text-sm">{gap.reason}.</span>
              {gap.suggestion ? (
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm text-muted">
                    Suggested: <span className="font-bold text-ink">{gap.suggestion.name}</span>. {gap.suggestion.reason}
                  </span>
                  <button type="button" className="btn btn-primary" disabled={busy === gap.run_id} onClick={() => void cover(gap.run_id, gap.suggestion!.id)}>
                    Give to {gap.suggestion.name}
                  </button>
                </div>
              ) : (
                <span className="text-sm text-muted">No one suitable has checked in yet.</span>
              )}
            </div>
          ))}
          {error ? <ErrorNote message={error} /> : null}
        </Card>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="grid content-start gap-2">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-extrabold">Routine duties</h2>
            <span className="text-sm text-muted">{d.duties.length ? `${done} of ${d.duties.length} done` : ""}</span>
          </div>
          {d.duties.length === 0 ? <p className="text-sm text-muted">No routine duties are set for your wards today. The administrator adds them under Areas.</p> : null}
          <ul className="grid gap-1.5 text-sm">
            {d.duties.map((duty) => (
              <li key={duty.run_id} className="flex items-center justify-between gap-2">
                <span>
                  <span className="font-bold">{duty.title}</span>
                  <span className="text-muted">
                    {" "}· {duty.assignee_name ?? "No one"}
                    {duty.covering ? " (covering)" : ""}
                    {duty.registration ? ` · ${duty.registration}` : ""}
                  </span>
                </span>
                <Badge tone={duty.status === "done" ? "good" : duty.status === "blocked" ? "bad" : duty.status === "in_progress" ? "info" : "plain"}>{DUTY[duty.status] ?? duty.status}</Badge>
              </li>
            ))}
          </ul>
        </Card>
        <Card className="grid content-start gap-2">
          <h2 className="text-lg font-extrabold">Checked in today</h2>
          {here.length === 0 ? <p className="text-sm text-muted">No one has checked in yet.</p> : null}
          <ul className="grid gap-1.5 text-sm">
            {here.map((person) => (
              <li key={person.id} className="flex items-center justify-between gap-2">
                <span>
                  <span className="font-bold">{person.name}</span>
                  <span className="text-muted">
                    {" "}· {person.designation ? person.designation.replace(/_/g, " ") : person.role}
                    {person.checked_in_at ? ` · ${when(person.checked_in_at)}` : ""}
                  </span>
                </span>
                {person.ppe_confirmed ? null : <Badge tone="warn">Safety gear not confirmed</Badge>}
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="grid gap-2">
        <h2 className="text-lg font-extrabold">Vehicle readiness</h2>
        {d.vehicles.length === 0 ? <p className="text-sm text-muted">No vehicles are set up for your wards.</p> : null}
        <ul className="grid gap-1.5 text-sm sm:grid-cols-2">
          {d.vehicles.map((vehicle) => (
            <li key={vehicle.id} className="flex items-center justify-between gap-2">
              <span>
                <span className="font-bold">{vehicle.registration}</span>
                <span className="text-muted">
                  {" "}· {vehicle.driver_name ?? "No driver"}
                  {vehicle.open_issues ? ` · ${vehicle.open_issues} problem${vehicle.open_issues > 1 ? "s" : ""}` : ""}
                </span>
              </span>
              <Badge tone={READINESS[vehicle.readiness]?.tone ?? "plain"}>{READINESS[vehicle.readiness]?.label ?? vehicle.readiness}</Badge>
            </li>
          ))}
        </ul>
      </Card>
      {d.unassigned_reports ? (
        <p className="text-sm text-muted">
          {d.unassigned_reports} report{d.unassigned_reports > 1 ? "s" : ""} could not be placed in a single ward and are in the review queue under Reports.
        </p>
      ) : null}
    </div>
  )
}
