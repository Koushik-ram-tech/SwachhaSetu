-- Stage 3.1. Approval follows live operational rows. Compactor repositioning is stored.

alter table public.plan_secondary
  add column reposition_from text,
  add column reposition_minutes integer not null default 0,
  add column reposition_distance_m integer not null default 0;

alter table public.operational_locations
  add column task_key text;

create unique index operational_locations_task_key
  on public.operational_locations (scenario_id, task_key)
  where task_key is not null;

create or replace function public.scenario_input_fingerprint_internal(target uuid)
returns text
language sql
stable
security definer
set search_path = public
as $$
  select md5(concat_ws('|',
    (select coalesce(string_agg(worker.id::text || ':' || worker.availability || ':' || worker.worker_role, ',' order by worker.id), '')
     from public.workers as worker where worker.scenario_id = target),
    (select coalesce(string_agg(attendance.worker_id::text || ':' || attendance.status, ',' order by attendance.worker_id), '')
     from public.worker_attendance as attendance
     join public.workers as worker on worker.id = attendance.worker_id
     where worker.scenario_id = target),
    (select coalesce(string_agg(shift.id::text || ':' || shift.starts_at::text || ':' || shift.ends_at::text || ':' || shift.rest_minutes::text, ',' order by shift.id), '')
     from public.shifts as shift where shift.scenario_id = target),
    (select coalesce(string_agg(vehicle.id::text || ':' || vehicle.availability || ':' || vehicle.capacity::text || ':' || vehicle.current_load::text, ',' order by vehicle.id), '')
     from public.vehicles as vehicle where vehicle.scenario_id = target),
    (select coalesce(string_agg(crew.vehicle_id::text || ':' || crew.worker_id::text || ':' || crew.crew_role, ',' order by crew.vehicle_id, crew.worker_id), '')
     from public.vehicle_crews as crew
     join public.vehicles as vehicle on vehicle.id = crew.vehicle_id
     where vehicle.scenario_id = target),
    (select coalesce(string_agg(facility.id::text || ':' || facility.availability, ',' order by facility.id), '')
     from public.facilities as facility where facility.scenario_id = target),
    (select coalesce(string_agg(demand.task_key || ':' || demand.quantity_kg::text || ':' || demand.waste_stream, ',' order by demand.task_key), '')
     from public.optimization_demands as demand where demand.scenario_id = target),
    (select coalesce(string_agg(task.task_key || ':' || task.mandatory::text || ':' || task.duration_minutes::text || ':' || coalesce(task.waste_stream, '') || ':' || task.category, ',' order by task.task_key), '')
     from public.collection_tasks as task where task.scenario_id = target),
    (select coalesce(string_agg(coalesce(location.task_key, location.location_role) || ':' || location.node_id, ',' order by location.node_id), '')
     from public.operational_locations as location where location.scenario_id = target),
    (select coalesce(string_agg(requirement.task_id::text || ':' || requirement.requirement_type || ':' || requirement.requirement_value || ':' || requirement.quantity::text, ',' order by requirement.id), '')
     from public.task_requirements as requirement
     join public.collection_tasks as task on task.id = requirement.task_id
     where task.scenario_id = target)
  ));
$$;

create or replace function public.scenario_input_fingerprint(target uuid)
returns text
language plpgsql
stable
security definer
set search_path = public
as $$
declare
  ward uuid;
begin
  select ward_id into ward from public.scenarios where id = target;
  if ward is null or not public.can_view_operations(ward) then
    raise exception 'forbidden';
  end if;
  return public.scenario_input_fingerprint_internal(target);
end;
$$;

create or replace function public.touch_scenario_inputs()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  target uuid;
begin
  if tg_table_name in ('worker_attendance', 'worker_shifts') then
    select scenario_id into target
    from public.workers
    where id = case when tg_op = 'DELETE' then old.worker_id else new.worker_id end;
  elsif tg_table_name = 'task_requirements' then
    select scenario_id into target
    from public.collection_tasks
    where id = case when tg_op = 'DELETE' then old.task_id else new.task_id end;
  elsif tg_table_name = 'vehicle_crews' then
    select scenario_id into target
    from public.vehicles
    where id = case when tg_op = 'DELETE' then old.vehicle_id else new.vehicle_id end;
  else
    target := case when tg_op = 'DELETE' then old.scenario_id else new.scenario_id end;
  end if;
  if target is null or not exists (select 1 from public.scenarios where id = target) then
    return coalesce(new, old);
  end if;
  insert into public.scenario_input_snapshots (scenario_id, input_hash)
  values (target, public.scenario_input_fingerprint_internal(target))
  on conflict (scenario_id) do update
    set input_hash = excluded.input_hash,
        updated_at = now();
  if tg_op = 'DELETE' then
    return old;
  end if;
  return new;
end;
$$;

create trigger attendance_touch_inputs
  after insert or update or delete on public.worker_attendance
  for each row execute function public.touch_scenario_inputs();

create trigger shifts_touch_inputs
  after insert or update or delete on public.shifts
  for each row execute function public.touch_scenario_inputs();

create trigger worker_shifts_touch_inputs
  after insert or update or delete on public.worker_shifts
  for each row execute function public.touch_scenario_inputs();

create trigger crews_touch_inputs
  after insert or update or delete on public.vehicle_crews
  for each row execute function public.touch_scenario_inputs();

create trigger facilities_touch_inputs
  after insert or update or delete on public.facilities
  for each row execute function public.touch_scenario_inputs();

create trigger demands_touch_inputs
  after insert or update or delete on public.optimization_demands
  for each row execute function public.touch_scenario_inputs();

create trigger tasks_touch_inputs
  after insert or update or delete on public.collection_tasks
  for each row execute function public.touch_scenario_inputs();

create trigger requirements_touch_inputs
  after insert or update or delete on public.task_requirements
  for each row execute function public.touch_scenario_inputs();

create trigger locations_touch_inputs
  after insert or update or delete on public.operational_locations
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
  current_hash := public.scenario_input_fingerprint_internal(plan_row.scenario_id);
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

revoke all on function public.scenario_input_fingerprint_internal(uuid) from public;
revoke all on function public.scenario_input_fingerprint(uuid) from public;
grant execute on function public.scenario_input_fingerprint(uuid) to authenticated;
