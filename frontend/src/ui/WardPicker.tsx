import { useState } from "react"
import { useApi } from "../lib/useApi.ts"
import { wardText, type Ward } from "../lib/ops.ts"

/** Search the 369 GBA wards by name or number. Single or multiple choice. */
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
  const results = useApi<Ward[]>(query.trim().length >= 2 ? `/wards?q=${encodeURIComponent(query.trim())}` : null)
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
      <input className="input" placeholder="Type a ward name or number" value={query} onChange={(event) => setQuery(event.target.value)} aria-label={`Search ${label.toLowerCase()}`} />
      {results.data && query.trim().length >= 2 ? (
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
