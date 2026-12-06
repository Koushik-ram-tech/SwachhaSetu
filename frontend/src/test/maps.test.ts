import { describe, expect, it } from "vitest"
import { directionsUrl, insideBengaluru, routeUrl } from "../lib/maps.ts"

describe("Google Maps links", () => {
  it("builds a directions link without an API key", () => {
    const url = directionsUrl({ latitude: 12.9452, longitude: 77.6274 })
    expect(url).toBe("https://www.google.com/maps/dir/?api=1&destination=12.945200,77.627400&travelmode=driving")
  })

  it("routes through every stop in order and ends at the last", () => {
    const url = routeUrl(
      [
        { latitude: 12.91, longitude: 77.6 },
        { latitude: 12.95, longitude: 77.6 },
        { latitude: 12.99, longitude: 77.6 },
      ],
      { latitude: 12.9, longitude: 77.6 },
    )!
    expect(url).toContain("destination=12.990000,77.600000")
    expect(url).toContain("origin=12.900000,77.600000")
    expect(decodeURIComponent(url)).toContain("waypoints=12.910000,77.600000|12.950000,77.600000")
    expect(routeUrl([])).toBeNull()
  })

  it("knows the Bengaluru service area", () => {
    expect(insideBengaluru(12.9716, 77.5946)).toBe(true)
    expect(insideBengaluru(19.07, 72.87)).toBe(false)
  })
})
