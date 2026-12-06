import { useState } from "react"
import { Link, useParams } from "react-router-dom"
import { patch, post } from "../../lib/api.ts"
import { day, when } from "../../lib/format.ts"
import { directionsUrl } from "../../lib/maps.ts"
import { streamLabel } from "../../lib/ops.ts"
import type { Job } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Photo } from "../../ui/Photo.tsx"
import { Badge, Card, ErrorNote, Field, jobTone, Loading, Modal, Notice, Page } from "../../ui/ui.tsx"
import { AssignFields, assignmentError, type Assignment } from "./AssignFields.tsx"

export function SupervisorJobDetail() {
  const { id } = useParams()
  const job = useApi<Job>(`/jobs/${id}`)
  const [dialog, setDialog] = useState<"reassign" | "sendback" | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (job.loading && !job.data) return <Loading />
  if (job.error || !job.data) return <ErrorNote message={job.error ?? "Not found."} onRetry={job.reload} />
  const item = job.data
  const closed = item.status === "completed" || item.status === "cancelled"

  async function verify(accept: boolean) {
    setBusy(true)
    setError(null)
    try {
      await post(`/jobs/${item.id}/unload/verify`, { accept })
      job.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save.")
    } finally {
      setBusy(false)
    }
  }

  async function approve() {
    setBusy(true)
    setError(null)
    try {
      job.setData(await post<Job>(`/jobs/${item.id}/approve`))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not approve.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <Page
      title={`Cleanup ${item.reference}`}
      subtitle={`Scheduled for ${day(item.scheduled_for)}`}
      back={{ to: "/app/supervisor/jobs", label: "Cleanups" }}
      actions={<Badge tone={jobTone(item.status)}>{item.status_label}</Badge>}
    >
      <div className="grid gap-4 lg:grid-cols-[1.15fr_0.85fr]">
        <div className="grid content-start gap-4">
          {item.status === "awaiting_review" ? (
            <Card className="grid gap-3 border-info">
              <h2 className="text-lg font-extrabold">Check the work</h2>
              <p className="text-muted">Compare the photos. Approve if the spot is clean. The citizen will be told it's done.</p>
              {item.worker_note ? <Notice tone="plain">Worker's note: “{item.worker_note}”</Notice> : null}
              {item.pickup_status === "pending" ? (
                <Notice tone="warn">The driver has not collected the waste yet. You can approve once the pickup is marked collected.</Notice>
              ) : null}
              {item.vehicle && item.pickup_status === "collected" && !item.unloaded ? (
                <Notice tone="warn">The driver still has to record where this waste was unloaded.</Notice>
              ) : null}
              {item.unloading?.verification === "pending" ? (
                <Notice tone="warn">The unloading place was written by hand. Verify it below before approving.</Notice>
              ) : null}
              {error ? <ErrorNote message={error} /> : null}
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  className="btn btn-good btn-big"
                  onClick={() => void approve()}
                  disabled={busy || !item.has_after_photo || item.pickup_status === "pending" || Boolean(item.vehicle && (!item.unloaded || item.unloading?.verification !== "verified"))}
                >
                  {busy ? "Approving…" : "Approve"}
                </button>
                <button type="button" className="btn btn-outline btn-big" onClick={() => setDialog("sendback")}>
                  Send back
                </button>
              </div>
            </Card>
          ) : null}
          {item.status === "needs_reassignment" ? (
            <Card className="grid gap-3">
              <h2 className="text-lg font-extrabold text-bad">
                {!item.worker_note && item.review_note?.startsWith("The citizen") ? "Reopened: the citizen says it's still dirty" : "This cleanup needs someone new"}
              </h2>
              <p>{item.worker_note ? `Worker said: “${item.worker_note}”` : item.review_note}</p>
              <button type="button" className="btn btn-primary btn-big" onClick={() => setDialog("reassign")}>
                Reassign
              </button>
            </Card>
          ) : null}
          {item.status === "completed" ? (
            <Notice tone="good">Approved {when(item.completed_at)}. The citizen has been told the spot is clean.</Notice>
          ) : null}

          <Card className="grid gap-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="grid gap-1">
                <span className="text-sm font-semibold text-muted">Before</span>
                <Photo path={`/jobs/${item.id}/before-photo`} alt="Before cleanup" />
              </div>
              <div className="grid gap-1">
                <span className="text-sm font-semibold text-muted">After</span>
                {item.has_after_photo ? (
                  <Photo path={`/jobs/${item.id}/after-photo`} alt="After cleanup" />
                ) : (
                  <div className="grid h-56 place-items-center rounded-xl bg-paper text-sm text-muted">Not uploaded yet</div>
                )}
              </div>
            </div>
            {item.description ? <p className="text-muted">Citizen said: “{item.description}”</p> : null}
          </Card>
        </div>

        <div className="grid content-start gap-4">
          <Card className="grid gap-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-lg font-extrabold">Who's on it</h2>
              {!closed && item.status !== "needs_reassignment" ? (
                <button type="button" className="btn btn-outline" onClick={() => setDialog("reassign")}>
                  Change
                </button>
              ) : null}
            </div>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
              <dt className="text-muted">Worker</dt>
              <dd className="font-semibold">
                {item.worker?.name ?? "—"} {item.worker?.phone ? <a className="ml-1 underline" href={`tel:${item.worker.phone}`}>{item.worker.phone}</a> : null}
              </dd>
              <dt className="text-muted">Vehicle</dt>
              <dd className="font-semibold">{item.vehicle ? `${item.vehicle.registration} · ${item.vehicle.type_label}` : "Not needed"}</dd>
              {item.driver ? (
                <>
                  <dt className="text-muted">Driver</dt>
                  <dd className="font-semibold">{item.driver.name}</dd>
                  <dt className="text-muted">Helper</dt>
                  <dd className="font-semibold">{item.helper?.name ?? "None"}</dd>
                  <dt className="text-muted">Window</dt>
                  <dd className="font-semibold">
                    {item.window ? `${item.window}, ${day(item.scheduled_for)}` : "—"}
                    {item.status === "assigned" || item.status === "in_progress"
                      ? ` · worker ${item.worker_ready ? "ready" : "not confirmed"}, driver ${item.driver_ready ? "ready" : "not confirmed"}`
                      : ""}
                  </dd>
                  <dt className="text-muted">Pickup</dt>
                  <dd className="font-semibold">{item.pickup_status === "collected" ? `Collected ${when(item.collected_at)}` : "Not yet"}</dd>
                  <dt className="text-muted">Unloading</dt>
                  <dd className="grid gap-1" data-testid="unloading">
                    {item.unloading ? (
                      <>
                        <span className="font-semibold">
                          {item.unloading.facility ?? `Hand-written: “${item.unloading.note}”`} · {when(item.unloading.at)}
                        </span>
                        <span className="text-muted">
                          {item.unloading.driver ?? "Driver"} · {item.unloading.stream ? streamLabel(item.unloading.stream) : streamLabel(item.waste_stream)} waste
                          {item.unloading.facility && item.unloading.note ? ` · “${item.unloading.note}”` : ""}
                        </span>
                        <Badge tone={item.unloading.verification === "verified" ? "good" : item.unloading.verification === "pending" ? "warn" : "bad"}>
                          {item.unloading.verification === "verified" ? "Verified" : item.unloading.verification === "pending" ? "Needs your check" : "Rejected"}
                        </Badge>
                        {item.unloading.verification === "pending" ? (
                          <span className="flex gap-2">
                            <button type="button" className="btn btn-good !py-1" disabled={busy} onClick={() => void verify(true)}>
                              Verify place
                            </button>
                            <button type="button" className="btn btn-outline !py-1" disabled={busy} onClick={() => void verify(false)}>
                              Reject
                            </button>
                          </span>
                        ) : null}
                      </>
                    ) : (
                      "Not recorded yet"
                    )}
                  </dd>
                </>
              ) : null}
              {item.instructions ? (
                <>
                  <dt className="text-muted">Instructions</dt>
                  <dd>{item.instructions}</dd>
                </>
              ) : null}
            </dl>
            {item.review_note && item.status === "in_progress" ? <Notice tone="warn">Sent back: “{item.review_note}”</Notice> : null}
          </Card>
          <Card className="grid gap-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-lg font-extrabold">Location</h2>
              <a className="btn btn-outline" href={directionsUrl(item)} target="_blank" rel="noreferrer">
                Google Maps
              </a>
            </div>
            <MapView className="h-56" points={[{ id: item.id, lat: item.latitude, lng: item.longitude }]} />
            <Link to={`/app/supervisor/reports/${item.complaint_id}`} className="text-sm font-bold underline">
              View the original report
            </Link>
          </Card>
        </div>
      </div>

      {dialog === "reassign" ? (
        <ReassignDialog
          job={item}
          onClose={() => setDialog(null)}
          onDone={(updated) => {
            job.setData(updated)
            setDialog(null)
          }}
        />
      ) : null}
      {dialog === "sendback" ? (
        <SendBackDialog
          job={item}
          onClose={() => setDialog(null)}
          onDone={(updated) => {
            job.setData(updated)
            setDialog(null)
          }}
        />
      ) : null}
    </Page>
  )
}

function ReassignDialog({ job, onClose, onDone }: { job: Job; onClose: () => void; onDone: (job: Job) => void }) {
  const vehicleOk = job.vehicle?.status === "available"
  const [assignment, setAssignment] = useState<Assignment>({
    workerId: job.worker?.id ?? "",
    needsVehicle: Boolean(job.vehicle),
    driverId: vehicleOk ? (job.driver?.id ?? "") : "",
    vehicleId: vehicleOk ? (job.vehicle?.id ?? "") : "",
    helperId: "",
    windowStart: "",
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save() {
    const problem = assignmentError(assignment)
    if (problem) return setError(problem)
    setBusy(true)
    setError(null)
    try {
      const body = assignment.needsVehicle
        ? {
            worker_id: assignment.workerId,
            driver_id: assignment.driverId,
            vehicle_id: assignment.vehicleId,
            helper_id: assignment.helperId || null,
            window_start: assignment.windowStart || null,
          }
        : { worker_id: assignment.workerId, clear_vehicle: true }
      onDone(await patch<Job>(`/jobs/${job.id}`, body))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save.")
      setBusy(false)
    }
  }

  return (
    <Modal title="Change assignment" onClose={onClose}>
      <div className="grid gap-4">
        {job.vehicle && !vehicleOk ? <Notice tone="warn">Vehicle {job.vehicle.registration} is not available. Pick another one.</Notice> : null}
        <AssignFields value={assignment} onChange={setAssignment} />
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className="btn btn-primary btn-big" onClick={() => void save()} disabled={busy}>
          {busy ? "Saving…" : "Save"}
        </button>
      </div>
    </Modal>
  )
}

function SendBackDialog({ job, onClose, onDone }: { job: Job; onClose: () => void; onDone: (job: Job) => void }) {
  const [note, setNote] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function send() {
    if (note.trim().length < 3) return setError("Tell the worker what is still needed.")
    setBusy(true)
    try {
      onDone(await post<Job>(`/jobs/${job.id}/send-back`, { note: note.trim() }))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not send back.")
      setBusy(false)
    }
  }

  return (
    <Modal title="Send back to the worker" onClose={onClose}>
      <div className="grid gap-4">
        <Field label="What still needs doing?">
          <textarea className="input" rows={3} maxLength={500} value={note} onChange={(event) => setNote(event.target.value)} placeholder="For example: some bags are still on the corner" />
        </Field>
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className="btn btn-primary btn-big" onClick={() => void send()} disabled={busy}>
          {busy ? "Sending…" : "Send back"}
        </button>
      </div>
    </Modal>
  )
}
