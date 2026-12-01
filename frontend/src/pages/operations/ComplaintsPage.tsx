import { useEffect, useMemo, useRef, useState } from "react"
import type { FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import * as L from "leaflet"
import "leaflet/dist/leaflet.css"
import { ComplaintPhoto } from "../../components/ComplaintPhoto.tsx"
import { api, ApiError } from "../../lib/api.ts"
import type { Complaint, StudyArea } from "../../lib/complaints.ts"
import { PILOT_WARD_ID } from "../../operations/pilot.ts"
import { Message } from "../../operations/ui.tsx"

type ScenarioRow = { id: string; code: string; ward_id: string; scenario_date: string }

const HAZARDOUS = new Set(["special_care", "uncertain", "construction_demolition"])

export function SupervisorComplaintsPage() {
  const [rows, setRows] = useState<Complaint[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState("")
  const [query, setQuery] = useState("")

  useEffect(() => {
    const params = new URLSearchParams()
    if (status) params.set("status", status)
    if (query.trim()) params.set("query", query.trim())
    const suffix = params.toString() ? `?${params}` : ""
    api<Complaint[]>(`/complaints${suffix}`)
      .then(setRows)
      .catch((caught: unknown) => setError(caught instanceof Error ? caught.message : "Complaints could not be loaded."))
  }, [status, query])

  const ordered = useMemo(() => {
    const rank = (value: string | null | undefined) => (value === "high" ? 0 : value === "normal" ? 1 : value === "low" ? 2 : 3)
    return [...(rows ?? [])].sort((left, right) => rank(left.urgency) - rank(right.urgency))
  }, [rows])

  return (
    <section className="grid gap-4">
      <div>
        <p className="app-page-kicker">Supervisor</p>
        <h1 className="app-page-title">Complaints</h1>
        <p className="app-page-lead">
          Review citizen photographs and locations. Verification does not dispatch a crew. These are not official municipal filings.
        </p>
      </div>
      <div className="flex flex-wrap gap-3">
        <label className="grid gap-1 text-sm">
          Status
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">All stored statuses</option>
            {["submitted", "under_review", "needs_clarification", "verified", "rejected", "cleanup_task_created"].map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label className="grid min-w-[12rem] flex-1 gap-1 text-sm">
          Search
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Reference or description" />
        </label>
      </div>
      {error ? <Message tone="error">{error}</Message> : null}
      {!rows && !error ? <p className="text-sm text-teal">Loading authorized complaints…</p> : null}
      {rows && rows.length === 0 ? <p className="surface p-5">No complaints match this filter in your assigned wards.</p> : null}
      <ul className="grid gap-3">
        {ordered.map((row) => (
          <li key={row.id}>
            <Link to={`/app/supervisor/complaints/${row.id}`} className="surface grid gap-2 p-4 sm:grid-cols-[8rem_1fr]">
              <ComplaintPhoto complaintId={row.id} alt="" className="h-24 w-full rounded-xl object-cover" />
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-amber">{row.reference}</p>
                <p className="text-lg text-forest">{row.status}</p>
                <p className="text-sm text-teal">
                  {row.urgency ? `Recorded urgency ${row.urgency}. ` : "Urgency not yet recorded. "}
                  {row.submitted_at ? new Date(row.submitted_at).toLocaleString() : ""}
                </p>
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

export function SupervisorComplaintDetailPage() {
  const { complaintId } = useParams()
  const [row, setRow] = useState<Complaint | null>(null)
  const [area, setArea] = useState<StudyArea | null>(null)
  const [scenarios, setScenarios] = useState<ScenarioRow[]>([])
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [clarify, setClarify] = useState("")
  const [reject, setReject] = useState("")
  const [scenarioId, setScenarioId] = useState("")
  const [form, setForm] = useState({
    assigned_ward_id: PILOT_WARD_ID,
    waste_stream: "dry",
    quantity_category: "small",
    estimated_quantity_note: "",
    urgency: "normal",
    severity: "minor",
    accessibility: "",
    duration_minutes: 25,
    team_size: 2,
    required_qualification: "manual_collection",
    vehicle_category: "auto_tipper",
    requires_synchronized_arrival: true,
    safety_concerns: "",
    hazard_review_confirmed: false,
    supervisor_notes: "",
    citizen_visible_note: "A supervisor confirmed this report.",
  })

  useEffect(() => {
    if (!complaintId) return
    Promise.all([api<Complaint>(`/complaints/${complaintId}`), api<StudyArea>("/complaints/study-area"), api<ScenarioRow[]>("/scenarios")])
      .then(([complaint, study, list]) => {
        setRow(complaint)
        setArea(study)
        const matching = list.filter((item) => item.ward_id === (complaint.assigned_ward_id || PILOT_WARD_ID))
        setScenarios(matching)
        setScenarioId(matching[0]?.id ?? "")
        if (complaint.assigned_ward_id) setForm((current) => ({ ...current, assigned_ward_id: complaint.assigned_ward_id as string }))
      })
      .catch((caught: unknown) => setError(caught instanceof Error ? caught.message : "That complaint is not available."))
  }, [complaintId])

  async function act(path: string, body?: unknown) {
    if (!complaintId || busy) return
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const updated = await api<Complaint>(path, body === undefined ? { method: "POST" } : { method: "POST", body: JSON.stringify(body) })
      const fresh = await api<Complaint>(`/complaints/${complaintId}`)
      setRow({ ...fresh, duplicate_task_prevented: updated.duplicate_task_prevented })
      if (updated.duplicate_task_prevented) setNotice("A cleanup task already exists for this complaint.")
      else setNotice("Saved.")
    } catch (caught: unknown) {
      setError(caught instanceof ApiError ? caught.message : "That action was refused.")
    } finally {
      setBusy(false)
    }
  }

  if (error && !row) return <Message tone="error">{error}</Message>
  if (!row) return <p className="text-sm text-teal">Loading complaint…</p>

  const hazardous = HAZARDOUS.has(form.waste_stream)

  return (
    <section className="grid gap-4">
      <div>
        <p className="app-page-kicker">{row.reference}</p>
        <h1 className="app-page-title">Verify complaint</h1>
        <p className="app-page-lead">{row.status_label}</p>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <article className="surface grid gap-3 p-4">
          <ComplaintPhoto complaintId={row.id} alt="Citizen photograph for review" />
          <p className="text-sm">{row.description || "No description was provided."}</p>
          <p className="text-sm text-teal">{row.location_note}</p>
        </article>
        {area ? <ReadOnlyLeaflet latitude={row.latitude} longitude={row.longitude} area={area} /> : null}
      </div>
      {notice ? <Message tone="ok">{notice}</Message> : null}
      {error ? <Message tone="error">{error}</Message> : null}

      <div className="flex flex-wrap gap-2">
        <button className="btn btn-ghost" disabled={busy} type="button" onClick={() => act(`/complaints/${row.id}/review`)}>
          Mark under review
        </button>
      </div>

      <form
        className="surface grid gap-3 p-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault()
          void act(`/complaints/${row.id}/request-clarification`, { message: clarify })
        }}
      >
        <label className="grid gap-1 text-sm">
          Request clarification
          <textarea rows={2} value={clarify} onChange={(event) => setClarify(event.target.value)} required />
        </label>
        <button className="btn btn-ghost w-fit" disabled={busy}>
          Ask for more information
        </button>
      </form>

      <form
        className="surface grid gap-3 p-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault()
          void act(`/complaints/${row.id}/reject`, { reason: reject })
        }}
      >
        <label className="grid gap-1 text-sm">
          Reject with reason
          <textarea rows={2} value={reject} onChange={(event) => setReject(event.target.value)} required minLength={3} />
        </label>
        <button className="btn btn-ghost w-fit" disabled={busy}>
          Reject this report
        </button>
      </form>

      <form
        className="surface grid gap-3 p-4 sm:grid-cols-2"
        onSubmit={(event: FormEvent) => {
          event.preventDefault()
          void act(`/complaints/${row.id}/verify`, {
            ...form,
            vehicle_category: form.vehicle_category || null,
            estimated_quantity_note: form.estimated_quantity_note || null,
            accessibility: form.accessibility || null,
            safety_concerns: form.safety_concerns || null,
            supervisor_notes: form.supervisor_notes || null,
          })
        }}
      >
        <h2 className="text-lg text-forest sm:col-span-2">Cleanup requirements</h2>
        <p className="text-sm text-teal sm:col-span-2">
          A photograph does not set kilograms, team size, or dispatch. These fields are a supervisor confirmation.
        </p>
        <label className="grid gap-1 text-sm">
          Assigned ward
          <input value={form.assigned_ward_id} onChange={(event) => setForm({ ...form, assigned_ward_id: event.target.value })} />
        </label>
        <label className="grid gap-1 text-sm">
          Waste stream
          <select value={form.waste_stream} onChange={(event) => setForm({ ...form, waste_stream: event.target.value })}>
            {["wet", "dry", "sanitary", "special_care", "construction_demolition", "uncertain"].map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm">
          Quantity category
          <select value={form.quantity_category} onChange={(event) => setForm({ ...form, quantity_category: event.target.value })}>
            {["small", "medium", "large", "unknown"].map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm">
          Urgency
          <select value={form.urgency} onChange={(event) => setForm({ ...form, urgency: event.target.value })}>
            {["low", "normal", "high"].map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm">
          Severity
          <select value={form.severity} onChange={(event) => setForm({ ...form, severity: event.target.value })}>
            {["minor", "moderate", "severe"].map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm">
          Service duration (minutes)
          <input type="number" min={5} max={480} value={form.duration_minutes} onChange={(event) => setForm({ ...form, duration_minutes: Number(event.target.value) })} />
        </label>
        <label className="grid gap-1 text-sm">
          Team size
          <input type="number" min={1} max={8} value={form.team_size} onChange={(event) => setForm({ ...form, team_size: Number(event.target.value) })} />
        </label>
        <label className="grid gap-1 text-sm">
          Vehicle
          <select value={form.vehicle_category} onChange={(event) => setForm({ ...form, vehicle_category: event.target.value })}>
            <option value="">None</option>
            <option value="auto_tipper">auto_tipper</option>
            <option value="compactor">compactor</option>
            <option value="pushcart">pushcart</option>
          </select>
        </label>
        <label className="grid gap-1 text-sm">
          Qualification
          <input value={form.required_qualification} onChange={(event) => setForm({ ...form, required_qualification: event.target.value })} />
        </label>
        <label className="grid gap-1 text-sm sm:col-span-2">
          Accessibility
          <input value={form.accessibility} onChange={(event) => setForm({ ...form, accessibility: event.target.value })} />
        </label>
        <label className="grid gap-1 text-sm sm:col-span-2">
          Quantity note (not a kilogram claim)
          <input value={form.estimated_quantity_note} onChange={(event) => setForm({ ...form, estimated_quantity_note: event.target.value })} />
        </label>
        <label className="grid gap-1 text-sm sm:col-span-2">
          Safety concerns
          <input value={form.safety_concerns} onChange={(event) => setForm({ ...form, safety_concerns: event.target.value })} />
        </label>
        <label className="flex items-center gap-2 text-sm sm:col-span-2">
          <input
            type="checkbox"
            checked={form.requires_synchronized_arrival}
            onChange={(event) => setForm({ ...form, requires_synchronized_arrival: event.target.checked })}
          />
          Worker and vehicle must arrive together
        </label>
        {hazardous ? (
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              checked={form.hazard_review_confirmed}
              onChange={(event) => setForm({ ...form, hazard_review_confirmed: event.target.checked })}
            />
            I have reviewed this as uncertain or special-care waste. It is not ordinary collection.
          </label>
        ) : null}
        <label className="grid gap-1 text-sm sm:col-span-2">
          Internal notes
          <textarea rows={2} value={form.supervisor_notes} onChange={(event) => setForm({ ...form, supervisor_notes: event.target.value })} />
        </label>
        <label className="grid gap-1 text-sm sm:col-span-2">
          Note visible to the citizen
          <textarea rows={2} value={form.citizen_visible_note} onChange={(event) => setForm({ ...form, citizen_visible_note: event.target.value })} />
        </label>
        <button className="btn btn-primary sm:col-span-2" disabled={busy} data-testid="verify-complaint">
          Verify complaint
        </button>
      </form>

      <form
        className="surface grid gap-3 p-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault()
          void act(`/complaints/${row.id}/cleanup-task`, { scenario_id: scenarioId })
        }}
      >
        <h2 className="text-lg text-forest">Verified cleanup task</h2>
        <p className="text-sm text-teal">
          Creates a roadside cleanup task for later planning. It does not dispatch resources or change an approved route until a later stage.
        </p>
        <label className="grid gap-1 text-sm">
          Scenario
          <select value={scenarioId} onChange={(event) => setScenarioId(event.target.value)} required>
            <option value="">Select a stored scenario</option>
            {scenarios.map((item) => (
              <option key={item.id} value={item.id}>
                {item.code} ({item.scenario_date})
              </option>
            ))}
          </select>
        </label>
        <button className="btn btn-primary w-fit" disabled={busy || !scenarioId} data-testid="create-cleanup-task">
          Create cleanup task
        </button>
        {row.cleanup_task_id ? <p data-testid="cleanup-task-id">Task {row.cleanup_task_id}</p> : null}
      </form>
      <Link className="text-sm text-teal" to="/app/supervisor/complaints">
        All authorized complaints
      </Link>
    </section>
  )
}

function ReadOnlyLeaflet({ latitude, longitude, area }: { latitude: number; longitude: number; area: StudyArea }) {
  const holder = useRef<HTMLDivElement | null>(null)
  useEffect(() => {
    const element = holder.current
    if (!element) return
    const map = L.map(element, { scrollWheelZoom: false })
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map)
    L.rectangle(
      [
        [area.south, area.west],
        [area.north, area.east],
      ],
      { color: "#B18A50", weight: 1, dashArray: "4 4" },
    ).addTo(map)
    L.circleMarker(L.latLng(latitude, longitude), { radius: 8, color: "#14353F" }).addTo(map)
    map.setView([latitude, longitude], 16)
    return () => {
      map.remove()
    }
  }, [area, latitude, longitude])
  return (
    <div
      ref={holder}
      className="h-72 w-full overflow-hidden rounded-2xl border border-forest/15"
      aria-label="Reported location"
    />
  )
}
