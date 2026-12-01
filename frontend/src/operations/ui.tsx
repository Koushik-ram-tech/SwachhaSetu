import { useState } from "react"
import type { FormEvent } from "react"
import { api } from "../lib/api.ts"
import type { ScenarioRow } from "./useScenario.ts"

export function StatusPill({ value }: { value: string }) {
  const calm = value === "present" || value === "available" || value === "generated" || value === "planned" || value === "feasible"
  const warn = value === "absent" || value === "unavailable" || value === "blocked" || value === "unresolved" || value === "infeasible_problem"
  const tone = calm ? "bg-mint text-forest" : warn ? "bg-alert/10 text-alert" : "bg-amber/15 text-amber"
  return <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${tone}`}>{value}</span>
}

export function Message({ tone, children }: { tone: "error" | "ok"; children: string }) {
  const className =
    tone === "error"
      ? "rounded-xl border border-alert/30 bg-red-50 px-3 py-2 text-sm text-alert"
      : "rounded-xl border border-forest/15 bg-mint px-3 py-2 text-sm text-forest"
  return (
    <p className={className} role={tone === "error" ? "alert" : "status"}>
      {children}
    </p>
  )
}

export function ScenarioControls({
  scenarios,
  scenarioId,
  wardId,
  canManage,
  onChoose,
  onCreated,
}: {
  scenarios: ScenarioRow[]
  scenarioId: string
  wardId: string
  canManage: boolean
  onChoose: (id: string) => void
  onCreated: () => Promise<void>
}) {
  const [code, setCode] = useState("")
  const [scenarioDate, setScenarioDate] = useState("2026-12-08")
  const [seed, setSeed] = useState("148")
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [problem, setProblem] = useState<string | null>(null)

  async function createDay(event: FormEvent) {
    event.preventDefault()
    setProblem(null)
    setNotice(null)
    if (!code.trim()) {
      setProblem("Enter a scenario identifier.")
      return
    }
    setBusy(true)
    try {
      const created = await api<{ id: string }>("/scenarios", {
        method: "POST",
        body: JSON.stringify({
          ward_id: wardId,
          code: code.trim(),
          scenario_date: scenarioDate,
          random_seed: Number(seed),
        }),
      })
      setNotice("Simulated day stored. Historical records were left unchanged.")
      setCode("")
      await onCreated()
      onChoose(created.id)
    } catch (caught) {
      setProblem(caught instanceof Error ? caught.message : "The scenario was not stored.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="surface grid gap-3 p-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm">
          Simulated day
          <select
            className="w-full min-w-0 max-w-full rounded-xl border border-forest/20 bg-paper px-3 py-2 sm:min-w-56"
            value={scenarioId}
            onChange={(event) => onChoose(event.target.value)}
          >
            {scenarios.length === 0 ? <option value="">No simulated day yet</option> : null}
            {scenarios.map((row) => (
              <option key={row.id} value={row.id}>
                {row.code} · {row.scenario_date} · {row.time_zone} · {row.provenance}
              </option>
            ))}
          </select>
        </label>
        <p className="text-xs text-teal">Counts below belong to this scenario only.</p>
      </div>
      {canManage ? (
        <form className="grid gap-3 border-t border-forest/10 pt-3 sm:grid-cols-2" onSubmit={(event) => void createDay(event)}>
          <label className="grid gap-1 text-sm">
            Scenario identifier
            <input className="rounded-xl border border-forest/20 px-3 py-2" value={code} onChange={(event) => setCode(event.target.value)} />
          </label>
          <label className="grid gap-1 text-sm">
            Scenario date
            <input className="rounded-xl border border-forest/20 px-3 py-2" type="date" value={scenarioDate} onChange={(event) => setScenarioDate(event.target.value)} />
          </label>
          <label className="grid gap-1 text-sm">
            Random seed
            <input className="rounded-xl border border-forest/20 px-3 py-2" inputMode="numeric" value={seed} onChange={(event) => setSeed(event.target.value)} />
          </label>
          <button className="btn btn-primary w-fit disabled:opacity-60 sm:col-span-2" disabled={busy} type="submit">
            Start simulated day
          </button>
        </form>
      ) : null}
      {problem ? <Message tone="error">{problem}</Message> : null}
      {notice ? <Message tone="ok">{notice}</Message> : null}
    </section>
  )
}
