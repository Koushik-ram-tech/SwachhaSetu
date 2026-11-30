import type { ReactNode } from "react"
import { useAuth } from "../auth/useAuth.ts"
import { PILOT_WARD_ID } from "./pilot.ts"
import { useScenario } from "./useScenario.ts"
import { Message, ScenarioControls } from "./ui.tsx"

export function OperationsFrame({
  title,
  children,
}: {
  title: string
  children: (scenarioId: string) => ReactNode
}) {
  const auth = useAuth()
  const assignedWard = auth.account?.wards[0]?.id
  const scenario = useScenario(assignedWard)
  const canManage = Boolean(auth.account?.roles.some((role) => role === "supervisor" || role === "administrator"))
  return (
    <section className="grid gap-4">
      <h1 className="text-3xl text-forest">{title}</h1>
      {scenario.loading ? <p className="text-sm text-teal">Loading operational records…</p> : null}
      {scenario.error ? <Message tone="error">{scenario.error}</Message> : null}
      <ScenarioControls
        scenarios={scenario.scenarios}
        scenarioId={scenario.scenarioId}
        wardId={assignedWard ?? PILOT_WARD_ID}
        canManage={canManage}
        onChoose={scenario.choose}
        onCreated={scenario.reload}
      />
      {scenario.scenario ? (
        <p className="text-sm text-teal">
          Selected scenario <span className="font-semibold text-ink">{scenario.scenario.code}</span> · simulated ·{" "}
          {scenario.scenario.time_zone}
        </p>
      ) : (
        <p className="text-sm text-teal">No simulated day is selected.</p>
      )}
      {scenario.scenarioId ? children(scenario.scenarioId) : null}
    </section>
  )
}
