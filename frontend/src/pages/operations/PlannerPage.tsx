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
    reposition_from?: string | null
    reposition_minutes?: number
    reposition_distance_m?: number
  }[]
  unserved: { task_id: string; reason: string }[]
  violations: { code: string; detail: string }[]
  stale?: boolean
  route_legs?: { vehicle_id: string; label: string; coordinates: [number, number][] }[]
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
  const [readiness, setReadiness] = useState<string>("Readiness has not been checked.")

  useEffect(() => {
    let active = true
    api<RunSummary[]>(`/optimization/scenarios/${scenarioId}/runs`)
      .then((body) => {
        if (!active) return
        setRuns(body)
        const latest = body.find((run) => run.method === "proposed") ?? body[0]
        if (latest) return api<PlanDetail>(`/optimization/plans/${latest.plan_id}`)
        return null as PlanDetail | null
      })
      .then((detail) => {
        if (active) setPlan(detail ?? null)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Plans could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [scenarioId])

  async function createRoadDemo() {
    setBusy(true)
    setError(null)
    try {
      const body = await api<{ scenario_id: string }>("/optimization/road-demo", { method: "POST" })
      sessionStorage.setItem("swachhasetu.scenario", body.scenario_id)
      window.location.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The road scenario was not created.")
      setBusy(false)
    }
  }

  async function createDemo() {
    setBusy(true)
    setError(null)
    try {
      const body = await api<{ scenario_id: string }>("/optimization/operational-demo", { method: "POST" })
      sessionStorage.setItem("swachhasetu.scenario", body.scenario_id)
      window.location.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The simulated scenario was not created.")
      setBusy(false)
    }
  }

  async function checkReadiness() {
    setBusy(true)
    setError(null)
    try {
      const body = await api<{ ready: boolean; errors: { code: string; detail: string }[] }>(
        `/optimization/scenarios/${scenarioId}/readiness`,
      )
      setReadiness(body.ready ? "This scenario is ready to solve." : body.errors.map((item) => `${item.code} (${item.detail})`).join("; "))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Readiness could not be checked.")
    } finally {
      setBusy(false)
    }
  }

  async function prepare() {
    setBusy(true)
    setError(null)
    try {
      const body = await api<{ ready: boolean; errors: { code: string; detail: string }[]; assumption_version: string }>(
        `/optimization/scenarios/${scenarioId}/prepare`,
        { method: "POST" },
      )
      setReadiness(
        body.ready
          ? `Preparation ${body.assumption_version} recorded synthetic demand and grid locations. Original tasks were kept.`
          : body.errors.map((item) => `${item.code} (${item.detail})`).join("; "),
      )
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Preparation did not finish.")
    } finally {
      setBusy(false)
    }
  }

  async function generate() {
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const body = await api<{ plan_id: string }>(`/optimization/scenarios/${scenarioId}/solve`, { method: "POST" })
      const detail = await api<PlanDetail>(`/optimization/plans/${body.plan_id}`)
      setPlan(detail)
      setRuns(await api<RunSummary[]>(`/optimization/scenarios/${scenarioId}/runs`))
      setNotice("Optimization finished. The result is a simulated plan, not a dispatch to municipal staff.")
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Optimization did not finish.")
    } finally {
      setBusy(false)
    }
  }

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
      <ol className="grid gap-1 text-sm text-teal sm:grid-cols-3">
        <li>1. Check readiness</li>
        <li>2. Generate a plan</li>
        <li>3. Inspect and approve if current and feasible</li>
      </ol>
      <div className="surface grid gap-3 p-4">
        <p className="text-sm font-semibold text-forest">Build a plan</p>
        <div className="flex flex-wrap gap-2">
          <button className="btn btn-line disabled:opacity-60" type="button" disabled={busy || !scenarioId} onClick={() => void checkReadiness()}>
            Check readiness
          </button>
          <button className="btn btn-line disabled:opacity-60" type="button" disabled={busy || !scenarioId} onClick={() => void prepare()}>
            Prepare inputs
          </button>
          <button className="btn btn-primary disabled:opacity-60" type="button" disabled={busy || !scenarioId} onClick={() => void generate()}>
            {busy ? "Solving…" : "Generate plan"}
          </button>
        </div>
        <div className="flex flex-wrap gap-2 border-t border-forest/10 pt-3">
          <button className="btn btn-primary disabled:opacity-60" type="button" disabled={busy} onClick={() => void createDemo()}>
            Create simulated operations scenario
          </button>
          <button className="btn btn-line disabled:opacity-60" type="button" disabled={busy} onClick={() => void createRoadDemo()}>
            Use downloaded road network
          </button>
        </div>
      </div>
      <p className="text-sm text-teal" data-testid="readiness">{readiness}</p>
      <div className="surface grid gap-3 p-4">
        <p className="text-sm font-semibold text-forest">Research scenarios</p>
        <p className="text-xs text-teal">These recreate stored research cases. They do not dispatch staff.</p>
        <div className="flex flex-wrap gap-2">
          <button className="rounded-full border border-forest/20 bg-forest px-4 py-2 text-sm text-white disabled:opacity-60" type="button" disabled={busy} onClick={() => void runBenchmark("hand-checked")}>
            {busy ? "Solving…" : "Run hand-checked benchmark"}
          </button>
          <button className="rounded-full border border-forest/20 px-4 py-2 text-sm disabled:opacity-60" type="button" disabled={busy} onClick={() => void runBenchmark("pilot")}>
            Run pilot research scenario
          </button>
          <button className="rounded-full border border-forest/20 px-4 py-2 text-sm disabled:opacity-60" type="button" disabled={busy} onClick={() => void runBenchmark("shortage")}>
            Run resource-shortage scenario
          </button>
        </div>
      </div>
      {error ? <Message tone="error">{error}</Message> : null}
      {notice ? <Message tone="ok">{notice}</Message> : null}
      {runs.length === 0 ? <p className="text-sm text-teal">No optimization run is stored for this scenario.</p> : null}
      {runs.length > 0 ? (
        <div className="surface app-table-wrap">
          <table className="app-table min-w-[40rem]">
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
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
      <div className="grid gap-4">
      <div className="surface p-4 text-sm leading-6">
        <p>
          Result <span className="font-semibold">{plan.validator_outcome}</span> · solver {plan.solver_status} · plan {plan.status}
        </p>
        <p data-testid="plan-freshness">{plan.stale ? "This plan is stale. Scenario inputs changed after it was generated." : "This plan matches the current scenario inputs."}</p>
        <p>
          Network {plan.network_kind ?? "unknown"} · {plan.node_count ?? "?"} nodes · {plan.edge_count ?? "?"} edges
        </p>
        <p>Primary distance {distance ?? "—"} m · primary travel {travel ?? "—"} min. These are estimates, not measured traffic.</p>
        {plan.network_notes ? <p className="text-teal">{plan.network_notes}</p> : null}
        {!canApprove ? <p className="text-teal">Approval stays off unless this plan is a current feasible result.</p> : null}
        <button className="btn btn-primary mt-3 disabled:opacity-50" type="button" disabled={!canApprove} onClick={onApprove}>
          Approve plan
        </button>
      </div>
      <PlanMap stops={plan.stops} extent={plan.extent} networkKind={plan.network_kind} legs={plan.route_legs ?? []} />
      <StopPlayback stops={plan.stops} />
      </div>
      <div className="grid gap-4">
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
        title="Synchronized cleanup"
        rows={plan.assignments
          .filter((row) => plan.stops.some((stop) => stop.kind === "cleanup" && stop.task_id === row.task_id))
          .map((row) => [row.worker_id, row.task_id, String(row.start_min), String(row.end_min)])}
        columns={["Worker", "Task", "Service start", "Service end"]}
        empty="No synchronized cleanup assignment was stored."
      />
      <SimpleTable
        title="Secondary transportation"
        rows={plan.secondary.map((row) => [
          row.vehicle_id,
          row.reposition_from ?? "",
          String(row.reposition_minutes ?? 0),
          row.source_vehicle_id,
          row.stream,
          String(row.quantity_kg),
          String(row.start_min),
          String(row.end_min),
        ])}
        columns={["Compactor", "Reposition from", "Reposition min", "From vehicle", "Stream", "Kg", "Start", "End"]}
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
    </div>
  )
}

function StopPlayback({
  stops,
}: {
  stops: PlanDetail["stops"]
}) {
  const ordered = [...stops].sort((left, right) => left.vehicle_id.localeCompare(right.vehicle_id) || left.sequence - right.sequence)
  const [index, setIndex] = useState(0)
  if (ordered.length === 0) return null
  const current = ordered[Math.min(index, ordered.length - 1)]
  return (
    <div className="surface grid gap-2 p-4">
      <p className="text-sm font-semibold text-forest">Simulated stop playback</p>
      <p className="text-xs text-teal">This steps through stored assignment sequence. It is not live GPS tracking.</p>
      <p className="text-sm">
        {current.vehicle_id} · stop {current.sequence} · {current.kind} · load {current.load_after_kg} kg
      </p>
      <div className="flex flex-wrap gap-2">
        <button className="btn btn-line" type="button" onClick={() => setIndex(0)}>
          Restart
        </button>
        <button className="btn btn-primary" type="button" onClick={() => setIndex((value) => (value + 1) % ordered.length)}>
          Next stored stop
        </button>
      </div>
    </div>
  )
}

function SimpleTable({ title, columns, rows, empty }: { title: string; columns: string[]; rows: string[][]; empty: string }) {
  if (rows.length === 0) return <p className="text-sm text-teal">{title}: {empty}</p>
  return (
    <div className="surface app-table-wrap">
      <table className="app-table">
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
                <td key={cellIndex} className="px-3 py-2" data-label={columns[cellIndex]}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
