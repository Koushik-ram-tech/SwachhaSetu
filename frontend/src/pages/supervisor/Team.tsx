import { useState } from "react"
import { patch } from "../../lib/api.ts"
import { when } from "../../lib/format.ts"
import type { StaffMember, Vehicle, VehicleIssue } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { Badge, Card, ErrorNote, Loading, Notice, Page } from "../../ui/ui.tsx"

export function SupervisorTeam() {
  const staff = useApi<StaffMember[]>("/staff")
  const vehicles = useApi<Vehicle[]>("/vehicles")
  const issues = useApi<VehicleIssue[]>("/vehicle-issues")
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function toggleDuty(person: StaffMember) {
    setError(null)
    setMessage(null)
    try {
      const result = await patch<{ on_duty: boolean; jobs_needing_reassignment: number }>(`/staff/${person.id}/duty`, { on_duty: !person.on_duty })
      staff.setData((staff.data ?? []).map((item) => (item.id === person.id ? { ...item, on_duty: result.on_duty } : item)))
      if (result.jobs_needing_reassignment > 0) {
        setMessage(`${person.display_name} is off duty. ${result.jobs_needing_reassignment} of their cleanups moved to "Needs you" so you can reassign them.`)
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update.")
    }
  }

  async function setVehicle(vehicle: Vehicle, status: Vehicle["status"]) {
    setError(null)
    try {
      await patch(`/vehicles/${vehicle.id}`, { status })
      vehicles.reload()
      issues.reload()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update.")
    }
  }

  const people = staff.data ?? []
  const groups: { title: string; list: StaffMember[] }[] = [
    { title: "Workers", list: people.filter((person) => person.role === "worker") },
    { title: "Drivers", list: people.filter((person) => person.role === "driver") },
  ]

  return (
    <Page title="Team" subtitle="Who is working today, and which vehicles can go out.">
      {error ? <ErrorNote message={error} /> : null}
      {message ? <Notice tone="warn">{message}</Notice> : null}

      {issues.data && issues.data.length > 0 ? (
        <Card className="grid gap-3 border-bad/40">
          <h2 className="text-lg font-extrabold text-bad">Vehicle problems</h2>
          {issues.data.map((issue) => {
            const vehicle = vehicles.data?.find((item) => item.id === issue.vehicle_id)
            return (
              <div key={issue.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-bad-bg p-3">
                <div className="grid gap-0.5">
                  <span className="font-bold">{issue.registration}: “{issue.description}”</span>
                  <span className="text-xs text-muted">
                    Reported by {issue.reported_by} · {when(issue.created_at)}
                  </span>
                </div>
                {vehicle ? (
                  <button type="button" className="btn btn-good" onClick={() => void setVehicle(vehicle, "available")}>
                    Mark fixed
                  </button>
                ) : null}
              </div>
            )
          })}
        </Card>
      ) : null}

      {staff.loading && !staff.data ? <Loading /> : null}
      {staff.error ? <ErrorNote message={staff.error} onRetry={staff.reload} /> : null}
      <div className="grid gap-4 md:grid-cols-2">
        {groups.map((group) => (
          <Card key={group.title} className="grid content-start gap-2">
            <h2 className="text-lg font-extrabold">
              {group.title} <span className="text-sm font-semibold text-muted">· {group.list.filter((p) => p.on_duty).length} on duty</span>
            </h2>
            {group.list.length === 0 ? <p className="text-sm text-muted">No {group.title.toLowerCase()} yet. The administrator adds them.</p> : null}
            {group.list.map((person) => (
              <div key={person.id} className="flex items-center justify-between gap-3 border-t border-line pt-2">
                <div className="grid min-w-0 gap-0.5">
                  <span className="truncate font-bold">{person.display_name}</span>
                  <span className="text-xs text-muted">
                    {person.open_jobs} open job{person.open_jobs === 1 ? "" : "s"}
                    {person.vehicle ? ` · ${person.vehicle}` : ""}
                    {person.phone ? (
                      <>
                        {" · "}
                        <a className="underline" href={`tel:${person.phone}`}>
                          {person.phone}
                        </a>
                      </>
                    ) : null}
                  </span>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={person.on_duty}
                  aria-label={`${person.display_name} on duty`}
                  className={`badge cursor-pointer ${person.on_duty ? "tone-good" : "tone-plain"}`}
                  onClick={() => void toggleDuty(person)}
                >
                  {person.on_duty ? "On duty" : "Off duty"}
                </button>
              </div>
            ))}
          </Card>
        ))}
      </div>

      <Card className="grid gap-2">
        <h2 className="text-lg font-extrabold">Vehicles</h2>
        {vehicles.data?.length === 0 ? <p className="text-sm text-muted">No vehicles yet. The administrator adds them.</p> : null}
        {vehicles.data
          ?.filter((vehicle) => vehicle.status !== "retired")
          .map((vehicle) => (
            <div key={vehicle.id} className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-2">
              <div className="grid gap-0.5">
                <span className="font-bold">
                  {vehicle.registration} <span className="font-semibold text-muted">· {vehicle.type_label}</span>
                </span>
                <span className="text-xs text-muted">{vehicle.driver_name ? `Driver: ${vehicle.driver_name}` : "No regular driver"}</span>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={vehicle.status === "available" ? "good" : "bad"}>{vehicle.status === "available" ? "Available" : "Under repair"}</Badge>
                <button
                  type="button"
                  className="text-sm font-bold underline"
                  onClick={() => void setVehicle(vehicle, vehicle.status === "available" ? "under_repair" : "available")}
                >
                  {vehicle.status === "available" ? "Mark under repair" : "Mark available"}
                </button>
              </div>
            </div>
          ))}
      </Card>
    </Page>
  )
}
