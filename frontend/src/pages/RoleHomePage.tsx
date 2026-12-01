import { Link } from "react-router-dom"
import { useAuth } from "../auth/useAuth.ts"
import { roleLabel } from "../auth/types.ts"
import type { AppRole } from "../auth/types.ts"
import { OperationsHome } from "./operations/OperationsHome.tsx"
import { PlannedState } from "../components/PlannedState.tsx"

export function RoleHomePage({ role }: { role: AppRole }) {
  const auth = useAuth()
  const wards = auth.account?.wards ?? []
  if (role === "supervisor" || role === "administrator") {
    return <OperationsHome title={`${roleLabel(role)} overview`} />
  }

  if (role === "citizen") {
    return (
      <section className="mx-auto grid max-w-lg gap-4">
        <div>
          <p className="app-page-kicker">Citizen</p>
          <h1 className="app-page-title">Citizen overview</h1>
          <p className="app-page-lead">Hello {auth.account?.displayName}. You can photograph accumulated waste and track the stored status of that report. This is not a municipal filing.</p>
        </div>
        <article className="surface p-5">
          <h2 className="text-lg text-forest">Ward</h2>
          {wards.length === 0 ? <p className="mt-2 text-teal">No ward is assigned to this account.</p> : wards.map((ward) => <p key={ward.id} className="mt-2">{ward.name}</p>)}
        </article>
        <Link to="/app/citizen/report" className="surface block p-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-amber">Available</p>
          <h2 className="mt-1 text-lg text-forest">Report waste</h2>
          <p className="mt-1 text-sm text-teal">Photograph, confirm a location, and receive a stored reference.</p>
        </Link>
        <Link to="/app/citizen/complaints" className="surface block p-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-amber">Available</p>
          <h2 className="mt-1 text-lg text-forest">My complaints</h2>
          <p className="mt-1 text-sm text-teal">Track the stored status of reports you submitted.</p>
        </Link>
        <Link to="/app/citizen/profile" className="btn btn-primary w-full">
          Open profile
        </Link>
      </section>
    )
  }

  if (role === "worker") {
    return (
      <section className="mx-auto grid max-w-lg gap-4">
        <div>
          <p className="app-page-kicker">Field</p>
          <h1 className="app-page-title">Worker overview</h1>
          <p className="app-page-lead">Signed in as {auth.account?.displayName}. Assigned work is not issued in this stage.</p>
        </div>
        <WardCard wards={wards} />
        <PlannedState title="Assigned tasks" detail="A worker’s task list is not assigned yet." />
      </section>
    )
  }

  return (
    <section className="mx-auto grid max-w-lg gap-4">
      <div>
        <p className="app-page-kicker">Field</p>
        <h1 className="app-page-title">Driver overview</h1>
        <p className="app-page-lead">Signed in as {auth.account?.displayName}. No vehicle is assigned in this stage.</p>
      </div>
      <WardCard wards={wards} />
      <PlannedState title="Assigned vehicle" detail="No vehicle is assigned in this stage." />
    </section>
  )
}

function WardCard({ wards }: { wards: { id: string; name: string }[] }) {
  return (
    <article className="surface p-5">
      <h2 className="text-lg text-forest">Ward assignment</h2>
      {wards.length === 0 ? (
        <p className="mt-2">No ward is assigned to this account.</p>
      ) : (
        <ul className="mt-3 grid gap-2">
          {wards.map((ward) => (
            <li key={ward.id} className="rounded-2xl bg-paper px-4 py-3">
              {ward.name}
            </li>
          ))}
        </ul>
      )}
    </article>
  )
}
