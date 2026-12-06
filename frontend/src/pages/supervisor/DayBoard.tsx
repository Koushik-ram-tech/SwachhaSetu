import { useState } from "react"
import { Link } from "react-router-dom"
import { post } from "../../lib/api.ts"
import { ATTENDANCE_LABEL } from "../../lib/ops.ts"
import { when } from "../../lib/format.ts"
import { useApi } from "../../lib/useApi.ts"
import { Badge, Card, ErrorNote } from "../../ui/ui.tsx"

type Suggestion = { id: string; name: string; reason: string; helper_id?: string | null; helper_name?: string | null; helper_borrowed?: boolean }
type Day = {
  clock: { demo: boolean; label: string | null }
  duties: {
    run_id: string
    kind: string
    title: string
    ward_name: string | null
    assignee_name: string | null
    helper_name: string | null
    registration: string | null
    time: string | null
    status: string
    attendance: string
    covering: boolean
  }[]
  uncovered: { run_id: string; title: string; kind: string; ward_name: string | null; category: string; reason: string; suggestion: Suggestion | null; no_valid_option: boolean }[]
  cleanup_alerts: { job_id: string; reference: string; reason: string }[]
  unloads_to_verify: { job_id: string; reference: string; note: string | null; facility: string | null; driver: string | null; stream: string | null; created_at: string | null; verification: string }[]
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

  async function cover(runId: string, suggestion: Suggestion) {
    setBusy(runId)
    setError(null)
    try {
      await post(`/duty-runs/${runId}/reassign`, { assignee_id: suggestion.id, helper_id: suggestion.helper_id ?? null })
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
      {d.clock.demo ? <p className="rounded-xl bg-warn-bg px-4 py-2 text-sm font-semibold">{d.clock.label}</p> : null}
      {d.cleanup_alerts.length ? (
        <Card className="grid gap-2" data-testid="cleanup-alerts">
          <h2 className="text-lg font-extrabold text-bad">Cleanups to reassign or reschedule</h2>
          {d.cleanup_alerts.map((alert) => (
            <Link key={alert.job_id} to={`/app/supervisor/jobs/${alert.job_id}`} className="flex flex-wrap justify-between gap-2 rounded-xl border border-line p-3 text-sm card-link">
              <span className="font-bold">{alert.reference}</span>
              <span>{alert.reason}</span>
            </Link>
          ))}
        </Card>
      ) : null}
      {d.unloads_to_verify.length ? (
        <Card className="grid gap-2" data-testid="unloads-to-verify">
          <h2 className="text-lg font-extrabold">Unloading to verify</h2>
          {d.unloads_to_verify.map((item) => (
            <Link key={item.job_id} to={`/app/supervisor/jobs/${item.job_id}`} className="grid gap-0.5 rounded-xl border border-line p-3 text-sm card-link">
              <span className="font-bold">{item.reference}</span>
              <span>
                {item.facility ?? `“${item.note}”`} · {item.driver ?? "driver"} · {item.stream ?? "waste type not recorded"}
                {item.created_at ? ` · ${when(item.created_at)}` : ""}
              </span>
            </Link>
          ))}
        </Card>
      ) : null}
      {d.uncovered.length ? (
        <Card className="grid gap-2">
          <h2 className="text-lg font-extrabold">Uncovered routine work</h2>
          {d.uncovered.map((gap) => (
            <div key={gap.run_id} className="grid gap-2 rounded-xl border border-line p-3" data-testid="uncovered">
              <span className="font-bold">
                {gap.title} <span className="font-normal text-muted">· {KIND[gap.kind] ?? gap.kind}{gap.ward_name ? ` · ${gap.ward_name}` : ""}</span>
              </span>
              <span className="text-sm">{gap.reason}.</span>
              {gap.category === "late" ? (
                <span className="text-sm text-muted">Late, not absent yet. Wait or call them before moving the duty.</span>
              ) : gap.suggestion ? (
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm text-muted">
                    Proposal: <span className="font-bold text-ink">{gap.suggestion.name}</span>
                    {gap.suggestion.helper_name ? ` with helper ${gap.suggestion.helper_name}` : ""}. {gap.suggestion.reason}
                  </span>
                  <button type="button" className="btn btn-primary" disabled={busy === gap.run_id} onClick={() => void cover(gap.run_id, gap.suggestion!)}>
                    {gap.category === "no_helper" ? `Add helper ${gap.suggestion.helper_name}` : `Give to ${gap.suggestion.name}`}
                  </button>
                </div>
              ) : (
                <span className="text-sm text-muted">No valid option right now: nobody checked in passes the checks. The duty stays pending.</span>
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
                    {duty.helper_name ? ` + ${duty.helper_name}` : ""}
                    {duty.registration ? ` · ${duty.registration}` : ""}
                    {duty.time ? ` · ${duty.time}` : ""}
                    {duty.status === "scheduled" && duty.attendance !== "on_duty" ? ` · ${ATTENDANCE_LABEL[duty.attendance] ?? duty.attendance}` : ""}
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
