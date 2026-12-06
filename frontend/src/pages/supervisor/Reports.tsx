import { useMemo, useState } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import { when } from "../../lib/format.ts"
import type { Report } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Badge, Empty, ErrorNote, Loading, Page, reportTone, Tabs } from "../../ui/ui.tsx"
import { ReportChips } from "./ReportDetail.tsx"

type Tab = "new" | "details" | "assigned" | "done" | "closed"

const GROUPS: Record<Tab, string[]> = {
  new: ["submitted", "under_review"],
  details: ["needs_clarification"],
  assigned: ["verified", "cleanup_task_created"],
  done: ["resolved"],
  closed: ["rejected", "linked"],
}

export function SupervisorReports() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const tab = (params.get("tab") as Tab) || "new"
  const [showMap, setShowMap] = useState(false)
  const [query, setQuery] = useState("")
  const reports = useApi<Report[]>("/complaints")

  const counts = useMemo(() => {
    const all = reports.data ?? []
    return Object.fromEntries(Object.entries(GROUPS).map(([key, statuses]) => [key, all.filter((r) => statuses.includes(r.status)).length])) as Record<Tab, number>
  }, [reports.data])

  const visible = (reports.data ?? []).filter(
    (report) =>
      GROUPS[tab].includes(report.status) &&
      (!query.trim() || `${report.reference} ${report.description ?? ""}`.toLowerCase().includes(query.trim().toLowerCase())),
  )

  return (
    <Page
      title="Reports"
      subtitle="Review what citizens have sent in."
      actions={
        <button type="button" className="btn btn-outline" onClick={() => setShowMap((value) => !value)}>
          {showMap ? "Show list only" : "Show on map"}
        </button>
      }
    >
      <Tabs
        value={tab}
        onChange={(value) => setParams({ tab: value }, { replace: true })}
        options={[
          { value: "new", label: "New", count: counts.new },
          { value: "details", label: "Waiting for details", count: counts.details },
          { value: "assigned", label: "Assigned", count: counts.assigned },
          { value: "done", label: "Cleaned", count: counts.done },
          { value: "closed", label: "Closed", count: counts.closed },
        ]}
      />
      <input className="input" placeholder="Search by reference or description" value={query} onChange={(event) => setQuery(event.target.value)} />
      {reports.loading && !reports.data ? <Loading /> : null}
      {reports.error ? <ErrorNote message={reports.error} onRetry={reports.reload} /> : null}
      {showMap && visible.length > 0 ? (
        <MapView
          className="h-80"
          points={visible.slice(0, 200).map((report) => ({ id: report.id, lat: report.latitude, lng: report.longitude, title: report.reference }))}
          onPointClick={(id) => navigate(`/app/supervisor/reports/${id}`)}
        />
      ) : null}
      {reports.data && visible.length === 0 ? <Empty title="Nothing here">No reports in this list.</Empty> : null}
      <div className="grid gap-2">
        {visible.slice(0, 100).map((report) => (
          <Link key={report.id} to={`/app/supervisor/reports/${report.id}`} className="card flex items-center justify-between gap-3 p-4 card-link">
            <div className="grid min-w-0 gap-0.5">
              <span className="font-bold">{report.reference}</span>
              <span className="truncate text-sm text-muted">{report.description || "No description"}</span>
              <span className="text-xs text-muted">{when(report.submitted_at)}</span>
              <ReportChips report={report} compact />
            </div>
            <div className="flex shrink-0 flex-col items-end gap-1">
              <Badge tone={reportTone(report.status)}>{report.status_title}</Badge>
              {report.has_duplicate_candidates ? <span className="text-xs font-semibold text-warn">Possible repeat</span> : null}
            </div>
          </Link>
        ))}
        {visible.length > 100 ? <p className="text-center text-sm text-muted">Showing the latest 100. Use search to find older ones.</p> : null}
      </div>
    </Page>
  )
}
