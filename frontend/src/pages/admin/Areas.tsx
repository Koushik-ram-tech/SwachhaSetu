import { useState, type FormEvent, type ReactNode } from "react"
import { useSearchParams } from "react-router-dom"
import { patch, post } from "../../lib/api.ts"
import { CLASS_BADGE, DAYS, DUTY_KINDS, FACILITY_TYPES, STREAMS, streamLabel, wardText, type Facility, type Ward } from "../../lib/ops.ts"
import type { PersonRecord, Vehicle } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { WardPicker } from "../../ui/WardPicker.tsx"
import { Badge, Card, Empty, ErrorNote, Field, Loading, Modal, Page, Tabs } from "../../ui/ui.tsx"

type Point = {
  id: string
  name: string
  ward_id: string | null
  ward_name: string | null
  ward_no: string | null
  corporation: string | null
  latitude: number | null
  longitude: number | null
  notes: string | null
  active: boolean
  record_class: string
}
type Provider = { id: string; name: string; kind: string; notes: string | null; active: boolean; record_class: string }
type Duty = {
  id: string
  kind: string
  title: string
  street_notes: string | null
  days: string
  ward_id: string | null
  ward_name: string | null
  ward_no: string | null
  corporation: string | null
  worker_id: string | null
  driver_id: string | null
  vehicle_id: string | null
  registration: string | null
  worker_name: string | null
  driver_name: string | null
  mustering_point_id: string | null
  mustering_point: string | null
  start_time: string | null
  end_time: string | null
  citizen_note: string | null
  active: boolean
  record_class: string
}
type FacilityRow = Facility & { active: boolean }
type Section = "duties" | "points" | "facilities" | "providers"

const SOURCE_LABEL: Record<string, string> = {
  name_only: "Named in BBMP's 2023-24 report; location not published",
  community_mapped: "OpenStreetMap, community-mapped, may be out of date",
  administrator_entered: "Entered here",
  demonstration: "Demonstration record for the Ejipura academic setup",
}
const FACILITY_GROUPS = [
  { value: "all", label: "All" },
  { value: "operational", label: "Verified here" },
  { value: "demonstration", label: "Demo" },
  { value: "community_reference", label: "Community-mapped" },
  { value: "historical_reference", label: "Historical" },
]

/** Places, contractors and routine schedules. Only what the administrator actually knows is entered. */
export function AdminAreas() {
  const [params, setParams] = useSearchParams()
  const section = (params.get("section") as Section) || "duties"
  return (
    <Page title="Areas and schedules" subtitle="Routine duties, mustering points, facilities and contractors. Enter only what you actually have.">
      <Tabs
        value={section}
        onChange={(value) => setParams(value === "duties" ? {} : { section: value }, { replace: true })}
        options={[
          { value: "duties", label: "Routine duties" },
          { value: "points", label: "Mustering points" },
          { value: "facilities", label: "Facilities" },
          { value: "providers", label: "Contractors" },
        ]}
      />
      {section === "duties" ? <Duties /> : null}
      {section === "points" ? <Points /> : null}
      {section === "facilities" ? <Facilities /> : null}
      {section === "providers" ? <Providers /> : null}
    </Page>
  )
}

function ClassBadge({ value }: { value: string }) {
  const badge = CLASS_BADGE[value]
  return badge ? <Badge tone={badge.tone}>{badge.label}</Badge> : null
}

function Row({ title, detail, badges, actions }: { title: ReactNode; detail?: ReactNode; badges?: ReactNode; actions?: ReactNode }) {
  return (
    <li className="flex flex-wrap items-start justify-between gap-2 p-3">
      <span className="grid min-w-0 gap-0.5">
        <span className="font-bold">{title}</span>
        {detail ? <span className="text-sm text-muted">{detail}</span> : null}
      </span>
      <span className="flex flex-wrap items-center justify-end gap-2">
        {badges}
        {actions}
      </span>
    </li>
  )
}

function useSave() {
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  async function run(action: () => Promise<unknown>, done: () => void) {
    setBusy(true)
    setError(null)
    try {
      await action()
      done()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save.")
    } finally {
      setBusy(false)
    }
  }
  return { error, busy, run }
}

function Toolbar({ query, setQuery, showAll, setShowAll, hiddenLabel, onAdd, addLabel }: {
  query: string
  setQuery: (value: string) => void
  showAll: boolean
  setShowAll: (value: boolean) => void
  hiddenLabel: string
  onAdd: () => void
  addLabel: string
}) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <input className="input max-w-sm" placeholder="Search" value={query} onChange={(event) => setQuery(event.target.value)} />
      <label className="flex items-center gap-2 text-sm font-semibold">
        <input type="checkbox" checked={showAll} onChange={(event) => setShowAll(event.target.checked)} />
        {hiddenLabel}
      </label>
      <button type="button" className="btn btn-primary ml-auto" onClick={onAdd}>
        {addLabel}
      </button>
    </div>
  )
}

const matches = (query: string, ...values: (string | null | undefined)[]) =>
  !query.trim() || values.join(" ").toLowerCase().includes(query.trim().toLowerCase())

const wardOf = (row: { ward_id: string | null; ward_name: string | null; ward_no?: string | null; corporation?: string | null }): Ward[] =>
  row.ward_id ? [{ id: row.ward_id, name: row.ward_name ?? "Ward", ward_no: row.ward_no ?? null, corporation: row.corporation ?? null }] : []

// --------------------------------------------------------------------------- map coordinates

function CoordPicker({ lat, lng, onChange }: { lat: number | null; lng: number | null; onChange: (lat: number | null, lng: number | null) => void }) {
  return (
    <div className="grid gap-1.5">
      <span className="text-sm font-bold">Location</span>
      <MapView className="h-56" points={lat != null && lng != null ? [{ id: "chosen", lat, lng, title: "Chosen location" }] : []} onPick={(pickedLat, pickedLng) => onChange(pickedLat, pickedLng)} />
      <span className="flex flex-wrap items-center gap-2 text-xs text-muted">
        {lat != null && lng != null ? `Chosen: ${lat.toFixed(5)}, ${lng.toFixed(5)}` : "Tap the map where it is. Leave empty if you do not know."}
        {lat != null ? (
          <button type="button" className="underline" onClick={() => onChange(null, null)}>
            Clear
          </button>
        ) : null}
      </span>
    </div>
  )
}

// --------------------------------------------------------------------------- routine duties

function Duties() {
  const duties = useApi<Duty[]>("/routine-duties")
  const save = useSave()
  const [query, setQuery] = useState("")
  const [showAll, setShowAll] = useState(false)
  const [editing, setEditing] = useState<Duty | "new" | null>(null)
  const rows = (duties.data ?? []).filter(
    (duty) =>
      (showAll || (duty.active && duty.record_class !== "automated_test")) &&
      matches(query, duty.title, duty.ward_name, duty.worker_name, duty.driver_name, duty.registration, duty.street_notes),
  )
  const hidden = (duties.data ?? []).filter((duty) => !duty.active || duty.record_class === "automated_test").length

  return (
    <Card className="grid gap-3">
      <p className="text-sm text-muted">Sweeping beats and collection routes that repeat each week. They appear on the person's day and on the supervisor's board.</p>
      <Toolbar query={query} setQuery={setQuery} showAll={showAll} setShowAll={setShowAll} hiddenLabel={`Show stopped and test duties (${hidden})`} onAdd={() => setEditing("new")} addLabel="+ Add duty" />
      {duties.loading && !duties.data ? <Loading rows={2} /> : null}
      {duties.data && rows.length === 0 ? <Empty title="No duties here" /> : null}
      {save.error ? <ErrorNote message={save.error} /> : null}
      <ul className="divide-y divide-line rounded-xl border border-line">
        {rows.map((duty) => (
          <Row
            key={duty.id}
            title={duty.title}
            detail={
              <>
                {DUTY_KINDS.find((item) => item.value === duty.kind)?.label} · {duty.worker_name ?? duty.driver_name ?? "No one"}
                {duty.registration ? ` · ${duty.registration}` : ""}
                {duty.ward_name ? ` · ${duty.ward_name}` : ""}
                {duty.start_time ? ` · ${duty.start_time}–${duty.end_time ?? ""}` : ""} ·{" "}
                {duty.days.length === 7 ? "Every day" : duty.days.split("").map((day) => DAYS[Number(day) - 1]).join(" ")}
                {duty.street_notes ? <span className="block text-xs">{duty.street_notes}</span> : null}
              </>
            }
            badges={
              <>
                <ClassBadge value={duty.record_class} />
                {!duty.active ? <Badge tone="plain">Stopped</Badge> : null}
              </>
            }
            actions={
              <>
                <button type="button" className="btn btn-outline !px-3 !py-1 text-xs" onClick={() => setEditing(duty)}>
                  Edit
                </button>
                <button
                  type="button"
                  className="btn btn-outline !px-3 !py-1 text-xs"
                  disabled={save.busy}
                  onClick={() => void save.run(() => patch(`/routine-duties/${duty.id}`, { active: !duty.active }), duties.reload)}
                >
                  {duty.active ? "Stop" : "Restart"}
                </button>
              </>
            }
          />
        ))}
      </ul>
      {editing ? (
        <DutyForm
          duty={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onDone={() => {
            setEditing(null)
            duties.reload()
          }}
        />
      ) : null}
    </Card>
  )
}

function DutyForm({ duty, onClose, onDone }: { duty: Duty | null; onClose: () => void; onDone: () => void }) {
  const workers = useApi<PersonRecord[]>("/people?role=worker")
  const drivers = useApi<PersonRecord[]>("/people?role=driver")
  const vehicles = useApi<Vehicle[]>("/vehicles")
  const points = useApi<Point[]>("/mustering-points")
  const save = useSave()
  const [kind, setKind] = useState<string>(duty?.kind ?? "sweeping")
  const [title, setTitle] = useState(duty?.title ?? "")
  const [streets, setStreets] = useState(duty?.street_notes ?? "")
  const [ward, setWard] = useState<Ward[]>(duty ? wardOf(duty) : [])
  const [person, setPerson] = useState(duty?.worker_id ?? duty?.driver_id ?? "")
  const [vehicle, setVehicle] = useState(duty?.vehicle_id ?? "")
  const [point, setPoint] = useState(duty?.mustering_point_id ?? "")
  const [days, setDays] = useState(duty?.days ?? "123456")
  const [start, setStart] = useState(duty?.start_time ?? "06:00")
  const [end, setEnd] = useState(duty?.end_time ?? "14:00")
  const [note, setNote] = useState(duty?.citizen_note ?? "")
  const role = DUTY_KINDS.find((item) => item.value === kind)?.role ?? "worker"
  const people = ((role === "worker" ? workers.data : drivers.data) ?? []).filter((item) => item.active && item.record_class !== "automated_test")

  function submit(event: FormEvent) {
    event.preventDefault()
    const body = {
      title: title.trim(),
      street_notes: streets.trim() || (duty ? "" : null),
      ward_id: ward[0]?.id ?? null,
      ...(role === "worker" ? { worker_id: person || null } : { driver_id: person || null, vehicle_id: vehicle || null }),
      mustering_point_id: point || null,
      days,
      start_time: start || null,
      end_time: end || null,
      citizen_note: note.trim() || (duty ? "" : null),
    }
    void save.run(() => (duty ? patch(`/routine-duties/${duty.id}`, body) : post("/routine-duties", { ...body, kind })), onDone)
  }

  return (
    <Modal title={duty ? `Edit ${duty.title}` : "Add a routine duty"} onClose={onClose}>
      <form className="grid gap-3" onSubmit={submit}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Kind">
            <select className="input" value={kind} disabled={Boolean(duty)} onChange={(event) => { setKind(event.target.value); setPerson("") }}>
              {DUTY_KINDS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Name">
            <input className="input" required minLength={2} placeholder="Beat 4, 1st Main" value={title} onChange={(event) => setTitle(event.target.value)} />
          </Field>
        </div>
        <Field label="Streets or blocks" hint="As the beat or route is actually set. Not drawn or guessed.">
          <textarea className="input" rows={2} value={streets} onChange={(event) => setStreets(event.target.value)} maxLength={500} />
        </Field>
        <WardPicker value={ward} onChange={(wards) => setWard(wards.slice(-1))} />
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={role === "worker" ? "Worker" : "Driver"}>
            <select className="input" required value={person} onChange={(event) => setPerson(event.target.value)}>
              <option value="">Choose</option>
              {people.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.display_name}
                </option>
              ))}
            </select>
          </Field>
          {role === "driver" ? (
            <Field label="Vehicle">
              <select className="input" value={vehicle} onChange={(event) => setVehicle(event.target.value)}>
                <option value="">Their usual vehicle</option>
                {(vehicles.data ?? []).filter((item) => item.status !== "retired" && item.record_class !== "automated_test").map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.registration} · {item.type_label}
                  </option>
                ))}
              </select>
            </Field>
          ) : null}
          <Field label="Mustering point">
            <select className="input" value={point} onChange={(event) => setPoint(event.target.value)}>
              <option value="">Not set</option>
              {(points.data ?? []).filter((item) => item.active && item.record_class !== "automated_test").map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Starts">
            <input className="input" type="time" value={start} onChange={(event) => setStart(event.target.value)} />
          </Field>
          <Field label="Ends">
            <input className="input" type="time" value={end} onChange={(event) => setEnd(event.target.value)} />
          </Field>
        </div>
        <fieldset className="flex flex-wrap gap-2">
          <legend className="mb-1 text-sm font-bold">Days</legend>
          {DAYS.map((label, index) => {
            const code = String(index + 1)
            return (
              <label key={code} className="flex items-center gap-1 text-sm">
                <input
                  type="checkbox"
                  checked={days.includes(code)}
                  onChange={(event) => setDays(event.target.checked ? [...days, code].sort().join("") : days.replace(code, ""))}
                />
                {label}
              </label>
            )
          })}
        </fieldset>
        <Field label="Note for citizens in this ward" hint="Optional. Shown on the report form. Only enter a timetable you actually run.">
          <input className="input" value={note} onChange={(event) => setNote(event.target.value)} maxLength={300} />
        </Field>
        {duty ? <p className="text-xs text-muted">Changing the person, vehicle, days or times rebuilds today's run if it has not started.</p> : null}
        {save.error ? <ErrorNote message={save.error} /> : null}
        <button type="submit" className="btn btn-primary btn-big" disabled={save.busy || !days}>
          {save.busy ? "Saving…" : "Save duty"}
        </button>
      </form>
    </Modal>
  )
}

// --------------------------------------------------------------------------- mustering points

function Points() {
  const points = useApi<Point[]>("/mustering-points")
  const save = useSave()
  const [query, setQuery] = useState("")
  const [showAll, setShowAll] = useState(false)
  const [editing, setEditing] = useState<Point | "new" | null>(null)
  const rows = (points.data ?? []).filter(
    (item) => (showAll || (item.active && item.record_class !== "automated_test")) && matches(query, item.name, item.ward_name, item.notes),
  )
  const hidden = (points.data ?? []).filter((item) => !item.active || item.record_class === "automated_test").length
  const mapped = rows.filter((item) => item.latitude != null && item.longitude != null)

  return (
    <Card className="grid gap-3">
      <p className="text-sm text-muted">Where crews and vehicles report at the start of the day.</p>
      <Toolbar query={query} setQuery={setQuery} showAll={showAll} setShowAll={setShowAll} hiddenLabel={`Show inactive and test points (${hidden})`} onAdd={() => setEditing("new")} addLabel="+ Add point" />
      {mapped.length ? <MapView className="h-56" zoom={15} points={mapped.map((item) => ({ id: item.id, lat: item.latitude!, lng: item.longitude!, title: item.name }))} /> : null}
      {save.error ? <ErrorNote message={save.error} /> : null}
      <ul className="divide-y divide-line rounded-xl border border-line">
        {rows.map((item) => (
          <Row
            key={item.id}
            title={item.name}
            detail={`${item.ward_name ? wardText({ ward_no: item.ward_no, name: item.ward_name, corporation: item.corporation }) : "No ward"}${item.latitude == null ? " · location not entered" : ""}`}
            badges={
              <>
                <ClassBadge value={item.record_class} />
                {!item.active ? <Badge tone="plain">Inactive</Badge> : null}
              </>
            }
            actions={
              <>
                <button type="button" className="btn btn-outline !px-3 !py-1 text-xs" onClick={() => setEditing(item)}>
                  Edit
                </button>
                <button
                  type="button"
                  className="btn btn-outline !px-3 !py-1 text-xs"
                  disabled={save.busy}
                  onClick={() => void save.run(() => patch(`/mustering-points/${item.id}`, { active: !item.active }), points.reload)}
                >
                  {item.active ? "Deactivate" : "Reactivate"}
                </button>
              </>
            }
          />
        ))}
      </ul>
      {editing ? (
        <PointForm
          point={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onDone={() => {
            setEditing(null)
            points.reload()
          }}
        />
      ) : null}
    </Card>
  )
}

function PointForm({ point, onClose, onDone }: { point: Point | null; onClose: () => void; onDone: () => void }) {
  const save = useSave()
  const [name, setName] = useState(point?.name ?? "")
  const [ward, setWard] = useState<Ward[]>(point ? wardOf(point) : [])
  const [lat, setLat] = useState<number | null>(point?.latitude ?? null)
  const [lng, setLng] = useState<number | null>(point?.longitude ?? null)
  const [notes, setNotes] = useState(point?.notes ?? "")

  function submit(event: FormEvent) {
    event.preventDefault()
    const body = { name: name.trim(), ward_id: ward[0]?.id ?? null, latitude: lat, longitude: lng, notes: notes.trim() || (point ? "" : null) }
    void save.run(() => (point ? patch(`/mustering-points/${point.id}`, body) : post("/mustering-points", body)), onDone)
  }

  return (
    <Modal title={point ? `Edit ${point.name}` : "Add a mustering point"} onClose={onClose}>
      <form className="grid gap-3" onSubmit={submit}>
        <Field label="Name">
          <input className="input" required minLength={2} value={name} onChange={(event) => setName(event.target.value)} />
        </Field>
        <WardPicker value={ward} onChange={(wards) => setWard(wards.slice(-1))} />
        <CoordPicker lat={lat} lng={lng} onChange={(nextLat, nextLng) => { setLat(nextLat); setLng(nextLng) }} />
        <Field label="Notes">
          <input className="input" value={notes} onChange={(event) => setNotes(event.target.value)} maxLength={300} />
        </Field>
        {save.error ? <ErrorNote message={save.error} /> : null}
        <button type="submit" className="btn btn-primary btn-big" disabled={save.busy}>
          {save.busy ? "Saving…" : "Save point"}
        </button>
      </form>
    </Modal>
  )
}

// --------------------------------------------------------------------------- facilities

function Facilities() {
  const facilities = useApi<FacilityRow[]>("/facilities")
  const save = useSave()
  const [query, setQuery] = useState("")
  const [group, setGroup] = useState("all")
  const [showAll, setShowAll] = useState(false)
  const [editing, setEditing] = useState<FacilityRow | "new" | null>(null)
  const rows = (facilities.data ?? []).filter(
    (item) =>
      (showAll || (item.active && item.record_class !== "automated_test")) &&
      (group === "all" || item.record_class === group) &&
      matches(query, item.name, item.facility_type, item.streams.map(streamLabel).join(" ")),
  )
  const hidden = (facilities.data ?? []).filter((item) => !item.active || item.record_class === "automated_test").length
  const reference = (item: FacilityRow) => item.record_class === "historical_reference" || item.record_class === "community_reference"

  return (
    <Card className="grid gap-3">
      <p className="text-sm text-muted">
        Where drivers unload. Facilities you enter are marked as verified here. Community-mapped and historical entries come from published or OpenStreetMap sources and cannot be edited.
      </p>
      <Toolbar query={query} setQuery={setQuery} showAll={showAll} setShowAll={setShowAll} hiddenLabel={`Show inactive and test facilities (${hidden})`} onAdd={() => setEditing("new")} addLabel="+ Add facility" />
      <div className="flex flex-wrap gap-1.5">
        {FACILITY_GROUPS.map((item) => (
          <button key={item.value} type="button" className={`chip ${group === item.value ? "!bg-ink !text-white" : ""}`} aria-pressed={group === item.value} onClick={() => setGroup(item.value)}>
            {item.label}
          </button>
        ))}
      </div>
      {save.error ? <ErrorNote message={save.error} /> : null}
      {facilities.data && rows.length === 0 ? <Empty title="No facility matches" /> : null}
      <ul className="max-h-[32rem] divide-y divide-line overflow-y-auto rounded-xl border border-line">
        {rows.map((item) => (
          <Row
            key={item.id}
            title={
              <>
                {item.name} <span className="font-normal text-muted">· {FACILITY_TYPES.find((entry) => entry.value === item.facility_type)?.label}</span>
              </>
            }
            detail={
              <>
                {item.streams.length ? `Accepts ${item.streams.map(streamLabel).join(", ").toLowerCase()} · ` : "Waste types not recorded · "}
                {SOURCE_LABEL[item.verification] ?? item.verification}
                {item.latitude == null ? " · no location" : ""}
              </>
            }
            badges={
              <>
                {item.record_class === "operational" ? <Badge tone="good">Verified here</Badge> : <ClassBadge value={item.record_class} />}
                {!item.active ? <Badge tone="plain">Inactive</Badge> : null}
              </>
            }
            actions={
              <>
                {reference(item) ? null : (
                  <button type="button" className="btn btn-outline !px-3 !py-1 text-xs" onClick={() => setEditing(item)}>
                    Edit
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-outline !px-3 !py-1 text-xs"
                  disabled={save.busy}
                  onClick={() => void save.run(() => patch(`/facilities/${item.id}`, { active: !item.active }), facilities.reload)}
                >
                  {item.active ? "Deactivate" : "Reactivate"}
                </button>
              </>
            }
          />
        ))}
      </ul>
      {editing ? (
        <FacilityForm
          facility={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onDone={() => {
            setEditing(null)
            facilities.reload()
          }}
        />
      ) : null}
    </Card>
  )
}

function FacilityForm({ facility, onClose, onDone }: { facility: FacilityRow | null; onClose: () => void; onDone: () => void }) {
  const save = useSave()
  const [name, setName] = useState(facility?.name ?? "")
  const [type, setType] = useState(facility?.facility_type ?? "transfer")
  const [streams, setStreams] = useState<string[]>(facility?.streams ?? ["wet", "dry"])
  const [lat, setLat] = useState<number | null>(facility?.latitude ?? null)
  const [lng, setLng] = useState<number | null>(facility?.longitude ?? null)

  function submit(event: FormEvent) {
    event.preventDefault()
    const body = { name: name.trim(), facility_type: type, streams, latitude: lat, longitude: lng }
    void save.run(() => (facility ? patch(`/facilities/${facility.id}`, body) : post("/facilities", body)), onDone)
  }

  return (
    <Modal title={facility ? `Edit ${facility.name}` : "Add a facility"} onClose={onClose}>
      <form className="grid gap-3" onSubmit={submit}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Name">
            <input className="input" required minLength={2} value={name} onChange={(event) => setName(event.target.value)} />
          </Field>
          <Field label="Type">
            <select className="input" value={type} onChange={(event) => setType(event.target.value)}>
              {FACILITY_TYPES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <fieldset className="flex flex-wrap gap-3">
          <legend className="mb-1 text-sm font-bold">Accepts</legend>
          {STREAMS.map((item) => (
            <label key={item.value} className="flex items-center gap-1.5 text-sm">
              <input
                type="checkbox"
                checked={streams.includes(item.value)}
                onChange={(event) => setStreams(event.target.checked ? [...streams, item.value] : streams.filter((value) => value !== item.value))}
              />
              {item.label}
            </label>
          ))}
        </fieldset>
        <CoordPicker lat={lat} lng={lng} onChange={(nextLat, nextLng) => { setLat(nextLat); setLng(nextLng) }} />
        {save.error ? <ErrorNote message={save.error} /> : null}
        <button type="submit" className="btn btn-primary btn-big" disabled={save.busy}>
          {save.busy ? "Saving…" : "Save facility"}
        </button>
      </form>
    </Modal>
  )
}

// --------------------------------------------------------------------------- contractors

function Providers() {
  const providers = useApi<Provider[]>("/service-providers")
  const save = useSave()
  const [query, setQuery] = useState("")
  const [showAll, setShowAll] = useState(false)
  const [editing, setEditing] = useState<Provider | "new" | null>(null)
  const rows = (providers.data ?? []).filter(
    (item) => (showAll || (item.active && item.record_class !== "automated_test")) && matches(query, item.name, item.notes, item.kind),
  )
  const hidden = (providers.data ?? []).filter((item) => !item.active || item.record_class === "automated_test").length
  const kindLabel: Record<string, string> = { contractor: "Contractor", operator: "Facility operator", government: "Government body" }
  return (
    <Card className="grid gap-3">
      <p className="text-sm text-muted">Who employs the crews and runs the vehicles. Link people and vehicles to them in People and Vehicles.</p>
      <Toolbar query={query} setQuery={setQuery} showAll={showAll} setShowAll={setShowAll} hiddenLabel={`Show inactive (${hidden})`} onAdd={() => setEditing("new")} addLabel="+ Add contractor" />
      {save.error ? <ErrorNote message={save.error} /> : null}
      {providers.data && rows.length === 0 ? <Empty title="No contractors yet" /> : null}
      <ul className="divide-y divide-line rounded-xl border border-line">
        {rows.map((item) => (
          <Row
            key={item.id}
            title={item.name}
            detail={`${kindLabel[item.kind] ?? item.kind}${item.notes ? ` · ${item.notes}` : ""}`}
            badges={
              <>
                <ClassBadge value={item.record_class} />
                {!item.active ? <Badge tone="plain">Inactive</Badge> : null}
              </>
            }
            actions={
              <>
                <button type="button" className="btn btn-outline !px-3 !py-1 text-xs" onClick={() => setEditing(item)}>
                  Edit
                </button>
                <button
                  type="button"
                  className="btn btn-outline !px-3 !py-1 text-xs"
                  disabled={save.busy}
                  onClick={() => void save.run(() => patch(`/service-providers/${item.id}`, { active: !item.active }), providers.reload)}
                >
                  {item.active ? "Deactivate" : "Reactivate"}
                </button>
              </>
            }
          />
        ))}
      </ul>
      {editing ? (
        <ProviderForm
          provider={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onDone={() => {
            setEditing(null)
            providers.reload()
          }}
        />
      ) : null}
    </Card>
  )
}

function ProviderForm({ provider, onClose, onDone }: { provider: Provider | null; onClose: () => void; onDone: () => void }) {
  const save = useSave()
  const [name, setName] = useState(provider?.name ?? "")
  const [kind, setKind] = useState(provider?.kind ?? "contractor")
  const [notes, setNotes] = useState(provider?.notes ?? "")
  return (
    <Modal title={provider ? `Edit ${provider.name}` : "Add a contractor"} onClose={onClose}>
      <form
        className="grid gap-3"
        onSubmit={(event) => {
          event.preventDefault()
          const body = { name: name.trim(), kind, notes: notes.trim() || (provider ? "" : null) }
          void save.run(() => (provider ? patch(`/service-providers/${provider.id}`, body) : post("/service-providers", body)), onDone)
        }}
      >
        <Field label="Name">
          <input className="input" required minLength={2} value={name} onChange={(event) => setName(event.target.value)} />
        </Field>
        <Field label="Kind">
          <select className="input" value={kind} onChange={(event) => setKind(event.target.value)}>
            <option value="contractor">Contractor</option>
            <option value="operator">Facility operator</option>
            <option value="government">Government body</option>
          </select>
        </Field>
        <Field label="Notes">
          <input className="input" value={notes} onChange={(event) => setNotes(event.target.value)} maxLength={300} />
        </Field>
        {save.error ? <ErrorNote message={save.error} /> : null}
        <button type="submit" className="btn btn-primary btn-big" disabled={save.busy}>
          {save.busy ? "Saving…" : "Save"}
        </button>
      </form>
    </Modal>
  )
}
