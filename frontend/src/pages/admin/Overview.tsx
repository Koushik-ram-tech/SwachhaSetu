import { Link } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { greeting } from "../../lib/format.ts"
import { useApi } from "../../lib/useApi.ts"
import { Card, ErrorNote, Hero, Loading, Notice, Stat } from "../../ui/ui.tsx"

type Tally = { total: number; active: number; deactivated: number; by_role: Record<string, { active: number; deactivated: number }> }
type Fleet = { available: number; under_repair: number; retired: number }
type Summary = {
  date: string
  registered: {
    operational: { people: Tally; vehicles: Fleet }
    demonstration: { people: Tally; vehicles: Fleet }
    facilities: Record<string, number>
    duties: number
    mustering_points: number
    contractors: number
  }
  coverage: { corporations: number; wards: number; wards_with_supervisor: number }
  today: {
    duties: { total: number; done: number; in_progress: number; not_started: number; handed_back: number; uncovered: number }
    attendance: { scheduled_today: number; checked_in: number; scheduled_not_checked_in: number }
    fleet: { vehicles: number; ready: number; under_repair: number; gps_live: number; gps_stale_or_offline: number; gps_not_sharing: number }
    reports: { new: number; waiting_for_citizen: number }
    cleanups: Record<string, number>
  }
  test_activity: {
    automated_test_accounts: Tally
    local_development_accounts: Tally
    test_vehicles: Fleet
    reports: Record<string, { total: number; waiting: number }>
  }
  published: { figures: number; sources: number }
}

const ROLES = ["supervisor", "worker", "driver", "citizen", "administrator"]
const ROLE_LABEL: Record<string, string> = { supervisor: "Supervisors", worker: "Workers", driver: "Drivers", citizen: "Citizens", administrator: "Admins" }

/** Three things kept apart: what is registered, what is test activity, and published statistics. */
export function AdminOverview() {
  const auth = useAuth()
  const summary = useApi<Summary>("/admin/summary")
  const data = summary.data

  return (
    <section className="page-in mx-auto grid w-full max-w-5xl gap-6">
      <Hero eyebrow="Administrator" title={greeting(auth.account?.displayName)} text="What is set up, what is happening today, and what is only test data.">
        <div className="flex flex-wrap gap-2">
          <Link to="/app/administrator/people?add=1" className="btn btn-primary">
            + Add staff member
          </Link>
          <Link to="/app/administrator/vehicles?add=1" className="btn btn-ghost">
            + Add vehicle
          </Link>
          <Link to="/app/administrator/assistant" className="btn btn-ghost">
            Ask Setu AI
          </Link>
        </div>
      </Hero>
      {summary.loading && !data ? <Loading /> : null}
      {summary.error ? <ErrorNote message={summary.error} onRetry={summary.reload} /> : null}
      {data ? (
        <>
          <div className="grid gap-3" data-testid="overview-today">
            <h2 className="text-lg font-extrabold">Today in SwachhaSetu</h2>
            <p className="text-sm text-muted">Live from the app's own records for {new Date(data.date).toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" })}. Test records are left out.</p>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Stat label="Routine duties done" value={data.today.duties.done} tone="good" />
              <Stat label="Duties needing cover" value={data.today.duties.uncovered} tone={data.today.duties.uncovered ? "bad" : "plain"} />
              <Stat label="Staff checked in" value={data.today.attendance.checked_in} tone="info" />
              <Stat label="Scheduled, not checked in" value={data.today.attendance.scheduled_not_checked_in} tone="warn" />
              <Stat label="New reports to review" value={data.today.reports.new} tone="warn" />
              <Stat label="Cleanups needing a new assignee" value={data.today.cleanups.needs_new_assignee ?? 0} tone="bad" />
              <Stat label="Vehicles ready" value={data.today.fleet.ready} tone="good" />
              <Stat label="Vehicles sharing GPS now" value={data.today.fleet.gps_live} tone="info" />
            </div>
            <p className="text-sm text-muted">
              {data.today.duties.total} routine duties scheduled · {data.today.duties.in_progress} in progress · {data.today.duties.not_started} not started ·{" "}
              {data.today.fleet.under_repair} vehicle{data.today.fleet.under_repair === 1 ? "" : "s"} under repair · GPS stale or offline: {data.today.fleet.gps_stale_or_offline}
            </p>
          </div>

          <div className="grid gap-3" data-testid="overview-registered">
            <h2 className="text-lg font-extrabold">Registered in the app</h2>
            <div className="grid gap-3 md:grid-cols-2">
              <Resources title="Operational records" note="Entered by an administrator for real use." tally={data.registered.operational.people} fleet={data.registered.operational.vehicles} />
              <Resources
                title="Ejipura demonstration"
                note="Fictional people and DEMO vehicles for the academic demonstration. Not municipal staff."
                tally={data.registered.demonstration.people}
                fleet={data.registered.demonstration.vehicles}
              />
            </div>
            <Card className="grid gap-1 text-sm">
              <h3 className="font-extrabold">Coverage and setup</h3>
              <p>
                {data.coverage.corporations} corporations and {data.coverage.wards} wards loaded (OpenStreetMap). {data.coverage.wards_with_supervisor} ward
                {data.coverage.wards_with_supervisor === 1 ? " has" : "s have"} a supervisor assigned.
              </p>
              <p>
                {data.registered.duties} routine duties · {data.registered.mustering_points} mustering points · {data.registered.contractors} contractors ·{" "}
                {(data.registered.facilities.operational ?? 0) + (data.registered.facilities.demonstration ?? 0)} facilities entered here, plus{" "}
                {data.registered.facilities.community_reference ?? 0} community-mapped and {data.registered.facilities.historical_reference ?? 0} historical references.
              </p>
              <Link to="/app/administrator/areas" className="font-bold underline">
                Manage areas and schedules
              </Link>
            </Card>
          </div>

          <div className="grid gap-3" data-testid="overview-tests">
            <h2 className="text-lg font-extrabold">Test activity</h2>
            <Card className="grid gap-1 text-sm">
              <p>
                <strong>{data.test_activity.automated_test_accounts.total}</strong> accounts were created by the automated tests ({data.test_activity.automated_test_accounts.active} still active,{" "}
                {data.test_activity.automated_test_accounts.deactivated} deactivated). <strong>{data.test_activity.local_development_accounts.total}</strong> are the local sign-in accounts from the seed file.
                They are hidden from People by default and never deleted.
              </p>
              <p>
                Test vehicles: {data.test_activity.test_vehicles.available} available, {data.test_activity.test_vehicles.retired} retired. Test reports:{" "}
                {(data.test_activity.reports.academic_test?.total ?? 0).toLocaleString("en-IN")} ({data.test_activity.reports.academic_test?.waiting ?? 0} still waiting). Demonstration reports:{" "}
                {data.test_activity.reports.demonstration?.total ?? 0}. Real reports: {data.test_activity.reports.operational?.total ?? 0}.
              </p>
              <AccountMath summary={data} />
            </Card>
          </div>

          <div className="grid gap-3">
            <h2 className="text-lg font-extrabold">Published Bengaluru statistics</h2>
            <Notice>
              {data.published.figures} published figures from {data.published.sources} sources are kept separately, with their dates. They describe the city, not this app.{" "}
              <Link to="/app/administrator/reference" className="font-bold underline">
                Open Reference
              </Link>
            </Notice>
          </div>
        </>
      ) : null}
    </section>
  )
}

function Resources({ title, note, tally, fleet }: { title: string; note: string; tally: Tally; fleet: Fleet }) {
  return (
    <Card className="grid content-start gap-2">
      <h3 className="font-extrabold">{title}</h3>
      <p className="text-xs text-muted">{note}</p>
      <ul className="grid gap-1 text-sm">
        {ROLES.filter((role) => tally.by_role[role]).map((role) => (
          <li key={role} className="flex justify-between gap-2 border-t border-line pt-1">
            <span>{ROLE_LABEL[role]}</span>
            <span className="font-bold tabular-nums">
              {tally.by_role[role].active}
              {tally.by_role[role].deactivated ? <span className="font-normal text-muted"> (+{tally.by_role[role].deactivated} deactivated)</span> : null}
            </span>
          </li>
        ))}
        {tally.total === 0 ? <li className="text-muted">No accounts yet.</li> : null}
        <li className="flex justify-between gap-2 border-t border-line pt-1">
          <span>Vehicles</span>
          <span className="font-bold tabular-nums">
            {fleet.available} available{fleet.under_repair ? `, ${fleet.under_repair} under repair` : ""}
            {fleet.retired ? <span className="font-normal text-muted"> (+{fleet.retired} retired)</span> : null}
          </span>
        </li>
      </ul>
    </Card>
  )
}

/** Explains the account numbers so active and total never look inconsistent. */
function AccountMath({ summary }: { summary: Summary }) {
  const groups = [summary.registered.operational.people, summary.registered.demonstration.people, summary.test_activity.automated_test_accounts, summary.test_activity.local_development_accounts]
  const total = groups.reduce((sum, item) => sum + item.total, 0)
  const active = groups.reduce((sum, item) => sum + item.active, 0)
  return (
    <p className="text-xs text-muted">
      All accounts: {total} = {active} active + {total - active} deactivated. Of these, {summary.registered.operational.people.total} are operational,{" "}
      {summary.registered.demonstration.people.total} demonstration, and {summary.test_activity.automated_test_accounts.total + summary.test_activity.local_development_accounts.total} test.
    </p>
  )
}
