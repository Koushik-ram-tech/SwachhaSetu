import { useEffect, useRef, useState } from "react"
import { useParams } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { apiForm, post } from "../../lib/api.ts"
import { pileLabel, streamLabel } from "../../lib/ops.ts"
import { day } from "../../lib/format.ts"
import { directionsUrl } from "../../lib/maps.ts"
import type { Job } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Photo } from "../../ui/Photo.tsx"
import { Badge, Card, ErrorNote, Field, jobTone, Loading, Modal, Notice, Page } from "../../ui/ui.tsx"

export function WorkerJobDetail() {
  const { id } = useParams()
  const auth = useAuth()
  const job = useApi<Job>(`/jobs/${id}`)
  const [dialog, setDialog] = useState<"done" | "cannot" | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (job.loading && !job.data) return <Loading />
  if (job.error || !job.data) return <ErrorNote message={job.error ?? "Not found."} onRetry={job.reload} />
  const item = job.data
  const mine = item.worker?.id === auth.account?.id
  const open = mine && (item.status === "assigned" || item.status === "in_progress")
  const waitingForPickup = Boolean(item.vehicle) && item.pickup_status === "pending"

  async function act(path: string, failure: string) {
    setBusy(true)
    setError(null)
    try {
      job.setData(await post<Job>(path))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Page title={item.reference} subtitle={day(item.scheduled_for)} back={{ to: "/app/worker", label: "My jobs" }} actions={<Badge tone={jobTone(item.status)}>{item.status_label}</Badge>}>
      <div className="mx-auto grid w-full max-w-2xl gap-4">
        {item.review_note && item.status === "in_progress" ? <Notice tone="warn">Supervisor: “{item.review_note}”</Notice> : null}
        {!mine ? <Notice tone="info">You are the helper on this cleanup. Load the waste with the driver; the worker sends the photo.</Notice> : null}
        {item.status === "awaiting_review" ? <Notice tone="info">Sent. Your supervisor will check the after photo{item.vehicle ? " and the unloading record" : ""}.</Notice> : null}
        {item.status === "completed" ? <Notice tone="good">Approved. Great work!</Notice> : null}
        {item.status === "needs_reassignment" ? <Notice tone="plain">Returned to your supervisor.</Notice> : null}

        {open ? (
          <Card className="grid gap-2">
            {error ? <ErrorNote message={error} /> : null}
            <a className="btn btn-outline btn-big" href={directionsUrl(item)} target="_blank" rel="noreferrer">
              🧭 Get directions
            </a>
            {item.status === "assigned" ? (
              <button type="button" className="btn btn-primary btn-big" onClick={() => void act(`/jobs/${item.id}/start`, "Could not start.")} disabled={busy}>
                {busy ? "Starting…" : item.vehicle ? "I'm at the spot: start the cleanup" : "I'm starting this cleanup"}
              </button>
            ) : null}
            {waitingForPickup && item.status === "in_progress" ? (
              <Notice tone="plain">
                Clear the waste into a pile and load it with the vehicle crew. The clean-site photo can be sent once the driver confirms collection.
                {item.driver_ready ? " The driver has confirmed they are ready." : " The driver has not confirmed arrival yet."}
              </Notice>
            ) : null}
            <button type="button" className="btn btn-good btn-big" onClick={() => setDialog("done")} disabled={waitingForPickup || item.status !== "in_progress"}>
              ✓ Finished: add clean-site photo
            </button>
            <button type="button" className="mt-1 text-sm font-bold text-muted underline" onClick={() => setDialog("cannot")}>
              I can't do this cleanup
            </button>
          </Card>
        ) : null}

        <Card className="grid gap-3">
          <h2 className="text-lg font-extrabold">What to clean</h2>
          <Photo path={`/jobs/${item.id}/before-photo`} alt="Waste to clean" className="max-h-80 w-full rounded-xl object-cover" />
          {item.instructions ? (
            <p>
              <strong>Instructions:</strong> {item.instructions}
            </p>
          ) : null}
          {item.description ? <p className="text-muted">Citizen said: “{item.description}”</p> : null}
          <p className="text-sm">
            <strong>Waste:</strong> {streamLabel(item.waste_stream)} · {pileLabel(item.quantity)}
          </p>
          {item.window ? (
            <p className="text-sm">
              <strong>Service window:</strong> {item.window} on {day(item.scheduled_for)} (a booked slot to meet the vehicle crew, not a travel estimate)
            </p>
          ) : null}
          {item.vehicle ? (
            <p className="text-sm text-muted">
              Crew: {item.worker?.name ?? "worker"} (cleaning){item.helper ? `, ${item.helper.name} (helper)` : ""}, {item.driver?.name} with {item.vehicle.registration}.{" "}
              {item.pickup_status === "collected" ? "Waste collected." : "The vehicle loads the waste with you."}
              {item.driver?.phone ? (
                <>
                  {" "}
                  <a className="font-bold underline" href={`tel:${item.driver.phone}`}>
                    Call driver
                  </a>
                </>
              ) : null}
            </p>
          ) : null}
        </Card>

        {item.has_after_photo ? (
          <Card className="grid gap-2">
            <h2 className="text-lg font-extrabold">Your after photo</h2>
            <Photo path={`/jobs/${item.id}/after-photo`} alt="After cleanup" />
          </Card>
        ) : null}

        <Card className="grid gap-3">
          <h2 className="text-lg font-extrabold">Location</h2>
          <MapView className="h-56" points={[{ id: item.id, lat: item.latitude, lng: item.longitude }]} />
        </Card>
      </div>

      {dialog === "done" ? <DoneDialog job={item} onClose={() => setDialog(null)} onDone={(updated) => { job.setData(updated); setDialog(null) }} /> : null}
      {dialog === "cannot" ? <CannotDialog job={item} onClose={() => setDialog(null)} onDone={(updated) => { job.setData(updated); setDialog(null) }} /> : null}
    </Page>
  )
}

function DoneDialog({ job, onClose, onDone }: { job: Job; onClose: () => void; onDone: (job: Job) => void }) {
  const input = useRef<HTMLInputElement | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [note, setNote] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!file) return setPreview(null)
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  async function send() {
    if (!file) return setError("Take a photo of the clean spot.")
    setBusy(true)
    setError(null)
    const form = new FormData()
    form.append("photograph", file)
    if (note.trim()) form.append("note", note.trim())
    try {
      onDone(await apiForm<Job>(`/jobs/${job.id}/complete`, form))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not send.")
      setBusy(false)
    }
  }

  return (
    <Modal title="Cleanup finished" onClose={onClose}>
      <div className="grid gap-4">
        <input ref={input} type="file" accept="image/*" capture="environment" className="sr-only" aria-label="After photo" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
        {preview ? (
          <img src={preview} alt="After photo" className="max-h-72 w-full rounded-xl object-cover" />
        ) : (
          <button type="button" className="grid h-40 place-items-center rounded-xl border-2 border-dashed border-line bg-paper font-bold" onClick={() => input.current?.click()}>
            📷 Take a photo of the clean spot
          </button>
        )}
        {preview ? (
          <button type="button" className="btn btn-outline w-fit" onClick={() => input.current?.click()}>
            Retake
          </button>
        ) : null}
        <Field label="Note" hint="Optional.">
          <input className="input" maxLength={500} value={note} onChange={(event) => setNote(event.target.value)} placeholder="Anything the supervisor should know" />
        </Field>
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className="btn btn-good btn-big" onClick={() => void send()} disabled={busy}>
          {busy ? "Sending…" : "Send for approval"}
        </button>
      </div>
    </Modal>
  )
}

function CannotDialog({ job, onClose, onDone }: { job: Job; onClose: () => void; onDone: (job: Job) => void }) {
  const [note, setNote] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function send() {
    if (note.trim().length < 3) return setError("Tell your supervisor why.")
    setBusy(true)
    try {
      onDone(await post<Job>(`/jobs/${job.id}/cannot-complete`, { note: note.trim() }))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not send.")
      setBusy(false)
    }
  }

  return (
    <Modal title="Can't do this cleanup?" onClose={onClose}>
      <div className="grid gap-4">
        <div className="flex flex-wrap gap-2">
          {["Too much waste for one person", "Can't reach the spot", "Hazardous waste", "I'm unwell"].map((reason) => (
            <button key={reason} type="button" className="tab" aria-selected={note === reason} onClick={() => setNote(reason)}>
              {reason}
            </button>
          ))}
        </div>
        <Field label="Reason">
          <textarea className="input" rows={2} maxLength={500} value={note} onChange={(event) => setNote(event.target.value)} />
        </Field>
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className="btn btn-primary btn-big" onClick={() => void send()} disabled={busy}>
          {busy ? "Sending…" : "Send to supervisor"}
        </button>
      </div>
    </Modal>
  )
}
