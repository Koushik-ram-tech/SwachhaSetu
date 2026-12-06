-- Stage 6.1: reject non-managers on privileged disruption RPCs before plan lookup.
-- Replaces Stage 6 function bodies only. Does not reset data.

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
  if not (public.is_administrator() or public.has_operational_role(array['supervisor'])) then
    raise exception 'forbidden';
  end if;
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

create or replace function public.set_disruption_event_status(ids uuid[], next_status text)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  event_row public.disruption_events;
begin
  if not (public.is_administrator() or public.has_operational_role(array['supervisor'])) then
    raise exception 'forbidden';
  end if;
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

revoke all on function public.record_operational_disruption(
  uuid, text, uuid, integer, text, text, integer, text[], text[], boolean, boolean, integer
) from public;
revoke all on function public.record_operational_disruption(
  uuid, text, uuid, integer, text, text, integer, text[], text[], boolean, boolean, integer
) from anon;
revoke all on function public.set_disruption_event_status(uuid[], text) from public;
revoke all on function public.set_disruption_event_status(uuid[], text) from anon;
grant execute on function public.record_operational_disruption(
  uuid, text, uuid, integer, text, text, integer, text[], text[], boolean, boolean, integer
) to authenticated;
grant execute on function public.set_disruption_event_status(uuid[], text) to authenticated;
