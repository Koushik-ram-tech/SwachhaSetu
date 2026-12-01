import { useEffect, useRef } from "react"
import * as L from "leaflet"
import "leaflet/dist/leaflet.css"
import type { StudyArea } from "../lib/complaints.ts"

export function LocationPicker({
  latitude,
  longitude,
  area,
  onPick,
}: {
  latitude: number | null
  longitude: number | null
  area: StudyArea
  onPick: (lat: number, lng: number) => void
}) {
  const holder = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)
  const markerRef = useRef<L.CircleMarker | null>(null)
  const onPickRef = useRef(onPick)
  useEffect(() => {
    onPickRef.current = onPick
  }, [onPick])

  useEffect(() => {
    const element = holder.current
    if (!element) return
    const map = L.map(element, { scrollWheelZoom: false })
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map)
    L.rectangle(
      [
        [area.south, area.west],
        [area.north, area.east],
      ],
      { color: "#B18A50", weight: 1, dashArray: "4 4" },
    )
      .addTo(map)
      .bindTooltip("Approximate research extent. Not an official ward boundary.")
    map.fitBounds([
      [area.south, area.west],
      [area.north, area.east],
    ])
    map.on("click", (event: L.LeafletMouseEvent) => {
      onPickRef.current(Number(event.latlng.lat.toFixed(6)), Number(event.latlng.lng.toFixed(6)))
    })
    mapRef.current = map
    return () => {
      map.remove()
      mapRef.current = null
      markerRef.current = null
    }
  }, [area])

  useEffect(() => {
    const map = mapRef.current
    if (!map || latitude == null || longitude == null) return
    const point = L.latLng(latitude, longitude)
    if (!markerRef.current) {
      markerRef.current = L.circleMarker(point, { radius: 8, color: "#14353F" }).addTo(map)
    } else {
      markerRef.current.setLatLng(point)
    }
    map.panTo(point)
  }, [latitude, longitude])

  return (
    <div
      ref={holder}
      className="h-64 w-full overflow-hidden rounded-2xl border border-forest/15"
      role="application"
      aria-label="Map for selecting a report location"
    />
  )
}
