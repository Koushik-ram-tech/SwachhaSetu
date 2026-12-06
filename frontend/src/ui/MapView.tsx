import { useEffect, useRef } from "react"
import * as L from "leaflet"
import "leaflet/dist/leaflet.css"
import { BENGALURU } from "../lib/maps.ts"

export type MapPoint = { id: string; lat: number; lng: number; label?: string; done?: boolean; title?: string }

const plainPin = L.divIcon({
  className: "",
  html: '<svg width="30" height="40" viewBox="0 0 30 40" aria-hidden="true"><path d="M15 0C6.7 0 0 6.7 0 15c0 11 15 25 15 25s15-14 15-25C30 6.7 23.3 0 15 0z" fill="#14353f"/><circle cx="15" cy="15" r="6" fill="#fff"/></svg>',
  iconSize: [30, 40],
  iconAnchor: [15, 40],
})

function numberPin(label: string, done?: boolean) {
  return L.divIcon({
    className: "",
    html: `<div class="stop-pin${done ? " done" : ""}">${label}</div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  })
}

const youPin = L.divIcon({ className: "", html: '<div class="you-pin"></div>', iconSize: [16, 16], iconAnchor: [8, 8] })

export function MapView({
  points = [],
  route = false,
  you,
  onPick,
  onPointClick,
  className = "h-64",
  zoom = 16,
}: {
  points?: MapPoint[]
  route?: boolean
  you?: { lat: number; lng: number } | null
  onPick?: (lat: number, lng: number) => void
  onPointClick?: (id: string) => void
  className?: string
  zoom?: number
}) {
  const holder = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)
  const layerRef = useRef<L.LayerGroup | null>(null)
  const pickRef = useRef(onPick)
  const clickRef = useRef(onPointClick)
  useEffect(() => {
    pickRef.current = onPick
    clickRef.current = onPointClick
  }, [onPick, onPointClick])

  useEffect(() => {
    if (!holder.current) return
    const map = L.map(holder.current, { scrollWheelZoom: false, zoomControl: true })
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap",
      maxZoom: 19,
    }).addTo(map)
    map.setView([BENGALURU.lat, BENGALURU.lng], 12)
    map.on("click", (event: L.LeafletMouseEvent) => {
      pickRef.current?.(Number(event.latlng.lat.toFixed(6)), Number(event.latlng.lng.toFixed(6)))
    })
    layerRef.current = L.layerGroup().addTo(map)
    mapRef.current = map
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(holder.current)
    return () => {
      observer.disconnect()
      map.remove()
      mapRef.current = null
    }
  }, [])

  const key = JSON.stringify([points, you, route])
  useEffect(() => {
    const map = mapRef.current
    const layer = layerRef.current
    if (!map || !layer) return
    layer.clearLayers()
    const bounds: L.LatLngExpression[] = []
    points.forEach((point) => {
      const marker = L.marker([point.lat, point.lng], {
        icon: point.label ? numberPin(point.label, point.done) : plainPin,
        title: point.title,
      }).addTo(layer)
      if (point.title) marker.bindTooltip(point.title)
      marker.on("click", () => clickRef.current?.(point.id))
      bounds.push([point.lat, point.lng])
    })
    if (you) {
      L.marker([you.lat, you.lng], { icon: youPin, title: "You" }).addTo(layer)
      bounds.push([you.lat, you.lng])
    }
    if (route && points.length > 1) {
      const line: L.LatLngExpression[] = [...(you ? [[you.lat, you.lng] as L.LatLngExpression] : []), ...points.filter((p) => !p.done).map((p) => [p.lat, p.lng] as L.LatLngExpression)]
      L.polyline(line, { color: "#14353f", weight: 3, dashArray: "6 8", opacity: 0.7 }).addTo(layer)
    }
    if (bounds.length === 1) map.setView(bounds[0], zoom)
    else if (bounds.length > 1) map.fitBounds(L.latLngBounds(bounds), { padding: [36, 36], maxZoom: 17 })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, zoom])

  return (
    <div
      ref={holder}
      className={`w-full overflow-hidden rounded-xl border border-line ${onPick ? "cursor-crosshair" : ""} ${className}`}
      role="application"
      aria-label={onPick ? "Map. Tap to choose the location." : "Map"}
    />
  )
}
