import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { api } from "../../lib/api.ts"
import { OperationsFrame } from "../../operations/Frame.tsx"
import { Message } from "../../operations/ui.tsx"

type Summary = {
  code: string
  scenario_date: string
  time_zone: string
  label: string
  simulated_workers: number
  available_by_role: Record<string, number>
  absent_workers: number
  available_auto_tippers: number
  available_compactors: number
  vehicles_unavailable: number
  routine_tasks: number
  mandatory_tasks: number
  optional_tasks: number
  pending_secondary_loads: number
}

const metrics: { key: "simulated_workers" | "absent_workers" | "available_auto_tippers" | "available_compactors" | "vehicles_unavailable" | "routine_tasks" | "mandatory_tasks" | "optional_tasks" | "pending_secondary_loads"; label: string }[] = [
  { key: "simulated_workers", label: "Simulated workers" },
  { key: "absent_workers", label: "Absent workers" },
  { key: "available_auto_tippers", label: "Available auto-tippers" },
  { key: "available_compactors", label: "Available compactors" },
  { key: "vehicles_unavailable", label: "Vehicles unavailable" },
  { key: "routine_tasks", label: "Routine tasks" },
  { key: "mandatory_tasks", label: "Mandatory tasks" },
  { key: "optional_tasks", label: "Optional tasks" },
  { key: "pending_secondary_loads", label: "Pending secondary loads" },
]

export function OperationsHome({ title }: { title: string }) {
  return (
    <OperationsFrame title={title}>
      {(scenarioId) => <SummaryPanel scenarioId={scenarioId} title={title} />}
    </OperationsFrame>
  )
}

function SummaryPanel({ scenarioId, title }: { scenarioId: string; title: string }) {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    api<Summary>(`/operations/summary?scenario_id=${scenarioId}`)
      .then((body) => {
        if (active) setSummary(body)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "The summary could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [scenarioId])

  if (error) return <Message tone="error">{error}</Message>
  if (!summary) return <p className="text-sm text-teal">Loading the selected scenario…</p>
  return (
    <div className="grid gap-4">
      <p className="text-sm text-teal">
        These figures are {summary.label} records for {summary.code} on {summary.scenario_date} ({summary.time_zone}).
        They are not historical ward totals and they are not a route result.
      </p>
      <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {metrics.map((metric) => (
          <div key={metric.key} className="surface app-metric">
            <dt className="text-sm text-teal">{metric.label}</dt>
            <dd data-testid={metric.key}>
              <b>{summary[metric.key]}</b>
            </dd>
          </div>
        ))}
      </dl>
      {title === "Supervisor overview" ? (
        <div className="flex flex-wrap gap-3">
          <Link to="/app/supervisor/complaints" className="btn btn-primary w-fit">
            Review complaints
          </Link>
          <Link to="/app/supervisor/planner" className="btn btn-ghost w-fit">
            Continue to planning
          </Link>
        </div>
      ) : null}
      <div className="surface px-4 py-4">
        <h2 className="text-lg text-forest">Available workers by role</h2>
        <ul className="mt-2 grid gap-1 text-sm">
          {Object.keys(summary.available_by_role).length === 0 ? (
            <li>No available workers are stored for this scenario.</li>
          ) : (
            Object.entries(summary.available_by_role).map(([role, count]) => (
              <li key={role} className="flex justify-between gap-3 border-t border-forest/10 py-2">
                <span>{role}</span>
                <span className="font-semibold">{count}</span>
              </li>
            ))
          )}
        </ul>
      </div>
    </div>
  )
}
