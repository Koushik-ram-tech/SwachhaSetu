import { Link } from "react-router-dom"
import type { Overview, PersonRecord, Vehicle } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { useAuth } from "../../auth/useAuth.ts"
import { greeting } from "../../lib/format.ts"
import { ErrorNote, Hero, Loading, Stat } from "../../ui/ui.tsx"

export function AdminOverview() {
  const auth = useAuth()
  const people = useApi<PersonRecord[]>("/people")
  const vehicles = useApi<Vehicle[]>("/vehicles")
  const overview = useApi<Overview>("/overview")
  const count = (role: PersonRecord["role"]) => (people.data ?? []).filter((person) => person.role === role && person.active).length

  return (
    <section className="page-in mx-auto grid w-full max-w-5xl gap-6">
      <Hero eyebrow="Administrator" title={greeting(auth.account?.displayName)} text="Accounts, vehicles and how the city is doing, at a glance.">
        <div className="flex flex-wrap gap-2">
          <Link to="/app/administrator/people?add=1" className="btn btn-primary">
            + Add staff member
          </Link>
          <Link to="/app/administrator/vehicles?add=1" className="btn btn-ghost">
            + Add vehicle
          </Link>
        </div>
      </Hero>
      {people.loading && !people.data ? <Loading /> : null}
      {people.error ? <ErrorNote message={people.error} onRetry={people.reload} /> : null}
      <div className="grid gap-3">
        <h2 className="text-lg font-extrabold">People</h2>
        <div className="stagger grid grid-cols-2 gap-3 md:grid-cols-5">
          <Stat label="Supervisors" value={count("supervisor")} to="/app/administrator/people?role=supervisor" />
          <Stat label="Workers" value={count("worker")} to="/app/administrator/people?role=worker" />
          <Stat label="Drivers" value={count("driver")} to="/app/administrator/people?role=driver" />
          <Stat label="Citizens" value={count("citizen")} to="/app/administrator/people?role=citizen" />
          <Stat label="Administrators" value={count("administrator")} to="/app/administrator/people?role=administrator" />
        </div>
      </div>
      <div className="grid gap-3">
        <h2 className="text-lg font-extrabold">Vehicles</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Available" value={(vehicles.data ?? []).filter((v) => v.status === "available").length} tone="good" to="/app/administrator/vehicles" />
          <Stat label="Under repair" value={(vehicles.data ?? []).filter((v) => v.status === "under_repair").length} tone="bad" to="/app/administrator/vehicles" />
        </div>
      </div>
      {overview.data ? (
        <div className="grid gap-3">
          <h2 className="text-lg font-extrabold">Reports</h2>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="New, not reviewed" value={overview.data.new_reports} tone="warn" />
            <Stat label="Cleanups in progress" value={overview.data.jobs_open} tone="info" />
            <Stat label="Waiting for approval" value={overview.data.jobs_to_approve} />
            <Stat label="Cleaned today" value={overview.data.done_today} tone="good" />
          </div>
        </div>
      ) : null}
    </section>
  )
}
