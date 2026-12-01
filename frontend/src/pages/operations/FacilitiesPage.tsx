import { useEffect, useState } from "react"
import { api } from "../../lib/api.ts"
import { OperationsFrame } from "../../operations/Frame.tsx"
import { Message, StatusPill } from "../../operations/ui.tsx"

type FacilityRow = {
  id: string
  synthetic_code: string
  name: string
  category: string
  provenance: string
  availability: string
  geometry_type: string
  geometry_missing: boolean
  accepted_streams: string[]
  operating_note: string | null
}

export function FacilitiesPage() {
  return (
    <OperationsFrame title="Facilities">
      {(scenarioId) => <FacilityTable scenarioId={scenarioId} />}
    </OperationsFrame>
  )
}

function FacilityTable({ scenarioId }: { scenarioId: string }) {
  const [rows, setRows] = useState<FacilityRow[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    api<FacilityRow[]>(`/facilities?scenario_id=${scenarioId}`)
      .then((body) => {
        if (active) setRows(body)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Facilities could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [scenarioId])

  if (error) return <Message tone="error">{error}</Message>
  if (rows.length === 0) return <p className="text-sm text-teal">This scenario has no facilities.</p>
  return (
    <div className="surface app-table-wrap">
      <table className="app-table min-w-[40rem]">
        <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">
          Simulated facilities. These are not named Bengaluru plants.
        </caption>
        <thead className="text-xs uppercase tracking-wide text-teal">
          <tr>
            <th className="px-3 py-2">Facility</th>
            <th className="px-3 py-2">Accepts</th>
            <th className="px-3 py-2">Geometry</th>
            <th className="px-3 py-2">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} className="border-t border-forest/10">
              <td className="px-3 py-2" data-label="Facility">
                <span className="block font-semibold">{row.name}</span>
                <span className="text-xs text-teal">
                  {row.synthetic_code} · {row.category} · {row.provenance}
                </span>
              </td>
              <td className="px-3 py-2" data-label="Accepts">{row.accepted_streams.join(", ")}</td>
              <td className="px-3 py-2" data-label="Geometry">{row.geometry_missing ? "None stored" : row.geometry_type}</td>
              <td className="px-3 py-2" data-label="Status">
                <StatusPill value={row.availability} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
