import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { post } from "../../lib/api.ts"
import { day, todayIso, when } from "../../lib/format.ts"
import { directionsUrl } from "../../lib/maps.ts"
import type { Job, Report, SimilarReport, Suggestion } from "../../lib/types.ts"
import { sizeLabel, waitingFor, wasteLabel } from "../../lib/waste.ts"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Photo } from "../../ui/Photo.tsx"
import { Badge, Card, ErrorNote, Field, jobTone, Loading, Modal, Notice, Page, reportTone } from "../../ui/ui.tsx"
import { AssignFields, assignmentError, type Assignment } from "./AssignFields.tsx"
import { PhotoCheck } from "./PhotoCheck.tsx"

const OPEN = ["submitted", "under_review", "needs_clarification", "verified"]

export function SupervisorReportDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const report = useApi<Report>(`/complaints/${id}`)
  const item = report.data
  const open = item ? OPEN.includes(item.status) : false
  const similar = useApi<SimilarReport[]>(item && open ? `/complaints/${id}/similar` : null)
  const job = useApi<Job | null>(item?.cleanup_task_id ? `/complaints/${id}/job` : null)
  const [dialog, setDialog] = useState<"accept" | "ask" | "close" | null>(null)
  const [mergeError, setMergeError] = useState<string | null>(null)

  if (report.loading && !item) return <Loading />
  if (report.error || !item) return <ErrorNote message={report.error ?? "Not found."} onRetry={report.reload} />

  async function merge(intoId: string) {
    setMergeError(null)
    try {
      await post(`/complaints/${item!.id}/merge`, { into_id: intoId })
      report.reload()
    } catch (caught) {
      setMergeError(caught instanceof Error ? caught.message : "Could not merge.")
    }
  }

  return (
    <Page
      title={item.reference}
      subtitle={`Reported ${when(item.submitted_at)} · ${
        item.location_match === "matched" ? `${item.ward_label}, ${item.corporation_label ?? ""}` : "Not placed in a ward (review queue)"
      }`}
      back={{ to: "/app/supervisor/reports", label: "Reports" }}
      actions={<Badge tone={reportTone(item.status)}>{item.status_title}</Badge>}
    >
      <div className="grid gap-4 lg:grid-cols-[1.15fr_0.85fr]">
        <div className="grid content-start gap-4">
          <Card className="grid gap-3">
            <Photo path={`/complaints/${item.id}/photograph`} alt="Reported waste" className="max-h-[26rem] w-full rounded-xl object-cover" />
            <ReportChips report={item} />
            <p className={item.description ? "" : "text-muted"}>{item.description || "The citizen did not add a description."}</p>
            <PhotoCheck complaintId={item.id} />
          </Card>
          <Card className="grid gap-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-lg font-extrabold">Location</h2>
              <a className="btn btn-outline" href={directionsUrl(item)} target="_blank" rel="noreferrer">
                Open in Google Maps
              </a>
            </div>
            <MapView className="h-64" points={[{ id: item.id, lat: item.latitude, lng: item.longitude }]} />
          </Card>
        </div>

        <div className="grid content-start gap-4">
          {open ? (
            <Card className="grid gap-3">
              <h2 className="text-lg font-extrabold">What should happen?</h2>
              {item.status === "needs_clarification" ? (
                item.citizen_clarification ? (
                  <Notice tone="good">
                    You asked: “{item.clarification_request}”
                    <br />
                    Citizen replied: <strong>“{item.citizen_clarification}”</strong>
                  </Notice>
                ) : (
                  <Notice tone="warn">Waiting for the citizen to answer: “{item.clarification_request}”</Notice>
                )
              ) : null}
              <button type="button" className="btn btn-primary btn-big" onClick={() => setDialog("accept")}>
                Accept and assign cleanup
              </button>
              <div className="grid grid-cols-2 gap-2">
                <button type="button" className="btn btn-outline" onClick={() => setDialog("ask")}>
                  Ask for details
                </button>
                <button type="button" className="btn btn-danger" onClick={() => setDialog("close")}>
                  Close report
                </button>
              </div>
            </Card>
          ) : null}

          {item.status === "linked" && item.duplicate_of ? (
            <Card>
              <p>
                This is a repeat of{" "}
                <Link className="font-bold underline" to={`/app/supervisor/reports/${item.duplicate_of}`}>
                  another report
                </Link>
                . It will be closed together with that one.
              </p>
            </Card>
          ) : null}

          {item.status === "rejected" ? (
            <Card>
              <p className="font-bold">Closed</p>
              <p className="text-muted">{item.rejection_reason}</p>
            </Card>
          ) : null}

          {job.data ? (
            <Card className="grid gap-3">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-lg font-extrabold">Cleanup</h2>
                <Badge tone={jobTone(job.data.status)}>{job.data.status_label}</Badge>
              </div>
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
                <dt className="text-muted">Worker</dt>
                <dd className="font-semibold">{job.data.worker?.name ?? "—"}</dd>
                {job.data.vehicle ? (
                  <>
                    <dt className="text-muted">Vehicle</dt>
                    <dd className="font-semibold">
                      {job.data.vehicle.registration} · {job.data.driver?.name}
                    </dd>
                  </>
                ) : null}
                <dt className="text-muted">Date</dt>
                <dd className="font-semibold">{day(job.data.scheduled_for)}</dd>
              </dl>
              <Link to={`/app/supervisor/jobs/${job.data.id}`} className="btn btn-outline">
                Open cleanup
              </Link>
            </Card>
          ) : null}

          {open && similar.data && similar.data.length > 0 ? (
            <Card className="grid gap-3">
              <div>
                <h2 className="text-lg font-extrabold">Reported before?</h2>
                <p className="text-sm text-muted">These reports are very close by. If it's the same waste, merge this one into it.</p>
              </div>
              {mergeError ? <ErrorNote message={mergeError} /> : null}
              {similar.data.map((other) => (
                <div key={other.id} className="flex items-center justify-between gap-3 rounded-xl border border-line p-3">
                  <div className="grid min-w-0 gap-0.5">
                    <Link to={`/app/supervisor/reports/${other.id}`} className="font-bold underline">
                      {other.reference}
                    </Link>
                    <span className="text-xs text-muted">
                      {other.distance_m} m away · {other.status_title} · {when(other.submitted_at)}
                    </span>
                  </div>
                  <button type="button" className="btn btn-outline shrink-0" onClick={() => void merge(other.id)}>
                    Same spot
                  </button>
                </div>
              ))}
            </Card>
          ) : null}

          {item.history && item.history.length > 0 ? (
            <Card className="grid gap-2">
              <h2 className="text-lg font-extrabold">History</h2>
              <ol className="grid gap-2 text-sm">
                {item.history.map((entry, index) => (
                  <li key={index} className="flex justify-between gap-3">
                    <span>{entry.label}{entry.citizen_visible_note ? `: “${entry.citizen_visible_note}”` : ""}</span>
                    <span className="shrink-0 text-muted">{when(entry.created_at)}</span>
                  </li>
                ))}
              </ol>
            </Card>
          ) : null}
        </div>
      </div>

      {dialog === "accept" ? (
        <AcceptDialog
          report={item}
          onClose={() => setDialog(null)}
          onDone={(created) => {
            setDialog(null)
            navigate(`/app/supervisor/jobs/${created.id}`)
          }}
        />
      ) : null}
      {dialog === "ask" ? (
        <TextDialog
          title="Ask the citizen for details"
          label="Your question"
          placeholder="For example: Is the waste on the footpath or inside the plot?"
          submit="Send question"
          path={`/complaints/${item.id}/request-clarification`}
          field="message"
          onClose={() => setDialog(null)}
          onDone={() => {
            setDialog(null)
            report.reload()
          }}
        />
      ) : null}
      {dialog === "close" ? (
        <TextDialog
          title="Close this report"
          label="Reason (the citizen will see this)"
          placeholder="For example: The spot is on private property."
          submit="Close report"
          danger
          path={`/complaints/${item.id}/reject`}
          field="reason"
          onClose={() => setDialog(null)}
          onDone={() => {
            setDialog(null)
            report.reload()
          }}
        />
      ) : null}
    </Page>
  )
}

function fromSuggestion(suggestion: Suggestion): Assignment {
  return {
    workerId: suggestion.worker?.id ?? "",
    needsVehicle: suggestion.needs_vehicle && Boolean(suggestion.vehicle),
    driverId: suggestion.vehicle?.driver_id ?? "",
    vehicleId: suggestion.vehicle?.vehicle_id ?? "",
    helperId: suggestion.vehicle?.helper_borrowed ? (suggestion.vehicle.helper_id ?? "") : "",
    windowStart: suggestion.window_start ?? "",
  }
}

function SuggestionCard({ suggestion, onUse, used }: { suggestion: Suggestion; onUse: () => void; used: boolean }) {
  return (
    <div className="grid gap-2 rounded-2xl border border-gold/50 bg-soft p-3.5" data-testid="suggestion">
      <div className="flex items-center justify-between gap-2">
        <p className="flex items-center gap-2 font-extrabold">
          <span className="live-dot" aria-hidden="true" /> Suggested crew
        </p>
        {used ? (
          <span className="text-xs font-bold text-good">Filled in below</span>
        ) : (
          <button type="button" className="btn btn-outline !min-h-0 !px-3 !py-1 text-sm" onClick={onUse}>
            Use this
          </button>
        )}
      </div>
      <ul className="grid gap-1.5 text-sm">
        <li>
          <b>Worker:</b> {suggestion.worker ? `${suggestion.worker.name}. ${suggestion.worker.reason}` : "Nobody is on duty."}
        </li>
        <li>
          <b>Vehicle:</b>{" "}
          {suggestion.needs_vehicle
            ? suggestion.vehicle
              ? `${suggestion.vehicle.registration} with ${suggestion.vehicle.driver_name}. ${suggestion.vehicle.reason}`
              : "Needed, but no vehicle passes the checks. Keep the report pending."
            : "Not needed."}{" "}
          <span className="text-muted">{suggestion.vehicle_reason}</span>
        </li>
        {suggestion.vehicle?.helper_name ? (
          <li>
            <b>Helper:</b> {suggestion.vehicle.helper_name}
            {suggestion.vehicle.helper_borrowed ? " (from another crew; confirm with them)" : ""}
          </li>
        ) : null}
        {suggestion.window ? (
          <li>
            <b>Shared window:</b> {suggestion.window} today. <span className="text-muted">{suggestion.window_note}</span>
          </li>
        ) : null}
      </ul>
      {suggestion.notes.map((note) => (
        <Notice key={note} tone="warn">
          {note}
        </Notice>
      ))}
    </div>
  )
}

function AcceptDialog({ report, onClose, onDone }: { report: Report; onClose: () => void; onDone: (job: Job) => void }) {
  const [assignment, setAssignment] = useState<Assignment>({ workerId: "", needsVehicle: false, driverId: "", vehicleId: "", helperId: "", windowStart: "" })
  const suggestion = useApi<Suggestion>(`/complaints/${report.id}/suggestion`)
  const [applied, setApplied] = useState(false)
  const [touched, setTouched] = useState(false)
  // Fill in the suggestion once, unless the supervisor has already started choosing.
  if (suggestion.data && !applied) {
    setApplied(true)
    if (!touched) setAssignment(fromSuggestion(suggestion.data))
  }
  const used = Boolean(suggestion.data) && JSON.stringify(assignment) === JSON.stringify(fromSuggestion(suggestion.data!))
  const [date, setDate] = useState(todayIso())
  const [instructions, setInstructions] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit() {
    const problem = assignmentError(assignment)
    if (problem) return setError(problem)
    setBusy(true)
    setError(null)
    try {
      const job = await post<Job>(`/complaints/${report.id}/accept`, {
        worker_id: assignment.workerId,
        driver_id: assignment.needsVehicle ? assignment.driverId : null,
        vehicle_id: assignment.needsVehicle ? assignment.vehicleId : null,
        helper_id: assignment.needsVehicle && assignment.helperId ? assignment.helperId : null,
        window_start: assignment.needsVehicle && assignment.windowStart && date === todayIso() ? assignment.windowStart : null,
        scheduled_for: date,
        instructions: instructions.trim() || null,
      })
      onDone(job)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not assign.")
      setBusy(false)
    }
  }

  return (
    <Modal title="Accept and assign" onClose={onClose}>
      <div className="grid gap-4">
        {suggestion.data ? (
          <SuggestionCard suggestion={suggestion.data} used={used} onUse={() => setAssignment(fromSuggestion(suggestion.data!))} />
        ) : null}
        <AssignFields
          value={assignment}
          onChange={(next) => {
            setTouched(true)
            setAssignment(next)
          }}
        />
        <Field label="When">
          <input className="input" type="date" min={todayIso()} value={date} onChange={(event) => setDate(event.target.value)} />
        </Field>
        <Field label="Instructions for the worker" hint="Optional.">
          <textarea className="input" rows={2} maxLength={500} value={instructions} onChange={(event) => setInstructions(event.target.value)} placeholder="For example: bring gloves and two bags" />
        </Field>
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className="btn btn-primary btn-big" onClick={() => void submit()} disabled={busy}>
          {busy ? "Assigning…" : "Assign cleanup"}
        </button>
      </div>
    </Modal>
  )
}

function TextDialog({
  title,
  label,
  placeholder,
  submit,
  path,
  field,
  danger,
  onClose,
  onDone,
}: {
  title: string
  label: string
  placeholder: string
  submit: string
  path: string
  field: string
  danger?: boolean
  onClose: () => void
  onDone: () => void
}) {
  const [text, setText] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function send() {
    if (text.trim().length < 3) return setError("Please write a little more.")
    setBusy(true)
    setError(null)
    try {
      await post(path, { [field]: text.trim() })
      onDone()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "That didn't work.")
      setBusy(false)
    }
  }

  return (
    <Modal title={title} onClose={onClose}>
      <div className="grid gap-4">
        <Field label={label}>
          <textarea className="input" rows={3} maxLength={500} value={text} onChange={(event) => setText(event.target.value)} placeholder={placeholder} />
        </Field>
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className={`btn btn-big ${danger ? "btn-danger" : "btn-primary"}`} onClick={() => void send()} disabled={busy}>
          {busy ? "Sending…" : submit}
        </button>
      </div>
    </Modal>
  )
}

export function ReportChips({ report, compact }: { report: Report; compact?: boolean }) {
  const waiting = ["submitted", "under_review", "needs_clarification", "verified"].includes(report.status) ? waitingFor(report.submitted_at) : null
  const type = wasteLabel(report.waste_stream)
  const size = sizeLabel(report.quantity_category)
  if (!waiting && !type && !size) return null
  return (
    <div className={`flex flex-wrap gap-1.5 ${compact ? "" : "pt-1"}`}>
      {type ? <span className={`chip ${report.waste_stream === "special_care" ? "tone-bad" : report.waste_stream === "construction_demolition" ? "tone-warn" : ""}`}>{type}</span> : null}
      {size ? <span className={`chip ${report.quantity_category === "large" ? "tone-warn" : ""}`}>{size}</span> : null}
      {waiting ? <span className="chip">⏱ Waiting {waiting}</span> : null}
    </div>
  )
}
