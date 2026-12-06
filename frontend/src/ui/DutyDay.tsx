import { useState } from "react"
import { patch, post } from "../lib/api.ts"
import { ATTENDANCE_LABEL, streamLabel } from "../lib/ops.ts"
import { useApi } from "../lib/useApi.ts"
import { Badge, Card, ErrorNote, Notice } from "./ui.tsx"

type Muster = {
  checked_in: boolean
  checked_in_at: string | null
  ppe_confirmed: boolean
  vehicle_ready: boolean | null
  helper_present: boolean | null
  needs_helper: boolean
  attendance: string
  report_time: string | null
  can_start: boolean
  blockers: string[]
  clock: { demo: boolean; label: string | null }
  vehicle: { id: string; registration: string; status: string; helper_name: string | null; streams: string[]; capacity_note: string | null } | null
  safety: string[]
}
type Duty = {
  id: string
  kind: string
  title: string
  status: "scheduled" | "in_progress" | "done" | "blocked"
  street_notes: string | null
  start_time: string | null
  end_time: string | null
  ward_name: string | null
  mustering_point: string | null
  note: string | null
  my_part: "lead" | "helper"
  registration: string | null
  driver_name: string | null
  helper_name: string | null
  can_start: boolean
  blockers: string[]
}

const KIND: Record<string, string> = { sweeping: "Street sweeping", collection: "Door-to-door collection", transfer: "Transfer to facility" }
const STATE: Record<Duty["status"], { label: string; tone: "plain" | "info" | "good" | "bad" }> = {
  scheduled: { label: "To do", tone: "plain" },
  in_progress: { label: "Doing now", tone: "info" },
  done: { label: "Done", tone: "good" },
  blocked: { label: "Handed back", tone: "bad" },
}

/** A yes/no question with no answer chosen in advance. */
function YesNo({ label, value, onChange }: { label: string; value: boolean | null; onChange: (value: boolean) => void }) {
  return (
    <fieldset className="grid gap-1 text-sm">
      <legend className="font-semibold">{label}</legend>
      <div className="flex gap-2">
        {[true, false].map((option) => (
          <label key={String(option)} className={`chip cursor-pointer ${value === option ? "tone-info" : ""}`}>
            <input type="radio" className="sr-only" checked={value === option} onChange={() => onChange(option)} />
            {option ? "Yes" : "No"}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

/** Check in for duty, confirm safety, today's regular duties, and end duty. Shared by workers and drivers. */
export function DutyDay({ driver = false, onDutyChange }: { driver?: boolean; onDutyChange?: (checkedIn: boolean) => void }) {
  const muster = useApi<Muster>("/muster/today")
  const duties = useApi<Duty[]>("/duties/today")
  const [ppe, setPpe] = useState<boolean | null>(null)
  const [ready, setReady] = useState<boolean | null>(null)
  const [helper, setHelper] = useState<boolean | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [handBack, setHandBack] = useState<string | null>(null)
  const [reason, setReason] = useState("")
  const data = muster.data
  const checkedIn = Boolean(data?.checked_in)
  const hasVehicle = driver && Boolean(data?.vehicle)
  const needsHelper = hasVehicle && Boolean(data?.needs_helper)
  const answered = ppe !== null && (!hasVehicle || ready !== null) && (!needsHelper || helper !== null)

  async function act(action: () => Promise<unknown>) {
    setBusy(true)
    setError(null)
    try {
      await action()
      muster.reload()
      duties.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "That did not go through.")
    } finally {
      setBusy(false)
    }
  }

  const answers = () => ({
    ppe_confirmed: ppe,
    ...(hasVehicle ? { vehicle_ready: ready } : {}),
    ...(needsHelper ? { helper_present: helper } : {}),
  })
  const checkIn = () =>
    act(async () => {
      await post("/muster/in", answers())
      onDutyChange?.(true)
    })
  const correct = () => act(() => patch("/muster/today", answers()))
  const endDuty = () =>
    act(async () => {
      await post("/muster/out")
      onDutyChange?.(false)
    })

  const questions = data ? (
    <div className="grid gap-3">
      <YesNo label="I am wearing gloves, a mask, footwear and a reflective jacket" value={ppe} onChange={setPpe} />
      {hasVehicle ? (
        <YesNo label={`${data.vehicle!.registration} is ready (fuel, tyres, compartments, cover net)`} value={ready} onChange={setReady} />
      ) : null}
      {needsHelper ? (
        <YesNo label={data.vehicle!.helper_name ? `My helper ${data.vehicle!.helper_name} is here` : "My helper is here"} value={helper} onChange={setHelper} />
      ) : null}
      {ready === false ? <Notice tone="warn">Your supervisor will see that the vehicle is not ready.</Notice> : null}
    </div>
  ) : null

  return (
    <Card className="grid gap-3" data-testid="duty-day">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-extrabold">Today's regular duty</h2>
        {data ? (
          <Badge tone={checkedIn ? (data.can_start ? "good" : "warn") : data.attendance === "late" || data.attendance === "absent" ? "bad" : "plain"}>
            {checkedIn ? (data.can_start ? "On duty" : "Checked in, safety check missing") : ATTENDANCE_LABEL[data.attendance] ?? "Not checked in"}
          </Badge>
        ) : null}
      </div>
      {data?.clock.demo ? <Notice tone="warn">{data.clock.label}</Notice> : null}
      {data && !checkedIn && data.report_time ? <p className="text-sm text-muted">Report by {data.report_time}.</p> : null}
      {data?.vehicle ? (
        <p className="text-sm text-muted">
          Vehicle {data.vehicle.registration}
          {data.vehicle.helper_name ? ` · helper ${data.vehicle.helper_name}` : data.vehicle && data.needs_helper ? " · no helper assigned" : ""}
          {data.vehicle.streams.length ? ` · carries ${data.vehicle.streams.map(streamLabel).join(", ").toLowerCase()}` : ""}
        </p>
      ) : null}
      {data && !checkedIn ? (
        <div className="grid gap-3">
          <ul className="grid gap-1 text-sm text-muted">
            {data.safety.map((line) => (
              <li key={line}>• {line}</li>
            ))}
          </ul>
          {questions}
          <button type="button" className="btn btn-primary btn-big" disabled={busy || !answered} onClick={() => void checkIn()}>
            Check in for duty
          </button>
          {!answered ? <p className="text-xs text-muted">Answer each question to check in.</p> : null}
        </div>
      ) : null}
      {checkedIn && data && !data.can_start ? (
        <div className="grid gap-3 rounded-xl border border-line p-3" data-testid="safety-fix">
          <Notice tone="warn">You are checked in, but work cannot start yet: {data.blockers.join(" ")}</Notice>
          {questions}
          <button type="button" className="btn btn-primary w-fit" disabled={busy || !answered} onClick={() => void correct()}>
            Update safety answers
          </button>
        </div>
      ) : null}

      {(duties.data ?? []).length ? (
        <ul className="grid gap-2">
          {duties.data!.map((duty) => (
            <li key={duty.id} className="grid gap-2 rounded-xl border border-line p-3" data-testid="routine-duty">
              <div className="flex items-start justify-between gap-2">
                <span className="grid gap-0.5">
                  <span className="font-bold">{duty.title}</span>
                  <span className="text-sm text-muted">
                    {KIND[duty.kind] ?? duty.kind}
                    {duty.start_time ? ` · ${duty.start_time}–${duty.end_time ?? ""}` : ""}
                    {duty.ward_name ? ` · ${duty.ward_name}` : ""}
                  </span>
                  {duty.registration ? (
                    <span className="text-sm">
                      {duty.my_part === "helper" ? `You ride with ${duty.driver_name ?? "the driver"} on ${duty.registration}` : `Vehicle ${duty.registration}`}
                      {duty.my_part === "lead" ? (duty.helper_name ? ` · helper ${duty.helper_name}` : "") : ""}
                    </span>
                  ) : null}
                  {duty.street_notes ? <span className="text-sm">{duty.street_notes}</span> : null}
                  {duty.mustering_point ? <span className="text-xs text-muted">Report at: {duty.mustering_point}</span> : null}
                </span>
                <Badge tone={STATE[duty.status].tone}>{STATE[duty.status].label}</Badge>
              </div>
              {duty.my_part === "lead" && checkedIn && (duty.status === "scheduled" || duty.status === "in_progress") && !duty.can_start ? (
                <p className="text-sm text-bad">{duty.blockers.join(" ")}</p>
              ) : null}
              {duty.my_part === "lead" && checkedIn && duty.status === "scheduled" ? (
                <button type="button" className="btn btn-primary" disabled={busy || !duty.can_start} onClick={() => void act(() => post(`/duties/${duty.id}/start`))}>
                  Start
                </button>
              ) : null}
              {duty.my_part === "lead" && checkedIn && duty.status === "in_progress" ? (
                <div className="grid grid-cols-2 gap-2">
                  <button type="button" className="btn btn-good" disabled={busy || !duty.can_start} onClick={() => void act(() => post(`/duties/${duty.id}/complete`))}>
                    ✓ Done
                  </button>
                  <button type="button" className="btn btn-outline" disabled={busy} onClick={() => setHandBack(duty.id)}>
                    Can't finish
                  </button>
                </div>
              ) : null}
              {handBack === duty.id ? (
                <div className="grid gap-2">
                  <label className="grid gap-1 text-sm font-bold">
                    What stopped you?
                    <input className="input font-normal" value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} />
                  </label>
                  <button
                    type="button"
                    className="btn btn-danger"
                    disabled={busy || reason.trim().length < 3}
                    onClick={() =>
                      void act(async () => {
                        await post(`/duties/${duty.id}/cannot`, { note: reason.trim() })
                        setHandBack(null)
                        setReason("")
                      })
                    }
                  >
                    Hand back to supervisor
                  </button>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      ) : duties.data ? (
        <p className="text-sm text-muted">No regular duty is scheduled for you today.</p>
      ) : null}
      {error ? <ErrorNote message={error} /> : null}
      {checkedIn ? (
        <button type="button" className="btn btn-outline w-fit" disabled={busy} onClick={() => void endDuty()}>
          End duty
        </button>
      ) : null}
    </Card>
  )
}
