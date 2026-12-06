// Google Maps links need no API key. They open the Google Maps app on phones.

type Point = { latitude: number; longitude: number }

const fmt = (p: Point) => `${p.latitude.toFixed(6)},${p.longitude.toFixed(6)}`

export function directionsUrl(to: Point): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${fmt(to)}&travelmode=driving`
}

export function placeUrl(at: Point): string {
  return `https://www.google.com/maps/search/?api=1&query=${fmt(at)}`
}

/** Full route through every stop in order. Google allows up to 9 waypoints on the web. */
export function routeUrl(stops: Point[], origin?: Point | null): string | null {
  if (stops.length === 0) return null
  const list = stops.slice(0, 10)
  const destination = list[list.length - 1]
  const waypoints = list.slice(0, -1).map(fmt).join("|")
  let url = `https://www.google.com/maps/dir/?api=1&destination=${fmt(destination)}&travelmode=driving`
  if (origin) url += `&origin=${fmt(origin)}`
  if (waypoints) url += `&waypoints=${encodeURIComponent(waypoints)}`
  return url
}

export const BENGALURU = { lat: 12.9716, lng: 77.5946, south: 12.8, west: 77.4, north: 13.2, east: 77.85 }

export function insideBengaluru(lat: number, lng: number): boolean {
  return lat >= BENGALURU.south && lat <= BENGALURU.north && lng >= BENGALURU.west && lng <= BENGALURU.east
}

export type PlaceResult = { label: string; lat: number; lng: number }

/** Free place search (OpenStreetMap Nominatim), limited to Bengaluru. */
export async function searchPlace(query: string): Promise<PlaceResult[]> {
  const params = new URLSearchParams({
    q: query,
    format: "json",
    limit: "5",
    countrycodes: "in",
    viewbox: `${BENGALURU.west},${BENGALURU.north},${BENGALURU.east},${BENGALURU.south}`,
    bounded: "1",
  })
  const response = await fetch(`https://nominatim.openstreetmap.org/search?${params}`, {
    headers: { "Accept-Language": "en" },
  })
  if (!response.ok) throw new Error("Search is unavailable right now.")
  const rows = (await response.json()) as { display_name: string; lat: string; lon: string }[]
  return rows.map((row) => ({
    label: row.display_name.split(",").slice(0, 3).join(","),
    lat: Number(row.lat),
    lng: Number(row.lon),
  }))
}
