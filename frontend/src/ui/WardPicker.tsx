import { useState } from "react"
import { useApi } from "../lib/useApi.ts"
import { wardText, type Ward } from "../lib/ops.ts"

type Corporation = { id: string; name: string; wards: number }

/** Search the 369 GBA wards by name or number, optionally within one corporation. Single or multiple choice. */
export function WardPicker({
  value,
  onChange,
  multiple = false,
  label = "Ward",
}: {
  value: Ward[]
  onChange: (wards: Ward[]) => void
  multiple?: boolean
  label?: string
}) {
  const [query, setQuery] = useState("")
  const [corporation, setCorporation] = useState("")
  const corporations = useApi<Corporation[]>("/corporations")
  const term = query.trim()
  const searching = term.length >= 2 || Boolean(corporation)
  const results = useApi<Ward[]>(
    searching ? `/wards?q=${encodeURIComponent(term.length >= 2 ? term : "")}${corporation ? `&corporation=${corporation}` : ""}` : null,
  )
  const chosen = new Set(value.map((ward) => ward.id))

  function pick(ward: Ward) {
    onChange(multiple ? (chosen.has(ward.id) ? value : [...value, ward]) : [ward])
    setQuery("")
  }

  return (
    <div className="grid gap-2">
      <span className="text-sm font-bold">{label}</span>
      {value.length ? (
        <div className="flex flex-wrap gap-1.5">
          {value.map((ward) => (
            <button key={ward.id} type="button" className="chip" onClick={() => onChange(value.filter((item) => item.id !== ward.id))} aria-label={`Remove ${ward.name}`}>
              {wardText(ward)} ✕
            </button>
          ))}
        </div>
      ) : null}
      <div className="grid gap-2 sm:grid-cols-[minmax(0,12rem)_1fr]">
        <select className="input" value={corporation} onChange={(event) => setCorporation(event.target.value)} aria-label={`Corporation for ${label.toLowerCase()}`}>
          <option value="">All corporations</option>
          {(corporations.data ?? []).map((item) => (
            <option key={item.id} value={item.id}>
              {item.name.replace("Bengaluru ", "").replace(" City Corporation", "")} ({item.wards})
            </option>
          ))}
        </select>
        <input className="input" placeholder="Type a ward name or number" value={query} onChange={(event) => setQuery(event.target.value)} aria-label={`Search ${label.toLowerCase()}`} />
      </div>
      {results.data && searching ? (
        <ul className="grid max-h-48 gap-0.5 overflow-y-auto rounded-lg border border-line p-1 text-sm">
          {results.data.length === 0 ? <li className="p-2 text-muted">No ward found.</li> : null}
          {results.data.map((ward) => (
            <li key={ward.id}>
              <button type="button" className="w-full rounded p-2 text-left hover:bg-soft" onClick={() => pick(ward)} disabled={chosen.has(ward.id)}>
                {wardText(ward)}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  )
}
