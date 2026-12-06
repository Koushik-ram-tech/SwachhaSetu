-- Stage 6 disruption recording and recovery proposals. Additive.

alter table public.operational_plans
  add column parent_plan_id uuid references public.operational_plans (id),
  add column disruption_ids uuid[] not null default '{}',
  add column preserved_completed jsonb not null default '[]'::jsonb;

alter table public.operational_plans
  drop constraint operational_plans_status;

alter table public.operational_plans
  add constraint operational_plans_status check (
    status in ('proposed', 'approved', 'superseded', 'rejected', 'disrupted')
  );

alter table public.plan_assignments
  add column frozen boolean not null default false;

alter table public.plan_stops
  add column frozen boolean not null default false;

alter table public.plan_secondary
  add column frozen boolean not null default false;

create table public.disruption_events (
  id uuid primary key default gen_random_uuid(),
  scenario_id uuid not null references public.scenarios (id),
  plan_id uuid not null references public.operational_plans (id),
  ward_id uuid not null references public.wards (id),
  kind text not null,
  resource_kind text not null,
  resource_id uuid not null,
  resource_code text not null,
  effective_min integer not null check (effective_min >= 0),
  expected_return_min integer,
  reason text not null,
  completed_task_keys text[] not null default '{}',
  in_progress_task_keys text[] not null default '{}',
  completed_secondary boolean not null default false,
  load_declared_at_transfer boolean not null default false,
  remaining_load_kg integer,
  status text not null default 'recorded',
  idempotency_key text not null,
  created_by uuid not null references public.profiles (id),
  created_at timestamptz not null default now(),
  provenance text not null default 'synthetic_simulation',
  constraint disruption_kind check (kind in ('vehicle_breakdown', 'worker_absence')),
  constraint disruption_resource_kind check (resource_kind in ('vehicle', 'worker')),
  constraint disruption_status check (
    status in ('recorded', 'recovery_proposed', 'accepted', 'rejected', 'unrecoverable')
  ),
  constraint disruption_provenance check (provenance = 'synthetic_simulation'),
  constraint disruption_return check (
    expected_return_min is null or expected_return_min >= effective_min
  ),
  unique (scenario_id, created_by, idempotency_key)
);

create index disruption_events_plan_idx on public.disruption_events (plan_id, created_at desc);
create index disruption_events_scenario_idx on public.disruption_events (scenario_id, created_at desc);

revoke all on table public.disruption_events from anon, authenticated;
grant select on table public.disruption_events to authenticated;

alter table public.disruption_events enable row level security;
alter table public.disruption_events force row level security;

create policy disruption_supervisor_read on public.disruption_events
  for select to authenticated
  using (public.can_manage_operations(ward_id));

create policy disruption_field_read on public.disruption_events
  for select to authenticated
  using (
    public.can_view_operations(ward_id)
    and not public.can_manage_operations(ward_id)
    and status in ('accepted')
  );

drop policy if exists plans_read on public.operational_plans;
create policy plans_read on public.operational_plans
  for select to authenticated
  using (
    public.can_manage_operations(ward_id)
    or (public.can_view_operations(ward_id) and status = 'approved')
  );

drop policy if exists assignments_read on public.plan_assignments;
create policy assignments_read on public.plan_assignments
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id
        and (
          public.can_manage_operations(plan.ward_id)
          or (public.can_view_operations(plan.ward_id) and plan.status = 'approved')
        )
    )
  );

drop policy if exists stops_read on public.plan_stops;
create policy stops_read on public.plan_stops
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id
        and (
          public.can_manage_operations(plan.ward_id)
          or (public.can_view_operations(plan.ward_id) and plan.status = 'approved')
        )
    )
  );

drop policy if exists secondary_read on public.plan_secondary;
create policy secondary_read on public.plan_secondary
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id
        and (
          public.can_manage_operations(plan.ward_id)
          or (public.can_view_operations(plan.ward_id) and plan.status = 'approved')
        )
    )
  );

drop policy if exists unserved_read on public.plan_unserved;
create policy unserved_read on public.plan_unserved
  for select to authenticated
  using (
    exists (
      select 1 from public.operational_plans as plan
      where plan.id = plan_id
        and (
          public.can_manage_operations(plan.ward_id)
          or (public.can_view_operations(plan.ward_id) and plan.status = 'approved')
        )
    )
  );

create or replace function public.record_operational_disruption(
  target_plan uuid,
  event_kind text,
  target_resource uuid,
  effective_min integer,
  event_reason text,
  idempotency_key text,
  expected_return_min integer default null,
  completed_task_keys text[] default '{}',
  in_progress_task_keys text[] default '{}',
  completed_secondary boolean default false,
  load_declared_at_transfer boolean default false,
  remaining_load_kg integer default null
)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare
  plan_row public.operational_plans;
  resource_kind text;
  resource_code text;
  existing uuid;
  event_id uuid;
begin
  if event_kind not in ('vehicle_breakdown', 'worker_absence') then
    raise exception 'invalid_disruption';
  end if;
  if idempotency_key is null or length(trim(idempotency_key)) < 8 then
    raise exception 'invalid_idempotency';
  end if;
  select * into plan_row from public.operational_plans where id = target_plan for update;
  if not found then
    raise exception 'missing_plan';
  end if;
  if not public.can_manage_operations(plan_row.ward_id) then
    raise exception 'forbidden';
  end if;
  if plan_row.status not in ('approved', 'disrupted') then
    raise exception 'plan_not_active';
  end if;

  select id into existing
  from public.disruption_events
  where scenario_id = plan_row.scenario_id
    and created_by = auth.uid()
    and disruption_events.idempotency_key = record_operational_disruption.idempotency_key;
  if existing is not null then
    return existing;
  end if;

  if event_kind = 'vehicle_breakdown' then
    resource_kind := 'vehicle';
    select synthetic_code into resource_code
    from public.vehicles
    where id = target_resource and scenario_id = plan_row.scenario_id
    for update;
    if resource_code is null then
      raise exception 'missing_resource';
    end if;
    update public.vehicles
    set availability = 'unavailable'
    where id = target_resource;
  else
    resource_kind := 'worker';
    select synthetic_code into resource_code
    from public.workers
    where id = target_resource and scenario_id = plan_row.scenario_id
    for update;
    if resource_code is null then
      raise exception 'missing_resource';
    end if;
    update public.workers
    set availability = 'unavailable'
    where id = target_resource;
    update public.worker_attendance
    set status = 'absent'
    where worker_id = target_resource;
  end if;

  event_id := gen_random_uuid();
  insert into public.disruption_events (
    id, scenario_id, plan_id, ward_id, kind, resource_kind, resource_id, resource_code,
    effective_min, expected_return_min, reason, completed_task_keys, in_progress_task_keys,
    completed_secondary, load_declared_at_transfer, remaining_load_kg, status,
    idempotency_key, created_by
  ) values (
    event_id, plan_row.scenario_id, plan_row.id, plan_row.ward_id, event_kind, resource_kind,
    target_resource, resource_code, effective_min, expected_return_min, event_reason,
    coalesce(completed_task_keys, '{}'), coalesce(in_progress_task_keys, '{}'),
    completed_secondary, load_declared_at_transfer, remaining_load_kg, 'recorded',
    trim(idempotency_key), auth.uid()
  );

  update public.operational_plans
  set status = 'disrupted'
  where id = plan_row.id
    and status = 'approved';

  update public.operational_plans
  set status = 'rejected'
  where scenario_id = plan_row.scenario_id
    and status = 'proposed';

  insert into public.audit_logs (actor_id, action, entity, snapshot)
  values (
    auth.uid(),
    'disruption.recorded',
    'disruption_events',
    jsonb_build_object(
      'id', event_id,
      'plan_id', plan_row.id,
      'kind', event_kind,
      'resource_code', resource_code,
      'effective_min', effective_min
    )
  );
  return event_id;
end;
$$;

create or replace function public.reject_operational_plan(target uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  plan_row public.operational_plans;
begin
  select * into plan_row from public.operational_plans where id = target for update;
  if not found then
    raise exception 'missing_plan';
  end if;
  if not public.can_manage_operations(plan_row.ward_id) then
    raise exception 'forbidden';
  end if;
  if plan_row.status <> 'proposed' then
    raise exception 'invalid_plan';
  end if;
  update public.operational_plans
  set status = 'rejected'
  where id = plan_row.id;
  insert into public.plan_approvals (plan_id, actor_id, decision)
  values (plan_row.id, auth.uid(), 'rejected');
  insert into public.audit_logs (actor_id, action, entity, snapshot)
  values (
    auth.uid(),
    'plan.rejected',
    'operational_plans',
    jsonb_build_object('id', plan_row.id)
  );
end;
$$;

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
  if plan_row.status in ('disrupted', 'rejected', 'superseded') then
    raise exception 'invalid_plan';
  end if;
  current_hash := public.scenario_input_fingerprint_internal(plan_row.scenario_id);
  if current_hash is distinct from plan_row.input_hash then
    raise exception 'stale_plan';
  end if;
  if plan_row.status = 'approved' then
    return;
  end if;
  if plan_row.status <> 'proposed' then
    raise exception 'invalid_plan';
  end if;
  select validator_outcome into outcome
  from public.optimization_runs
  where id = plan_row.run_id;
  if outcome not in ('feasible', 'feasible_with_optional_unserved') then
    raise exception 'invalid_plan';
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
  update public.disruption_events
  set status = 'accepted'
  where id = any (plan_row.disruption_ids);
  insert into public.plan_approvals (plan_id, actor_id, decision)
  values (plan_row.id, auth.uid(), 'approved');
end;
$$;

revoke all on function public.record_operational_disruption(
  uuid, text, uuid, integer, text, text, integer, text[], text[], boolean, boolean, integer
) from public;
create or replace function public.set_disruption_event_status(ids uuid[], next_status text)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  event_row public.disruption_events;
begin
  if next_status not in ('recorded', 'recovery_proposed', 'accepted', 'rejected', 'unrecoverable') then
    raise exception 'invalid_disruption';
  end if;
  for event_row in select * from public.disruption_events where id = any (ids) for update
  loop
    if not public.can_manage_operations(event_row.ward_id) then
      raise exception 'forbidden';
    end if;
  end loop;
  update public.disruption_events
  set status = next_status
  where id = any (ids);
end;
$$;

revoke all on function public.reject_operational_plan(uuid) from public;
revoke all on function public.set_disruption_event_status(uuid[], text) from public;
grant execute on function public.record_operational_disruption(
  uuid, text, uuid, integer, text, text, integer, text[], text[], boolean, boolean, integer
) to authenticated;
grant execute on function public.reject_operational_plan(uuid) to authenticated;
grant execute on function public.set_disruption_event_status(uuid[], text) to authenticated;
grant execute on function public.approve_operational_plan(uuid) to authenticated;
