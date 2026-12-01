import { useEffect, useState } from "react"
import { api } from "../../lib/api.ts"
import { OperationsFrame } from "../../operations/Frame.tsx"
import { Message, StatusPill } from "../../operations/ui.tsx"

type CrewMember = { worker_id: string; crew_role: string }
type VehicleRow = {
  id: string
  synthetic_code: string
  category_code: string
  availability: string
  capacity: number
  capacity_unit: string
  capacity_provenance: string
  current_load: number
  waste_streams: string[]
  required_driver_role: string
  required_helper_count: number
  crew: CrewMember[]
  provenance: string
}

export function FleetPage() {
  return (
    <OperationsFrame title="Fleet">
      {(scenarioId) => <FleetTable scenarioId={scenarioId} />}
    </OperationsFrame>
  )
}

function FleetTable({ scenarioId }: { scenarioId: string }) {
  const [rows, setRows] = useState<VehicleRow[]>([])
  const [category, setCategory] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    api<VehicleRow[]>(`/fleet?scenario_id=${scenarioId}`)
      .then((body) => {
        if (active) setRows(body)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Fleet records could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [scenarioId])

  async function release(vehicle: VehicleRow) {
    setError(null)
    setNotice(null)
    try {
      for (const member of vehicle.crew) {
        await api(`/fleet/${vehicle.id}/crew/${member.worker_id}`, { method: "DELETE" })
      }
      setRows((current) => current.map((row) => (row.id === vehicle.id ? { ...row, crew: [] } : row)))
      setNotice(`Crew released from ${vehicle.synthetic_code}.`)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The crew was not released.")
    }
  }

  async function setAvailability(vehicle: VehicleRow, availability: "available" | "unavailable") {
    setError(null)
    setNotice(null)
    try {
      await api(`/fleet/${vehicle.id}`, {
        method: "PATCH",
        body: JSON.stringify({ availability }),
      })
      setRows((current) => current.map((row) => (row.id === vehicle.id ? { ...row, availability } : row)))
      setNotice(`Availability saved for ${vehicle.synthetic_code}.`)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Availability was not changed.")
    }
  }

  const categories = ["", ...Array.from(new Set(rows.map((row) => row.category_code)))]
  const visible = rows.filter((row) => !category || row.category_code === category)

  return (
    <div className="grid gap-3">
      <label className="grid w-fit gap-1 text-sm">
        Vehicle category
        <select value={category} onChange={(event) => setCategory(event.target.value)}>
          {categories.map((item) => (
            <option key={item || "all"} value={item}>
              {item || "All categories"}
            </option>
          ))}
        </select>
      </label>
      {error ? <Message tone="error">{error}</Message> : null}
      {notice ? <Message tone="ok">{notice}</Message> : null}
      {visible.length === 0 ? (
        <p className="text-sm text-teal">This scenario has no simulated vehicles.</p>
      ) : (
        <div className="surface app-table-wrap">
          <table className="app-table min-w-[52rem]">
            <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">
              Simulated fleet for the selected scenario
            </caption>
            <thead className="text-xs uppercase tracking-wide text-teal">
              <tr>
                <th className="px-3 py-2">Vehicle</th>
                <th className="px-3 py-2">Capacity</th>
                <th className="px-3 py-2">Streams</th>
                <th className="px-3 py-2">Crew</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <tr key={row.id} className="border-t border-forest/10">
                  <td className="px-3 py-2" data-label="Vehicle">
                    <span className="block text-xs uppercase tracking-wide text-teal">
                      {row.category_code.includes("compactor") ? "Compactor truck" : "Auto-tipper"}
                    </span>
                    <span className="block font-semibold">{row.synthetic_code}</span>
                    <span className="text-xs text-teal">{row.category_code} · {row.provenance}</span>
                  </td>
                  <td className="px-3 py-2" data-label="Capacity">
                    {row.current_load} / {row.capacity} {row.capacity_unit}
                    <span className="block text-xs text-teal">{row.capacity_provenance}</span>
                  </td>
                  <td className="px-3 py-2" data-label="Streams">{row.waste_streams.join(", ")}</td>
                  <td className="px-3 py-2" data-label="Crew">
                    {row.crew.length === 0
                      ? "No crew"
                      : `${row.crew.length} assigned · driver ${row.required_driver_role} · helpers ${row.required_helper_count}`}
                  </td>
                  <td className="px-3 py-2" data-label="Status">
                    <StatusPill value={row.availability} />
                  </td>
                  <td className="px-3 py-2" data-label="Action">
                    <div className="flex flex-wrap gap-2">
                      {row.crew.length > 0 ? (
                        <button className="rounded-full border border-forest/20 px-3 py-1" type="button" onClick={() => void release(row)}>
                          Release crew from {row.synthetic_code}
                        </button>
                      ) : null}
                      <button
                        className="rounded-full border border-forest/20 px-3 py-1"
                        type="button"
                        onClick={() =>
                          void setAvailability(row, row.availability === "available" ? "unavailable" : "available")
                        }
                      >
                        {row.availability === "available"
                          ? `Mark ${row.synthetic_code} unavailable`
                          : `Mark ${row.synthetic_code} available`}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
