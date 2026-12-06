-- A cleanup that needs a vehicle cannot be approved while the pickup is still
-- pending (D42). The API refuses first; this constraint makes sure no other
-- path can complete such a job.

alter table public.cleanup_jobs drop constraint if exists cleanup_jobs_pickup_before_completion;
alter table public.cleanup_jobs
  add constraint cleanup_jobs_pickup_before_completion
  check (status <> 'completed' or pickup_status <> 'pending');
