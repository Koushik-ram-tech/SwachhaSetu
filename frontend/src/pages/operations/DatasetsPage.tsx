import { useEffect, useState } from "react"
import { api } from "../../lib/api.ts"
import { Message, StatusPill } from "../../operations/ui.tsx"

type ImportRun = {
  id: string
  status: string
  accepted_count: number
  rejected_count: number
  created_at: string
}

export function DatasetsPage() {
  const [runs, setRuns] = useState<ImportRun[]>([])
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  function remember(runs: ImportRun[]) {
    setRuns(runs)
  }

  useEffect(() => {
    let active = true
    api<{ imports: ImportRun[] }>("/historical/inventory")
      .then((inventory) => {
        if (active) remember(inventory.imports)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "The dataset inventory could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [])

  async function rerun() {
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const result = await api<{ status: string; accepted_count: number }>("/imports/ejipura-2017", { method: "POST" })
      setNotice(`Import recorded as ${result.status}. Accepted rows: ${result.accepted_count}.`)
      const inventory = await api<{ imports: ImportRun[] }>("/historical/inventory")
      remember(inventory.imports)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The import was not stored.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="grid gap-4">
      <div>
        <p className="app-page-kicker">Administration</p>
        <h1 className="app-page-title">Dataset management</h1>
        <p className="app-page-lead">
          The Ejipura January 2017 text extract can be imported again. A repeated import updates the same records.
          The original PDF remains a blocked retrieval. This screen does not treat that block as a successful import.
        </p>
      </div>
      <button className="btn btn-primary w-fit disabled:opacity-60" disabled={busy} type="button" onClick={() => void rerun()}>
        Import Ejipura 2017 extract
      </button>
      {error ? <Message tone="error">{error}</Message> : null}
      {notice ? <Message tone="ok">{notice}</Message> : null}
      <div className="surface app-table-wrap">
        <table className="app-table">
          <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">Recent import runs</caption>
          <thead className="text-xs uppercase tracking-wide text-teal">
            <tr>
              <th className="px-3 py-2">When</th>
              <th className="px-3 py-2">Status</th>
              <th className="px-3 py-2">Accepted</th>
              <th className="px-3 py-2">Rejected</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((run) => (
              <tr key={run.id} className="border-t border-forest/10">
                <td className="px-3 py-2">{run.created_at}</td>
                <td className="px-3 py-2">
                  <StatusPill value={run.status} />
                </td>
                <td className="px-3 py-2">{run.accepted_count}</td>
                <td className="px-3 py-2">{run.rejected_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
