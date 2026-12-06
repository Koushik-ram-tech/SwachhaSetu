-- Simple workflow (D39): real staff accounts, real vehicles, and cleanup jobs
-- created directly from accepted reports. Replaces the simulated scenario path
-- in the user interface. Older tables are left in place and are no longer used
-- by the application.

-- Staff details on profiles -------------------------------------------------

alter table public.profiles add column if not exists phone text;
alter table public.profiles add column if not exists active boolean not null default true;
alter table public.profiles add column if not exists on_duty boolean not null default true;

alter table public.profiles drop constraint if exists profiles_phone_len;
alter table public.profiles
  add constraint profiles_phone_len check (phone is null or char_length(phone) <= 20);

-- Complaints: city-wide supervisor access and duplicate links ---------------

create or replace function public.is_staff_manager()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select public.has_role('supervisor') or public.has_role('administrator');
$$;

revoke all on function public.is_staff_manager() from public;
grant execute on function public.is_staff_manager() to authenticated;


alter table public.complaints add column if not exists duplicate_of uuid references public.complaints (id);

-- cleanup_task_id on complaints and incidents now points at cleanup_jobs.
alter table public.waste_incidents drop constraint if exists waste_incidents_cleanup_task_id_fkey;

-- Vehicles ------------------------------------------------------------------

create table if not exists public.fleet_vehicles (
  id uuid primary key default gen_random_uuid(),
  registration text not null,
  vehicle_type text not null,
  status text not null default 'available',
  driver_id uuid references public.profiles (id) on delete set null,
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint fleet_vehicles_registration_len check (char_length(registration) between 2 and 20),
  constraint fleet_vehicles_type check (
    vehicle_type in ('auto_tipper', 'compactor', 'tractor', 'pushcart', 'other')
  ),
  constraint fleet_vehicles_status check (status in ('available', 'under_repair', 'retired'))
);

create unique index if not exists fleet_vehicles_registration_idx
  on public.fleet_vehicles (upper(registration));
create unique index if not exists fleet_vehicles_driver_idx
  on public.fleet_vehicles (driver_id) where driver_id is not null and status <> 'retired';

-- Cleanup jobs --------------------------------------------------------------

create table if not exists public.cleanup_jobs (
  id uuid primary key default gen_random_uuid(),
  complaint_id uuid not null unique references public.complaints (id),
  reference text not null,
  latitude double precision not null,
  longitude double precision not null,
  description text,
  instructions text,
  scheduled_for date not null default current_date,
  worker_id uuid references public.profiles (id),
  driver_id uuid references public.profiles (id),
  vehicle_id uuid references public.fleet_vehicles (id),
  status text not null default 'assigned',
  pickup_status text not null default 'not_needed',
  after_photo_path text,
  worker_note text,
  review_note text,
  created_by uuid not null references public.profiles (id),
  created_at timestamptz not null default now(),
  started_at timestamptz,
  submitted_at timestamptz,
  collected_at timestamptz,
  completed_at timestamptz,
  completed_by uuid references public.profiles (id),
  updated_at timestamptz not null default now(),
  constraint cleanup_jobs_status check (
    status in ('assigned', 'in_progress', 'awaiting_review', 'needs_reassignment', 'completed', 'cancelled')
  ),
  constraint cleanup_jobs_pickup check (pickup_status in ('not_needed', 'pending', 'collected')),
  constraint cleanup_jobs_instructions_len check (instructions is null or char_length(instructions) <= 500),
  constraint cleanup_jobs_note_len check (worker_note is null or char_length(worker_note) <= 500),
  constraint cleanup_jobs_review_len check (review_note is null or char_length(review_note) <= 500)
);

create index if not exists cleanup_jobs_worker_idx on public.cleanup_jobs (worker_id, status);
create index if not exists cleanup_jobs_driver_idx on public.cleanup_jobs (driver_id, status);
create index if not exists cleanup_jobs_status_idx on public.cleanup_jobs (status, scheduled_for);

-- cleanup_task_id now points at cleanup_jobs. Older rows may still hold ids of
-- retired simulated tasks, so the new key is not validated against history.
alter table public.complaints drop constraint if exists complaints_cleanup_task_fk;
alter table public.complaints
  add constraint complaints_cleanup_task_fk
  foreign key (cleanup_task_id) references public.cleanup_jobs (id) not valid;

-- Vehicle problems ----------------------------------------------------------

create table if not exists public.vehicle_issues (
  id uuid primary key default gen_random_uuid(),
  vehicle_id uuid not null references public.fleet_vehicles (id) on delete cascade,
  reported_by uuid not null references public.profiles (id),
  description text not null,
  status text not null default 'open',
  created_at timestamptz not null default now(),
  resolved_at timestamptz,
  resolved_by uuid references public.profiles (id),
  constraint vehicle_issues_status check (status in ('open', 'resolved')),
  constraint vehicle_issues_description_len check (char_length(description) between 3 and 500)
);

create index if not exists vehicle_issues_open_idx on public.vehicle_issues (status, created_at desc);

-- Guards --------------------------------------------------------------------


create or replace function public.cleanup_jobs_guard()
returns trigger
language plpgsql
as $$
begin
  new.updated_at := now();
  -- Server-side maintenance (no signed-in user) and supervisors may change anything.
  if auth.uid() is null or public.is_staff_manager() then
    return new;
  end if;
  if new.complaint_id is distinct from old.complaint_id
     or new.worker_id is distinct from old.worker_id
     or new.driver_id is distinct from old.driver_id
     or new.vehicle_id is distinct from old.vehicle_id
     or new.instructions is distinct from old.instructions
     or new.scheduled_for is distinct from old.scheduled_for
     or new.review_note is distinct from old.review_note
     or new.completed_by is distinct from old.completed_by
     or new.latitude is distinct from old.latitude
     or new.longitude is distinct from old.longitude then
    raise exception 'Only a supervisor can change this job';
  end if;
  if new.status is distinct from old.status then
    if old.worker_id is distinct from auth.uid() then
      raise exception 'Only the assigned worker can change the job status';
    end if;
    if (old.status, new.status) not in (
      ('assigned', 'in_progress'),
      ('assigned', 'awaiting_review'),
      ('in_progress', 'awaiting_review'),
      ('assigned', 'needs_reassignment'),
      ('in_progress', 'needs_reassignment')
    ) then
      raise exception 'That job status change is not allowed';
    end if;
  end if;
  if new.pickup_status is distinct from old.pickup_status then
    if old.driver_id is distinct from auth.uid() then
      raise exception 'Only the assigned driver can record collection';
    end if;
    if not (old.pickup_status = 'pending' and new.pickup_status = 'collected') then
      raise exception 'That collection change is not allowed';
    end if;
  end if;
  return new;
end;
$$;

drop trigger if exists cleanup_jobs_guard on public.cleanup_jobs;
create trigger cleanup_jobs_guard
  before update on public.cleanup_jobs
  for each row execute function public.cleanup_jobs_guard();

create or replace function public.touch_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists fleet_vehicles_touch on public.fleet_vehicles;
create trigger fleet_vehicles_touch
  before update on public.fleet_vehicles
  for each row execute function public.touch_updated_at();

-- Row level security --------------------------------------------------------

alter table public.fleet_vehicles enable row level security;
alter table public.cleanup_jobs enable row level security;
alter table public.vehicle_issues enable row level security;
alter table public.fleet_vehicles force row level security;
alter table public.cleanup_jobs force row level security;
alter table public.vehicle_issues force row level security;

grant select, insert, update on public.fleet_vehicles to authenticated;
grant select, insert, update on public.cleanup_jobs to authenticated;
grant select, insert, update on public.vehicle_issues to authenticated;

drop policy if exists fleet_vehicles_read on public.fleet_vehicles;
create policy fleet_vehicles_read on public.fleet_vehicles
  for select to authenticated
  using (public.is_staff_manager() or driver_id = auth.uid());

drop policy if exists fleet_vehicles_manage on public.fleet_vehicles;
create policy fleet_vehicles_manage on public.fleet_vehicles
  for all to authenticated
  using (public.is_staff_manager())
  with check (public.is_staff_manager());

drop policy if exists cleanup_jobs_read on public.cleanup_jobs;
create policy cleanup_jobs_read on public.cleanup_jobs
  for select to authenticated
  using (public.is_staff_manager() or worker_id = auth.uid() or driver_id = auth.uid());

drop policy if exists cleanup_jobs_insert on public.cleanup_jobs;
create policy cleanup_jobs_insert on public.cleanup_jobs
  for insert to authenticated
  with check (public.is_staff_manager() and created_by = auth.uid());

drop policy if exists cleanup_jobs_update on public.cleanup_jobs;
create policy cleanup_jobs_update on public.cleanup_jobs
  for update to authenticated
  using (public.is_staff_manager() or worker_id = auth.uid() or driver_id = auth.uid())
  with check (public.is_staff_manager() or worker_id = auth.uid() or driver_id = auth.uid());

drop policy if exists vehicle_issues_read on public.vehicle_issues;
create policy vehicle_issues_read on public.vehicle_issues
  for select to authenticated
  using (public.is_staff_manager() or reported_by = auth.uid());

drop policy if exists vehicle_issues_insert on public.vehicle_issues;
create policy vehicle_issues_insert on public.vehicle_issues
  for insert to authenticated
  with check (
    reported_by = auth.uid()
    and (
      public.is_staff_manager()
      or exists (
        select 1 from public.fleet_vehicles as vehicle
        where vehicle.id = vehicle_issues.vehicle_id and vehicle.driver_id = auth.uid()
      )
    )
  );

drop policy if exists vehicle_issues_resolve on public.vehicle_issues;
create policy vehicle_issues_resolve on public.vehicle_issues
  for update to authenticated
  using (public.is_staff_manager())
  with check (public.is_staff_manager());

-- Performance ---------------------------------------------------------------
-- Role checks in policies are wrapped in a sub-select so Postgres evaluates
-- them once per query instead of once per row.

create index if not exists complaint_duplicate_left_idx
  on public.complaint_duplicate_candidates (left_complaint_id) where status = 'candidate';
create index if not exists complaint_duplicate_right_idx
  on public.complaint_duplicate_candidates (right_complaint_id) where status = 'candidate';
create index if not exists complaints_cleanup_task_idx on public.complaints (cleanup_task_id);
create index if not exists complaints_duplicate_of_idx on public.complaints (duplicate_of);

drop policy if exists complaints_staff_read on public.complaints;
create policy complaints_staff_read on public.complaints
  for select to authenticated
  using ((select public.is_staff_manager()));

drop policy if exists complaints_staff_update on public.complaints;
create policy complaints_staff_update on public.complaints
  for update to authenticated
  using ((select public.is_staff_manager()))
  with check ((select public.is_staff_manager()));

drop policy if exists complaints_citizen_read on public.complaints;
create policy complaints_citizen_read on public.complaints
  for select to authenticated
  using (reporter_id = (select auth.uid()));

drop policy if exists complaint_duplicates_staff on public.complaint_duplicate_candidates;
create policy complaint_duplicates_staff on public.complaint_duplicate_candidates
  for select to authenticated
  using ((select public.is_staff_manager()));

drop policy if exists cleanup_jobs_read on public.cleanup_jobs;
create policy cleanup_jobs_read on public.cleanup_jobs
  for select to authenticated
  using ((select public.is_staff_manager()) or worker_id = (select auth.uid()) or driver_id = (select auth.uid()));

drop policy if exists cleanup_jobs_update on public.cleanup_jobs;
create policy cleanup_jobs_update on public.cleanup_jobs
  for update to authenticated
  using ((select public.is_staff_manager()) or worker_id = (select auth.uid()) or driver_id = (select auth.uid()))
  with check ((select public.is_staff_manager()) or worker_id = (select auth.uid()) or driver_id = (select auth.uid()));

drop policy if exists fleet_vehicles_read on public.fleet_vehicles;
create policy fleet_vehicles_read on public.fleet_vehicles
  for select to authenticated
  using ((select public.is_staff_manager()) or driver_id = (select auth.uid()));
