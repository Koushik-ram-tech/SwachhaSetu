import { useEffect, useRef } from "react"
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

const COLORS = ["#075B43", "#0F766E", "#D97706", "#1D4ED8", "#7C3AED"]

export function PlanMap({
  stops,
  extent,
  networkKind,
}: {
  stops: Stop[]
  extent: { south: number; west: number; north: number; east: number } | null
  networkKind: string | null
}) {
  const holder = useRef<HTMLDivElement | null>(null)
  const located = stops.filter((stop) => stop.latitude != null && stop.longitude != null)

  useEffect(() => {
    const element = holder.current
    const points = stops.filter((stop) => stop.latitude != null && stop.longitude != null)
    if (!element || points.length === 0) return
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
        { color: "#0F766E", weight: 1, dashArray: "4 4" },
      )
        .addTo(map)
        .bindTooltip("Approximate research extent. Not an official ward boundary.")
    }
    const byVehicle = new Map<string, Stop[]>()
    for (const stop of points) {
      const group = byVehicle.get(stop.vehicle_id) ?? []
      group.push(stop)
      byVehicle.set(stop.vehicle_id, group)
    }
    let colorIndex = 0
    for (const [vehicle, group] of byVehicle) {
      const color = COLORS[colorIndex % COLORS.length]
      colorIndex += 1
      const ordered = [...group].sort((left, right) => left.sequence - right.sequence)
      L.polyline(
        ordered.map((stop) => L.latLng(stop.latitude as number, stop.longitude as number)),
        { color },
      )
        .addTo(map)
        .bindTooltip(`${vehicle} route`)
      for (const stop of ordered) {
        L.circleMarker(L.latLng(stop.latitude as number, stop.longitude as number), { radius: 6, color })
          .addTo(map)
          .bindTooltip(`${vehicle} ${stop.sequence} ${stop.node_id} ${stop.kind}`)
      }
    }
    const bounds = L.latLngBounds(points.map((stop) => L.latLng(stop.latitude as number, stop.longitude as number)))
    map.fitBounds(bounds.pad(0.2))
    return () => {
      map.remove()
    }
  }, [extent, stops])

  if (located.length === 0) {
    return <p className="text-sm text-teal">No route coordinates are stored. The tables below still list the plan.</p>
  }
  return (
    <div className="grid gap-2">
      <p className="text-sm text-teal">
        {networkKind === "openstreetmap"
          ? "Road geometry from the cached OpenStreetMap extract."
          : "Synthetic locations inside the study extent. This is not the Bengaluru road network."}{" "}
        Map tiles © OpenStreetMap contributors.
      </p>
      <div ref={holder} className="h-80 rounded-2xl" data-testid="plan-map" />
    </div>
  )
}
