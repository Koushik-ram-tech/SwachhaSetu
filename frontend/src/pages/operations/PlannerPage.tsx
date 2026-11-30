import { useEffect, useState } from "react"
import { api } from "../../lib/api.ts"
import { OperationsFrame } from "../../operations/Frame.tsx"
import { Message } from "../../operations/ui.tsx"
import { PlanMap } from "./PlanMap.tsx"

type RunSummary = {
  run_id: string
  plan_id: string
  method: string
  solver_status: string
  validator_outcome: string
  status: string
  metrics: Record<string, number | null>
}

type PlanDetail = {
  plan_id: string
  status: string
  method: string
  solver_status: string
  validator_outcome: string
  metrics: Record<string, number | null>
  notes: string[]
  network_kind: string | null
  node_count: number | null
  edge_count: number | null
  attribution: string | null
  network_notes: string | null
  extent: { south: number; west: number; north: number; east: number; label: string } | null
  assignments: { worker_id: string; task_id: string; start_min: number; end_min: number; kind: string }[]
  stops: {
    vehicle_id: string
    sequence: number
    node_id: string
    task_id: string | null
    kind: string
    arrive_min: number
    depart_min: number
    load_after_kg: number
    stream: string | null
    latitude: number | null
    longitude: number | null
  }[]
  secondary: {
    vehicle_id: string
    source_vehicle_id: string
    stream: string
    quantity_kg: number
    start_min: number
    end_min: number
  }[]
  unserved: { task_id: string; reason: string }[]
  violations: { code: string; detail: string }[]
}

const APPROVABLE = new Set(["feasible", "feasible_with_optional_unserved"])

export function PlannerPage() {
  return (
    <OperationsFrame title="Route planner">
      {(scenarioId) => <Planner scenarioId={scenarioId} />}
    </OperationsFrame>
  )
}

function Planner({ scenarioId }: { scenarioId: string }) {
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [plan, setPlan] = useState<PlanDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true
    api<RunSummary[]>(`/optimization/scenarios/${scenarioId}/runs`)
      .then((body) => {
        if (!active) return
        setRuns(body)
        const latest = body.find((run) => run.method === "proposed") ?? body[0]
        if (latest) return api<PlanDetail>(`/optimization/plans/${latest.plan_id}`)
        return null
      })
      .then((detail) => {
        if (active) setPlan(detail)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Plans could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [scenarioId])

  async function runBenchmark(caseName: string) {
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const body = await api<{ scenario_id: string; runs: { plan_id: string; method: string }[] }>(
        `/optimization/benchmarks/${caseName}`,
        { method: "POST" },
      )
      const proposed = body.runs.find((run) => run.method === "proposed") ?? body.runs[0]
      const detail = await api<PlanDetail>(`/optimization/plans/${proposed.plan_id}`)
      setPlan(detail)
      const listed = await api<RunSummary[]>(`/optimization/scenarios/${body.scenario_id}/runs`)
      setRuns(listed)
      setNotice("Optimization finished. The result is a simulated plan, not a dispatch to municipal staff.")
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Optimization did not finish.")
    } finally {
      setBusy(false)
    }
  }

  async function approve() {
    if (!plan) return
    setError(null)
    try {
      await api(`/optimization/plans/${plan.plan_id}/approve`, { method: "POST" })
      setPlan({ ...plan, status: "approved" })
      setNotice("Plan approved for this simulated scenario.")
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The plan was not approved.")
    }
  }

  const canApprove = Boolean(plan && plan.status === "proposed" && APPROVABLE.has(plan.validator_outcome))

  return (
    <div className="grid gap-4">
      <p className="text-sm leading-6 text-teal">
        Plans are simulated research outputs. They are not sent to sanitation workers or drivers.
        The map extent is an approximate study box, not an official ward boundary.
      </p>
      <div className="flex flex-wrap gap-2">
        <button className="rounded-full bg-forest px-4 py-2 text-sm text-white disabled:opacity-60" type="button" disabled={busy} onClick={() => void runBenchmark("hand-checked")}>
          {busy ? "Solving…" : "Run hand-checked benchmark"}
        </button>
        <button className="rounded-full border border-forest/20 px-4 py-2 text-sm disabled:opacity-60" type="button" disabled={busy} onClick={() => void runBenchmark("pilot")}>
          Run pilot research scenario
        </button>
        <button className="rounded-full border border-forest/20 px-4 py-2 text-sm disabled:opacity-60" type="button" disabled={busy} onClick={() => void runBenchmark("shortage")}>
          Run resource-shortage scenario
        </button>
      </div>
      {error ? <Message tone="error">{error}</Message> : null}
      {notice ? <Message tone="ok">{notice}</Message> : null}
      {runs.length === 0 ? <p className="text-sm text-teal">No optimization run is stored for this scenario.</p> : null}
      {runs.length > 0 ? (
        <div className="overflow-x-auto rounded-2xl bg-white">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">Stored runs for this scenario</caption>
            <thead className="text-xs uppercase tracking-wide text-teal">
              <tr>
                <th className="px-3 py-2">Method</th>
                <th className="px-3 py-2">Solver</th>
                <th className="px-3 py-2">Validator</th>
                <th className="px-3 py-2">Primary distance m</th>
                <th className="px-3 py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => (
                <tr key={run.plan_id} className="border-t border-forest/10">
                  <td className="px-3 py-2">{run.method}</td>
                  <td className="px-3 py-2">{run.solver_status}</td>
                  <td className="px-3 py-2">{run.validator_outcome}</td>
                  <td className="px-3 py-2">{run.metrics?.primary_distance_m ?? "—"}</td>
                  <td className="px-3 py-2">{run.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {plan ? <PlanBody plan={plan} canApprove={canApprove} onApprove={() => void approve()} /> : null}
    </div>
  )
}

function PlanBody({ plan, canApprove, onApprove }: { plan: PlanDetail; canApprove: boolean; onApprove: () => void }) {
  const distance = plan.metrics?.primary_distance_m
  const travel = plan.metrics?.primary_travel_min
  return (
    <div className="grid gap-4">
      <div className="rounded-2xl bg-white p-4 text-sm leading-6">
        <p>
          Result <span className="font-semibold">{plan.validator_outcome}</span> · solver {plan.solver_status} · plan {plan.status}
        </p>
        <p>
          Network {plan.network_kind ?? "unknown"} · {plan.node_count ?? "?"} nodes · {plan.edge_count ?? "?"} edges
        </p>
        <p>Primary distance {distance ?? "—"} m · primary travel {travel ?? "—"} min. These are estimates, not measured traffic.</p>
        {plan.network_notes ? <p className="text-teal">{plan.network_notes}</p> : null}
        {!canApprove ? <p className="text-teal">Approval stays off unless this plan is a current feasible result.</p> : null}
        <button className="mt-3 rounded-full bg-forest px-4 py-2 text-white disabled:opacity-50" type="button" disabled={!canApprove} onClick={onApprove}>
          Approve plan
        </button>
      </div>
      <PlanMap stops={plan.stops} extent={plan.extent} networkKind={plan.network_kind} />
      <SimpleTable
        title="Worker assignments"
        rows={plan.assignments.map((row) => [row.worker_id, row.kind, row.task_id, String(row.start_min), String(row.end_min)])}
        columns={["Worker", "Kind", "Task", "Start min", "End min"]}
        empty="No worker assignment was stored."
      />
      <SimpleTable
        title="Vehicle stops"
        rows={plan.stops.map((row) => [row.vehicle_id, String(row.sequence), row.node_id, row.kind, String(row.arrive_min), String(row.depart_min), String(row.load_after_kg), row.stream ?? ""])}
        columns={["Vehicle", "Sequence", "Node", "Kind", "Arrive", "Depart", "Load kg", "Stream"]}
        empty="No vehicle stop was stored."
      />
      <SimpleTable
        title="Secondary transportation"
        rows={plan.secondary.map((row) => [row.vehicle_id, row.source_vehicle_id, row.stream, String(row.quantity_kg), String(row.start_min), String(row.end_min)])}
        columns={["Compactor", "From vehicle", "Stream", "Kg", "Start", "End"]}
        empty="No secondary haul was stored."
      />
      <SimpleTable
        title="Unserved tasks"
        rows={plan.unserved.map((row) => [row.task_id, row.reason])}
        columns={["Task", "Reason"]}
        empty="No unserved task was reported."
      />
      <SimpleTable
        title="Validator results"
        rows={plan.violations.map((row) => [row.code, row.detail])}
        columns={["Code", "Detail"]}
        empty="The validator reported no violation."
      />
    </div>
  )
}

function SimpleTable({ title, columns, rows, empty }: { title: string; columns: string[]; rows: string[][]; empty: string }) {
  if (rows.length === 0) return <p className="text-sm text-teal">{title}: {empty}</p>
  return (
    <div className="overflow-x-auto rounded-2xl bg-white">
      <table className="w-full text-left text-sm">
        <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">{title}</caption>
        <thead className="text-xs uppercase tracking-wide text-teal">
          <tr>
            {columns.map((column) => (
              <th key={column} className="px-3 py-2">{column}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={`${title}-${index}`} className="border-t border-forest/10">
              {row.map((cell, cellIndex) => (
                <td key={cellIndex} className="px-3 py-2">{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
