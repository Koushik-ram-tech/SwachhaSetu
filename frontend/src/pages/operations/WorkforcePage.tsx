import { useEffect, useState } from "react"
import { api } from "../../lib/api.ts"
import { OperationsFrame } from "../../operations/Frame.tsx"
import { Message, StatusPill } from "../../operations/ui.tsx"

type WorkerRow = {
  id: string
  synthetic_code: string
  display_name: string
  worker_role: string
  availability: string
  attendance: string | null
  qualifications: string[]
  starts_at: string | null
  ends_at: string | null
  rest_minutes: number | null
  provenance: string
}

export function WorkforcePage() {
  return (
    <OperationsFrame title="Workforce">
      {(scenarioId) => <WorkforceTable scenarioId={scenarioId} />}
    </OperationsFrame>
  )
}

function WorkforceTable({ scenarioId }: { scenarioId: string }) {
  const [rows, setRows] = useState<WorkerRow[]>([])
  const [role, setRole] = useState("")
  const [query, setQuery] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    const filter = role ? `&role=${encodeURIComponent(role)}` : ""
    api<WorkerRow[]>(`/workforce?scenario_id=${scenarioId}${filter}`)
      .then((body) => {
        if (active) setRows(body)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Workforce records could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [scenarioId, role])

  async function mark(worker: WorkerRow, status: "present" | "absent") {
    setError(null)
    setNotice(null)
    try {
      await api(`/workforce/${worker.id}/attendance`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      })
      setRows((current) => current.map((row) => (row.id === worker.id ? { ...row, attendance: status } : row)))
      setNotice(`Attendance saved for ${worker.display_name}.`)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Attendance was not changed.")
    }
  }

  const visible = rows.filter((row) =>
    `${row.synthetic_code} ${row.display_name} ${row.worker_role}`.toLowerCase().includes(query.toLowerCase()),
  )
  const roles = ["", "pourakarmika", "auto_tipper_driver", "auto_tipper_helper", "compactor_driver", "compactor_helper", "supervisor"]

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap gap-3">
        <label className="grid gap-1 text-sm">
          Role
          <select className="rounded-xl border border-forest/20 bg-white px-3 py-2" value={role} onChange={(event) => setRole(event.target.value)}>
            {roles.map((item) => (
              <option key={item || "all"} value={item}>
                {item || "All roles"}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm">
          Search
          <input className="rounded-xl border border-forest/20 bg-white px-3 py-2" value={query} onChange={(event) => setQuery(event.target.value)} />
        </label>
      </div>
      <SchedulePanel scenarioId={scenarioId} />
      {error ? <Message tone="error">{error}</Message> : null}
      {notice ? <Message tone="ok">{notice}</Message> : null}
      {visible.length === 0 ? (
        <p className="text-sm text-teal">No simulated workers match this filter.</p>
      ) : (
        <div className="surface app-table-wrap">
          <table className="app-table min-w-[48rem]">
            <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">
              Simulated workforce for the selected scenario
            </caption>
            <thead className="text-xs uppercase tracking-wide text-teal">
              <tr>
                <th className="px-3 py-2">Worker</th>
                <th className="px-3 py-2">Role</th>
                <th className="px-3 py-2">Attendance</th>
                <th className="px-3 py-2">Shift</th>
                <th className="px-3 py-2">Qualification</th>
                <th className="px-3 py-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <tr key={row.id} className="border-t border-forest/10">
                  <td className="px-3 py-2" data-label="Worker">
                    <span className="block font-semibold">{row.display_name}</span>
                    <span className="text-xs text-teal">{row.synthetic_code} · {row.provenance}</span>
                  </td>
                  <td className="px-3 py-2" data-label="Role">{row.worker_role}</td>
                  <td className="px-3 py-2" data-label="Attendance">
                    <StatusPill value={row.attendance ?? "unrecorded"} />
                  </td>
                  <td className="px-3 py-2" data-label="Shift">
                    {row.starts_at ? `${row.starts_at} – ${row.ends_at} · rest ${row.rest_minutes} min` : "No shift"}
                  </td>
                  <td className="px-3 py-2" data-label="Qualification">{row.qualifications.join(", ")}</td>
                  <td className="px-3 py-2" data-label="Action">
                    <button
                      className="rounded-full border border-forest/20 px-3 py-1"
                      type="button"
                      onClick={() => void mark(row, row.attendance === "absent" ? "present" : "absent")}
                    >
                      {row.attendance === "absent"
                        ? `Mark ${row.display_name} present`
                        : `Mark ${row.display_name} absent`}
                    </button>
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

function SchedulePanel({ scenarioId }: { scenarioId: string }) {
  const [rows, setRows] = useState<{ worker_id: string; task_id: string; start_min: number; end_min: number; kind: string }[]>([])
  const [note, setNote] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    api<{ plan_id: string; method: string }[]>(`/optimization/scenarios/${scenarioId}/runs`)
      .then((runs) => {
        const proposed = runs.find((run) => run.method === "proposed")
        if (!proposed) return null
        return api<{ assignments: { worker_id: string; task_id: string; start_min: number; end_min: number; kind: string }[] }>(
          `/optimization/plans/${proposed.plan_id}`,
        )
      })
      .then((plan) => {
        if (!active) return
        setRows(plan?.assignments ?? [])
        setNote(plan ? "Scheduled minutes come from the stored plan. Attendance is not utilization." : null)
      })
      .catch(() => {
        if (active) setNote(null)
      })
    return () => {
      active = false
    }
  }, [scenarioId])

  if (rows.length === 0) return <p className="text-sm text-teal">No optimization assignment is stored for this scenario.</p>
  const minutes = new Map<string, number>()
  for (const row of rows) minutes.set(row.worker_id, (minutes.get(row.worker_id) ?? 0) + (row.end_min - row.start_min))
  return (
    <div className="surface app-table-wrap">
      <table className="app-table">
        <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">
          Optimization assignments. Utilization is scheduled minutes against the scenario shift, not attendance.
        </caption>
        <thead className="text-xs uppercase tracking-wide text-teal">
          <tr>
            <th className="px-3 py-2">Worker</th>
            <th className="px-3 py-2">Task</th>
            <th className="px-3 py-2">Interval</th>
            <th className="px-3 py-2">Kind</th>
            <th className="px-3 py-2">Scheduled min</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={`${row.worker_id}-${row.task_id}-${row.start_min}`} className="border-t border-forest/10">
              <td className="px-3 py-2">{row.worker_id}</td>
              <td className="px-3 py-2">{row.task_id}</td>
              <td className="px-3 py-2">{row.start_min}–{row.end_min}</td>
              <td className="px-3 py-2">{row.kind}</td>
              <td className="px-3 py-2">{minutes.get(row.worker_id)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {note ? <p className="px-4 py-3 text-xs text-teal">{note}</p> : null}
    </div>
  )
}
