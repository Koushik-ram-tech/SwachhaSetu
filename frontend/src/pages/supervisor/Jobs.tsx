import { useMemo } from "react"
import { Link, useSearchParams } from "react-router-dom"
import { day } from "../../lib/format.ts"
import type { Job } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { Badge, Empty, ErrorNote, jobTone, Loading, Page, Tabs } from "../../ui/ui.tsx"

type Tab = "action" | "progress" | "done"
const GROUPS: Record<Tab, Job["status"][]> = {
  action: ["awaiting_review", "needs_reassignment"],
  progress: ["assigned", "in_progress"],
  done: ["completed"],
}

export function SupervisorJobs() {
  const [params, setParams] = useSearchParams()
  const tab = (params.get("tab") as Tab) || "action"
  const jobs = useApi<Job[]>("/jobs?status=all")
  const counts = useMemo(() => {
    const all = jobs.data ?? []
    return {
      action: all.filter((job) => GROUPS.action.includes(job.status)).length,
      progress: all.filter((job) => GROUPS.progress.includes(job.status)).length,
      done: all.filter((job) => GROUPS.done.includes(job.status)).length,
    }
  }, [jobs.data])
  const visible = (jobs.data ?? []).filter((job) => GROUPS[tab].includes(job.status))

  return (
    <Page title="Cleanups" subtitle="Track assigned work and approve finished cleanups.">
      <Tabs
        value={tab}
        onChange={(value) => setParams({ tab: value }, { replace: true })}
        options={[
          { value: "action", label: "Needs you", count: counts.action },
          { value: "progress", label: "In progress", count: counts.progress },
          { value: "done", label: "Done", count: counts.done },
        ]}
      />
      {jobs.loading && !jobs.data ? <Loading /> : null}
      {jobs.error ? <ErrorNote message={jobs.error} onRetry={jobs.reload} /> : null}
      {jobs.data && visible.length === 0 ? (
        <Empty title={tab === "action" ? "Nothing needs you right now" : "Nothing here"}>
          {tab === "action" ? "Finished cleanups and problems will show up here." : null}
        </Empty>
      ) : null}
      <div className="grid gap-2">
        {visible.map((job) => (
          <Link key={job.id} to={`/app/supervisor/jobs/${job.id}`} className="card flex items-center justify-between gap-3 p-4 card-link">
            <div className="grid min-w-0 gap-0.5">
              <span className="font-bold">{job.reference}</span>
              <span className="truncate text-sm text-muted">
                {job.worker?.name ?? "No worker"}
                {job.vehicle ? ` · ${job.vehicle.registration}` : ""} · {day(job.scheduled_for)}
              </span>
              {job.status === "needs_reassignment" && (job.review_note || job.worker_note) ? (
                <span className="truncate text-xs font-semibold text-bad">{job.worker_note || job.review_note}</span>
              ) : null}
            </div>
            <Badge tone={jobTone(job.status)}>{job.status_label}</Badge>
          </Link>
        ))}
      </div>
    </Page>
  )
}
