-- Stage 2 historical reference data and simulated operations.
-- The Stage 1 identity migration is unchanged.
-- Historical rows stay separate from scenario rows.

create or replace function public.has_operational_role(allowed text[])
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1
    from public.user_roles as assignment
    join public.roles as role_row on role_row.id = assignment.role_id
    where assignment.user_id = auth.uid()
      and role_row.name = any (allowed)
  );
$$;

create or replace function public.can_view_operations(target_ward uuid)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select public.is_administrator()
    or (
      public.has_operational_role(array['supervisor', 'worker', 'driver'])
      and exists (
        select 1
        from public.user_ward_assignments as assignment
        where assignment.user_id = auth.uid()
          and assignment.ward_id = target_ward
      )
    );
$$;

create or replace function public.can_manage_operations(target_ward uuid)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select public.is_administrator()
    or (
      public.has_operational_role(array['supervisor'])
      and exists (
        select 1
        from public.user_ward_assignments as assignment
        where assignment.user_id = auth.uid()
          and assignment.ward_id = target_ward
      )
    );
$$;

revoke all on function public.has_operational_role(text[]) from public;
revoke all on function public.can_view_operations(uuid) from public;
revoke all on function public.can_manage_operations(uuid) from public;
grant execute on function public.has_operational_role(text[]) to authenticated;
grant execute on function public.can_view_operations(uuid) to authenticated;
grant execute on function public.can_manage_operations(uuid) to authenticated;

create table public.waste_streams (
  code text primary key,
  label text not null,
  historical_note text not null
);

insert into public.waste_streams (code, label, historical_note) values
  ('wet', 'Wet waste', 'Operational class. The 2017 sheets used the label mix waste.'),
  ('dry', 'Dry waste', 'Operational class. The 2017 sheets used the label mix waste.'),
  ('sanitary', 'Sanitary waste', 'Kept separate from ordinary wet and dry collection.'),
  ('special_care', 'Special-care waste', 'Not assigned to ordinary collection resources.'),
  ('construction_demolition', 'Construction and demolition waste', 'Separate handling category.'),
  ('uncertain', 'Uncertain waste', 'Requires review before a resource is chosen.');

create table public.vehicle_categories (
  code text primary key,
  label text not null,
  required_driver_role text not null,
  interchangeable_with text[] not null default '{}'
);

insert into public.vehicle_categories (code, label, required_driver_role) values
  ('auto_tipper', 'Auto-tipper', 'auto_tipper_driver'),
  ('compactor', 'Compactor truck', 'compactor_driver'),
  ('pushcart', 'Pushcart', 'pushcart_handler');

create table public.compatibility_rules (
  id bigint generated always as identity primary key,
  waste_stream text not null references public.waste_streams (code),
  vehicle_category text references public.vehicle_categories (code),
  required_qualification text,
  required_equipment text,
  facility_category text,
  allowed boolean not null,
  note text not null,
  unique (waste_stream, vehicle_category, facility_category)
);

insert into public.compatibility_rules (
  waste_stream, vehicle_category, required_qualification, required_equipment, facility_category, allowed, note
) values
  ('wet', 'auto_tipper', 'manual_collection', null, 'transfer_point', true, 'Ordinary wet collection. Not a compliance certificate.'),
  ('dry', 'auto_tipper', 'manual_collection', null, 'transfer_point', true, 'Ordinary dry collection. Not a compliance certificate.'),
  ('wet', 'compactor', null, null, 'processing', true, 'Secondary haul of wet waste. Not interchangeable with an auto-tipper route.'),
  ('dry', 'compactor', null, null, 'processing', true, 'Secondary haul of dry waste.'),
  ('sanitary', 'auto_tipper', 'sanitary_handling', 'sealed_sanitary_container', null, false, 'Ordinary auto-tippers are not given sanitary waste.'),
  ('special_care', 'auto_tipper', 'special_care_handling', 'special_care_kit', null, false, 'Special-care waste stays off ordinary vehicles.'),
  ('special_care', 'compactor', 'special_care_handling', 'special_care_kit', null, false, 'Compactors are not a special-care destination.'),
  ('construction_demolition', 'auto_tipper', null, null, null, false, 'Construction waste is a separate handling category.'),
  ('construction_demolition', 'compactor', null, null, null, false, 'Compactors in this scenario do not take construction waste.'),
  ('uncertain', 'auto_tipper', null, null, null, false, 'Uncertain waste needs review before a vehicle is chosen.'),
  ('uncertain', 'compactor', null, null, null, false, 'Uncertain waste needs review before a vehicle is chosen.');

create table public.data_sources (
  id uuid primary key,
  title text not null,
  url text not null,
  publisher text not null,
  license_status text not null,
  source_type text not null,
  unique (url)
);

create table public.dataset_versions (
  id uuid primary key,
  source_id uuid not null references public.data_sources (id),
  ward_id uuid not null references public.wards (id),
  reference_period text not null,
  boundary_version text not null,
  retrieval_on date not null,
  retrieval_method text not null,
  retrieval_result text not null,
  verification_status text not null,
  checksum text,
  byte_size bigint,
  license_status text not null,
  unique (source_id, reference_period, retrieval_method)
);

create table public.import_runs (
  id uuid primary key,
  dataset_version_id uuid not null references public.dataset_versions (id),
  status text not null,
  accepted_count integer not null check (accepted_count >= 0),
  rejected_count integer not null check (rejected_count >= 0),
  detail jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  constraint import_runs_status_known check (
    status in ('imported_with_unresolved_discrepancies', 'blocked', 'failed', 'rejected')
  )
);

create table public.historical_statistics (
  id uuid primary key,
  dataset_version_id uuid not null references public.dataset_versions (id),
  ward_id uuid not null references public.wards (id),
  statistic_group text not null,
  name text not null,
  numeric_value numeric not null,
  unit text not null,
  verification_status text not null,
  quality_status text not null,
  reconciliation_note text not null,
  provenance text not null,
  unique (dataset_version_id, statistic_group, name)
);

create table public.data_discrepancies (
  id uuid primary key,
  dataset_version_id uuid not null references public.dataset_versions (id),
  code text not null,
  left_label text not null,
  left_value numeric,
  right_label text not null,
  right_value numeric,
  note text not null,
  status text not null default 'unresolved',
  unique (dataset_version_id, code),
  constraint data_discrepancies_open check (status = 'unresolved')
);

create table public.collection_blocks (
  id uuid primary key,
  dataset_version_id uuid not null references public.dataset_versions (id),
  ward_id uuid not null references public.wards (id),
  block_code text not null,
  household_count integer not null check (household_count >= 0),
  regular_households integer check (regular_households is null or regular_households >= 0),
  small_apartment_households integer check (small_apartment_households is null or small_apartment_households >= 0),
  verification_status text not null,
  geometry_type text not null default 'none',
  geom extensions.geometry(MultiPolygon, 4326),
  quality_note text not null,
  provenance text not null,
  unique (dataset_version_id, block_code),
  constraint collection_blocks_geometry check (
    (geometry_type = 'none' and geom is null)
    or (geometry_type = 'approximate_study_area' and geom is not null)
  )
);

create index collection_blocks_geom_gix on public.collection_blocks using gist (geom);

create table public.historical_vehicle_references (
  id uuid primary key,
  dataset_version_id uuid not null references public.dataset_versions (id),
  block_code text,
  registration_text text not null,
  vehicle_kind text not null,
  sheet_label text not null,
  note text not null,
  provenance text not null,
  unique (dataset_version_id, registration_text, block_code)
);

create table public.scenarios (
  id uuid primary key,
  ward_id uuid not null references public.wards (id),
  code text not null,
  scenario_date date not null,
  time_zone text not null default 'Asia/Kolkata',
  random_seed integer not null,
  dataset_version_id uuid references public.dataset_versions (id),
  assumptions jsonb not null,
  generation_fingerprint text,
  status text not null default 'draft',
  created_by uuid not null references public.profiles (id),
  provenance text not null default 'synthetic_simulation',
  created_at timestamptz not null default now(),
  unique (ward_id, code),
  constraint scenarios_timezone check (time_zone = 'Asia/Kolkata'),
  constraint scenarios_provenance check (provenance = 'synthetic_simulation'),
  constraint scenarios_status check (status in ('draft', 'generated'))
);

create table public.workers (
  id uuid primary key,
  scenario_id uuid not null references public.scenarios (id) on delete cascade,
  synthetic_code text not null,
  display_name text not null,
  worker_role text not null,
  ward_id uuid not null references public.wards (id),
  availability text not null default 'available',
  equipment_note text not null default '',
  routine_note text not null default '',
  provenance text not null default 'synthetic_simulation',
  unique (scenario_id, synthetic_code),
  constraint workers_role_known check (
    worker_role in (
      'pourakarmika', 'auto_tipper_driver', 'auto_tipper_helper',
      'compactor_driver', 'compactor_helper', 'pushcart_handler', 'supervisor'
    )
  ),
  constraint workers_availability check (availability in ('available', 'unavailable')),
  constraint workers_simulated check (provenance = 'synthetic_simulation')
);

create table public.worker_qualifications (
  worker_id uuid not null references public.workers (id) on delete cascade,
  qualification text not null,
  primary key (worker_id, qualification)
);

create table public.shifts (
  id uuid primary key,
  scenario_id uuid not null references public.scenarios (id) on delete cascade,
  name text not null,
  starts_at timestamptz not null,
  ends_at timestamptz not null,
  rest_minutes integer not null check (rest_minutes >= 0),
  check (ends_at > starts_at)
);

create table public.worker_shifts (
  worker_id uuid primary key references public.workers (id) on delete cascade,
  shift_id uuid not null references public.shifts (id) on delete cascade
);

create table public.worker_attendance (
  id uuid primary key,
  worker_id uuid not null references public.workers (id) on delete cascade,
  work_date date not null,
  status text not null,
  unique (worker_id, work_date),
  constraint worker_attendance_status check (status in ('present', 'absent'))
);

create table public.cleanup_teams (
  id uuid primary key,
  scenario_id uuid not null references public.scenarios (id) on delete cascade,
  name text not null,
  required_size integer not null check (required_size > 0),
  size_basis text not null,
  provenance text not null default 'synthetic_simulation'
);

create table public.cleanup_team_members (
  team_id uuid not null references public.cleanup_teams (id) on delete cascade,
  worker_id uuid not null references public.workers (id) on delete cascade,
  primary key (team_id, worker_id),
  unique (worker_id)
);

create table public.vehicles (
  id uuid primary key,
  scenario_id uuid not null references public.scenarios (id) on delete cascade,
  synthetic_code text not null,
  category_code text not null references public.vehicle_categories (code),
  ward_id uuid not null references public.wards (id),
  availability text not null default 'available',
  capacity numeric not null check (capacity >= 0),
  capacity_unit text not null,
  capacity_provenance text not null,
  current_load numeric not null default 0 check (current_load >= 0),
  waste_streams text[] not null,
  required_driver_role text not null,
  required_helper_count integer not null check (required_helper_count >= 0),
  window_start timestamptz not null,
  window_end timestamptz not null,
  maintenance_status text not null default 'none',
  provenance text not null default 'synthetic_simulation',
  unique (scenario_id, synthetic_code),
  check (current_load <= capacity),
  check (window_end > window_start),
  constraint vehicles_availability check (availability in ('available', 'unavailable', 'maintenance')),
  constraint vehicles_simulated check (provenance = 'synthetic_simulation')
);

create table public.vehicle_crews (
  id uuid primary key,
  vehicle_id uuid not null references public.vehicles (id) on delete cascade,
  worker_id uuid not null references public.workers (id) on delete cascade,
  crew_role text not null,
  unique (vehicle_id, worker_id),
  unique (worker_id),
  constraint vehicle_crews_role check (crew_role in ('driver', 'helper'))
);

create or replace function public.enforce_vehicle_crew()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  vehicle_row public.vehicles%rowtype;
  worker_row public.workers%rowtype;
  helper_count integer;
begin
  select * into vehicle_row from public.vehicles where id = new.vehicle_id;
  select * into worker_row from public.workers where id = new.worker_id;
  if vehicle_row.id is null or worker_row.id is null then
    raise exception 'Crew members must belong to an existing vehicle and worker';
  end if;
  if vehicle_row.scenario_id <> worker_row.scenario_id or vehicle_row.ward_id <> worker_row.ward_id then
    raise exception 'Crew member is outside this vehicle scenario';
  end if;
  if vehicle_row.availability <> 'available' then
    raise exception 'Unavailable vehicles cannot take a crew';
  end if;
  if worker_row.availability <> 'available' then
    raise exception 'Unavailable workers cannot join a crew';
  end if;
  if exists (
    select 1 from public.worker_attendance
    where worker_id = worker_row.id and status = 'absent'
  ) then
    raise exception 'Absent workers cannot join a crew';
  end if;
  if new.crew_role = 'driver' and worker_row.worker_role <> vehicle_row.required_driver_role then
    raise exception 'Driver qualification does not match this vehicle';
  end if;
  if new.crew_role = 'helper' and worker_row.worker_role not in ('auto_tipper_helper', 'compactor_helper', 'pourakarmika') then
    raise exception 'This worker is not a helper for the vehicle';
  end if;
  select count(*) into helper_count
  from public.vehicle_crews
  where vehicle_id = new.vehicle_id and crew_role = 'helper' and worker_id <> new.worker_id;
  if new.crew_role = 'helper' and helper_count >= vehicle_row.required_helper_count then
    raise exception 'This vehicle already has its helpers';
  end if;
  if new.crew_role = 'driver' and exists (
    select 1 from public.vehicle_crews
    where vehicle_id = new.vehicle_id and crew_role = 'driver' and worker_id <> new.worker_id
  ) then
    raise exception 'This vehicle already has a driver';
  end if;
  return new;
end;
$$;

create trigger vehicle_crews_enforce
  before insert or update on public.vehicle_crews
  for each row execute function public.enforce_vehicle_crew();

create table public.facilities (
  id uuid primary key,
  scenario_id uuid not null references public.scenarios (id) on delete cascade,
  synthetic_code text not null,
  name text not null,
  category text not null,
  provenance text not null,
  availability text not null default 'available',
  capacity numeric check (capacity is null or capacity >= 0),
  capacity_unit text,
  operating_note text not null,
  geometry_type text not null default 'none',
  geom extensions.geometry(Point, 4326),
  unique (scenario_id, synthetic_code),
  constraint facilities_category check (
    category in ('transfer_point', 'unloading_point', 'processing', 'recycling', 'disposal')
  ),
  constraint facilities_geometry check (
    (geometry_type = 'none' and geom is null) or (geometry_type <> 'none' and geom is not null)
  ),
  constraint facilities_not_a_named_plant check (provenance = 'synthetic_simulation')
);

create index facilities_geom_gix on public.facilities using gist (geom);

create table public.facility_acceptance (
  facility_id uuid not null references public.facilities (id) on delete cascade,
  waste_stream text not null references public.waste_streams (code),
  primary key (facility_id, waste_stream)
);

create table public.collection_tasks (
  id uuid primary key,
  scenario_id uuid not null references public.scenarios (id) on delete cascade,
  task_key text not null,
  ward_id uuid not null references public.wards (id),
  category text not null,
  block_id uuid references public.collection_blocks (id),
  mandatory boolean not null,
  earliest_at timestamptz not null,
  latest_at timestamptz not null,
  duration_minutes integer not null check (duration_minutes > 0),
  estimated_quantity numeric check (estimated_quantity is null or estimated_quantity >= 0),
  quantity_unit text,
  waste_stream text references public.waste_streams (code),
  priority integer not null default 1,
  provenance text not null,
  status text not null default 'planned',
  generation_fingerprint text not null,
  unique (scenario_id, task_key),
  check (latest_at > earliest_at),
  constraint collection_tasks_category check (
    category in (
      'household_collection', 'street_sweeping', 'street_cleaning',
      'roadside_cleanup', 'primary_unloading', 'secondary_transport'
    )
  ),
  constraint collection_tasks_status check (status = 'planned'),
  constraint collection_tasks_no_invented_weight check (estimated_quantity is null),
  constraint collection_tasks_simulated check (provenance = 'synthetic_simulation')
);

create table public.task_requirements (
  id uuid primary key,
  task_id uuid not null references public.collection_tasks (id) on delete cascade,
  requirement_type text not null,
  requirement_value text not null,
  quantity integer not null check (quantity > 0),
  constraint task_requirements_type check (requirement_type in ('role', 'equipment', 'vehicle'))
);

create table public.secondary_loads (
  id uuid primary key,
  scenario_id uuid not null references public.scenarios (id) on delete cascade,
  origin_task_id uuid not null references public.collection_tasks (id) on delete cascade,
  facility_id uuid not null references public.facilities (id) on delete cascade,
  waste_stream text not null references public.waste_streams (code),
  status text not null default 'pending',
  estimated_quantity numeric check (estimated_quantity is null),
  secondary_task_id uuid references public.collection_tasks (id),
  constraint secondary_loads_status check (status in ('pending', 'linked'))
);

create or replace function public.audit_operational_change()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.audit_logs (actor_id, action, entity, snapshot)
  values (auth.uid(), tg_op, tg_table_name, to_jsonb(new));
  return new;
end;
$$;

create trigger workers_audit
  after update on public.workers
  for each row execute function public.audit_operational_change();

create trigger attendance_audit
  after insert or update on public.worker_attendance
  for each row execute function public.audit_operational_change();

create trigger vehicles_audit
  after update on public.vehicles
  for each row execute function public.audit_operational_change();

alter table public.waste_streams enable row level security;
alter table public.vehicle_categories enable row level security;
alter table public.compatibility_rules enable row level security;
alter table public.data_sources enable row level security;
alter table public.dataset_versions enable row level security;
alter table public.import_runs enable row level security;
alter table public.historical_statistics enable row level security;
alter table public.data_discrepancies enable row level security;
alter table public.collection_blocks enable row level security;
alter table public.historical_vehicle_references enable row level security;
alter table public.scenarios enable row level security;
alter table public.workers enable row level security;
alter table public.worker_qualifications enable row level security;
alter table public.shifts enable row level security;
alter table public.worker_shifts enable row level security;
alter table public.worker_attendance enable row level security;
alter table public.cleanup_teams enable row level security;
alter table public.cleanup_team_members enable row level security;
alter table public.vehicles enable row level security;
alter table public.vehicle_crews enable row level security;
alter table public.facilities enable row level security;
alter table public.facility_acceptance enable row level security;
alter table public.collection_tasks enable row level security;
alter table public.task_requirements enable row level security;
alter table public.secondary_loads enable row level security;

alter table public.waste_streams force row level security;
alter table public.vehicle_categories force row level security;
alter table public.compatibility_rules force row level security;
alter table public.data_sources force row level security;
alter table public.dataset_versions force row level security;
alter table public.import_runs force row level security;
alter table public.historical_statistics force row level security;
alter table public.data_discrepancies force row level security;
alter table public.collection_blocks force row level security;
alter table public.historical_vehicle_references force row level security;
alter table public.scenarios force row level security;
alter table public.workers force row level security;
alter table public.worker_qualifications force row level security;
alter table public.shifts force row level security;
alter table public.worker_shifts force row level security;
alter table public.worker_attendance force row level security;
alter table public.cleanup_teams force row level security;
alter table public.cleanup_team_members force row level security;
alter table public.vehicles force row level security;
alter table public.vehicle_crews force row level security;
alter table public.facilities force row level security;
alter table public.facility_acceptance force row level security;
alter table public.collection_tasks force row level security;
alter table public.task_requirements force row level security;
alter table public.secondary_loads force row level security;

grant select on public.waste_streams, public.vehicle_categories, public.compatibility_rules to authenticated;
grant select, insert, update, delete on public.data_sources, public.dataset_versions, public.import_runs to authenticated;
grant select, insert, update, delete on public.historical_statistics, public.data_discrepancies to authenticated;
grant select, insert, update, delete on public.collection_blocks, public.historical_vehicle_references to authenticated;
grant select, insert, update, delete on public.scenarios, public.workers, public.worker_qualifications to authenticated;
grant select, insert, update, delete on public.shifts, public.worker_shifts, public.worker_attendance to authenticated;
grant select, insert, update, delete on public.cleanup_teams, public.cleanup_team_members to authenticated;
grant select, insert, update, delete on public.vehicles, public.vehicle_crews to authenticated;
grant select, insert, update, delete on public.facilities, public.facility_acceptance to authenticated;
grant select, insert, update, delete on public.collection_tasks, public.task_requirements, public.secondary_loads to authenticated;

create policy waste_streams_read on public.waste_streams
  for select to authenticated
  using (public.is_administrator() or public.has_operational_role(array['supervisor', 'worker', 'driver']));

create policy vehicle_categories_read on public.vehicle_categories
  for select to authenticated
  using (public.is_administrator() or public.has_operational_role(array['supervisor', 'worker', 'driver']));

create policy compatibility_read on public.compatibility_rules
  for select to authenticated
  using (public.is_administrator() or public.has_operational_role(array['supervisor', 'worker', 'driver']));

create policy data_sources_read on public.data_sources
  for select to authenticated
  using (
    public.is_administrator()
    or exists (
      select 1 from public.dataset_versions as version
      where version.source_id = data_sources.id
        and public.can_view_operations(version.ward_id)
    )
  );

create policy data_sources_admin_write on public.data_sources
  for all to authenticated
  using (public.is_administrator())
  with check (public.is_administrator());

create policy dataset_versions_read on public.dataset_versions
  for select to authenticated
  using (public.can_view_operations(ward_id));

create policy dataset_versions_admin_write on public.dataset_versions
  for all to authenticated
  using (public.is_administrator())
  with check (public.is_administrator());

create policy import_runs_read on public.import_runs
  for select to authenticated
  using (
    exists (
      select 1 from public.dataset_versions as version
      where version.id = import_runs.dataset_version_id
        and public.can_view_operations(version.ward_id)
    )
  );

create policy import_runs_admin_write on public.import_runs
  for all to authenticated
  using (public.is_administrator())
  with check (public.is_administrator());

create policy historical_statistics_read on public.historical_statistics
  for select to authenticated
  using (public.can_view_operations(ward_id));

create policy historical_statistics_admin_write on public.historical_statistics
  for all to authenticated
  using (public.is_administrator())
  with check (public.is_administrator());

create policy discrepancies_read on public.data_discrepancies
  for select to authenticated
  using (
    exists (
      select 1 from public.dataset_versions as version
      where version.id = data_discrepancies.dataset_version_id
        and public.can_view_operations(version.ward_id)
    )
  );

create policy discrepancies_admin_write on public.data_discrepancies
  for all to authenticated
  using (public.is_administrator())
  with check (public.is_administrator());

create policy blocks_read on public.collection_blocks
  for select to authenticated
  using (public.can_view_operations(ward_id));

create policy blocks_admin_write on public.collection_blocks
  for all to authenticated
  using (public.is_administrator())
  with check (public.is_administrator());

create policy vehicle_refs_read on public.historical_vehicle_references
  for select to authenticated
  using (
    exists (
      select 1 from public.dataset_versions as version
      where version.id = historical_vehicle_references.dataset_version_id
        and public.can_view_operations(version.ward_id)
    )
  );

create policy vehicle_refs_admin_write on public.historical_vehicle_references
  for all to authenticated
  using (public.is_administrator())
  with check (public.is_administrator());

create policy scenarios_read on public.scenarios
  for select to authenticated
  using (public.can_view_operations(ward_id));

create policy scenarios_manage on public.scenarios
  for all to authenticated
  using (public.can_manage_operations(ward_id))
  with check (public.can_manage_operations(ward_id));

create policy workers_read on public.workers
  for select to authenticated
  using (public.can_view_operations(ward_id));

create policy workers_manage on public.workers
  for all to authenticated
  using (public.can_manage_operations(ward_id))
  with check (public.can_manage_operations(ward_id));

create policy qualifications_read on public.worker_qualifications
  for select to authenticated
  using (
    exists (
      select 1 from public.workers as worker
      where worker.id = worker_qualifications.worker_id
        and public.can_view_operations(worker.ward_id)
    )
  );

create policy qualifications_manage on public.worker_qualifications
  for all to authenticated
  using (
    exists (
      select 1 from public.workers as worker
      where worker.id = worker_qualifications.worker_id
        and public.can_manage_operations(worker.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.workers as worker
      where worker.id = worker_qualifications.worker_id
        and public.can_manage_operations(worker.ward_id)
    )
  );

create policy shifts_read on public.shifts
  for select to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = shifts.scenario_id
        and public.can_view_operations(scenario.ward_id)
    )
  );

create policy shifts_manage on public.shifts
  for all to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = shifts.scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = shifts.scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  );

create policy worker_shifts_read on public.worker_shifts
  for select to authenticated
  using (
    exists (
      select 1 from public.workers as worker
      where worker.id = worker_shifts.worker_id
        and public.can_view_operations(worker.ward_id)
    )
  );

create policy worker_shifts_manage on public.worker_shifts
  for all to authenticated
  using (
    exists (
      select 1 from public.workers as worker
      where worker.id = worker_shifts.worker_id
        and public.can_manage_operations(worker.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.workers as worker
      where worker.id = worker_shifts.worker_id
        and public.can_manage_operations(worker.ward_id)
    )
  );

create policy attendance_read on public.worker_attendance
  for select to authenticated
  using (
    exists (
      select 1 from public.workers as worker
      where worker.id = worker_attendance.worker_id
        and public.can_view_operations(worker.ward_id)
    )
  );

create policy attendance_manage on public.worker_attendance
  for all to authenticated
  using (
    exists (
      select 1 from public.workers as worker
      where worker.id = worker_attendance.worker_id
        and public.can_manage_operations(worker.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.workers as worker
      where worker.id = worker_attendance.worker_id
        and public.can_manage_operations(worker.ward_id)
    )
  );

create policy teams_read on public.cleanup_teams
  for select to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = cleanup_teams.scenario_id
        and public.can_view_operations(scenario.ward_id)
    )
  );

create policy teams_manage on public.cleanup_teams
  for all to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = cleanup_teams.scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = cleanup_teams.scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  );

create policy team_members_read on public.cleanup_team_members
  for select to authenticated
  using (
    exists (
      select 1
      from public.cleanup_teams as team
      join public.scenarios as scenario on scenario.id = team.scenario_id
      where team.id = cleanup_team_members.team_id
        and public.can_view_operations(scenario.ward_id)
    )
  );

create policy team_members_manage on public.cleanup_team_members
  for all to authenticated
  using (
    exists (
      select 1
      from public.cleanup_teams as team
      join public.scenarios as scenario on scenario.id = team.scenario_id
      where team.id = cleanup_team_members.team_id
        and public.can_manage_operations(scenario.ward_id)
    )
  )
  with check (
    exists (
      select 1
      from public.cleanup_teams as team
      join public.scenarios as scenario on scenario.id = team.scenario_id
      where team.id = cleanup_team_members.team_id
        and public.can_manage_operations(scenario.ward_id)
    )
  );

create policy vehicles_read on public.vehicles
  for select to authenticated
  using (public.can_view_operations(ward_id));

create policy vehicles_manage on public.vehicles
  for all to authenticated
  using (public.can_manage_operations(ward_id))
  with check (public.can_manage_operations(ward_id));

create policy crews_read on public.vehicle_crews
  for select to authenticated
  using (
    exists (
      select 1 from public.vehicles as vehicle
      where vehicle.id = vehicle_crews.vehicle_id
        and public.can_view_operations(vehicle.ward_id)
    )
  );

create policy crews_manage on public.vehicle_crews
  for all to authenticated
  using (
    exists (
      select 1 from public.vehicles as vehicle
      where vehicle.id = vehicle_crews.vehicle_id
        and public.can_manage_operations(vehicle.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.vehicles as vehicle
      where vehicle.id = vehicle_crews.vehicle_id
        and public.can_manage_operations(vehicle.ward_id)
    )
  );

create policy facilities_read on public.facilities
  for select to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = facilities.scenario_id
        and public.can_view_operations(scenario.ward_id)
    )
  );

create policy facilities_manage on public.facilities
  for all to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = facilities.scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = facilities.scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  );

create policy facility_acceptance_read on public.facility_acceptance
  for select to authenticated
  using (
    exists (
      select 1
      from public.facilities as facility
      join public.scenarios as scenario on scenario.id = facility.scenario_id
      where facility.id = facility_acceptance.facility_id
        and public.can_view_operations(scenario.ward_id)
    )
  );

create policy facility_acceptance_manage on public.facility_acceptance
  for all to authenticated
  using (
    exists (
      select 1
      from public.facilities as facility
      join public.scenarios as scenario on scenario.id = facility.scenario_id
      where facility.id = facility_acceptance.facility_id
        and public.can_manage_operations(scenario.ward_id)
    )
  )
  with check (
    exists (
      select 1
      from public.facilities as facility
      join public.scenarios as scenario on scenario.id = facility.scenario_id
      where facility.id = facility_acceptance.facility_id
        and public.can_manage_operations(scenario.ward_id)
    )
  );

create policy tasks_read on public.collection_tasks
  for select to authenticated
  using (public.can_view_operations(ward_id));

create policy tasks_manage on public.collection_tasks
  for all to authenticated
  using (public.can_manage_operations(ward_id))
  with check (public.can_manage_operations(ward_id));

create policy task_requirements_read on public.task_requirements
  for select to authenticated
  using (
    exists (
      select 1 from public.collection_tasks as task
      where task.id = task_requirements.task_id
        and public.can_view_operations(task.ward_id)
    )
  );

create policy task_requirements_manage on public.task_requirements
  for all to authenticated
  using (
    exists (
      select 1 from public.collection_tasks as task
      where task.id = task_requirements.task_id
        and public.can_manage_operations(task.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.collection_tasks as task
      where task.id = task_requirements.task_id
        and public.can_manage_operations(task.ward_id)
    )
  );

create policy secondary_loads_read on public.secondary_loads
  for select to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = secondary_loads.scenario_id
        and public.can_view_operations(scenario.ward_id)
    )
  );

create policy secondary_loads_manage on public.secondary_loads
  for all to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = secondary_loads.scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = secondary_loads.scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  );
