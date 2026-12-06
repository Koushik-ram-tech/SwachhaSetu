-- Bengaluru operational records (additive).
-- Reference geography is loaded by backend/app/ops/import_boundaries.py from the
-- local OpenStreetMap snapshot. This migration does not invent staff, plates, or coordinates.

alter table public.profiles add column if not exists reviews_unassigned boolean not null default false;

-- The local demo supervisor reviews reports outside every ward. seed.sql repeats this
-- for a fresh reset (the seed runs after migrations). Hosted accounts are untouched.
update public.profiles as profile
set reviews_unassigned = true
where profile.id in (
  select id from auth.users where email = 'supervisor@swachhasetu.local'
);

-- Reference geography -------------------------------------------------------

create table if not exists public.corporations (
  id uuid primary key default gen_random_uuid(),
  code text not null unique,
  name text not null,
  name_kn text,
  osm_id bigint unique,
  geom geometry(MultiPolygon, 4326),
  source_code text not null default 'D1',
  attribution text not null default '© OpenStreetMap contributors (ODbL). Community-mapped, not an official gazette.'
);

create table if not exists public.zones (
  id uuid primary key default gen_random_uuid(),
  corporation_code text not null,
  name text not null,
  source_code text not null default 'G8',
  status_label text not null default 'current',
  unique (corporation_code, name)
);

insert into public.zones (corporation_code, name) values
  ('central', 'C.V. Raman Nagar'),
  ('central', 'Gandhinagar'),
  ('east', 'Mahadevapura'),
  ('east', 'K.R. Puram'),
  ('south', 'Jayanagar'),
  ('south', 'Bommanahalli'),
  ('west', 'Rajarajeshwari Nagar'),
  ('west', 'Malleshwaram'),
  ('north', 'Byatarayanapura'),
  ('north', 'Yelahanka')
on conflict do nothing;

create table if not exists public.gba_wards (
  id uuid primary key default gen_random_uuid(),
  corporation_id uuid references public.corporations (id),
  ward_no text,
  name text not null,
  name_kn text,
  osm_id bigint unique,
  geom geometry(MultiPolygon, 4326),
  source_code text not null default 'D1'
);

create index if not exists gba_wards_geom_idx on public.gba_wards using gist (geom);
create index if not exists corporations_geom_idx on public.corporations using gist (geom);

create table if not exists public.reference_sources (
  code text primary key,
  publisher text not null,
  title text not null,
  document_date date,
  licence text not null,
  checksum text,
  status_label text not null,
  note text
);

insert into public.reference_sources (code, publisher, title, document_date, licence, status_label, note) values
  ('D1', 'OpenStreetMap contributors', 'GBA corporations and wards (Overpass snapshot)', '2026-12-06', 'ODbL', 'current_community_mapped', 'Not an official ward gazette. Gattahalli relation 10475787 is excluded.'),
  ('W1', 'Karnataka Urban Development Department', 'GO 235 BBS 2025, distribution of posts, Table 15', '2025-09-01', 'cite only; PDF not redistributed', 'current', 'Pourakarmika and inspector totals by corporation.'),
  ('F2', 'BBMP via CPCB / NGT OA 151/2025', 'Form IV solid-waste annual report 2023-24', '2024-08-28', 'cite only; PDF not redistributed', 'historical', 'Crew and fleet totals for 2023-24. Not today''s attendance.'),
  ('G8', 'Greater Bengaluru Authority', 'Naming of zones, 11 Sep 2025', '2025-09-11', 'cite only', 'current', 'Ten zone names. No zone polygons are stored.'),
  ('D10', 'OpenStreetMap contributors', 'Waste facilities in the GBA area (Overpass snapshot)', '2026-12-06', 'ODbL', 'current_community_mapped', 'Community-mapped. Mixed with private scrap dealers; only features named as dry waste centres are imported.')
on conflict (code) do nothing;

create table if not exists public.reference_figures (
  id uuid primary key default gen_random_uuid(),
  source_code text not null references public.reference_sources (code),
  metric text not null,
  scope text not null,
  value numeric not null,
  unit text not null,
  reference_date date,
  status_label text not null,
  unique (source_code, metric, scope)
);

insert into public.reference_figures (source_code, metric, scope, value, unit, reference_date, status_label) values
  ('W1', 'pourakarmikas', 'north', 3405, 'people', '2025-09-01', 'current'),
  ('W1', 'pourakarmikas', 'south', 3295, 'people', '2025-09-01', 'current'),
  ('W1', 'pourakarmikas', 'east', 1429, 'people', '2025-09-01', 'current'),
  ('W1', 'pourakarmikas', 'west', 4942, 'people', '2025-09-01', 'current'),
  ('W1', 'pourakarmikas', 'central', 2746, 'people', '2025-09-01', 'current'),
  ('W1', 'pourakarmikas', 'city', 15817, 'people', '2025-09-01', 'current'),
  ('W1', 'pourakarmika_supervisors', 'city', 747, 'people', '2025-09-01', 'current'),
  ('W1', 'junior_health_inspectors', 'city', 198, 'people', '2025-09-01', 'current'),
  ('W1', 'assistant_executive_engineers_sanitation', 'city', 27, 'posts', '2025-09-01', 'current'),
  ('F2', 'auto_tipper_drivers', 'city', 4646, 'people', '2024-08-28', 'historical'),
  ('F2', 'auto_tipper_helpers', 'city', 4646, 'people', '2024-08-28', 'historical'),
  ('F2', 'transport_drivers', 'city', 593, 'people', '2024-08-28', 'historical'),
  ('F2', 'transport_helpers', 'city', 593, 'people', '2024-08-28', 'historical'),
  ('F2', 'compactors_listed', 'city', 664, 'vehicles', '2024-08-28', 'historical'),
  ('F2', 'crewed_transport_vehicles', 'city', 593, 'vehicles', '2024-08-28', 'historical'),
  ('F2', 'waste_tonnes_per_day', 'city', 5500, 'tonnes_per_day', '2024-08-28', 'historical'),
  ('F2', 'dry_waste_centres', 'city', 119, 'facilities', '2024-08-28', 'historical')
on conflict do nothing;

-- Operational setup ---------------------------------------------------------

create table if not exists public.service_providers (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  kind text not null default 'contractor',
  notes text,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  constraint service_providers_kind check (kind in ('contractor', 'operator', 'government')),
  constraint service_providers_name_len check (char_length(name) between 2 and 120)
);

create table if not exists public.staff_details (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  designation text,
  employment_type text,
  service_provider_id uuid references public.service_providers (id),
  home_ward_id uuid references public.gba_wards (id),
  constraint staff_designation check (
    designation is null or designation in (
      'pourakarmika', 'collection_helper', 'ward_inspector', 'pourakarmika_supervisor',
      'auto_tipper_driver', 'compactor_driver', 'tractor_driver'
    )
  ),
  constraint staff_employment check (
    employment_type is null or employment_type in ('permanent', 'direct_payment', 'contract')
  )
);

create table if not exists public.supervisor_wards (
  user_id uuid not null references public.profiles (id) on delete cascade,
  ward_id uuid not null references public.gba_wards (id) on delete cascade,
  primary key (user_id, ward_id)
);

create table if not exists public.mustering_points (
  id uuid primary key default gen_random_uuid(),
  ward_id uuid references public.gba_wards (id),
  name text not null,
  latitude double precision,
  longitude double precision,
  notes text,
  created_at timestamptz not null default now(),
  constraint mustering_name_len check (char_length(name) between 2 and 120)
);

create table if not exists public.collection_areas (
  id uuid primary key default gen_random_uuid(),
  ward_id uuid references public.gba_wards (id),
  name text not null,
  notes text,
  created_at timestamptz not null default now(),
  constraint collection_area_name_len check (char_length(name) between 2 and 120)
);

create table if not exists public.facilities_ops (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  facility_type text not null,
  streams text[] not null default '{}',
  latitude double precision,
  longitude double precision,
  source_code text,
  verification text not null default 'administrator_entered',
  record_class text not null default 'operational',
  osm_id bigint,
  created_at timestamptz not null default now(),
  constraint facilities_ops_type check (facility_type in ('plant', 'dwcc', 'landfill', 'transfer', 'cd_plant', 'other')),
  constraint facilities_ops_verification check (verification in ('name_only', 'community_mapped', 'administrator_entered')),
  constraint facilities_ops_class check (record_class in ('historical_reference', 'community_reference', 'operational'))
);

create unique index if not exists facilities_ops_name_idx on public.facilities_ops (name);

insert into public.facilities_ops (name, facility_type, streams, source_code, verification, record_class) values
  ('Kannahalli composting plant', 'plant', '{wet}', 'F2', 'name_only', 'historical_reference'),
  ('Seegehalli composting plant', 'plant', '{wet}', 'F2', 'name_only', 'historical_reference'),
  ('Doddabidarakallu composting plant', 'plant', '{wet}', 'F2', 'name_only', 'historical_reference'),
  ('Lingadheeranahalli composting plant', 'plant', '{wet}', 'F2', 'name_only', 'historical_reference'),
  ('Chikkanagamangala composting plant', 'plant', '{wet}', 'F2', 'name_only', 'historical_reference'),
  ('Subbarayanapalya composting plant', 'plant', '{wet}', 'F2', 'name_only', 'historical_reference'),
  ('KCDC composting plant', 'plant', '{wet}', 'F2', 'name_only', 'historical_reference')
on conflict (name) do nothing;

create table if not exists public.routine_duties (
  id uuid primary key default gen_random_uuid(),
  ward_id uuid references public.gba_wards (id),
  kind text not null,
  title text not null,
  street_notes text,
  days text not null default '1234567',
  start_time time,
  end_time time,
  worker_id uuid references public.profiles (id),
  driver_id uuid references public.profiles (id),
  vehicle_id uuid references public.fleet_vehicles (id),
  citizen_note text,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  constraint routine_kind check (kind in ('sweeping', 'collection', 'transfer')),
  constraint routine_title_len check (char_length(title) between 2 and 160)
);

create table if not exists public.duty_runs (
  id uuid primary key default gen_random_uuid(),
  duty_id uuid not null references public.routine_duties (id) on delete cascade,
  service_date date not null,
  assignee_id uuid references public.profiles (id),
  vehicle_id uuid references public.fleet_vehicles (id),
  status text not null default 'scheduled',
  note text,
  original_assignee_id uuid references public.profiles (id),
  reassigned_by uuid references public.profiles (id),
  updated_at timestamptz not null default now(),
  unique (duty_id, service_date),
  constraint duty_run_status check (status in ('scheduled', 'in_progress', 'done', 'blocked'))
);

create table if not exists public.musters (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id),
  vehicle_id uuid references public.fleet_vehicles (id),
  service_date date not null,
  checked_in_at timestamptz not null default now(),
  ended_at timestamptz,
  latitude double precision,
  longitude double precision,
  ppe_confirmed boolean not null default false,
  helper_present boolean,
  vehicle_ready boolean,
  unique (user_id, service_date)
);

create table if not exists public.unloadings (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null unique references public.cleanup_jobs (id) on delete cascade,
  vehicle_id uuid references public.fleet_vehicles (id),
  facility_id uuid references public.facilities_ops (id),
  stream text,
  weight_kg numeric,
  note text,
  created_by uuid not null references public.profiles (id),
  created_at timestamptz not null default now(),
  constraint unloadings_weight check (weight_kg is null or weight_kg >= 0),
  constraint unloadings_where check (facility_id is not null or (note is not null and char_length(note) >= 3))
);

create table if not exists public.vehicle_locations (
  vehicle_id uuid primary key references public.fleet_vehicles (id) on delete cascade,
  driver_id uuid not null references public.profiles (id),
  latitude double precision,
  longitude double precision,
  accuracy_m double precision,
  recorded_at timestamptz,
  sharing boolean not null default false,
  low_accuracy boolean not null default false,
  geom geography(Point, 4326)
);

-- Complaint and job extensions ----------------------------------------------

alter table public.complaints add column if not exists record_class text not null default 'operational';
alter table public.complaints add column if not exists location_match text not null default 'unmatched';
alter table public.complaints add column if not exists gba_ward_id uuid references public.gba_wards (id);
alter table public.complaints add column if not exists corporation_id uuid references public.corporations (id);
alter table public.complaints add column if not exists ward_label text;
alter table public.complaints add column if not exists corporation_label text;

alter table public.complaints drop constraint if exists complaints_record_class;
alter table public.complaints add constraint complaints_record_class
  check (record_class in ('operational', 'academic_test', 'legacy'));
alter table public.complaints drop constraint if exists complaints_location_match;
alter table public.complaints add constraint complaints_location_match
  check (location_match in ('matched', 'unmatched', 'ambiguous'));

alter table public.cleanup_jobs add column if not exists record_class text not null default 'operational';
alter table public.cleanup_jobs add column if not exists waste_stream text;

alter table public.fleet_vehicles add column if not exists waste_streams text[] not null default '{}';
alter table public.fleet_vehicles add column if not exists capacity_note text;
alter table public.fleet_vehicles add column if not exists helper_id uuid references public.profiles (id);
alter table public.fleet_vehicles add column if not exists home_ward_id uuid references public.gba_wards (id);
alter table public.fleet_vehicles add column if not exists service_provider_id uuid references public.service_providers (id);
alter table public.fleet_vehicles add column if not exists record_class text not null default 'operational';

update public.complaints as complaint
set record_class = case
  when exists (
    select 1 from auth.users as users
    where users.id = complaint.reporter_id
      and (users.email ilike '%@swachhasetu.local' or users.email ilike '%@swachhasetu.example')
  ) then 'academic_test'
  else 'legacy'
end;

update public.cleanup_jobs as job
set record_class = complaint.record_class
from public.complaints as complaint
where complaint.id = job.complaint_id;

-- Place a report in at most one ward. Zero or several matches stay unassigned.
create or replace function public.complaints_place()
returns trigger
language plpgsql
as $$
declare
  point geometry;
  ward_count integer;
  corp_count integer;
  ward public.gba_wards%rowtype;
  corp public.corporations%rowtype;
begin
  if tg_op = 'INSERT' and (new.record_class is null or new.record_class = 'operational') then
    if exists (
      select 1 from auth.users as users
      where users.id = new.reporter_id
        and (users.email ilike '%@swachhasetu.local' or users.email ilike '%@swachhasetu.example')
    ) then
      new.record_class := 'academic_test';
    elsif new.record_class is null then
      new.record_class := 'operational';
    end if;
  end if;

  point := ST_SetSRID(ST_MakePoint(new.longitude, new.latitude), 4326);
  select count(*) into ward_count from public.gba_wards as ward_row where ST_Covers(ward_row.geom, point);
  if ward_count = 1 then
    select * into ward from public.gba_wards as ward_row where ST_Covers(ward_row.geom, point);
    new.gba_ward_id := ward.id;
    new.ward_label := case when ward.ward_no is null then ward.name else 'Ward ' || ward.ward_no || ' · ' || ward.name end;
    new.location_match := 'matched';
    if ward.corporation_id is not null then
      select * into corp from public.corporations where id = ward.corporation_id;
      new.corporation_id := corp.id;
      new.corporation_label := corp.name;
    else
      new.corporation_id := null;
      new.corporation_label := null;
    end if;
  elsif ward_count > 1 then
    new.gba_ward_id := null;
    new.corporation_id := null;
    new.ward_label := null;
    new.corporation_label := null;
    new.location_match := 'ambiguous';
  else
    new.gba_ward_id := null;
    new.ward_label := null;
    new.location_match := 'unmatched';
    select count(*) into corp_count from public.corporations as corp_row where ST_Covers(corp_row.geom, point);
    if corp_count = 1 then
      select * into corp from public.corporations as corp_row where ST_Covers(corp_row.geom, point);
      new.corporation_id := corp.id;
      new.corporation_label := corp.name;
    else
      new.corporation_id := null;
      new.corporation_label := null;
    end if;
  end if;
  return new;
end;
$$;

drop trigger if exists complaints_place on public.complaints;
create trigger complaints_place
  before insert or update of latitude, longitude on public.complaints
  for each row execute function public.complaints_place();

-- Who may see a complaint ---------------------------------------------------

drop policy if exists complaints_staff_read on public.complaints;
create policy complaints_staff_read on public.complaints
  for select to authenticated
  using (
    (select public.has_role('administrator'))
    or (
      (select public.has_role('supervisor'))
      and (
        gba_ward_id in (select ward_id from public.supervisor_wards where user_id = (select auth.uid()))
        or (
          location_match in ('unmatched', 'ambiguous')
          and exists (
            select 1 from public.profiles as profile
            where profile.id = (select auth.uid()) and profile.reviews_unassigned
          )
        )
      )
    )
  );

drop policy if exists complaints_staff_update on public.complaints;
create policy complaints_staff_update on public.complaints
  for update to authenticated
  using (
    (select public.has_role('administrator'))
    or (
      (select public.has_role('supervisor'))
      and (
        gba_ward_id in (select ward_id from public.supervisor_wards where user_id = (select auth.uid()))
        or (
          location_match in ('unmatched', 'ambiguous')
          and exists (
            select 1 from public.profiles as profile
            where profile.id = (select auth.uid()) and profile.reviews_unassigned
          )
        )
      )
    )
  )
  with check (
    (select public.has_role('administrator'))
    or (select public.has_role('supervisor'))
  );

drop policy if exists cleanup_jobs_read on public.cleanup_jobs;
create policy cleanup_jobs_read on public.cleanup_jobs
  for select to authenticated
  using (
    (select public.has_role('administrator'))
    or worker_id = (select auth.uid())
    or driver_id = (select auth.uid())
    or (
      (select public.has_role('supervisor'))
      and exists (
        select 1 from public.complaints as complaint
        where complaint.id = cleanup_jobs.complaint_id
          and (
            complaint.gba_ward_id in (select ward_id from public.supervisor_wards where user_id = (select auth.uid()))
            or (
              complaint.location_match in ('unmatched', 'ambiguous')
              and exists (
                select 1 from public.profiles as profile
                where profile.id = (select auth.uid()) and profile.reviews_unassigned
              )
            )
          )
      )
    )
  );

drop policy if exists cleanup_jobs_update on public.cleanup_jobs;
create policy cleanup_jobs_update on public.cleanup_jobs
  for update to authenticated
  using (
    (select public.has_role('administrator'))
    or worker_id = (select auth.uid())
    or driver_id = (select auth.uid())
    or (
      (select public.has_role('supervisor'))
      and exists (
        select 1 from public.complaints as complaint
        where complaint.id = cleanup_jobs.complaint_id
          and (
            complaint.gba_ward_id in (select ward_id from public.supervisor_wards where user_id = (select auth.uid()))
            or (
              complaint.location_match in ('unmatched', 'ambiguous')
              and exists (
                select 1 from public.profiles as profile
                where profile.id = (select auth.uid()) and profile.reviews_unassigned
              )
            )
          )
      )
    )
  );

-- Direct clients cannot write live positions. The API does, on a server connection.
alter table public.corporations enable row level security;
alter table public.zones enable row level security;
alter table public.gba_wards enable row level security;
alter table public.reference_sources enable row level security;
alter table public.reference_figures enable row level security;
alter table public.service_providers enable row level security;
alter table public.staff_details enable row level security;
alter table public.supervisor_wards enable row level security;
alter table public.mustering_points enable row level security;
alter table public.collection_areas enable row level security;
alter table public.facilities_ops enable row level security;
alter table public.routine_duties enable row level security;
alter table public.duty_runs enable row level security;
alter table public.musters enable row level security;
alter table public.unloadings enable row level security;
alter table public.vehicle_locations enable row level security;

alter table public.vehicle_locations force row level security;

grant select on public.corporations, public.zones, public.gba_wards, public.reference_sources, public.reference_figures to authenticated;
grant select on public.facilities_ops, public.routine_duties, public.service_providers to authenticated;

drop policy if exists reference_read_corporations on public.corporations;
create policy reference_read_corporations on public.corporations for select to authenticated using (true);
drop policy if exists reference_read_zones on public.zones;
create policy reference_read_zones on public.zones for select to authenticated using (true);
drop policy if exists reference_read_wards on public.gba_wards;
create policy reference_read_wards on public.gba_wards for select to authenticated using (true);
drop policy if exists reference_read_sources on public.reference_sources;
create policy reference_read_sources on public.reference_sources for select to authenticated using (true);
drop policy if exists reference_read_figures on public.reference_figures;
create policy reference_read_figures on public.reference_figures for select to authenticated using (true);

revoke insert, update, delete on public.vehicle_locations from anon, authenticated;

drop policy if exists vehicle_locations_read on public.vehicle_locations;
create policy vehicle_locations_read on public.vehicle_locations
  for select to authenticated
  using (
    (select public.has_role('administrator'))
    or driver_id = (select auth.uid())
    or (
      (select public.has_role('supervisor'))
      and (
        exists (
          select 1 from public.fleet_vehicles as vehicle
          join public.supervisor_wards as link on link.ward_id = vehicle.home_ward_id
          where vehicle.id = vehicle_locations.vehicle_id and link.user_id = (select auth.uid())
        )
        or exists (
          select 1 from public.cleanup_jobs as job
          join public.complaints as complaint on complaint.id = job.complaint_id
          join public.supervisor_wards as link on link.ward_id = complaint.gba_ward_id
          where job.vehicle_id = vehicle_locations.vehicle_id
            and link.user_id = (select auth.uid())
            and job.status in ('assigned', 'in_progress', 'awaiting_review', 'needs_reassignment')
        )
      )
    )
    or exists (
      select 1 from public.cleanup_jobs as job
      where job.vehicle_id = vehicle_locations.vehicle_id
        and (job.worker_id = (select auth.uid()) or job.driver_id = (select auth.uid()))
        and job.status in ('assigned', 'in_progress', 'awaiting_review')
    )
  );

grant select on public.unloadings to authenticated;

drop policy if exists unloadings_read on public.unloadings;
create policy unloadings_read on public.unloadings
  for select to authenticated
  using (
    (select public.has_role('administrator'))
    or created_by = (select auth.uid())
    or exists (
      select 1 from public.cleanup_jobs as job
      where job.id = unloadings.job_id
        and (
          job.driver_id = (select auth.uid())
          or job.worker_id = (select auth.uid())
          or (
            (select public.has_role('supervisor'))
            and exists (
              select 1 from public.complaints as complaint
              where complaint.id = job.complaint_id
                and (
                  complaint.gba_ward_id in (select ward_id from public.supervisor_wards where user_id = (select auth.uid()))
                  or (
                    complaint.location_match in ('unmatched', 'ambiguous')
                    and exists (
                      select 1 from public.profiles as profile
                      where profile.id = (select auth.uid()) and profile.reviews_unassigned
                    )
                  )
                )
            )
          )
        )
    )
  );
