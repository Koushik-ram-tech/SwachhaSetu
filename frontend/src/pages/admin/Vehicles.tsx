import { useState } from "react"
import { useSearchParams } from "react-router-dom"
import { patch, post } from "../../lib/api.ts"
import type { PersonRecord, Vehicle } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { Badge, Empty, ErrorNote, Field, Loading, Modal, Page } from "../../ui/ui.tsx"

const TYPES = [
  { value: "auto_tipper", label: "Auto tipper" },
  { value: "compactor", label: "Compactor" },
  { value: "tractor", label: "Tractor" },
  { value: "pushcart", label: "Pushcart" },
  { value: "other", label: "Other" },
]
const STATUS: Record<Vehicle["status"], { label: string; tone: "good" | "bad" | "plain" }> = {
  available: { label: "Available", tone: "good" },
  under_repair: { label: "Under repair", tone: "bad" },
  retired: { label: "Retired", tone: "plain" },
}

export function AdminVehicles() {
  const [params, setParams] = useSearchParams()
  const vehicles = useApi<Vehicle[]>("/vehicles")
  const drivers = useApi<PersonRecord[]>("/people?role=driver")
  const [editing, setEditing] = useState<Vehicle | "new" | null>(params.get("add") === "1" ? "new" : null)

  function close() {
    setEditing(null)
    if (params.get("add")) setParams({}, { replace: true })
  }

  return (
    <Page title="Vehicles" subtitle="Add vehicles and set who usually drives them." actions={<button type="button" className="btn btn-primary" onClick={() => setEditing("new")}>+ Add vehicle</button>}>
      {vehicles.loading && !vehicles.data ? <Loading /> : null}
      {vehicles.error ? <ErrorNote message={vehicles.error} onRetry={vehicles.reload} /> : null}
      {vehicles.data?.length === 0 ? <Empty title="No vehicles yet">Add the vehicles your team uses.</Empty> : null}
      <div className="card divide-y divide-line">
        {vehicles.data?.map((vehicle) => (
          <button key={vehicle.id} type="button" className="flex w-full items-center justify-between gap-3 p-4 text-left hover:bg-soft transition-colors" onClick={() => setEditing(vehicle)}>
            <div className="grid gap-0.5">
              <span className="font-bold">
                {vehicle.registration} <span className="font-semibold text-muted">· {vehicle.type_label}</span>
              </span>
              <span className="text-sm text-muted">{vehicle.driver_name ? `Driver: ${vehicle.driver_name}` : "No driver assigned"}</span>
            </div>
            <Badge tone={STATUS[vehicle.status].tone}>{STATUS[vehicle.status].label}</Badge>
          </button>
        ))}
      </div>
      {editing ? (
        <VehicleForm
          vehicle={editing === "new" ? null : editing}
          drivers={(drivers.data ?? []).filter((person) => person.active)}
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

function VehicleForm({ vehicle, drivers, onClose, onDone }: { vehicle: Vehicle | null; drivers: PersonRecord[]; onClose: () => void; onDone: () => void }) {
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
      if (vehicle) {
        await patch(`/vehicles/${vehicle.id}`, {
          registration: registration.trim(),
          vehicle_type: type,
          status,
          ...(driver ? { driver_id: driver } : { clear_driver: true }),
        })
      } else {
        await post("/vehicles", { registration: registration.trim(), vehicle_type: type, driver_id: driver || null })
      }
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
