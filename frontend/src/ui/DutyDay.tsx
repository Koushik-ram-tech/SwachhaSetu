import { useState } from "react"
import { post } from "../lib/api.ts"
import { useApi } from "../lib/useApi.ts"
import { Badge, Card, ErrorNote, Notice } from "./ui.tsx"

type Muster = {
  checked_in: boolean
  checked_in_at: string | null
  ppe_confirmed: boolean
  vehicle_ready: boolean | null
  helper_present: boolean | null
  vehicle: { id: string; registration: string; status: string } | null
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
}

const KIND: Record<string, string> = { sweeping: "Street sweeping", collection: "Door-to-door collection", transfer: "Transfer to facility" }
const STATE: Record<Duty["status"], { label: string; tone: "plain" | "info" | "good" | "bad" }> = {
  scheduled: { label: "To do", tone: "plain" },
  in_progress: { label: "Doing now", tone: "info" },
  done: { label: "Done", tone: "good" },
  blocked: { label: "Handed back", tone: "bad" },
}

/** Check in for duty, today's routine duties, and end duty. Shared by workers and drivers. */
export function DutyDay({ driver = false, onDutyChange }: { driver?: boolean; onDutyChange?: (checkedIn: boolean) => void }) {
  const muster = useApi<Muster>("/muster/today")
  const duties = useApi<Duty[]>("/duties/today")
  const [ppe, setPpe] = useState(false)
  const [ready, setReady] = useState(true)
  const [helper, setHelper] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [handBack, setHandBack] = useState<string | null>(null)
  const [reason, setReason] = useState("")
  const checkedIn = Boolean(muster.data?.checked_in)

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

  const checkIn = () =>
    act(async () => {
      await post("/muster/in", driver ? { ppe_confirmed: ppe, vehicle_ready: ready, helper_present: helper } : { ppe_confirmed: ppe })
      onDutyChange?.(true)
    })
  const endDuty = () =>
    act(async () => {
      await post("/muster/out")
      onDutyChange?.(false)
    })

  return (
    <Card className="grid gap-3" data-testid="duty-day">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-extrabold">Today's duty</h2>
        {checkedIn ? <Badge tone="good">On duty</Badge> : <Badge tone="plain">Not checked in</Badge>}
      </div>
      {muster.data && !checkedIn ? (
        <div className="grid gap-2">
          <ul className="grid gap-1 text-sm text-muted">
            {muster.data.safety.map((line) => (
              <li key={line}>• {line}</li>
            ))}
          </ul>
          <label className="flex items-center gap-2 text-sm font-semibold">
            <input type="checkbox" checked={ppe} onChange={(event) => setPpe(event.target.checked)} />
            I have gloves, a mask, footwear and a reflective jacket
          </label>
          {driver ? (
            <>
              <label className="flex items-center gap-2 text-sm font-semibold">
                <input type="checkbox" checked={ready} onChange={(event) => setReady(event.target.checked)} />
                {muster.data.vehicle ? `${muster.data.vehicle.registration} is ready (fuel, tyres, compartments, cover net)` : "My vehicle is ready"}
              </label>
              <label className="flex items-center gap-2 text-sm font-semibold">
                <input type="checkbox" checked={helper} onChange={(event) => setHelper(event.target.checked)} />
                My helper is here
              </label>
              {!ready ? <Notice tone="warn">Your supervisor will see that the vehicle is not ready.</Notice> : null}
            </>
          ) : null}
          <button type="button" className="btn btn-primary btn-big" disabled={busy} onClick={() => void checkIn()}>
            Check in for duty
          </button>
        </div>
      ) : null}
      {checkedIn && muster.data && !muster.data.ppe_confirmed ? (
        <Notice tone="warn">You checked in without confirming safety gear. Please wear gloves, a mask and a jacket.</Notice>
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
                  {duty.street_notes ? <span className="text-sm">{duty.street_notes}</span> : null}
                  {duty.mustering_point ? <span className="text-xs text-muted">Report at: {duty.mustering_point}</span> : null}
                </span>
                <Badge tone={STATE[duty.status].tone}>{STATE[duty.status].label}</Badge>
              </div>
              {checkedIn && duty.status === "scheduled" ? (
                <button type="button" className="btn btn-primary" disabled={busy} onClick={() => void act(() => post(`/duties/${duty.id}/start`))}>
                  Start
                </button>
              ) : null}
              {checkedIn && duty.status === "in_progress" ? (
                <div className="grid grid-cols-2 gap-2">
                  <button type="button" className="btn btn-good" disabled={busy} onClick={() => void act(() => post(`/duties/${duty.id}/complete`))}>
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
        <p className="text-sm text-muted">No routine duty is set for you today.</p>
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
