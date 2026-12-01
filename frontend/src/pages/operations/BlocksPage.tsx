import { useEffect, useState } from "react"
import { useAuth } from "../../auth/useAuth.ts"
import { api } from "../../lib/api.ts"
import { PILOT_WARD_ID } from "../../operations/pilot.ts"
import { Message } from "../../operations/ui.tsx"

type BlockRow = {
  id: string
  block_code: string
  household_count: number
  regular_households: number | null
  small_apartment_households: number | null
  verification_status: string
  geometry_type: string
  geometry_missing: boolean
  quality_note: string | null
  provenance: string
}

export function BlocksPage() {
  const auth = useAuth()
  const wardId = auth.account?.wards[0]?.id ?? PILOT_WARD_ID
  const [rows, setRows] = useState<BlockRow[]>([])
  const [query, setQuery] = useState("")
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    api<BlockRow[]>(`/historical/blocks?ward_id=${wardId}`)
      .then((body) => {
        if (active) setRows(body)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Collection blocks could not be loaded.")
      })
    return () => {
      active = false
    }
  }, [wardId])

  const visible = rows.filter((row) => row.block_code.includes(query))
  return (
    <section className="grid gap-4">
      <div>
        <p className="app-page-kicker">Historical records</p>
        <h1 className="app-page-title">Collection blocks</h1>
        <p className="app-page-lead">
          Historical extract for the assigned ward. Missing blocks are not filled in, and no official polygon is stored.
        </p>
      </div>
      <label className="grid w-fit gap-1 text-sm">
        Block
        <input className="rounded-xl border border-forest/20 bg-white px-3 py-2" value={query} onChange={(event) => setQuery(event.target.value)} />
      </label>
      {error ? <Message tone="error">{error}</Message> : null}
      {visible.length === 0 ? (
        <p className="text-sm text-teal">No extracted blocks are visible for this assignment.</p>
      ) : (
        <div className="surface app-table-wrap">
          <table className="app-table min-w-[40rem]">
            <caption className="px-4 py-3 text-left text-xs uppercase tracking-wide text-teal">
              {rows.length} extracted blocks · provenance {rows[0]?.provenance}
            </caption>
            <thead className="text-xs uppercase tracking-wide text-teal">
              <tr>
                <th className="px-3 py-2">Block</th>
                <th className="px-3 py-2">Households</th>
                <th className="px-3 py-2">Verification</th>
                <th className="px-3 py-2">Geometry</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <tr key={row.id} className="border-t border-forest/10">
                  <td className="px-3 py-2 font-semibold">{row.block_code}</td>
                  <td className="px-3 py-2">{row.household_count}</td>
                  <td className="px-3 py-2">{row.verification_status}</td>
                  <td className="px-3 py-2">{row.geometry_missing ? "None" : row.geometry_type}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
