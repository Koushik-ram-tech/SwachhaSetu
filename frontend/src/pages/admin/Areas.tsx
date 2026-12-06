import { useState, type FormEvent, type ReactNode } from "react"
import { patch, post } from "../../lib/api.ts"
import { DAYS, DUTY_KINDS, FACILITY_TYPES, STREAMS, streamLabel, type Facility, type Ward } from "../../lib/ops.ts"
import type { PersonRecord, Vehicle } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { WardPicker } from "../../ui/WardPicker.tsx"
import { Badge, Card, ErrorNote, Field, Loading, Page } from "../../ui/ui.tsx"

type Point = { id: string; name: string; ward_name: string | null; latitude: number | null; longitude: number | null }
type Provider = { id: string; name: string; kind: string }
type Duty = {
  id: string
  kind: string
  title: string
  street_notes: string | null
  days: string
  ward_name: string | null
  worker_name: string | null
  driver_name: string | null
  start_time: string | null
  end_time: string | null
  active: boolean
}

const SOURCE_LABEL: Record<string, string> = {
  name_only: "Named in BBMP's 2023-24 report, location not published",
  community_mapped: "OpenStreetMap, community-mapped, may be out of date",
  administrator_entered: "Entered here",
}

/** Places, contractors and routine schedules. Only what the administrator actually knows is entered. */
export function AdminAreas() {
  return (
    <Page title="Areas and schedules" subtitle="Enter only places, contractors and schedules you actually have. Nothing here is filled in for you.">
      <div className="grid gap-4 lg:grid-cols-2">
        <Duties />
        <Points />
        <Facilities />
        <Providers />
      </div>
    </Page>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card className="grid content-start gap-3">
      <h2 className="text-lg font-extrabold">{title}</h2>
      {children}
    </Card>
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

function coords(lat: string, lng: string): { latitude?: number; longitude?: number } | null {
  if (!lat.trim() && !lng.trim()) return {}
  const latitude = Number(lat)
  const longitude = Number(lng)
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return null
  return { latitude, longitude }
}

function Duties() {
  const duties = useApi<Duty[]>("/routine-duties")
  const workers = useApi<PersonRecord[]>("/people?role=worker")
  const drivers = useApi<PersonRecord[]>("/people?role=driver")
  const vehicles = useApi<Vehicle[]>("/vehicles")
  const points = useApi<Point[]>("/mustering-points")
  const save = useSave()
  const [kind, setKind] = useState<string>("sweeping")
  const [title, setTitle] = useState("")
  const [streets, setStreets] = useState("")
  const [ward, setWard] = useState<Ward[]>([])
  const [person, setPerson] = useState("")
  const [vehicle, setVehicle] = useState("")
  const [point, setPoint] = useState("")
  const [days, setDays] = useState("123456")
  const [start, setStart] = useState("06:00")
  const [end, setEnd] = useState("14:00")
  const [note, setNote] = useState("")
  const role = DUTY_KINDS.find((item) => item.value === kind)?.role ?? "worker"
  const people = ((role === "worker" ? workers.data : drivers.data) ?? []).filter((item) => item.active)

  function submit(event: FormEvent) {
    event.preventDefault()
    void save.run(
      () =>
        post("/routine-duties", {
          kind,
          title: title.trim(),
          street_notes: streets.trim() || null,
          ward_id: ward[0]?.id ?? null,
          ...(role === "worker" ? { worker_id: person || null } : { driver_id: person || null, vehicle_id: vehicle || null }),
          mustering_point_id: point || null,
          days,
          start_time: start || null,
          end_time: end || null,
          citizen_note: note.trim() || null,
        }),
      () => {
        setTitle("")
        setStreets("")
        setNote("")
        duties.reload()
      },
    )
  }

  return (
    <Section title="Routine duties">
      <p className="text-sm text-muted">Sweeping beats and collection routes that repeat each week. They appear on the person's day and on the supervisor's board.</p>
      {duties.loading && !duties.data ? <Loading rows={2} /> : null}
      <ul className="grid gap-2 text-sm">
        {(duties.data ?? []).filter((duty) => duty.active).map((duty) => (
          <li key={duty.id} className="flex items-start justify-between gap-2 rounded-lg border border-line p-2.5">
            <span className="grid gap-0.5">
              <span className="font-bold">{duty.title}</span>
              <span className="text-muted">
                {DUTY_KINDS.find((item) => item.value === duty.kind)?.label} · {duty.worker_name ?? duty.driver_name ?? "No one"}
                {duty.ward_name ? ` · ${duty.ward_name}` : ""}
                {duty.start_time ? ` · ${duty.start_time}–${duty.end_time ?? ""}` : ""} · {duty.days.split("").map((day) => DAYS[Number(day) - 1]).join(" ")}
              </span>
            </span>
            <button type="button" className="btn btn-outline !px-3 !py-1 text-xs" onClick={() => void save.run(() => patch(`/routine-duties/${duty.id}`, { active: false }), duties.reload)}>
              Stop
            </button>
          </li>
        ))}
      </ul>
      <form className="grid gap-3 border-t border-line pt-3" onSubmit={submit}>
        <h3 className="font-bold">Add a duty</h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Kind">
            <select className="input" value={kind} onChange={(event) => { setKind(event.target.value); setPerson("") }}>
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
                {(vehicles.data ?? []).filter((item) => item.status !== "retired").map((item) => (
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
              {(points.data ?? []).map((item) => (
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
        <Field label="Note for citizens in this ward" hint="Optional. Shown on the report form, for example 'Collection from 6:30 am'. Only enter a timetable you actually run.">
          <input className="input" value={note} onChange={(event) => setNote(event.target.value)} maxLength={300} />
        </Field>
        {save.error ? <ErrorNote message={save.error} /> : null}
        <button type="submit" className="btn btn-primary" disabled={save.busy || !days}>
          Save duty
        </button>
      </form>
    </Section>
  )
}

function Points() {
  const points = useApi<Point[]>("/mustering-points")
  const save = useSave()
  const [name, setName] = useState("")
  const [ward, setWard] = useState<Ward[]>([])
  const [lat, setLat] = useState("")
  const [lng, setLng] = useState("")

  function submit(event: FormEvent) {
    event.preventDefault()
    const place = coords(lat, lng)
    if (place === null) return
    void save.run(
      () => post("/mustering-points", { name: name.trim(), ward_id: ward[0]?.id ?? null, ...place }),
      () => {
        setName("")
        setLat("")
        setLng("")
        points.reload()
      },
    )
  }

  return (
    <Section title="Mustering points">
      <p className="text-sm text-muted">Where crews and vehicles report at the start of the day.</p>
      <ul className="grid gap-1 text-sm">
        {(points.data ?? []).map((item) => (
          <li key={item.id}>
            <span className="font-bold">{item.name}</span>
            <span className="text-muted">
              {item.ward_name ? ` · ${item.ward_name}` : ""}
              {item.latitude == null ? " · location not entered" : ""}
            </span>
          </li>
        ))}
      </ul>
      <form className="grid gap-3 border-t border-line pt-3" onSubmit={submit}>
        <Field label="Name">
          <input className="input" required minLength={2} value={name} onChange={(event) => setName(event.target.value)} />
        </Field>
        <WardPicker value={ward} onChange={(wards) => setWard(wards.slice(-1))} />
        <LatLng lat={lat} lng={lng} setLat={setLat} setLng={setLng} />
        {save.error ? <ErrorNote message={save.error} /> : null}
        <button type="submit" className="btn btn-primary" disabled={save.busy}>
          Save point
        </button>
      </form>
    </Section>
  )
}

function LatLng({ lat, lng, setLat, setLng }: { lat: string; lng: string; setLat: (value: string) => void; setLng: (value: string) => void }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Field label="Latitude" hint="Optional. Only if you know it.">
        <input className="input" inputMode="decimal" value={lat} onChange={(event) => setLat(event.target.value)} />
      </Field>
      <Field label="Longitude">
        <input className="input" inputMode="decimal" value={lng} onChange={(event) => setLng(event.target.value)} />
      </Field>
    </div>
  )
}

function Facilities() {
  const facilities = useApi<Facility[]>("/facilities")
  const save = useSave()
  const [name, setName] = useState("")
  const [type, setType] = useState("transfer")
  const [streams, setStreams] = useState<string[]>(["wet", "dry"])
  const [lat, setLat] = useState("")
  const [lng, setLng] = useState("")

  function submit(event: FormEvent) {
    event.preventDefault()
    const place = coords(lat, lng)
    if (place === null) return
    void save.run(
      () => post("/facilities", { name: name.trim(), facility_type: type, streams, ...place }),
      () => {
        setName("")
        setLat("")
        setLng("")
        facilities.reload()
      },
    )
  }

  return (
    <Section title="Facilities">
      <p className="text-sm text-muted">Where drivers unload. Each one shows where its details came from.</p>
      <ul className="grid max-h-72 gap-1.5 overflow-y-auto text-sm">
        {(facilities.data ?? []).map((item) => (
          <li key={item.id} className="grid">
            <span className="font-bold">
              {item.name} <span className="font-normal text-muted">· {FACILITY_TYPES.find((entry) => entry.value === item.facility_type)?.label}</span>
            </span>
            <span className="text-xs text-muted">
              {item.streams.length ? `${item.streams.map(streamLabel).join(", ")} · ` : ""}
              {SOURCE_LABEL[item.verification] ?? item.verification}
            </span>
          </li>
        ))}
      </ul>
      <form className="grid gap-3 border-t border-line pt-3" onSubmit={submit}>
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
        <LatLng lat={lat} lng={lng} setLat={setLat} setLng={setLng} />
        {save.error ? <ErrorNote message={save.error} /> : null}
        <button type="submit" className="btn btn-primary" disabled={save.busy}>
          Save facility
        </button>
      </form>
    </Section>
  )
}

function Providers() {
  const providers = useApi<Provider[]>("/service-providers")
  const save = useSave()
  const [name, setName] = useState("")
  const [kind, setKind] = useState("contractor")
  return (
    <Section title="Contractors and operators">
      <p className="text-sm text-muted">Who employs the crews and runs the vehicles. Link people and vehicles to them in People and Vehicles.</p>
      <ul className="grid gap-1 text-sm">
        {(providers.data ?? []).map((item) => (
          <li key={item.id} className="flex items-center gap-2">
            <span className="font-bold">{item.name}</span>
            <Badge tone="plain">{item.kind}</Badge>
          </li>
        ))}
      </ul>
      <form
        className="grid gap-3 border-t border-line pt-3"
        onSubmit={(event) => {
          event.preventDefault()
          void save.run(() => post("/service-providers", { name: name.trim(), kind }), () => {
            setName("")
            providers.reload()
          })
        }}
      >
        <div className="grid gap-3 sm:grid-cols-2">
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
        </div>
        {save.error ? <ErrorNote message={save.error} /> : null}
        <button type="submit" className="btn btn-primary" disabled={save.busy}>
          Save
        </button>
      </form>
    </Section>
  )
}
