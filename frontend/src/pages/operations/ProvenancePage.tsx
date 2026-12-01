import { useEffect, useState } from "react"
import { useAuth } from "../../auth/useAuth.ts"
import { api } from "../../lib/api.ts"
import { PILOT_WARD_ID } from "../../operations/pilot.ts"
import { Message, StatusPill } from "../../operations/ui.tsx"

type SourceRow = {
  id: string
  title: string
  url: string
  publisher: string
  license_status: string
  reference_period: string
  verification_status: string
  retrieval_result: string
}
type Gap = {
  code: string
  left_label: string
  left_value: string
  right_label: string
  right_value: string
  note: string
  status: string
}
type Statistic = {
  statistic_group: string
  name: string
  numeric_value: number | null
  unit: string | null
  verification_status: string
  quality_status: string
  reconciliation_note: string | null
  provenance: string
}

export function ProvenancePage() {
  const auth = useAuth()
  const wardId = auth.account?.wards[0]?.id ?? PILOT_WARD_ID
  const [sources, setSources] = useState<SourceRow[]>([])
  const [gaps, setGaps] = useState<Gap[]>([])
  const [statistics, setStatistics] = useState<Statistic[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    Promise.all([
      api<{ sources: SourceRow[] }>("/historical/inventory"),
      api<Gap[]>("/historical/discrepancies"),
      api<Statistic[]>(`/historical/statistics?ward_id=${wardId}`),
    ])
      .then(([inventory, discrepancyRows, statisticRows]) => {
        if (!active) return
        setSources(inventory.sources)
        setGaps(discrepancyRows)
        setStatistics(statisticRows)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Provenance records could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [wardId])

  return (
    <section className="grid gap-4">
      <div>
        <p className="app-page-kicker">Historical records</p>
        <h1 className="app-page-title">Data provenance</h1>
        <p className="app-page-lead">
          Historical reference values stay separate from the simulated working day. Unresolved differences are shown as stored.
        </p>
      </div>
      {error ? <Message tone="error">{error}</Message> : null}
      <div className="grid gap-3">
        {sources.map((source) => (
          <article key={source.id} className="surface p-4 text-sm">
            <h2 className="text-lg text-forest">{source.title}</h2>
            <p className="mt-1 text-teal">{source.publisher}</p>
            <p className="mt-2">Period {source.reference_period} · {source.verification_status} · {source.retrieval_result}</p>
            <p>License {source.license_status}</p>
            <a className="mt-2 inline-block text-teal underline" href={source.url}>
              Source reference
            </a>
          </article>
        ))}
      </div>
      <div className="surface app-table-wrap">
        <table className="app-table min-w-[40rem]">
          <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">Unresolved discrepancies</caption>
          <thead className="text-xs uppercase tracking-wide text-teal">
            <tr>
              <th className="px-3 py-2">Comparison</th>
              <th className="px-3 py-2">Values</th>
              <th className="px-3 py-2">Status</th>
            </tr>
          </thead>
          <tbody>
            {gaps.map((gap) => (
              <tr key={gap.code} className="border-t border-forest/10">
                <td className="px-3 py-2">
                  <span className="block font-semibold">{gap.code}</span>
                  <span className="text-xs text-teal">{gap.note}</span>
                </td>
                <td className="px-3 py-2">
                  {gap.left_label}: {gap.left_value}
                  <span className="block">{gap.right_label}: {gap.right_value}</span>
                </td>
                <td className="px-3 py-2">
                  <StatusPill value={gap.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="surface app-table-wrap">
        <table className="app-table min-w-[40rem]">
          <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">
            Historical statistics · not today’s attendance
          </caption>
          <thead className="text-xs uppercase tracking-wide text-teal">
            <tr>
              <th className="px-3 py-2">Statistic</th>
              <th className="px-3 py-2">Value</th>
              <th className="px-3 py-2">Quality</th>
            </tr>
          </thead>
          <tbody>
            {statistics.map((row) => (
              <tr key={`${row.statistic_group}-${row.name}`} className="border-t border-forest/10">
                <td className="px-3 py-2">
                  {row.name}
                  <span className="block text-xs text-teal">{row.statistic_group} · {row.provenance}</span>
                </td>
                <td className="px-3 py-2">
                  {row.numeric_value} {row.unit}
                </td>
                <td className="px-3 py-2">{row.quality_status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
