-- D46: coordinated complaint cleanups, routine crew helpers and verified unloading.
-- Additive only. Existing rows keep their meaning; nothing is deleted.

-- A cleanup that needs transport carries its whole crew and a planned service window.
alter table public.cleanup_jobs add column if not exists needs_transport boolean;
alter table public.cleanup_jobs add column if not exists helper_id uuid references public.profiles (id);
alter table public.cleanup_jobs add column if not exists window_start time;
alter table public.cleanup_jobs add column if not exists window_end time;
alter table public.cleanup_jobs add column if not exists worker_ready_at timestamptz;
alter table public.cleanup_jobs add column if not exists driver_ready_at timestamptz;
update public.cleanup_jobs set needs_transport = vehicle_id is not null where needs_transport is null;

-- The helper riding with a routine collection vehicle sees the run on their own day list.
alter table public.duty_runs add column if not exists helper_id uuid references public.profiles (id);
update public.duty_runs as run
set helper_id = vehicle.helper_id
from public.routine_duties as duty, public.fleet_vehicles as vehicle
where duty.id = run.duty_id and duty.kind <> 'sweeping' and vehicle.id = run.vehicle_id
  and run.helper_id is null and run.service_date >= (now() at time zone 'Asia/Kolkata')::date;

-- A hand-over written as free text waits for a supervisor; a listed, compatible facility is verified at once.
alter table public.unloadings add column if not exists verification text not null default 'verified';
alter table public.unloadings drop constraint if exists unloadings_verification_check;
alter table public.unloadings add constraint unloadings_verification_check
  check (verification in ('verified', 'pending', 'rejected'));
alter table public.unloadings add column if not exists verified_by uuid references public.profiles (id);
alter table public.unloadings add column if not exists verified_at timestamptz;
alter table public.unloadings add column if not exists driver_id uuid references public.profiles (id);
update public.unloadings set driver_id = created_by where driver_id is null;
-- Open jobs with a free-text unloading must now be checked. Completed jobs are left as they were.
update public.unloadings as unload
set verification = 'pending'
from public.cleanup_jobs as job
where job.id = unload.job_id and unload.facility_id is null and job.status <> 'completed' and unload.verification = 'verified';

-- The crew helper may read the cleanup they are part of.
drop policy if exists cleanup_jobs_helper_read on public.cleanup_jobs;
create policy cleanup_jobs_helper_read on public.cleanup_jobs
  for select to authenticated using (helper_id = auth.uid());
