import { useEffect } from "react"
import { Link } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { greeting, when } from "../../lib/format.ts"
import type { Overview } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Card, ErrorNote, Hero, Loading, Stat } from "../../ui/ui.tsx"
import { DayBoard } from "./DayBoard.tsx"

type FleetPoint = {
  vehicle_id: string
  registration: string | null
  driver_name: string | null
  latitude: number | null
  longitude: number | null
  recorded_at: string | null
  state: "live" | "stale" | "offline" | "tracking_disabled" | "waiting"
  low_accuracy: boolean
}

const STATE_LABEL: Record<FleetPoint["state"], string> = {
  live: "Live",
  stale: "Stale",
  offline: "Offline",
  tracking_disabled: "Tracking off",
  waiting: "Waiting for a fix",
}

type Alert = { text: string; action: string; to: string; tone: "bad" | "warn" | "info" }

export function SupervisorToday() {
  const auth = useAuth()
  const overview = useApi<Overview>("/overview")
  const o = overview.data

  const alerts: Alert[] = []
  if (o) {
    const s = (n: number) => (n > 1 ? "s" : "")
    if (o.jobs_to_reassign) alerts.push({ text: `${o.jobs_to_reassign} cleanup${s(o.jobs_to_reassign)} need a new worker or vehicle`, action: "Reassign", to: "/app/supervisor/jobs", tone: "bad" })
    if (o.vehicle_problems) alerts.push({ text: `${o.vehicle_problems} vehicle problem${s(o.vehicle_problems)} reported`, action: "View", to: "/app/supervisor/team", tone: "bad" })
    if (o.jobs_to_approve) alerts.push({ text: `${o.jobs_to_approve} finished cleanup${s(o.jobs_to_approve)} to approve`, action: "Review", to: "/app/supervisor/jobs", tone: "info" })
    if (o.new_reports) alerts.push({ text: `${o.new_reports} new report${s(o.new_reports)} to review`, action: "Open", to: "/app/supervisor/reports", tone: "warn" })
  }
  const waiting = alerts.length

  return (
    <section className="page-in mx-auto grid w-full max-w-5xl gap-6">
      <Hero
        eyebrow="Today"
        title={greeting(auth.account?.displayName)}
        text={o ? (waiting ? `${waiting} thing${waiting > 1 ? "s" : ""} need${waiting > 1 ? "" : "s"} you. Start at the top.` : "All caught up. Nice work.") : "Getting today's picture…"}
      >
        <div className="flex flex-wrap gap-2">
          <Link to="/app/supervisor/reports" className="btn btn-primary">
            Review reports <span className="arrow">→</span>
          </Link>
          <Link to="/app/supervisor/team" className="btn btn-ghost">
            Who's on duty
          </Link>
        </div>
      </Hero>

      {overview.loading && !o ? <Loading rows={2} /> : null}
      {overview.error ? <ErrorNote message={overview.error} onRetry={overview.reload} /> : null}
      {o ? (
        <>
          <div className="grid gap-2">
            <h2 className="text-lg font-extrabold">Needs you</h2>
            {alerts.length === 0 ? (
              <div className="card flex items-center gap-3 p-4">
                <span className="grid h-10 w-10 place-items-center rounded-full bg-good-bg text-lg text-good">✓</span>
                <span className="font-bold">Nothing waiting. New reports will appear here.</span>
              </div>
            ) : (
              <div className="stagger grid gap-2">
                {alerts.map((alert) => (
                  <Link key={alert.text} to={alert.to} className="card card-link flex items-center justify-between gap-3 p-3.5 pl-4">
                    <span className="flex min-w-0 items-center gap-3">
                      <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${alert.tone === "bad" ? "bg-bad" : alert.tone === "warn" ? "bg-warn" : "bg-info"}`} aria-hidden="true" />
                      <span className="font-bold">{alert.text}</span>
                    </span>
                    <span className={`badge shrink-0 tone-${alert.tone}`}>
                      {alert.action} <span className="arrow">→</span>
                    </span>
                  </Link>
                ))}
              </div>
            )}
          </div>
          <div className="stagger grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="New reports" value={o.new_reports} to="/app/supervisor/reports" tone="warn" />
            <Stat label="Cleanups in progress" value={o.jobs_open} to="/app/supervisor/jobs" tone="info" />
            <Stat label="Cleaned today" value={o.done_today} tone="good" />
            <Stat label="Workers on duty" value={o.workers_on_duty} to="/app/supervisor/team" />
          </div>
          <DayBoard />
          <LiveFleet />
        </>
      ) : null}
    </section>
  )
}

function LiveFleet() {
  const fleet = useApi<FleetPoint[]>("/fleet/locations")
  const { reload } = fleet
  useEffect(() => {
    const timer = window.setInterval(() => reload(), 12_000)
    return () => window.clearInterval(timer)
  }, [reload])
  const points = (fleet.data ?? []).filter((item) => item.latitude != null && item.longitude != null)
  return (
    <Card className="grid gap-3">
      <h2 className="text-lg font-extrabold">Vehicles</h2>
      {points.length ? (
        <MapView className="h-72" points={points.map((item) => ({ id: item.vehicle_id, lat: item.latitude!, lng: item.longitude!, label: item.registration ?? "•", title: STATE_LABEL[item.state] }))} />
      ) : (
        <p className="text-sm text-muted">No vehicle is sharing its location right now. Drivers share from their route page while on duty.</p>
      )}
      <ul className="grid gap-1 text-sm">
        {(fleet.data ?? []).map((item) => (
          <li key={item.vehicle_id}>
            <span className="font-bold">{item.registration ?? "Vehicle"}</span>
            {item.driver_name ? ` · ${item.driver_name}` : ""} · {STATE_LABEL[item.state]}
            {item.recorded_at ? ` · last update ${when(item.recorded_at)}` : ""}
            {item.low_accuracy ? " · approximate" : ""}
          </li>
        ))}
      </ul>
    </Card>
  )
}
