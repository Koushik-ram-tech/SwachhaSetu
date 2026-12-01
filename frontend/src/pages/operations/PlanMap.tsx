import { useEffect, useMemo, useRef, useState } from "react"
import * as L from "leaflet"
import "leaflet/dist/leaflet.css"

type Stop = {
  vehicle_id: string
  sequence: number
  node_id: string
  kind: string
  latitude: number | null
  longitude: number | null
}

const COLORS = ["#14353F", "#526168", "#B18A50", "#1D4ED8", "#7C3AED"]

type Leg = { vehicle_id: string; label: string; coordinates: [number, number][] }

export function PlanMap({
  stops,
  extent,
  networkKind,
  legs = [],
}: {
  stops: Stop[]
  extent: { south: number; west: number; north: number; east: number } | null
  networkKind: string | null
  legs?: Leg[]
}) {
  const holder = useRef<HTMLDivElement | null>(null)
  const markerRef = useRef<L.CircleMarker | null>(null)
  const [cursor, setCursor] = useState(0)
  const located = stops.filter((stop) => stop.latitude != null && stop.longitude != null)
  const roadFollowing = networkKind === "openstreetmap"
  const path = useMemo(() => legs.flatMap((leg) => leg.coordinates), [legs])

  useEffect(() => {
    const element = holder.current
    const points = stops.filter((stop) => stop.latitude != null && stop.longitude != null)
    if (!roadFollowing || !element || points.length === 0) return
    const map = L.map(element)
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map)
    if (extent) {
      L.rectangle(
        [
          [extent.south, extent.west],
          [extent.north, extent.east],
        ],
        { color: "#B18A50", weight: 1, dashArray: "4 4" },
      )
        .addTo(map)
        .bindTooltip("Approximate research extent. Not an official ward boundary.")
    }
    let colorIndex = 0
    const drawn = legs.length > 0 ? legs : []
    for (const leg of drawn) {
      const color = COLORS[colorIndex % COLORS.length]
      colorIndex += 1
      L.polyline(
        leg.coordinates.map((point) => L.latLng(point[0], point[1])),
        { color },
      )
        .addTo(map)
        .bindTooltip(`${leg.vehicle_id} ${leg.label}`)
    }
    for (const stop of points) {
      L.circleMarker(L.latLng(stop.latitude as number, stop.longitude as number), {
        radius: 6,
        color: "#14353F",
      })
        .addTo(map)
        .bindTooltip(`${stop.vehicle_id} ${stop.sequence} ${stop.kind}`)
    }
    const bounds = L.latLngBounds([
      ...points.map((stop) => L.latLng(stop.latitude as number, stop.longitude as number)),
      ...legs.flatMap((leg) => leg.coordinates.map((point) => L.latLng(point[0], point[1]))),
    ])
    map.fitBounds(bounds.pad(0.2))
    const start = legs.flatMap((leg) => leg.coordinates)[0]
    if (start) {
      markerRef.current = L.circleMarker(L.latLng(start[0], start[1]), {
        radius: 9,
        color: "#B18A50",
        fillColor: "#B18A50",
        fillOpacity: 0.95,
      })
        .addTo(map)
        .bindTooltip("Simulated playback position")
    }
    return () => {
      markerRef.current = null
      map.remove()
    }
  }, [extent, legs, roadFollowing, stops])

  const stopList = [...stops].sort((left, right) => left.vehicle_id.localeCompare(right.vehicle_id) || left.sequence - right.sequence)

  if (roadFollowing && legs.length === 0) {
    return (
      <div className="surface p-4 text-sm" data-testid="road-route">
        <p className="text-teal">OpenStreetMap network. Road-following geometry is not available for this plan, so no straight line is drawn as a route.</p>
        <ol className="mt-3 grid gap-1">
          {stopList.map((stop) => (
            <li key={`${stop.vehicle_id}-${stop.sequence}`}>{stop.vehicle_id} · {stop.sequence} · {stop.node_id} · {stop.kind}</li>
          ))}
        </ol>
      </div>
    )
  }

  if (!roadFollowing) {
    const ordered = [...stops].sort((left, right) => left.vehicle_id.localeCompare(right.vehicle_id) || left.sequence - right.sequence)
    return (
      <div className="surface p-4 text-sm" data-testid="synthetic-route">
        <p className="text-teal">
          Synthetic network ({networkKind ?? "unspecified"}). Stop order is listed here and is not drawn over OpenStreetMap tiles.
        </p>
        {ordered.length === 0 ? <p className="mt-2 text-teal">No vehicle stop was stored.</p> : null}
        <ol className="mt-3 grid gap-1">
          {ordered.map((stop) => (
            <li key={`${stop.vehicle_id}-${stop.sequence}`}>
              {stop.vehicle_id} · {stop.sequence} · {stop.node_id} · {stop.kind}
            </li>
          ))}
        </ol>
      </div>
    )
  }

  if (located.length === 0) {
    return <p className="text-sm text-teal">No route coordinates are stored. The tables below still list the plan.</p>
  }
  return (
    <div className="grid gap-2">
      <p className="text-sm text-teal">
        Road-following geometry from the imported OpenStreetMap extract. Stops are simulated. Map tiles © OpenStreetMap contributors.
        The study box is an approximate extent, not an official ward boundary. The tables below remain if the tiles do not load.
      </p>
      <div ref={holder} className="h-80 rounded-2xl lg:h-[32rem]" data-testid="plan-map" />
      {path.length > 0 ? (
        <div className="surface grid gap-2 p-4">
          <p className="text-sm font-semibold text-forest">Simulated route playback</p>
          <p className="text-xs text-teal">
            The marker follows stored OpenStreetMap route geometry and assignment sequence. This is not live GPS tracking.
          </p>
          <p className="text-sm">
            Point {Math.min(cursor, path.length - 1) + 1} of {path.length}
          </p>
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-line" type="button" onClick={() => move(0)}>
              Restart
            </button>
            <button className="btn btn-primary" type="button" onClick={() => move(cursor + 8)}>
              Advance along stored path
            </button>
          </div>
        </div>
      ) : null}
      <ol className="grid gap-1 text-sm text-teal">
        {stopList.map((stop) => (
          <li key={`${stop.vehicle_id}-${stop.sequence}`}>{stop.vehicle_id} · {stop.sequence} · {stop.kind}</li>
        ))}
      </ol>
    </div>
  )

  function move(next: number) {
    const index = ((next % path.length) + path.length) % path.length
    setCursor(index)
    const point = path[index]
    if (point) markerRef.current?.setLatLng(L.latLng(point[0], point[1]))
  }
}
