import { useAuth } from "../auth/useAuth.ts"
import { roleLabel } from "../auth/types.ts"
import type { AppRole } from "../auth/types.ts"
import { OperationsHome } from "./operations/OperationsHome.tsx"

export function RoleHomePage({ role }: { role: AppRole }) {
  const auth = useAuth()
  const wards = auth.account?.wards ?? []
  if (role === "supervisor" || role === "administrator") {
    return <OperationsHome title={`${roleLabel(role)} overview`} />
  }
  return (
    <section className="max-w-3xl">
      <h1 className="font-display text-5xl text-forest">{roleLabel(role)} overview</h1>
      <p className="mt-4 text-lg">
        Signed in as {auth.account?.displayName}. This overview confirms the account and its
        ward assignment. It is not a performance report.
      </p>
      <h2 className="mt-8 font-display text-2xl text-teal">Ward assignment</h2>
      {wards.length === 0 ? (
        <p className="mt-2">No ward is assigned to this account.</p>
      ) : (
        <ul className="mt-3 grid gap-2">
          {wards.map((ward) => (
            <li key={ward.id} className="rounded-2xl bg-white px-4 py-3">
              {ward.name}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-6 text-sm leading-6 text-teal">
        Routing, complaints, fleet status, and detection remain planned. Nothing on this page
        estimates work completed or vehicles on the road.
      </p>
    </section>
  )
}
