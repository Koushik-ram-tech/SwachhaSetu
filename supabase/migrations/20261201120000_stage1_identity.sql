-- Stage 1 identity, ward metadata, and deny-by-default authorization.
-- Historical household and fleet counts are intentionally absent.
-- Ward geometry stays null until a sourced polygon exists.

create extension if not exists postgis with schema extensions;

create table public.roles (
  id smallint primary key,
  name text not null unique,
  constraint roles_name_known check (
    name in ('citizen', 'supervisor', 'worker', 'driver', 'administrator')
  )
);

insert into public.roles (id, name) values
  (1, 'citizen'),
  (2, 'supervisor'),
  (3, 'worker'),
  (4, 'driver'),
  (5, 'administrator');

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  display_name text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint profiles_display_name_len check (char_length(btrim(display_name)) between 1 and 80)
);

create table public.user_roles (
  user_id uuid not null references public.profiles (id) on delete cascade,
  role_id smallint not null references public.roles (id),
  granted_by uuid references public.profiles (id),
  granted_at timestamptz not null default now(),
  primary key (user_id, role_id)
);

create table public.wards (
  id uuid primary key,
  historical_ward_number integer,
  name text not null,
  boundary_version text not null,
  geometry_type text not null,
  geom extensions.geometry(MultiPolygon, 4326),
  fixture_label text,
  provenance text not null,
  created_at timestamptz not null default now(),
  constraint wards_geometry_type_known check (
    geometry_type in ('none', 'official', 'approximate_study_area')
  ),
  constraint wards_geom_matches_type check (
    (geometry_type = 'none' and geom is null)
    or (geometry_type <> 'none' and geom is not null)
  ),
  constraint wards_provenance_known check (
    provenance in (
      'official_historical',
      'other_public',
      'user_submitted',
      'supervisor_verified',
      'derived_estimate',
      'synthetic_simulation',
      'experimental_result'
    )
  )
);

create unique index wards_historical_number_uidx
  on public.wards (boundary_version, historical_ward_number)
  where historical_ward_number is not null;

create index wards_geom_gix on public.wards using gist (geom);

create table public.user_ward_assignments (
  id uuid primary key,
  user_id uuid not null references public.profiles (id) on delete cascade,
  ward_id uuid not null references public.wards (id) on delete cascade,
  assigned_by uuid references public.profiles (id),
  created_at timestamptz not null default now(),
  unique (user_id, ward_id)
);

create index user_ward_assignments_ward_idx
  on public.user_ward_assignments (ward_id);

create table public.audit_logs (
  id bigint generated always as identity primary key,
  actor_id uuid,
  action text not null,
  entity text not null,
  snapshot jsonb,
  created_at timestamptz not null default now()
);

create index audit_logs_actor_idx on public.audit_logs (actor_id, created_at desc);

create or replace function public.is_administrator()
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
      and role_row.name = 'administrator'
  );
$$;

create or replace function public.can_access_ward(target_ward uuid)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select public.is_administrator()
    or exists (
      select 1
      from public.user_ward_assignments as assignment
      where assignment.user_id = auth.uid()
        and assignment.ward_id = target_ward
    );
$$;

revoke all on function public.is_administrator() from public;
revoke all on function public.can_access_ward(uuid) from public;
grant execute on function public.is_administrator() to authenticated;
grant execute on function public.can_access_ward(uuid) to authenticated;

create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  chosen_name text;
begin
  chosen_name := nullif(btrim(coalesce(new.raw_user_meta_data ->> 'display_name', '')), '');
  if chosen_name is null then
    chosen_name := 'Citizen';
  end if;
  if char_length(chosen_name) > 80 then
    chosen_name := left(chosen_name, 80);
  end if;

  insert into public.profiles (id, display_name)
  values (new.id, chosen_name);

  insert into public.user_roles (user_id, role_id)
  select new.id, role_row.id
  from public.roles as role_row
  where role_row.name = 'citizen';

  insert into public.audit_logs (actor_id, action, entity, snapshot)
  values (
    new.id,
    'profile_created',
    'profiles',
    jsonb_build_object('user_id', new.id, 'role', 'citizen')
  );

  return new;
end;
$$;

revoke all on function public.handle_new_user() from public, anon, authenticated;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

create or replace function public.touch_profile_updated_at()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

create trigger profiles_touch_updated_at
  before update on public.profiles
  for each row execute function public.touch_profile_updated_at();

alter table public.roles enable row level security;
alter table public.profiles enable row level security;
alter table public.user_roles enable row level security;
alter table public.wards enable row level security;
alter table public.user_ward_assignments enable row level security;
alter table public.audit_logs enable row level security;

alter table public.roles force row level security;
alter table public.profiles force row level security;
alter table public.user_roles force row level security;
alter table public.wards force row level security;
alter table public.user_ward_assignments force row level security;
alter table public.audit_logs force row level security;

revoke all on table public.roles from anon, authenticated;
revoke all on table public.profiles from anon, authenticated;
revoke all on table public.user_roles from anon, authenticated;
revoke all on table public.wards from anon, authenticated;
revoke all on table public.user_ward_assignments from anon, authenticated;
revoke all on table public.audit_logs from anon, authenticated;

grant select on table public.roles to authenticated;
grant select on table public.profiles to authenticated;
grant update (display_name) on table public.profiles to authenticated;
grant select on table public.user_roles to authenticated;
grant select on table public.wards to authenticated;
grant select on table public.user_ward_assignments to authenticated;
grant select on table public.audit_logs to authenticated;

create policy roles_select_authenticated
  on public.roles
  for select
  to authenticated
  using (true);

create policy profiles_select_own_or_admin
  on public.profiles
  for select
  to authenticated
  using (id = auth.uid() or public.is_administrator());

create policy profiles_update_own
  on public.profiles
  for update
  to authenticated
  using (id = auth.uid())
  with check (id = auth.uid());

create policy user_roles_select_own_or_admin
  on public.user_roles
  for select
  to authenticated
  using (user_id = auth.uid() or public.is_administrator());

create policy wards_select_assigned_or_admin
  on public.wards
  for select
  to authenticated
  using (public.can_access_ward(id));

create policy assignments_select_own_or_admin
  on public.user_ward_assignments
  for select
  to authenticated
  using (user_id = auth.uid() or public.is_administrator());

create policy audit_select_admin
  on public.audit_logs
  for select
  to authenticated
  using (public.is_administrator());
