import { useEffect, useState } from "react"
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
      {(scenarioId) => <SummaryPanel scenarioId={scenarioId} />}
    </OperationsFrame>
  )
}

function SummaryPanel({ scenarioId }: { scenarioId: string }) {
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
          <div key={metric.key} className="rounded-2xl bg-white px-4 py-3">
            <dt className="text-xs uppercase tracking-wide text-teal">{metric.label}</dt>
            <dd className="mt-1 text-2xl text-forest" data-testid={metric.key}>
              {summary[metric.key]}
            </dd>
          </div>
        ))}
      </dl>
      <div className="rounded-2xl bg-white px-4 py-3">
        <h2 className="text-lg text-forest">Available workers by role</h2>
        <ul className="mt-2 grid gap-1 text-sm">
          {Object.keys(summary.available_by_role).length === 0 ? (
            <li>No available workers are stored for this scenario.</li>
          ) : (
            Object.entries(summary.available_by_role).map(([role, count]) => (
              <li key={role}>
                {role}: {count}
              </li>
            ))
          )}
        </ul>
      </div>
    </div>
  )
}
