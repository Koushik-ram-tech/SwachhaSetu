import { useEffect, useState } from "react"
import { api } from "../../lib/api.ts"
import { OperationsFrame } from "../../operations/Frame.tsx"
import { Message, StatusPill } from "../../operations/ui.tsx"

type TaskRow = {
  id: string
  task_key: string
  category: string
  mandatory: boolean
  earliest_at: string
  latest_at: string
  duration_minutes: number
  estimated_quantity: number | null
  waste_stream: string | null
  block_code: string | null
  provenance: string
  status: string
  geometry_missing: boolean
}

const categories = ["", "household_collection", "street_sweeping", "street_cleaning", "roadside_cleanup", "primary_unloading", "secondary_transport"]

export function TasksPage() {
  return (
    <OperationsFrame title="Collection tasks">
      {(scenarioId) => <TaskTable scenarioId={scenarioId} />}
    </OperationsFrame>
  )
}

function TaskTable({ scenarioId }: { scenarioId: string }) {
  const [rows, setRows] = useState<TaskRow[]>([])
  const [category, setCategory] = useState("")
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    const filter = category ? `&category=${encodeURIComponent(category)}` : ""
    api<TaskRow[]>(`/tasks?scenario_id=${scenarioId}${filter}`)
      .then((body) => {
        if (active) setRows(body)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Tasks could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [scenarioId, category])

  return (
    <div className="grid gap-3">
      <label className="grid w-fit gap-1 text-sm">
        Task category
        <select className="rounded-xl border border-forest/20 bg-white px-3 py-2" value={category} onChange={(event) => setCategory(event.target.value)}>
          {categories.map((item) => (
            <option key={item || "all"} value={item}>
              {item || "All categories"}
            </option>
          ))}
        </select>
      </label>
      {error ? <Message tone="error">{error}</Message> : null}
      {rows.length === 0 ? (
        <p className="text-sm text-teal">This scenario has no routine tasks. Reset days stay empty until they are generated again.</p>
      ) : (
        <div className="surface app-table-wrap">
          <table className="app-table min-w-[48rem]">
            <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">
              Routine tasks generated for the selected scenario
            </caption>
            <thead className="text-xs uppercase tracking-wide text-teal">
              <tr>
                <th className="px-3 py-2">Task</th>
                <th className="px-3 py-2">Block</th>
                <th className="px-3 py-2">Window</th>
                <th className="px-3 py-2">Class</th>
                <th className="px-3 py-2">Quantity</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="border-t border-forest/10">
                  <td className="px-3 py-2" data-label="Task">
                    <span className="block font-semibold">{row.category}</span>
                    <span className="text-xs text-teal">{row.task_key} · {row.provenance}</span>
                  </td>
                  <td className="px-3 py-2" data-label="Block">
                    {row.block_code ?? "Ward task"}
                    {row.geometry_missing ? <span className="block text-xs text-teal">No geometry</span> : null}
                  </td>
                  <td className="px-3 py-2" data-label="Window">
                    {row.duration_minutes} min
                    <span className="block text-xs text-teal">{row.waste_stream ?? "No stream"}</span>
                  </td>
                  <td className="px-3 py-2" data-label="Class">
                    <StatusPill value={row.mandatory ? "mandatory" : "optional"} />
                  </td>
                  <td className="px-3 py-2" data-label="Quantity">{row.estimated_quantity === null ? "Not estimated" : row.estimated_quantity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
