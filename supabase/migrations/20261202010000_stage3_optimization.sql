-- Stage 3 optimization records. Stage 1 and Stage 2 migrations are unchanged.
-- Historical collection_tasks.estimated_quantity stays null. Demand lives here.

create table public.road_networks (
  id uuid primary key default gen_random_uuid(),
  source text not null,
  kind text not null,
  retrieved_on date not null,
  extent jsonb not null,
  network_type text not null,
  crs text not null,
  node_count integer not null check (node_count >= 0),
  edge_count integer not null check (edge_count >= 0),
  cache_version text not null,
  checksum text not null unique,
  attribution text not null,
  notes text not null,
  created_at timestamptz not null default now(),
  constraint road_networks_kind check (
    kind in ('openstreetmap', 'synthetic_hand_checked', 'synthetic_research_grid')
  )
);

create table public.scenario_input_snapshots (
  scenario_id uuid primary key references public.scenarios (id) on delete cascade,
  input_hash text not null,
  updated_at timestamptz not null default now()
);

create table public.optimization_demands (
  id uuid primary key default gen_random_uuid(),
  scenario_id uuid not null references public.scenarios (id) on delete cascade,
  task_key text not null,
  quantity_kg integer not null check (quantity_kg > 0),
  waste_stream text not null,
  basis text not null,
  assumption_version text not null,
  provenance text not null default 'synthetic_simulation',
  unique (scenario_id, task_key),
  constraint optimization_demands_provenance check (provenance = 'synthetic_simulation')
);

create table public.operational_locations (
  id uuid primary key default gen_random_uuid(),
  scenario_id uuid not null references public.scenarios (id) on delete cascade,
  node_id text not null,
  latitude double precision not null,
  longitude double precision not null,
  location_role text not null,
  network_checksum text not null,
  note text not null,
  provenance text not null default 'synthetic_simulation',
  unique (scenario_id, node_id),
  constraint operational_locations_provenance check (provenance = 'synthetic_simulation')
);

create table public.optimization_runs (
  id uuid primary key default gen_random_uuid(),
  scenario_id uuid not null references public.scenarios (id),
  ward_id uuid not null references public.wards (id),
  method text not null,
  solver_status text not null,
  validator_outcome text not null,
  input_hash text not null,
  network_id uuid references public.road_networks (id),
  config jsonb not null,
  metrics jsonb not null,
  notes jsonb not null,
  created_by uuid not null references public.profiles (id),
  created_at timestamptz not null default now()
);

create table public.operational_plans (
  id uuid primary key default gen_random_uuid(),
  run_id uuid not null unique references public.optimization_runs (id),
  scenario_id uuid not null references public.scenarios (id),
  ward_id uuid not null references public.wards (id),
  status text not null default 'proposed',
  input_hash text not null,
  approved_by uuid references public.profiles (id),
  approved_at timestamptz,
  constraint operational_plans_status check (status in ('proposed', 'approved', 'superseded', 'rejected'))
);

create unique index operational_plans_one_approved
  on public.operational_plans (scenario_id)
  where status = 'approved';

create table public.plan_assignments (
  id bigint generated always as identity primary key,
  plan_id uuid not null references public.operational_plans (id) on delete cascade,
  worker_id text not null,
  task_id text not null,
  start_min integer not null,
  end_min integer not null,
  kind text not null
);

create table public.plan_stops (
  id bigint generated always as identity primary key,
  plan_id uuid not null references public.operational_plans (id) on delete cascade,
  vehicle_id text not null,
  sequence integer not null,
  node_id text not null,
  task_id text,
  kind text not null,
  arrive_min integer not null,
  depart_min integer not null,
  load_after_kg integer not null,
  stream text,
  latitude double precision,
  longitude double precision
);

create table public.plan_secondary (
  id bigint generated always as identity primary key,
  plan_id uuid not null references public.operational_plans (id) on delete cascade,
  vehicle_id text not null,
  source_vehicle_id text not null,
  stream text not null,
  quantity_kg integer not null,
  available_min integer not null,
  start_min integer not null,
  end_min integer not null,
  origin_node text not null,
  destination_node text not null
);

create table public.plan_unserved (
  id bigint generated always as identity primary key,
  plan_id uuid not null references public.operational_plans (id) on delete cascade,
  task_id text not null,
  reason text not null
);

create table public.plan_violations (
  id bigint generated always as identity primary key,
  plan_id uuid not null references public.operational_plans (id) on delete cascade,
  code text not null,
  detail text not null
);

create table public.plan_approvals (
  id uuid primary key default gen_random_uuid(),
  plan_id uuid not null references public.operational_plans (id),
  actor_id uuid not null references public.profiles (id),
  decision text not null,
  created_at timestamptz not null default now()
);

create or replace function public.touch_scenario_inputs()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  target uuid;
begin
  target := case when tg_op = 'DELETE' then old.scenario_id else new.scenario_id end;
  if not exists (select 1 from public.scenarios where id = target) then
    return coalesce(new, old);
  end if;
  insert into public.scenario_input_snapshots (scenario_id, input_hash)
  values (target, md5(target::text || clock_timestamp()::text))
  on conflict (scenario_id) do update
    set input_hash = excluded.input_hash,
        updated_at = now();
  if tg_op = 'DELETE' then
    return old;
  end if;
  return new;
end;
$$;

create trigger workers_touch_inputs
  after insert or update or delete on public.workers
  for each row execute function public.touch_scenario_inputs();

create trigger vehicles_touch_inputs
  after insert or update or delete on public.vehicles
  for each row execute function public.touch_scenario_inputs();

create or replace function public.approve_operational_plan(target uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  plan_row public.operational_plans;
  outcome text;
  current_hash text;
begin
  select * into plan_row from public.operational_plans where id = target for update;
  if not found then
    raise exception 'missing_plan';
  end if;
  if not public.can_manage_operations(plan_row.ward_id) then
    raise exception 'forbidden';
  end if;
  select validator_outcome into outcome
  from public.optimization_runs
  where id = plan_row.run_id;
  if outcome not in ('feasible', 'feasible_with_optional_unserved') then
    raise exception 'invalid_plan';
  end if;
  select input_hash into current_hash
  from public.scenario_input_snapshots
  where scenario_id = plan_row.scenario_id;
  if current_hash is distinct from plan_row.input_hash then
    raise exception 'stale_plan';
  end if;
  update public.operational_plans
  set status = 'superseded'
  where scenario_id = plan_row.scenario_id
    and status = 'approved'
    and id <> plan_row.id;
  update public.operational_plans
  set status = 'approved',
      approved_by = auth.uid(),
      approved_at = now()
  where id = plan_row.id;
  insert into public.plan_approvals (plan_id, actor_id, decision)
  values (plan_row.id, auth.uid(), 'approved');
end;
$$;

revoke all on function public.touch_scenario_inputs() from public;
revoke all on function public.approve_operational_plan(uuid) from public;
grant execute on function public.approve_operational_plan(uuid) to authenticated;

grant select, insert, update on public.road_networks to authenticated;
grant select, insert, update on public.scenario_input_snapshots to authenticated;
grant select, insert, update, delete on public.optimization_demands to authenticated;
grant select, insert, update, delete on public.operational_locations to authenticated;
grant select, insert on public.optimization_runs to authenticated;
grant select, insert, update on public.operational_plans to authenticated;
grant select, insert on public.plan_assignments to authenticated;
grant select, insert on public.plan_stops to authenticated;
grant select, insert on public.plan_secondary to authenticated;
grant select, insert on public.plan_unserved to authenticated;
grant select, insert on public.plan_violations to authenticated;
grant select, insert on public.plan_approvals to authenticated;

alter table public.road_networks enable row level security;
alter table public.road_networks force row level security;
alter table public.scenario_input_snapshots enable row level security;
alter table public.scenario_input_snapshots force row level security;
alter table public.optimization_demands enable row level security;
alter table public.optimization_demands force row level security;
alter table public.operational_locations enable row level security;
alter table public.operational_locations force row level security;
alter table public.optimization_runs enable row level security;
alter table public.optimization_runs force row level security;
alter table public.operational_plans enable row level security;
alter table public.operational_plans force row level security;
alter table public.plan_assignments enable row level security;
alter table public.plan_assignments force row level security;
alter table public.plan_stops enable row level security;
alter table public.plan_stops force row level security;
alter table public.plan_secondary enable row level security;
alter table public.plan_secondary force row level security;
alter table public.plan_unserved enable row level security;
alter table public.plan_unserved force row level security;
alter table public.plan_violations enable row level security;
alter table public.plan_violations force row level security;
alter table public.plan_approvals enable row level security;
alter table public.plan_approvals force row level security;

create policy road_networks_read on public.road_networks
  for select to authenticated
  using (
    public.is_administrator()
    or public.has_operational_role(array['supervisor', 'worker', 'driver'])
  );

create policy road_networks_write on public.road_networks
  for insert to authenticated
  with check (public.is_administrator() or public.has_operational_role(array['supervisor']));

create policy snapshots_read on public.scenario_input_snapshots
  for select to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = scenario_id
        and public.can_view_operations(scenario.ward_id)
    )
  );

create policy snapshots_write on public.scenario_input_snapshots
  for all to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  );

create policy demands_read on public.optimization_demands
  for select to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = scenario_id
        and public.can_view_operations(scenario.ward_id)
    )
  );

create policy demands_write on public.optimization_demands
  for all to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  );

create policy locations_read on public.operational_locations
  for select to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = scenario_id
        and public.can_view_operations(scenario.ward_id)
    )
  );

create policy locations_write on public.operational_locations
  for all to authenticated
  using (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  )
  with check (
    exists (
      select 1 from public.scenarios as scenario
      where scenario.id = scenario_id
        and public.can_manage_operations(scenario.ward_id)
    )
  );

create policy runs_read on public.optimization_runs
  for select to authenticated
  using (public.can_view_operations(ward_id));

create policy runs_write on public.optimization_runs
  for insert to authenticated
  with check (public.can_manage_operations(ward_id));

create policy plans_read on public.operational_plans
  for select to authenticated
  using (public.can_view_operations(ward_id));

create policy plans_write on public.operational_plans
  for insert to authenticated
  with check (public.can_manage_operations(ward_id));

create policy plans_update on public.operational_plans
  for update to authenticated
  using (public.can_manage_operations(ward_id))
  with check (public.can_manage_operations(ward_id));

create policy assignments_read on public.plan_assignments
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_view_operations(plan.ward_id)
    )
  );

create policy assignments_write on public.plan_assignments
  for insert to authenticated
  with check (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_manage_operations(plan.ward_id)
    )
  );

create policy stops_read on public.plan_stops
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_view_operations(plan.ward_id)
    )
  );

create policy stops_write on public.plan_stops
  for insert to authenticated
  with check (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_manage_operations(plan.ward_id)
    )
  );

create policy secondary_read on public.plan_secondary
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_view_operations(plan.ward_id)
    )
  );

create policy secondary_write on public.plan_secondary
  for insert to authenticated
  with check (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_manage_operations(plan.ward_id)
    )
  );

create policy unserved_read on public.plan_unserved
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_view_operations(plan.ward_id)
    )
  );

create policy unserved_write on public.plan_unserved
  for insert to authenticated
  with check (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_manage_operations(plan.ward_id)
    )
  );

create policy violations_read on public.plan_violations
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_view_operations(plan.ward_id)
    )
  );

create policy violations_write on public.plan_violations
  for insert to authenticated
  with check (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_manage_operations(plan.ward_id)
    )
  );

create policy approvals_read on public.plan_approvals
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_view_operations(plan.ward_id)
    )
  );

create policy approvals_write on public.plan_approvals
  for insert to authenticated
  with check (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id and public.can_manage_operations(plan.ward_id)
    )
  );
