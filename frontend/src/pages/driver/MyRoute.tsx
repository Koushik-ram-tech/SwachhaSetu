import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { post } from "../../lib/api.ts"
import { directionsUrl, routeUrl } from "../../lib/maps.ts"
import type { Job } from "../../lib/types.ts"
import { STREAMS, pileLabel, streamLabel } from "../../lib/ops.ts"
import { DutyDay } from "../../ui/DutyDay.tsx"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Card, Empty, ErrorNote, Hero, Loading, Notice } from "../../ui/ui.tsx"
import { useTracking } from "./useTracking.ts"

type Route = {
  vehicle: { id: string; registration: string; type_label: string; status: string; helper_name: string | null; streams: string[]; capacity_note: string | null } | null
  stops: Job[]
  collected: Job[]
  order_note?: string
}
type Tracking = { sharing: boolean; checked_in: boolean }
type UnloadOptions = { confirm_stream: boolean; stream_label: string; facilities: { id: string; name: string; streams: string[] }[]; order_note: string }

export function DriverRoute() {
  const [you, setYou] = useState<{ lat: number; lng: number } | null>(null)
  const [located, setLocated] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [sharing, setSharing] = useState(false)
  const [onDuty, setOnDuty] = useState(false)
  const tracking = useTracking(sharing)
  const server = useApi<Tracking>("/driver/tracking")

  // Resume after a reload only if the server still has sharing on for this duty.
  useEffect(() => {
    if (!server.data) return
    setOnDuty(server.data.checked_in)
    if (server.data.sharing && server.data.checked_in) setSharing(true)
  }, [server.data])

  useEffect(() => {
    if (!navigator.geolocation) return setLocated(true)
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setYou({ lat: position.coords.latitude, lng: position.coords.longitude })
        setLocated(true)
      },
      () => setLocated(true),
      { timeout: 6000 },
    )
  }, [])

  const route = useApi<Route>(located ? `/driver/route${you ? `?lat=${you.lat.toFixed(5)}&lng=${you.lng.toFixed(5)}` : ""}` : null)
  const data = route.data

  async function share(enabled: boolean) {
    setError(null)
    try {
      await post("/driver/tracking", { enabled })
      setSharing(enabled)
    } catch (caught) {
      setSharing(false)
      setError(caught instanceof Error ? caught.message : "Location sharing did not start.")
    }
  }

  async function act(path: string) {
    setError(null)
    try {
      await post(path)
      route.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update.")
    }
  }

  const stops = data?.stops ?? []
  const pickups = stops.filter((stop) => stop.pickup_status === "pending")
  const fullRoute = routeUrl(pickups.map((stop) => ({ latitude: stop.latitude, longitude: stop.longitude })), you ? { latitude: you.lat, longitude: you.lng } : null)

  return (
    <section className="page-in mx-auto grid w-full max-w-3xl gap-5">
      <Hero
        eyebrow={data?.vehicle ? `${data.vehicle.registration} · ${data.vehicle.type_label}` : "My route"}
        title={stops.length ? `${stops.length} extra stop${stops.length > 1 ? "s" : ""} today` : "My route"}
        text={`${data?.vehicle?.helper_name ? `Helper: ${data.vehicle.helper_name}. ` : data?.vehicle ? "No helper is assigned to this vehicle. " : ""}Your regular route is below. Extra pickups are booked in a shared window with the worker; the list is nearby-first, not a road distance.`}
      >
        {fullRoute ? (
          <a className="btn btn-primary btn-big w-full sm:w-fit sm:px-8" href={fullRoute} target="_blank" rel="noreferrer">
            Start route in Google Maps <span className="arrow">→</span>
          </a>
        ) : null}
      </Hero>
      <DutyDay
        driver
        onDutyChange={(value) => {
          setOnDuty(value)
          if (!value) setSharing(false)
          server.reload()
        }}
      />
      <Card className="grid gap-2" data-testid="location-sharing">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-extrabold">Share this vehicle's location</h2>
            <p className="text-sm text-muted">Only while you are on duty. It stops when you turn it off, end duty, or sign out. A phone browser pauses this in the background.</p>
          </div>
          <button type="button" className={sharing ? "btn btn-outline" : "btn btn-primary"} disabled={!sharing && !onDuty} onClick={() => void share(!sharing)}>
            {sharing ? "Stop sharing" : "Share location"}
          </button>
        </div>
        {tracking.detail ? <Notice tone={tracking.state === "denied" || tracking.state === "blocked" ? "warn" : "plain"}>{tracking.detail}</Notice> : null}
        {!onDuty && !sharing ? <p className="text-sm text-muted">Check in for duty to share your location.</p> : null}
        {sharing && tracking.state === "live" ? <p className="text-sm font-semibold text-good">Live. Your supervisor can see this vehicle.</p> : null}
      </Card>
      {!located || (route.loading && !data) ? <Loading label="Loading today's stops…" /> : null}
      {route.error ? <ErrorNote message={route.error} onRetry={route.reload} /> : null}
      {error ? <ErrorNote message={error} /> : null}
      {data?.order_note ? <p className="text-sm text-muted">{data.order_note}</p> : null}
      {data && !data.vehicle ? <Notice tone="warn">No vehicle is assigned to you yet. Ask your supervisor.</Notice> : null}
      {data?.vehicle && data.vehicle.status !== "available" ? (
        <Notice tone="bad">
          Your vehicle is marked under repair. <Link to="/app/driver/vehicle" className="font-bold underline">See vehicle</Link>
        </Notice>
      ) : null}
      {data && stops.length === 0 ? <Empty title="No pickups right now">{data.collected.length ? `You've handed over ${data.collected.length} today.` : "New pickups will show up here."}</Empty> : null}

      {stops.length > 0 ? (
        <>
          <MapView
            className="h-72"
            you={you}
            points={[
              ...stops.map((stop, index) => ({ id: stop.id, lat: stop.latitude, lng: stop.longitude, label: String(index + 1), title: stop.reference })),
              ...(data?.collected ?? []).map((stop) => ({ id: stop.id, lat: stop.latitude, lng: stop.longitude, label: "✓", done: true, title: stop.reference })),
            ]}
          />
          <div className="stagger grid gap-2">
            {stops.map((stop, index) => (
              <Card key={stop.id} className="grid gap-3">
                <div className="flex items-start gap-3">
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand font-extrabold text-onbrand">{index + 1}</span>
                  <div className="grid min-w-0 flex-1 gap-0.5">
                    <span className="font-bold">{stop.reference}</span>
                    <span className="text-sm text-muted">{stop.instructions || stop.description || "Collect the cleared waste"}</span>
                    <span className="text-xs text-muted">
                      {streamLabel(stop.waste_stream)} waste · {pileLabel(stop.quantity)} · Worker: {stop.worker?.name ?? "—"}
                      {stop.helper ? ` · Helper: ${stop.helper.name}` : ""}
                    </span>
                    {stop.window ? (
                      <span className="text-sm font-semibold">
                        Meet the worker {stop.window}
                        {stop.scheduled_for ? ` (${stop.scheduled_for})` : ""}
                      </span>
                    ) : null}
                  </div>
                </div>
                <a className="btn btn-outline" href={directionsUrl(stop)} target="_blank" rel="noreferrer">
                  Directions
                </a>
                {stop.pickup_status === "pending" ? (
                  <div className="grid gap-2">
                    {!stop.driver_ready ? (
                      <button type="button" className="btn btn-outline" onClick={() => void act(`/jobs/${stop.id}/ready`)}>
                        I'm at the spot and ready
                      </button>
                    ) : (
                      <p className="text-sm text-good font-semibold">You confirmed you are at the spot.</p>
                    )}
                    {stop.status === "assigned" ? <p className="text-sm text-muted">Waiting for the worker to start at the spot. Load the waste together.</p> : null}
                    <button type="button" className="btn btn-good" disabled={stop.status === "assigned"} onClick={() => void act(`/jobs/${stop.id}/collected`)}>
                      ✓ Loaded and collected
                    </button>
                  </div>
                ) : stop.unloading ? (
                  <Notice tone={stop.unloading.verification === "verified" ? "good" : "warn"}>
                    Unloaded{stop.unloading.facility ? ` at ${stop.unloading.facility}` : `: ${stop.unloading.note}`}.{" "}
                    {stop.unloading.verification === "pending" ? "Waiting for the supervisor to verify the place." : stop.unloading.verification === "rejected" ? "The supervisor rejected it. Record it again." : ""}
                  </Notice>
                ) : (
                  <UnloadForm stop={stop} onSaved={route.reload} onError={setError} />
                )}
                {stop.unloading?.verification === "rejected" ? <UnloadForm stop={stop} onSaved={route.reload} onError={setError} /> : null}
              </Card>
            ))}
          </div>
        </>
      ) : null}
    </section>
  )
}


/** Record the unloading. Only facilities that take this load are listed; a hand-written place waits for the supervisor. */
function UnloadForm({ stop, onSaved, onError }: { stop: Job; onSaved: () => void; onError: (message: string) => void }) {
  const [stream, setStream] = useState("")
  const [place, setPlace] = useState("")
  const [note, setNote] = useState("")
  const options = useApi<UnloadOptions>(`/jobs/${stop.id}/unload-options${stream ? `?stream=${stream}` : ""}`)
  const confirm = Boolean(options.data?.confirm_stream)

  async function save() {
    try {
      await post(`/jobs/${stop.id}/unload`, {
        ...(place ? { facility_id: place } : {}),
        note: note.trim() || null,
        ...(confirm ? { stream: stream || null } : {}),
      })
      onSaved()
    } catch (caught) {
      onError(caught instanceof Error ? caught.message : "Could not save the unloading.")
    }
  }

  return (
    <div className="grid gap-2" data-testid="unload">
      <p className="text-sm font-bold">Collected. Where did you unload it?</p>
      {confirm ? (
        <label className="grid gap-1 text-sm font-bold">
          What was loaded? (the report did not confirm the type)
          <select className="input font-normal" value={stream} onChange={(event) => { setStream(event.target.value); setPlace("") }}>
            <option value="">Choose the waste type</option>
            <option value="mixed">Mixed wet and dry</option>
            {STREAMS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
      ) : (
        <p className="text-xs text-muted">Load: {options.data?.stream_label ?? streamLabel(stop.waste_stream)} waste.</p>
      )}
      <label className="grid gap-1 text-sm font-bold">
        Facility that takes this waste
        <select className="input font-normal" value={place} disabled={confirm && !stream} onChange={(event) => setPlace(event.target.value)}>
          <option value="">Not on the list (supervisor will verify)</option>
          {(options.data?.facilities ?? []).map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
      </label>
      {options.data?.order_note ? <p className="text-xs text-muted">{options.data.order_note}</p> : null}
      <label className="grid gap-1 text-sm font-bold">
        {place ? "Note (optional)" : "Where was it handed over?"}
        <input className="input font-normal" value={note} onChange={(event) => setNote(event.target.value)} maxLength={300} />
      </label>
      <button type="button" className="btn btn-good" disabled={(confirm && !stream) || (!place && note.trim().length < 3)} onClick={() => void save()}>
        Save unloading
      </button>
    </div>
  )
}
