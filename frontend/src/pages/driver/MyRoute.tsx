import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { post } from "../../lib/api.ts"
import { directionsUrl, routeUrl } from "../../lib/maps.ts"
import type { Job } from "../../lib/types.ts"
import { streamLabel, type Facility } from "../../lib/ops.ts"
import { DutyDay } from "../../ui/DutyDay.tsx"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Card, Empty, ErrorNote, Hero, Loading, Notice } from "../../ui/ui.tsx"
import { useTracking } from "./useTracking.ts"

type Route = {
  vehicle: { id: string; registration: string; type_label: string; status: string } | null
  stops: Job[]
  collected: Job[]
  order_note?: string
}
type Tracking = { sharing: boolean; checked_in: boolean }

export function DriverRoute() {
  const [you, setYou] = useState<{ lat: number; lng: number } | null>(null)
  const [located, setLocated] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [sharing, setSharing] = useState(false)
  const [notes, setNotes] = useState<Record<string, string>>({})
  const [places, setPlaces] = useState<Record<string, string>>({})
  const [onDuty, setOnDuty] = useState(false)
  const tracking = useTracking(sharing)
  const facilities = useApi<Facility[]>("/facilities")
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

  async function collected(job: Job) {
    setError(null)
    try {
      await post(`/jobs/${job.id}/collected`)
      route.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update.")
    }
  }

  async function unload(job: Job) {
    setError(null)
    try {
      const facility = places[job.id]
      await post(`/jobs/${job.id}/unload`, facility ? { facility_id: facility, note: notes[job.id] || null } : { note: notes[job.id] || "" })
      route.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save the unloading.")
    }
  }

  const stops = data?.stops ?? []
  const pickups = stops.filter((stop) => stop.pickup_status === "pending")
  const fullRoute = routeUrl(pickups.map((stop) => ({ latitude: stop.latitude, longitude: stop.longitude })), you ? { latitude: you.lat, longitude: you.lng } : null)
  const accepts = (job: Job) => (facilities.data ?? []).filter((item) => !job.waste_stream || item.streams.length === 0 || item.streams.includes(job.waste_stream))

  return (
    <section className="page-in mx-auto grid w-full max-w-3xl gap-5">
      <Hero
        eyebrow={data?.vehicle ? `${data.vehicle.registration} · ${data.vehicle.type_label}` : "My route"}
        title={stops.length ? `${stops.length} extra stop${stops.length > 1 ? "s" : ""} today` : "My route"}
        text="Do your routine route first. Extra pickups are listed nearby-first, which is not a road distance. Google Maps gives the road route."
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
                      {stop.waste_stream ? `${streamLabel(stop.waste_stream)} waste · ` : ""}Worker: {stop.worker?.name ?? "—"}
                    </span>
                  </div>
                </div>
                <a className="btn btn-outline" href={directionsUrl(stop)} target="_blank" rel="noreferrer">
                  Directions
                </a>
                {stop.pickup_status === "pending" ? (
                  <button type="button" className="btn btn-good" onClick={() => void collected(stop)}>
                    ✓ Collected
                  </button>
                ) : (
                  <div className="grid gap-2" data-testid="unload">
                    <p className="text-sm font-bold">Collected. Where did you unload it?</p>
                    <label className="grid gap-1 text-sm font-bold">
                      Facility
                      <select className="input font-normal" value={places[stop.id] ?? ""} onChange={(event) => setPlaces({ ...places, [stop.id]: event.target.value })}>
                        <option value="">Not on the list</option>
                        {accepts(stop).map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="grid gap-1 text-sm font-bold">
                      {places[stop.id] ? "Note (optional)" : "Where was it handed over?"}
                      <input className="input font-normal" value={notes[stop.id] ?? ""} onChange={(event) => setNotes({ ...notes, [stop.id]: event.target.value })} />
                    </label>
                    <button type="button" className="btn btn-good" onClick={() => void unload(stop)}>
                      Save unloading
                    </button>
                  </div>
                )}
              </Card>
            ))}
          </div>
        </>
      ) : null}
    </section>
  )
}
