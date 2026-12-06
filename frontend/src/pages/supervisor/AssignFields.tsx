import { useEffect } from "react"
import type { StaffMember, Vehicle } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { Field, Notice } from "../../ui/ui.tsx"

export type Assignment = { workerId: string; needsVehicle: boolean; driverId: string; vehicleId: string; helperId?: string; windowStart?: string }

const UNAVAILABLE = new Set(["absent", "ended", "off_duty", "late"])

function personLabel(person: StaffMember, extra = ""): string {
  if (!person.on_duty) return `${person.display_name} · off duty`
  const state = person.attendance && person.attendance !== "not_checked_in" ? ` · ${person.attendance_label}` : ""
  return `${person.display_name}${state}${extra}`
}

export function AssignFields({ value, onChange }: { value: Assignment; onChange: (value: Assignment) => void }) {
  const staff = useApi<StaffMember[]>("/staff")
  const vehicles = useApi<Vehicle[]>("/vehicles")
  const workers = (staff.data ?? []).filter((person) => person.role === "worker")
  const helpers = workers.filter((person) => person.designation === "collection_helper" || person.id === value.helperId)
  const drivers = (staff.data ?? []).filter((person) => person.role === "driver")
  const usable = (vehicles.data ?? []).filter((vehicle) => vehicle.status === "available")

  // Picking a driver selects their usual vehicle.
  useEffect(() => {
    if (!value.needsVehicle || !value.driverId || value.vehicleId) return
    const own = usable.find((vehicle) => vehicle.driver_id === value.driverId)
    if (own) onChange({ ...value, vehicleId: own.id })
  }, [value, usable, onChange])

  if (staff.loading || vehicles.loading) return <p className="text-sm text-muted">Loading team…</p>
  if (workers.length === 0) return <Notice tone="warn">No workers are set up yet. Ask the administrator to add worker accounts.</Notice>

  return (
    <div className="grid gap-4">
      <Field label="Cleanup worker">
        <select className="input" value={value.workerId} onChange={(event) => onChange({ ...value, workerId: event.target.value })}>
          <option value="">Choose a worker</option>
          {workers.map((person) => (
            <option key={person.id} value={person.id} disabled={!person.on_duty || UNAVAILABLE.has(person.attendance ?? "")}>
              {personLabel(person, ` · ${person.open_jobs} open job${person.open_jobs === 1 ? "" : "s"}`)}
            </option>
          ))}
        </select>
      </Field>

      <label className="flex items-center gap-3 rounded-xl border border-line p-3">
        <input
          type="checkbox"
          className="h-5 w-5"
          checked={value.needsVehicle}
          onChange={(event) => onChange({ ...value, needsVehicle: event.target.checked, driverId: "", vehicleId: "", helperId: "", windowStart: "" })}
        />
        <span>
          <span className="block font-bold">Needs a vehicle to take the waste away</span>
          <span className="text-sm text-muted">The driver and helper load the waste with the worker in one booked time window.</span>
        </span>
      </label>

      {value.needsVehicle ? (
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Driver">
            <select className="input" value={value.driverId} onChange={(event) => onChange({ ...value, driverId: event.target.value, vehicleId: "" })}>
              <option value="">Choose a driver</option>
              {drivers.map((person) => (
                <option key={person.id} value={person.id} disabled={!person.on_duty || UNAVAILABLE.has(person.attendance ?? "")}>
                  {personLabel(person)}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Vehicle">
            <select className="input" value={value.vehicleId} onChange={(event) => onChange({ ...value, vehicleId: event.target.value })}>
              <option value="">Choose a vehicle</option>
              {usable.map((vehicle) => (
                <option key={vehicle.id} value={vehicle.id}>
                  {vehicle.registration} · {vehicle.type_label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Helper" hint="Leave as is to use the vehicle's own helper. Every choice is checked again when you save.">
            <select className="input" value={value.helperId ?? ""} onChange={(event) => onChange({ ...value, helperId: event.target.value })}>
              <option value="">The vehicle's own helper</option>
              {helpers.map((person) => (
                <option key={person.id} value={person.id} disabled={!person.on_duty || UNAVAILABLE.has(person.attendance ?? "")}>
                  {personLabel(person)}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Shared start time" hint="Optional. Empty books the earliest time when all of them are free (90 minutes).">
            <input className="input" type="time" min="06:00" max="16:30" value={value.windowStart ?? ""} onChange={(event) => onChange({ ...value, windowStart: event.target.value })} />
          </Field>
          {drivers.length === 0 || usable.length === 0 ? (
            <div className="sm:col-span-2">
              <Notice tone="warn">No {drivers.length === 0 ? "drivers" : "vehicles"} are available right now.</Notice>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

export function assignmentError(value: Assignment): string | null {
  if (!value.workerId) return "Choose a worker."
  if (value.needsVehicle && (!value.driverId || !value.vehicleId)) return "Choose a driver and a vehicle."
  return null
}
