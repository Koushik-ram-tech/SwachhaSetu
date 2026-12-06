import { Link } from "react-router-dom"
import type { Report } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { Empty, ErrorNote, Loading, Page } from "../../ui/ui.tsx"
import { ReportRow } from "./Home.tsx"

export function MyReports() {
  const reports = useApi<Report[]>("/complaints")
  return (
    <Page title="My reports" actions={<Link to="/app/citizen/report" className="btn btn-primary">+ New report</Link>}>
      <div className="mx-auto grid w-full max-w-2xl gap-3">
        {reports.loading && !reports.data ? <Loading /> : null}
        {reports.error ? <ErrorNote message={reports.error} onRetry={reports.reload} /> : null}
        {reports.data?.length === 0 ? (
          <Empty title="No reports yet">
            <Link to="/app/citizen/report" className="btn btn-primary mt-2">
              Report waste
            </Link>
          </Empty>
        ) : null}
        {reports.data?.map((item) => <ReportRow key={item.id} report={item} />)}
      </div>
    </Page>
  )
}
