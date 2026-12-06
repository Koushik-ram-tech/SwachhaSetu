import { Link } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { day, greeting } from "../../lib/format.ts"
import type { Job } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { MapView } from "../../ui/MapView.tsx"
import { Badge, Empty, ErrorNote, Hero, jobTone, Loading } from "../../ui/ui.tsx"
import { DutyDay } from "../../ui/DutyDay.tsx"


export function WorkerJobs() {
  const auth = useAuth()
  const jobs = useApi<Job[]>("/jobs?status=open")
  const todo = (jobs.data ?? []).filter((job) => job.status === "assigned" || job.status === "in_progress")
  const waiting = (jobs.data ?? []).filter((job) => job.status === "awaiting_review")

  return (
    <section className="page-in mx-auto grid w-full max-w-3xl gap-5">
      <Hero
        eyebrow="My jobs"
        title={greeting(auth.account?.displayName)}
        text={
          jobs.data
            ? todo.length
              ? `Your regular duty is below, plus ${todo.length} extra cleanup${todo.length > 1 ? "s" : ""} from citizen reports.`
              : "Your regular duty for today is below. No extra cleanups right now."
            : "Loading your work…"
        }
      />
      <DutyDay />
      {jobs.loading && !jobs.data ? <Loading /> : null}
      {jobs.error ? <ErrorNote message={jobs.error} onRetry={jobs.reload} /> : null}
      {jobs.data && todo.length === 0 ? <Empty title="No extra cleanups right now">Extra cleanups from citizen reports will show up here. Your regular duty is above.</Empty> : null}
      {todo.length > 1 ? (
        <MapView className="h-56" points={todo.map((job, index) => ({ id: job.id, lat: job.latitude, lng: job.longitude, label: String(index + 1), title: job.reference }))} />
      ) : null}
      <div className="stagger grid gap-2">
        {todo.map((job, index) => (
          <Link key={job.id} to={`/app/worker/jobs/${job.id}`} className="card flex items-center gap-3 p-4 card-link">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand font-extrabold text-onbrand">{index + 1}</span>
            <div className="grid min-w-0 flex-1 gap-0.5">
              <span className="font-bold">{job.reference}</span>
              <span className="truncate text-sm text-muted">{job.instructions || job.description || "Clean up the reported spot"}</span>
              <span className="text-xs text-muted">
                {day(job.scheduled_for)}
                {job.window ? ` · ${job.window}` : ""}
                {job.vehicle ? ` · with ${job.vehicle.registration}` : ""}
                {job.helper && job.worker?.id !== auth.account?.id ? " · you are the helper" : ""}
              </span>
            </div>
            <Badge tone={jobTone(job.status)}>{job.status_label}</Badge>
          </Link>
        ))}
      </div>
      {waiting.length > 0 ? (
        <div className="grid gap-2">
          <h2 className="text-lg font-extrabold">Waiting for approval</h2>
          {waiting.map((job) => (
            <Link key={job.id} to={`/app/worker/jobs/${job.id}`} className="card flex items-center justify-between gap-3 p-4 opacity-80">
              <span className="font-bold">{job.reference}</span>
              <Badge tone="info">Sent</Badge>
            </Link>
          ))}
        </div>
      ) : null}
    </section>
  )
}
