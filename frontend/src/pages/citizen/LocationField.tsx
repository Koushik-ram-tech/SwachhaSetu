import { useState } from "react"
import { insideBengaluru, searchPlace, type PlaceResult } from "../../lib/maps.ts"
import { MapView } from "../../ui/MapView.tsx"

export type PickedLocation = { lat: number; lng: number; source: "device" | "map" }

export function LocationField({ value, onChange }: { value: PickedLocation | null; onChange: (value: PickedLocation) => void }) {
  const [note, setNote] = useState<string | null>(null)
  const [locating, setLocating] = useState(false)
  const [query, setQuery] = useState("")
  const [results, setResults] = useState<PlaceResult[] | null>(null)
  const [searching, setSearching] = useState(false)

  function useMyLocation() {
    if (!navigator.geolocation) {
      setNote("Your browser can't share location. Tap the map instead.")
      return
    }
    setLocating(true)
    setNote(null)
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocating(false)
        const lat = Number(position.coords.latitude.toFixed(6))
        const lng = Number(position.coords.longitude.toFixed(6))
        if (!insideBengaluru(lat, lng)) {
          setNote("You seem to be outside Bengaluru. Search or tap the map to pick the spot.")
          return
        }
        onChange({ lat, lng, source: "device" })
        setNote("Got it. Drag the map and tap to adjust if needed.")
      },
      () => {
        setLocating(false)
        setNote("Location permission was blocked. Search or tap the map instead.")
      },
      { enableHighAccuracy: true, timeout: 10000 },
    )
  }

  async function onSearch() {
    if (query.trim().length < 3) return
    setSearching(true)
    try {
      setResults(await searchPlace(query.trim()))
    } catch {
      setResults([])
    } finally {
      setSearching(false)
    }
  }

  return (
    <div className="grid gap-3">
      <div className="grid gap-2 sm:grid-cols-[auto_1fr]">
        <button type="button" className="btn btn-outline" onClick={useMyLocation} disabled={locating}>
          📍 {locating ? "Finding you…" : "Use my location"}
        </button>
        <div className="flex min-w-0 gap-2">
          <input
            className="input min-w-0"
            placeholder="Or search a place or street"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault()
                void onSearch()
              }
            }}
          />
          <button type="button" className="btn btn-outline" onClick={() => void onSearch()} disabled={searching}>
            {searching ? "…" : "Search"}
          </button>
        </div>
      </div>
      {results ? (
        results.length === 0 ? (
          <p className="text-sm text-muted">No places found in Bengaluru. Try another name, or tap the map.</p>
        ) : (
          <ul className="grid gap-1 rounded-xl border border-line bg-card p-1 shadow-lg">
            {results.map((result) => (
              <li key={`${result.lat},${result.lng}`}>
                <button
                  type="button"
                  className="w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-soft"
                  onClick={() => {
                    onChange({ lat: Number(result.lat.toFixed(6)), lng: Number(result.lng.toFixed(6)), source: "map" })
                    setResults(null)
                    setNote("Tap the map to place the pin exactly on the spot.")
                  }}
                >
                  {result.label}
                </button>
              </li>
            ))}
          </ul>
        )
      ) : null}
      <MapView
        className="h-72"
        points={value ? [{ id: "pin", lat: value.lat, lng: value.lng }] : []}
        onPick={(lat, lng) => {
          if (!insideBengaluru(lat, lng)) {
            setNote("That spot is outside Bengaluru.")
            return
          }
          onChange({ lat, lng, source: "map" })
          setNote(null)
        }}
      />
      <p className="text-sm text-muted">{note ?? (value ? "Pin placed. Tap the map to move it." : "Tap the map to drop a pin on the spot.")}</p>
    </div>
  )
}
