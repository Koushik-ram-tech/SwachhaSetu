import { useEffect, useRef, useState } from "react"
import { ApiError, post } from "../../lib/api.ts"
import { apiBaseUrl, supabase } from "../../lib/supabase.ts"

const GAP_MS = 12_000

async function keepaliveOff() {
  const session = await supabase.auth.getSession()
  const token = session.data.session?.access_token
  if (!token) return
  try {
    await fetch(`${apiBaseUrl.replace(/\/$/, "")}/driver/tracking`, {
      method: "POST",
      keepalive: true,
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: false }),
    })
  } catch {
    // The tab is closing. The next sign-in starts from sharing off.
  }
}

/** Sends the phone's real GPS while the driver has turned sharing on. Never invents a coordinate. */
export function useTracking(active: boolean) {
  const [state, setState] = useState<"off" | "waiting" | "live" | "denied" | "blocked">("off")
  const [detail, setDetail] = useState<string | null>(null)
  const lastSent = useRef(0)

  useEffect(() => {
    if (!active) {
      setState("off")
      return
    }
    if (!navigator.geolocation) {
      setState("blocked")
      setDetail("This browser cannot share a location.")
      return
    }
    setState("waiting")
    setDetail("Waiting for a location fix from this phone.")
    const watch = navigator.geolocation.watchPosition(
      (position) => {
        const now = Date.now()
        if (now - lastSent.current < GAP_MS) return
        const { latitude, longitude, accuracy } = position.coords
        if (accuracy == null || accuracy > 5000) {
          setDetail("That reading is too inaccurate to send. Waiting for a better fix.")
          return
        }
        lastSent.current = now
        void post("/driver/location", { latitude, longitude, accuracy_m: accuracy })
          .then(() => {
            setState("live")
            setDetail(accuracy > 100 ? "Shared. The fix is only approximate." : null)
          })
          .catch((caught: unknown) => {
            lastSent.current = Date.now() - GAP_MS + 5000
            if (caught instanceof ApiError && (caught.status === 403 || caught.status === 409)) {
              setState("blocked")
              setDetail(caught.message)
              navigator.geolocation.clearWatch(watch)
              return
            }
            setDetail("The last update did not reach the server. It will try again.")
          })
      },
      (error) => {
        if (error.code === error.PERMISSION_DENIED) {
          setState("denied")
          setDetail("Location permission was denied. Sharing is off.")
          void post("/driver/tracking", { enabled: false }).catch(() => undefined)
          return
        }
        setState("waiting")
        setDetail("No usable fix yet. Keep the page open.")
      },
      { enableHighAccuracy: true, maximumAge: 10_000, timeout: 20_000 },
    )
    const onHide = () => void keepaliveOff()
    window.addEventListener("pagehide", onHide)
    return () => {
      window.removeEventListener("pagehide", onHide)
      navigator.geolocation.clearWatch(watch)
      void post("/driver/tracking", { enabled: false }).catch(() => undefined)
    }
  }, [active])

  return { state, detail }
}
