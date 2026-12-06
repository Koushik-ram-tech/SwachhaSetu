import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { post } from "../../lib/api.ts"
import { directionsUrl, routeUrl } from "../../lib/maps.ts"
import type { Job } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Card, Empty, ErrorNote, Hero, Loading, Notice } from "../../ui/ui.tsx"

type Route = { vehicle: { id: string; registration: string; type_label: string; status: string } | null; stops: Job[]; collected: Job[] }

export function DriverRoute() {
  const [you, setYou] = useState<{ lat: number; lng: number } | null>(null)
  const [located, setLocated] = useState(false)
  const [error, setError] = useState<string | null>(null)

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

  async function collected(job: Job) {
    setError(null)
    try {
      await post(`/jobs/${job.id}/collected`)
      route.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update.")
    }
  }

  const stops = data?.stops ?? []
  const fullRoute = routeUrl(stops.map((stop) => ({ latitude: stop.latitude, longitude: stop.longitude })), you ? { latitude: you.lat, longitude: you.lng } : null)

  return (
    <section className="page-in mx-auto grid w-full max-w-3xl gap-5">
      <Hero
        eyebrow={data?.vehicle ? `${data.vehicle.registration} · ${data.vehicle.type_label}` : "My route"}
        title={stops.length ? `${stops.length} pickup${stops.length > 1 ? "s" : ""} today` : "My route"}
        text={stops.length ? "Ordered for the shortest drive from where you are." : "Today's pickups appear here in the best order."}
      >
        {fullRoute ? (
          <a className="btn btn-primary btn-big w-full sm:w-fit sm:px-8" href={fullRoute} target="_blank" rel="noreferrer">
            Start route in Google Maps <span className="arrow">→</span>
          </a>
        ) : null}
      </Hero>
      {!located || (route.loading && !data) ? <Loading label="Planning your route…" /> : null}
      {route.error ? <ErrorNote message={route.error} onRetry={route.reload} /> : null}
      {error ? <ErrorNote message={error} /> : null}
      {data && !data.vehicle ? <Notice tone="warn">No vehicle is assigned to you yet. Ask your supervisor.</Notice> : null}
      {data?.vehicle && data.vehicle.status !== "available" ? (
        <Notice tone="bad">
          Your vehicle is marked under repair. <Link to="/app/driver/vehicle" className="font-bold underline">See vehicle</Link>
        </Notice>
      ) : null}
      {data && stops.length === 0 ? <Empty title="No pickups right now">{data.collected.length ? `You've collected ${data.collected.length} today. Nice work.` : "New pickups will show up here."}</Empty> : null}

      {stops.length > 0 ? (
        <>
          <MapView
            className="h-72"
            route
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
                      Worker: {stop.worker?.name ?? "—"}
                      {stop.worker?.phone ? (
                        <>
                          {" · "}
                          <a className="underline" href={`tel:${stop.worker.phone}`}>
                            Call
                          </a>
                        </>
                      ) : null}
                      {" · "}
                      {stop.status === "awaiting_review" ? "Cleanup finished" : stop.status === "in_progress" ? "Cleaning now" : "Not started"}
                    </span>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <a className="btn btn-outline" href={directionsUrl(stop)} target="_blank" rel="noreferrer">
                    Directions
                  </a>
                  <button type="button" className="btn btn-good" onClick={() => void collected(stop)}>
                    ✓ Collected
                  </button>
                </div>
              </Card>
            ))}
          </div>
        </>
      ) : null}
    </section>
  )
}
