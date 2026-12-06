import { Link } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { greeting, when } from "../../lib/format.ts"
import type { Report } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { Badge, Empty, ErrorNote, Hero, Loading, reportTone, useCountUp } from "../../ui/ui.tsx"

export function CitizenHome() {
  const auth = useAuth()
  const reports = useApi<Report[]>("/complaints")
  const list = reports.data ?? []
  const open = list.filter((item) => !["resolved", "rejected", "linked"].includes(item.status)).length
  const cleaned = list.filter((item) => item.status === "resolved").length

  return (
    <section className="page-in mx-auto grid max-w-2xl gap-6">
      <Hero eyebrow="Bengaluru" title={greeting(auth.account?.displayName)} text="Spotted waste on the street? Snap a photo and we'll take it from there.">
        <div className="grid gap-4">
          <div className="flex flex-wrap gap-2">
            <Link to="/app/citizen/report" className="btn btn-primary btn-big w-full text-lg sm:w-fit sm:px-8">
              <span className="text-xl leading-none">+</span> Report waste <span className="arrow">→</span>
            </Link>
            <Link to="/map" className="btn btn-ghost btn-big hidden sm:inline-flex">
              City map
            </Link>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <HeroNumber value={open} label="Being handled" />
            <HeroNumber value={cleaned} label="Cleaned" good />
          </div>
        </div>
      </Hero>

      <div className="grid gap-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-extrabold">Recent reports</h2>
          {list.length > 3 ? (
            <Link to="/app/citizen/reports" className="text-sm font-bold text-gold-text hover:underline">
              See all →
            </Link>
          ) : null}
        </div>
        {reports.loading && !reports.data ? <Loading rows={2} /> : null}
        {reports.error ? <ErrorNote message={reports.error} onRetry={reports.reload} /> : null}
        {reports.data && list.length === 0 ? (
          <Empty title="Nothing reported yet">Your reports and their progress will appear here.</Empty>
        ) : null}
        <div className="stagger grid gap-3">
          {list.slice(0, 3).map((item) => (
            <ReportRow key={item.id} report={item} />
          ))}
        </div>
      </div>
    </section>
  )
}

function HeroNumber({ value, label, good }: { value: number; label: string; good?: boolean }) {
  const shown = useCountUp(value)
  return (
    <div className="rounded-2xl border border-ivory/10 bg-ivory/[0.06] p-4">
      <p className={`text-3xl font-extrabold tabular-nums ${good ? "text-[#7bd389]" : ""}`}>{shown}</p>
      <p className="text-sm font-semibold text-ivory/65">{label}</p>
    </div>
  )
}

export function ReportRow({ report }: { report: Report }) {
  return (
    <Link to={`/app/citizen/reports/${report.id}`} className="card card-link flex items-center justify-between gap-3 p-4">
      <div className="flex min-w-0 items-center gap-3">
        <span className={`h-10 w-1 shrink-0 rounded-full ${report.status === "resolved" ? "bg-good" : report.status === "rejected" ? "bg-line" : "bg-gold"}`} aria-hidden="true" />
        <div className="grid min-w-0 gap-0.5">
          <span className="font-bold">{report.reference}</span>
          <span className="truncate text-sm text-muted">{report.description || "No description"}</span>
          <span className="text-xs text-muted">{when(report.submitted_at)}</span>
        </div>
      </div>
      <Badge tone={reportTone(report.status)}>{report.status_title}</Badge>
    </Link>
  )
}
