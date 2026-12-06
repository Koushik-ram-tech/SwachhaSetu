import { useState } from "react"
import { useSearchParams } from "react-router-dom"
import { patch, post } from "../../lib/api.ts"
import type { PersonRecord, Vehicle } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { CLASS_BADGE, STREAMS, isTestClass, streamLabel, type Ward } from "../../lib/ops.ts"
import { WardPicker } from "../../ui/WardPicker.tsx"
import { Badge, Empty, ErrorNote, Field, Loading, Modal, Page } from "../../ui/ui.tsx"

const TYPES = [
  { value: "auto_tipper", label: "Auto tipper" },
  { value: "compactor", label: "Compactor" },
  { value: "tractor", label: "Tractor" },
  { value: "pushcart", label: "Pushcart" },
  { value: "other", label: "Other" },
]
const TRACKING: Record<string, { label: string; tone: "good" | "warn" | "plain" }> = {
  live: { label: "GPS live", tone: "good" },
  stale: { label: "GPS stale", tone: "warn" },
  offline: { label: "GPS offline", tone: "warn" },
  waiting: { label: "GPS waiting", tone: "plain" },
}
const STATUS: Record<Vehicle["status"], { label: string; tone: "good" | "bad" | "plain" }> = {
  available: { label: "Available", tone: "good" },
  under_repair: { label: "Under repair", tone: "bad" },
  retired: { label: "Retired", tone: "plain" },
}

export function AdminVehicles() {
  const [params, setParams] = useSearchParams()
  const vehicles = useApi<Vehicle[]>("/vehicles")
  const drivers = useApi<PersonRecord[]>("/people?role=driver")
  const workers = useApi<PersonRecord[]>("/people?role=worker")
  const providers = useApi<{ id: string; name: string }[]>("/service-providers")
  const [editing, setEditing] = useState<Vehicle | "new" | null>(params.get("add") === "1" ? "new" : null)
  const [showAll, setShowAll] = useState(false)
  const [query, setQuery] = useState("")
  const hidden = (vehicles.data ?? []).filter((vehicle) => vehicle.status === "retired" || isTestClass(vehicle.record_class))
  const list = (vehicles.data ?? []).filter(
    (vehicle) =>
      (showAll || !(vehicle.status === "retired" || isTestClass(vehicle.record_class))) &&
      (!query.trim() ||
        `${vehicle.registration} ${vehicle.driver_name ?? ""} ${vehicle.helper_name ?? ""} ${vehicle.home_ward_name ?? ""} ${vehicle.type_label}`
          .toLowerCase()
          .includes(query.trim().toLowerCase())),
  )

  function close() {
    setEditing(null)
    if (params.get("add")) setParams({}, { replace: true })
  }

  return (
    <Page title="Vehicles" subtitle="Add vehicles and set who usually drives them." actions={<button type="button" className="btn btn-primary" onClick={() => setEditing("new")}>+ Add vehicle</button>}>
      {vehicles.loading && !vehicles.data ? <Loading /> : null}
      {vehicles.error ? <ErrorNote message={vehicles.error} onRetry={vehicles.reload} /> : null}
      {vehicles.data?.length === 0 ? <Empty title="No vehicles yet">Add the vehicles your team uses.</Empty> : null}
      <div className="flex flex-wrap items-center gap-3">
        <input className="input max-w-sm" placeholder="Search registration, crew or ward" value={query} onChange={(event) => setQuery(event.target.value)} />
        <label className="flex items-center gap-2 text-sm font-semibold">
          <input type="checkbox" checked={showAll} onChange={(event) => setShowAll(event.target.checked)} />
          Show retired and test vehicles ({hidden.length})
        </label>
      </div>
      <div className="card divide-y divide-line">
        {list.map((vehicle) => (
          <button key={vehicle.id} type="button" className="flex w-full items-center justify-between gap-3 p-4 text-left hover:bg-soft transition-colors" onClick={() => setEditing(vehicle)}>
            <div className="grid gap-0.5">
              <span className="font-bold">
                {vehicle.registration} <span className="font-semibold text-muted">· {vehicle.type_label}</span>
              </span>
              <span className="text-sm text-muted">
                {vehicle.driver_name ? `Driver: ${vehicle.driver_name}` : "No driver assigned"}
                {vehicle.helper_name ? ` · Helper: ${vehicle.helper_name}` : " · No helper"}
                {vehicle.home_ward_name ? ` · ${vehicle.home_ward_name}${vehicle.corporation ? ` (${vehicle.corporation.replace("Bengaluru ", "").replace(" City Corporation", "")})` : ""}` : ""}
              </span>
              <span className="text-xs text-muted">
                {vehicle.waste_streams?.length ? `Carries ${vehicle.waste_streams.map(streamLabel).join(", ").toLowerCase()}` : "Waste types not set"}
                {vehicle.capacity_note ? ` · Capacity: ${vehicle.capacity_note}` : " · Capacity not recorded"}
                {vehicle.provider_name ? ` · ${vehicle.provider_name}` : ""}
                {vehicle.open_issues ? ` · ${vehicle.open_issues} open issue${vehicle.open_issues === 1 ? "" : "s"}` : ""}
              </span>
            </div>
            <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
              {CLASS_BADGE[vehicle.record_class ?? ""] ? <Badge tone={CLASS_BADGE[vehicle.record_class ?? ""]!.tone}>{CLASS_BADGE[vehicle.record_class ?? ""]!.label}</Badge> : null}
              {vehicle.tracking && TRACKING[vehicle.tracking] ? <Badge tone={TRACKING[vehicle.tracking].tone}>{TRACKING[vehicle.tracking].label}</Badge> : null}
              <Badge tone={STATUS[vehicle.status].tone}>{STATUS[vehicle.status].label}</Badge>
            </div>
          </button>
        ))}
      </div>
      {editing ? (
        <VehicleForm
          vehicle={editing === "new" ? null : editing}
          drivers={(drivers.data ?? []).filter((person) => person.active && person.record_class !== "automated_test")}
          helpers={(workers.data ?? []).filter((person) => person.active && person.record_class !== "automated_test")}
          providers={providers.data ?? []}
          onClose={close}
          onDone={() => {
            vehicles.reload()
            close()
          }}
        />
      ) : null}
    </Page>
  )
}

function VehicleForm({
  vehicle,
  drivers,
  helpers,
  providers,
  onClose,
  onDone,
}: {
  vehicle: Vehicle | null
  drivers: PersonRecord[]
  helpers: PersonRecord[]
  providers: { id: string; name: string }[]
  onClose: () => void
  onDone: () => void
}) {
  const [streams, setStreams] = useState<string[]>(vehicle?.waste_streams ?? [])
  const [capacity, setCapacity] = useState(vehicle?.capacity_note ?? "")
  const [helper, setHelper] = useState(vehicle?.helper_id ?? "")
  const [provider, setProvider] = useState(vehicle?.service_provider_id ?? "")
  const [ward, setWard] = useState<Ward[]>(vehicle?.home_ward_id ? [{ id: vehicle.home_ward_id, name: vehicle.home_ward_name ?? "Home ward", ward_no: null, corporation: null }] : [])
  const [registration, setRegistration] = useState(vehicle?.registration ?? "")
  const [type, setType] = useState(vehicle?.vehicle_type ?? "auto_tipper")
  const [driver, setDriver] = useState(vehicle?.driver_id ?? "")
  const [status, setStatus] = useState<Vehicle["status"]>(vehicle?.status ?? "available")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save() {
    if (registration.trim().length < 2) return setError("Enter the registration number.")
    setBusy(true)
    setError(null)
    try {
      let id = vehicle?.id
      if (vehicle) {
        await patch(`/vehicles/${vehicle.id}`, {
          registration: registration.trim(),
          vehicle_type: type,
          status,
          ...(driver ? { driver_id: driver } : { clear_driver: true }),
        })
      } else {
        id = (await post<Vehicle>("/vehicles", { registration: registration.trim(), vehicle_type: type, driver_id: driver || null })).id
      }
      await patch(`/vehicles/${id}`, {
        waste_streams: streams,
        capacity_note: capacity.trim(),
        ...(helper ? { helper_id: helper } : { clear_helper: true }),
        ...(ward[0] ? { home_ward_id: ward[0].id } : {}),
        ...(provider ? { service_provider_id: provider } : {}),
      })
      onDone()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save.")
      setBusy(false)
    }
  }

  return (
    <Modal title={vehicle ? `Edit ${vehicle.registration}` : "Add vehicle"} onClose={onClose}>
      <div className="grid gap-4">
        <Field label="Registration number">
          <input className="input uppercase" placeholder="KA 01 AB 1234" value={registration} onChange={(event) => setRegistration(event.target.value)} />
        </Field>
        <Field label="Type">
          <select className="input" value={type} onChange={(event) => setType(event.target.value)}>
            {TYPES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Usual driver" hint={drivers.length === 0 ? "Add a driver in People first." : undefined}>
          <select className="input" value={driver} onChange={(event) => setDriver(event.target.value)}>
            <option value="">No driver</option>
            {drivers.map((person) => (
              <option key={person.id} value={person.id}>
                {person.display_name}
              </option>
            ))}
          </select>
        </Field>
        <fieldset className="grid gap-1.5">
          <legend className="mb-1 text-sm font-bold">Waste it can carry</legend>
          <div className="flex flex-wrap gap-3">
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
          </div>
        </fieldset>
        <Field label="Capacity" hint="As printed on the vehicle or contract, for example 1.5 cubic metres. Leave blank if unknown.">
          <input className="input" value={capacity} onChange={(event) => setCapacity(event.target.value)} maxLength={200} />
        </Field>
        <Field label="Helper">
          <select className="input" value={helper} onChange={(event) => setHelper(event.target.value)}>
            <option value="">No helper</option>
            {helpers.map((person) => (
              <option key={person.id} value={person.id}>
                {person.display_name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Contractor or operator">
          <select className="input" value={provider} onChange={(event) => setProvider(event.target.value)}>
            <option value="">Not set</option>
            {providers.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </Field>
        <WardPicker label="Home ward" value={ward} onChange={(wards) => setWard(wards.slice(-1))} />
        {vehicle ? (
          <Field label="Status">
            <select className="input" value={status} onChange={(event) => setStatus(event.target.value as Vehicle["status"])}>
              <option value="available">Available</option>
              <option value="under_repair">Under repair</option>
              <option value="retired">Retired (no longer used)</option>
            </select>
          </Field>
        ) : null}
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className="btn btn-primary btn-big" onClick={() => void save()} disabled={busy}>
          {busy ? "Saving…" : "Save"}
        </button>
      </div>
    </Modal>
  )
}
