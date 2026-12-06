import { useEffect, useRef, useState } from "react"
import * as L from "leaflet"
import "leaflet/dist/leaflet.css"
import { Link } from "react-router-dom"
import { apiBaseUrl } from "../../lib/supabase.ts"
import { BENGALURU } from "../../lib/maps.ts"
import type { PublicMap } from "../../lib/types.ts"
import { useCountUp } from "../../ui/ui.tsx"
import { PublicLayout } from "./PublicLayout.tsx"

const RANGES = [
  { days: 30, label: "30 days" },
  { days: 90, label: "90 days" },
  { days: 365, label: "1 year" },
]

const COLORS = { cleaned: "#2f8f5b", in_progress: "#c98a1b", waiting: "#c2553f" }

type Cell = PublicMap["cells"][number]

function dominant(cell: Cell): keyof typeof COLORS {
  if (cell.waiting >= cell.in_progress && cell.waiting >= cell.cleaned && cell.waiting > 0) return "waiting"
  if (cell.in_progress >= cell.cleaned && cell.in_progress > 0) return "in_progress"
  return "cleaned"
}

function usePublicMap(days: number) {
  const [data, setData] = useState<PublicMap | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    let active = true
    const load = () =>
      fetch(`${apiBaseUrl}/public/map?days=${days}`)
        .then((response) => (response.ok ? response.json() : Promise.reject(new Error(String(response.status)))))
        .then((body: PublicMap) => {
          if (active) {
            setData(body)
            setError(false)
          }
        })
        .catch(() => active && setError(true))
    void load()
    const timer = window.setInterval(load, 60_000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [days])
  return { data, error }
}

function Total({ label, value, color }: { label: string; value: number | undefined; color: string }) {
  const shown = useCountUp(value ?? 0)
  return (
    <div className="card grid gap-1 p-4">
      <span className="flex items-center gap-2 text-sm font-semibold text-muted">
        <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} aria-hidden="true" />
        {label}
      </span>
      <span className="text-3xl font-extrabold tabular-nums">{value === undefined ? "—" : shown}</span>
    </div>
  )
}

export function CityMap() {
  const [days, setDays] = useState(90)
  const { data, error } = usePublicMap(days)
  const holder = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)
  const layerRef = useRef<L.LayerGroup | null>(null)

  useEffect(() => {
    if (!holder.current) return
    const map = L.map(holder.current, { scrollWheelZoom: false, zoomControl: true })
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "&copy; OpenStreetMap", maxZoom: 16 }).addTo(map)
    map.setView([BENGALURU.lat, BENGALURU.lng], 11)
    layerRef.current = L.layerGroup().addTo(map)
    mapRef.current = map
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(holder.current)
    return () => {
      observer.disconnect()
      map.remove()
    }
  }, [])

  useEffect(() => {
    const layer = layerRef.current
    if (!layer || !data) return
    layer.clearLayers()
    data.cells.forEach((cell) => {
      const total = cell.cleaned + cell.in_progress + cell.waiting
      const kind = dominant(cell)
      const parts = [
        cell.cleaned ? `${cell.cleaned} cleaned` : null,
        cell.in_progress ? `${cell.in_progress} being cleaned` : null,
        cell.waiting ? `${cell.waiting} waiting` : null,
      ].filter(Boolean)
      L.circleMarker([cell.lat, cell.lng], {
        radius: Math.min(26, 7 + Math.sqrt(total) * 3.2),
        color: COLORS[kind],
        weight: 1.5,
        fillColor: COLORS[kind],
        fillOpacity: 0.45,
      })
        .bindTooltip(`<b>${total} report${total === 1 ? "" : "s"}</b><br/>${parts.join(" · ")}`, { direction: "top" })
        .addTo(layer)
    })
  }, [data])

  return (
    <PublicLayout>
      <section className="mx-auto grid max-w-6xl gap-6 px-4 py-10 sm:px-6 sm:py-14">
        <div className="grid gap-3">
          <p className="flex items-center gap-2 text-sm font-bold tracking-wide text-gold-text uppercase">
            <span className="live-dot" aria-hidden="true" /> Live across Bengaluru
          </p>
          <h1 className="text-4xl leading-tight font-extrabold tracking-tight sm:text-5xl">Where the city is getting cleaned</h1>
          <p className="max-w-2xl text-lg text-muted">
            Every circle is an area of roughly 550 metres where people sent reports. Green means cleaned, amber means a crew is on it, red means
            it is waiting for a supervisor. No photos, names or exact spots are shown.
          </p>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="tabs" role="tablist" aria-label="Time range">
            {RANGES.map((range) => (
              <button key={range.days} type="button" role="tab" className="tab" aria-selected={days === range.days} onClick={() => setDays(range.days)}>
                {range.label}
              </button>
            ))}
          </div>
          <span className="text-sm text-muted">Updates every minute</span>
        </div>

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Total label="Cleaned" value={data?.totals.cleaned} color={COLORS.cleaned} />
          <Total label="Being cleaned" value={data?.totals.in_progress} color={COLORS.in_progress} />
          <Total label="Waiting" value={data?.totals.waiting} color={COLORS.waiting} />
          <Total label="Confirmed clean by citizens" value={data?.totals.confirmed_clean} color="var(--ss-gold)" />
        </div>

        <div className="relative">
          <div ref={holder} className="h-[60vh] min-h-[22rem] w-full overflow-hidden rounded-2xl border border-line" role="application" aria-label="Map of report activity in Bengaluru" />
          {error ? (
            <p className="absolute inset-x-4 top-4 z-[500] rounded-xl bg-card px-4 py-3 text-sm shadow-lg">The live numbers can't be loaded right now. Try again in a moment.</p>
          ) : null}
          {data && data.cells.length === 0 ? (
            <p className="absolute inset-x-4 top-4 z-[500] rounded-xl bg-card px-4 py-3 text-sm shadow-lg">No reports in this period yet.</p>
          ) : null}
        </div>

        <div className="card flex flex-wrap items-center justify-between gap-4 p-5 sm:p-6">
          <div className="grid gap-1">
            <p className="text-lg font-extrabold">See waste near you?</p>
            <p className="text-muted">A photo and a pin is all it takes. You'll see it on this map when it's cleaned.</p>
          </div>
          <Link to="/register" className="btn btn-primary btn-big">
            Report waste <span className="arrow">→</span>
          </Link>
        </div>
      </section>
    </PublicLayout>
  )
}
