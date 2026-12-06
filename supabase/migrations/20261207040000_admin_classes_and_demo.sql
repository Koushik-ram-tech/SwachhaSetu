-- Administrator clean-up and the Ejipura academic demonstration (D45). Additive only:
-- nothing is deleted, records are labelled so views can hide or separate them.
--
-- Record classes used across resources:
--   operational      entered by an administrator for real use
--   demonstration    the curated, fictional Ejipura demonstration (backend/app/ops/demo_setup.py)
--   automated_test   created by the automated test suites
--   development      the seven local sign-in accounts in supabase/seed.sql

-- People ----------------------------------------------------------------------
alter table public.profiles add column if not exists record_class text not null default 'operational';
alter table public.profiles drop constraint if exists profiles_record_class;
alter table public.profiles add constraint profiles_record_class
  check (record_class in ('operational', 'demonstration', 'automated_test', 'development'));

create or replace function public.classify_account(email text)
returns text
language sql
immutable
as $$
  select case
    when email is null then 'operational'
    when lower(email) like '%@demo.swachhasetu.local' then 'demonstration'
    when lower(email) in (
      'citizen@swachhasetu.local', 'citizen.b@swachhasetu.local', 'supervisor@swachhasetu.local',
      'supervisor.b@swachhasetu.local', 'worker@swachhasetu.local', 'driver@swachhasetu.local',
      'administrator@swachhasetu.local'
    ) then 'development'
    -- Accounts the automated suites create (tests/*.py, e2e/*.spec.ts).
    when lower(email) ~ '^(stage[0-9]+(-ui)?-|e2e\.|demo\.worker\.|absent\.|test\.|w[0-9]+@)' and lower(email) like '%@swachhasetu.local'
      then 'automated_test'
    else 'operational'
  end
$$;

create or replace function public.profiles_classify()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $$
begin
  if new.record_class is null or new.record_class = 'operational' then
    new.record_class := public.classify_account((select email from auth.users where id = new.id));
  end if;
  return new;
end;
$$;

drop trigger if exists profiles_classify on public.profiles;
create trigger profiles_classify before insert on public.profiles
  for each row execute function public.profiles_classify();

update public.profiles as profile
set record_class = public.classify_account(users.email)
from auth.users as users
where users.id = profile.id and profile.record_class = 'operational'
  and public.classify_account(users.email) <> 'operational';

-- Reports from demonstration accounts are kept out of public counts, like test reports.
alter table public.complaints drop constraint if exists complaints_record_class;
alter table public.complaints add constraint complaints_record_class
  check (record_class in ('operational', 'academic_test', 'legacy', 'demonstration'));

-- Fires before complaints_place (alphabetical), which then leaves the class alone.
create or replace function public.complaints_demo_class()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $$
begin
  if exists (select 1 from auth.users where id = new.reporter_id and lower(email) like '%@demo.swachhasetu.local') then
    new.record_class := 'demonstration';
  end if;
  return new;
end;
$$;

drop trigger if exists complaints_demo_class on public.complaints;
create trigger complaints_demo_class before insert on public.complaints
  for each row execute function public.complaints_demo_class();

-- Resources ---------------------------------------------------------------------
-- A name or registration starting with "TEST" or "Test " marks an automated-test record.
create or replace function public.classify_resource(label text)
returns text
language sql
immutable
as $$
  select case
    when label ~* '^test[ -]' then 'automated_test'
    when label ~* '^demo[ -]' then 'demonstration'
    else 'operational'
  end
$$;

alter table public.fleet_vehicles drop constraint if exists fleet_vehicles_record_class;
update public.fleet_vehicles set record_class = 'automated_test'
where record_class = 'operational' and status = 'retired' and driver_id is null
  and vehicle_type = 'tractor' and registration ~ '^KA01D[0-9A-F]{4}$';
alter table public.fleet_vehicles add constraint fleet_vehicles_record_class
  check (record_class in ('operational', 'demonstration', 'automated_test', 'development'));

alter table public.service_providers add column if not exists record_class text not null default 'operational';
alter table public.mustering_points add column if not exists record_class text not null default 'operational';
alter table public.mustering_points add column if not exists active boolean not null default true;
alter table public.collection_areas add column if not exists record_class text not null default 'operational';
alter table public.routine_duties add column if not exists record_class text not null default 'operational';
alter table public.facilities_ops add column if not exists active boolean not null default true;
alter table public.facilities_ops drop constraint if exists facilities_ops_class;
alter table public.facilities_ops add constraint facilities_ops_class
  check (record_class in ('historical_reference', 'community_reference', 'operational', 'demonstration', 'automated_test'));
alter table public.facilities_ops drop constraint if exists facilities_ops_verification;
alter table public.facilities_ops add constraint facilities_ops_verification
  check (verification in ('name_only', 'community_mapped', 'administrator_entered', 'demonstration'));

create or replace function public.resource_classify()
returns trigger
language plpgsql
as $$
declare
  row_data jsonb := to_jsonb(new);
  label text := coalesce(row_data ->> 'registration', row_data ->> 'title', row_data ->> 'name');
begin
  if new.record_class = 'operational' then
    new.record_class := public.classify_resource(label);
  end if;
  return new;
end;
$$;

do $$
declare
  t text;
begin
  foreach t in array array['fleet_vehicles', 'service_providers', 'mustering_points', 'collection_areas', 'routine_duties', 'facilities_ops'] loop
    execute format('drop trigger if exists %I_classify on public.%I', t, t);
    execute format('create trigger %I_classify before insert on public.%I for each row execute function public.resource_classify()', t, t);
  end loop;
end;
$$;

-- Earlier test records, by the exact names the suites used.
update public.mustering_points set record_class = 'automated_test' where name ~ '^Test muster [0-9a-f]{4}$';
update public.facilities_ops set record_class = 'automated_test' where name ~ '^Test wet plant [0-9a-f]{4}$';
update public.routine_duties set record_class = 'automated_test'
where title ~ '^(Sweep test beat|Second beat) [0-9a-f]{4}$' or title = 'No one';
update public.service_providers set record_class = 'automated_test' where name ~* '^test ';

-- Reference sources: links and the two documents the demonstration schedule follows.
alter table public.reference_sources add column if not exists url text;
update public.reference_sources set url = 'https://bswml.karnataka.gov.in/uploads/media_to_upload1756965228.pdf' where code = 'W1';
update public.reference_sources set url = 'https://greentribunal.gov.in/' ,
  note = coalesce(note, '') || ' Filed in NGT OA 151/2025 (SZ), CPCB reply, Annexure III; search the case on the tribunal site.'
  where code = 'F2' and url is null;
update public.reference_sources set url = 'https://www.openstreetmap.org/copyright' where code in ('D1', 'D10');
insert into public.reference_sources (code, publisher, title, document_date, licence, status_label, note, url) values
  ('G1', 'Bengaluru Solid Waste Management Limited (BSWML)', 'SOP for monthly collection and transport bills, BSWML/C&T/E-237221/2025-26',
   '2025-08-26', 'cite only; PDF not redistributed', 'current',
   'Auto-tipper crew of a driver and a helper; segregated hand-over at a designated place and time.',
   'https://bswml.karnataka.gov.in/uploads/media_to_upload1756791686.pdf'),
  ('G10', 'Bengaluru Solid Waste Management Limited (BSWML)', 'One tractor per division (Kannada circular)',
   '2025-09-20', 'cite only; PDF not redistributed', 'current',
   'A tractor per division for roadside debris and bulky waste.',
   'https://bswml.karnataka.gov.in/uploads/media_to_upload1758518467.pdf')
on conflict (code) do update set url = excluded.url, note = excluded.note;

-- Two leftovers from a local check on 4 Dec 2026: a "Test Worker" account and the seeded driver's vehicle.
update public.profiles as profile set record_class = 'automated_test'
from auth.users as users
where users.id = profile.id and profile.record_class = 'operational'
  and profile.display_name = 'Test Worker' and lower(users.email) like '%@swachhasetu.local';
update public.fleet_vehicles set record_class = 'development'
where record_class = 'operational' and driver_id = '44444444-4444-4444-8444-444444444444'::uuid;
