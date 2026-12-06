-- Stage 7: duplicate candidates, incidents, cleanup evidence.
-- Additive. Does not drop Stage 4–6 objects or rewrite history.

alter table public.complaints
  add column if not exists geom geography(Point, 4326);

alter table public.complaints
  add column if not exists incident_id uuid;

create or replace function public.complaints_set_geom()
returns trigger
language plpgsql
as $$
begin
  new.geom := ST_SetSRID(ST_MakePoint(new.longitude, new.latitude), 4326)::geography;
  return new;
end;
$$;

drop trigger if exists complaints_set_geom on public.complaints;
create trigger complaints_set_geom
  before insert or update of latitude, longitude on public.complaints
  for each row execute function public.complaints_set_geom();

alter table public.complaints disable trigger complaints_guard;
update public.complaints
set geom = ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
where geom is null;
alter table public.complaints enable trigger complaints_guard;

create index if not exists complaints_geom_gist on public.complaints using gist (geom);
create index if not exists complaint_images_sha256_idx on public.complaint_images (sha256);

alter table public.complaints drop constraint if exists complaints_status;
alter table public.complaints
  add constraint complaints_status check (
    status in (
      'submitted',
      'under_review',
      'needs_clarification',
      'verified',
      'rejected',
      'cleanup_task_created',
      'linked',
      'resolved'
    )
  );

create or replace function public.complaint_transition_allowed(from_status text, to_status text)
returns boolean
language sql
immutable
as $$
  select (from_status, to_status) in (
    ('submitted', 'under_review'),
    ('submitted', 'needs_clarification'),
    ('submitted', 'verified'),
    ('submitted', 'rejected'),
    ('submitted', 'linked'),
    ('under_review', 'needs_clarification'),
    ('under_review', 'verified'),
    ('under_review', 'rejected'),
    ('under_review', 'linked'),
    ('needs_clarification', 'under_review'),
    ('needs_clarification', 'verified'),
    ('needs_clarification', 'rejected'),
    ('needs_clarification', 'linked'),
    ('verified', 'cleanup_task_created'),
    ('verified', 'rejected'),
    ('verified', 'linked'),
    ('cleanup_task_created', 'linked'),
    ('cleanup_task_created', 'resolved'),
    ('linked', 'cleanup_task_created'),
    ('linked', 'resolved')
  );
$$;

alter table public.complaint_duplicate_candidates
  add column if not exists distance_m numeric,
  add column if not exists time_delta_min numeric,
  add column if not exists exact_sha256 boolean not null default false,
  add column if not exists perceptual_hamming integer,
  add column if not exists reason_codes text[] not null default '{}',
  add column if not exists evidence jsonb not null default '{}'::jsonb,
  add column if not exists reviewed_at timestamptz,
  add column if not exists review_note text;

alter table public.complaint_duplicate_candidates
  drop constraint if exists complaint_duplicate_status;
alter table public.complaint_duplicate_candidates
  add constraint complaint_duplicate_status check (
    status in ('candidate', 'dismissed', 'merged', 'confirmed')
  );

create unique index if not exists complaint_duplicate_pair_idx
  on public.complaint_duplicate_candidates (
    least(left_complaint_id, right_complaint_id),
    greatest(left_complaint_id, right_complaint_id)
  );

create table if not exists public.waste_incidents (
  id uuid primary key default gen_random_uuid(),
  ward_id uuid references public.wards (id),
  primary_complaint_id uuid not null references public.complaints (id),
  cleanup_task_id uuid references public.collection_tasks (id),
  status text not null default 'open',
  created_by uuid references public.profiles (id),
  created_at timestamptz not null default now(),
  constraint waste_incidents_status check (status in ('open', 'closed', 'recurrence')),
  unique (primary_complaint_id)
);

create table if not exists public.incident_complaint_links (
  incident_id uuid not null references public.waste_incidents (id) on delete cascade,
  complaint_id uuid not null references public.complaints (id),
  link_role text not null,
  created_at timestamptz not null default now(),
  primary key (incident_id, complaint_id),
  unique (complaint_id),
  constraint incident_link_role check (link_role in ('primary', 'member'))
);

create table if not exists public.cleanup_evidence (
  id uuid primary key default gen_random_uuid(),
  task_id uuid not null references public.collection_tasks (id),
  complaint_id uuid references public.complaints (id),
  storage_path text not null unique,
  sha256 text not null,
  perceptual_hash text,
  status text not null default 'uploaded',
  uploaded_by uuid not null references public.profiles (id),
  accepted_by uuid references public.profiles (id),
  accepted_at timestamptz,
  note text,
  created_at timestamptz not null default now(),
  constraint cleanup_evidence_status check (status in ('uploaded', 'accepted', 'rejected'))
);

alter table public.complaints
  drop constraint if exists complaints_incident_fk;
alter table public.complaints
  add constraint complaints_incident_fk
  foreign key (incident_id) references public.waste_incidents (id);

alter table public.waste_incidents enable row level security;
alter table public.incident_complaint_links enable row level security;
alter table public.cleanup_evidence enable row level security;
alter table public.waste_incidents force row level security;
alter table public.incident_complaint_links force row level security;
alter table public.cleanup_evidence force row level security;

grant select on public.waste_incidents to authenticated;
grant select on public.incident_complaint_links to authenticated;
grant select on public.cleanup_evidence to authenticated;

create policy waste_incidents_staff_read on public.waste_incidents
  for select to authenticated
  using (public.has_role('administrator') or public.can_manage_operations(ward_id));

create policy waste_incidents_citizen_read on public.waste_incidents
  for select to authenticated
  using (
    exists (
      select 1 from public.incident_complaint_links as link
      join public.complaints as complaint on complaint.id = link.complaint_id
      where link.incident_id = waste_incidents.id
        and complaint.reporter_id = auth.uid()
    )
  );

create policy incident_links_staff_read on public.incident_complaint_links
  for select to authenticated
  using (
    public.has_role('administrator')
    or exists (
      select 1 from public.waste_incidents as incident
      where incident.id = incident_complaint_links.incident_id
        and public.can_manage_operations(incident.ward_id)
    )
  );

create policy incident_links_citizen_read on public.incident_complaint_links
  for select to authenticated
  using (
    exists (
      select 1 from public.complaints as complaint
      where complaint.id = incident_complaint_links.complaint_id
        and complaint.reporter_id = auth.uid()
    )
  );

create policy cleanup_evidence_staff_read on public.cleanup_evidence
  for select to authenticated
  using (public.has_role('supervisor') or public.has_role('administrator'));

create or replace function public.confirm_complaint_duplicate(target_candidate uuid, keep_complaint uuid)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare
  cand public.complaint_duplicate_candidates;
  keep public.complaints;
  other public.complaints;
  other_id uuid;
  opened_incident uuid;
  ward uuid;
  existing_link uuid;
begin
  if not (public.is_administrator() or public.has_operational_role(array['supervisor'])) then
    raise exception 'forbidden';
  end if;
  select * into cand from public.complaint_duplicate_candidates where id = target_candidate for update;
  if not found then
    raise exception 'missing_candidate';
  end if;
  if keep_complaint not in (cand.left_complaint_id, cand.right_complaint_id) then
    raise exception 'invalid_primary';
  end if;
  other_id := case when keep_complaint = cand.left_complaint_id then cand.right_complaint_id else cand.left_complaint_id end;
  select * into keep from public.complaints where id = keep_complaint for update;
  select * into other from public.complaints where id = other_id for update;
  if keep.id is null or other.id is null then
    raise exception 'missing_complaint';
  end if;
  ward := coalesce(keep.assigned_ward_id, other.assigned_ward_id, keep.context_ward_id, other.context_ward_id);
  if ward is null or not public.can_manage_operations(ward) then
    raise exception 'forbidden';
  end if;
  if cand.status = 'confirmed' then
    select link.incident_id into opened_incident
    from public.incident_complaint_links as link
    where link.complaint_id in (keep.id, other.id)
    limit 1;
    return opened_incident;
  end if;
  if keep.cleanup_task_id is not null
     and other.cleanup_task_id is not null
     and keep.cleanup_task_id is distinct from other.cleanup_task_id then
    raise exception 'existing_cleanup_conflict';
  end if;
  if (
    select count(distinct link.incident_id)
    from public.incident_complaint_links as link
    where link.complaint_id in (keep.id, other.id)
  ) > 1 then
    raise exception 'incident_conflict';
  end if;

  select link.incident_id into existing_link
  from public.incident_complaint_links as link
  where link.complaint_id in (keep.id, other.id)
  order by link.created_at
  limit 1;

  if existing_link is not null then
    opened_incident := existing_link;
  else
    opened_incident := gen_random_uuid();
    insert into public.waste_incidents (id, ward_id, primary_complaint_id, cleanup_task_id, status, created_by)
    values (
      opened_incident,
      ward,
      keep.id,
      coalesce(keep.cleanup_task_id, other.cleanup_task_id),
      'open',
      auth.uid()
    );
  end if;

  insert into public.incident_complaint_links (incident_id, complaint_id, link_role)
  values (opened_incident, keep.id, 'primary')
  on conflict (complaint_id) do update set incident_id = excluded.incident_id, link_role = 'primary';
  insert into public.incident_complaint_links (incident_id, complaint_id, link_role)
  values (opened_incident, other.id, 'member')
  on conflict (complaint_id) do update set incident_id = excluded.incident_id, link_role = 'member';

  update public.waste_incidents
  set cleanup_task_id = coalesce(waste_incidents.cleanup_task_id, keep.cleanup_task_id, other.cleanup_task_id),
      primary_complaint_id = keep.id
  where id = opened_incident;

  update public.complaints
  set incident_id = opened_incident,
      cleanup_task_id = coalesce(keep.cleanup_task_id, other.cleanup_task_id),
      status = case
        when coalesce(keep.cleanup_task_id, other.cleanup_task_id) is not null
             and keep.status in ('verified', 'cleanup_task_created', 'linked')
          then 'cleanup_task_created'
        else keep.status
      end
  where id = keep.id;

  update public.complaints
  set incident_id = opened_incident,
      cleanup_task_id = coalesce(keep.cleanup_task_id, other.cleanup_task_id),
      status = 'linked',
      citizen_visible_note = 'This report is linked to an existing cleanup requirement. Other people''s photographs are not shown.'
  where id = other.id;

  update public.complaint_duplicate_candidates
  set status = 'confirmed',
      reviewed_by = auth.uid(),
      reviewed_at = now()
  where id = cand.id;

  insert into public.audit_logs (actor_id, action, entity, snapshot)
  values (
    auth.uid(),
    'duplicate.confirmed',
    'complaint_duplicate_candidates',
    jsonb_build_object(
      'candidate_id', cand.id,
      'incident_id', opened_incident,
      'primary_complaint_id', keep.id,
      'linked_complaint_id', other.id,
      'shared_cleanup_task_id', coalesce(keep.cleanup_task_id, other.cleanup_task_id)
    )
  );
  return opened_incident;
end;
$$;

create or replace function public.reject_complaint_duplicate(target_candidate uuid, review_note text default null)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  cand public.complaint_duplicate_candidates;
  left_row public.complaints;
  right_row public.complaints;
begin
  if not (public.is_administrator() or public.has_operational_role(array['supervisor'])) then
    raise exception 'forbidden';
  end if;
  select * into cand from public.complaint_duplicate_candidates where id = target_candidate for update;
  if not found then
    raise exception 'missing_candidate';
  end if;
  select * into left_row from public.complaints where id = cand.left_complaint_id;
  select * into right_row from public.complaints where id = cand.right_complaint_id;
  if not public.can_manage_operations(coalesce(left_row.assigned_ward_id, right_row.assigned_ward_id, left_row.context_ward_id, right_row.context_ward_id)) then
    raise exception 'forbidden';
  end if;
  if cand.status = 'confirmed' then
    raise exception 'already_confirmed';
  end if;
  update public.complaint_duplicate_candidates
  set status = 'dismissed',
      reviewed_by = auth.uid(),
      reviewed_at = now(),
      review_note = review_note
  where id = cand.id;
  insert into public.audit_logs (actor_id, action, entity, snapshot)
  values (
    auth.uid(),
    'duplicate.dismissed',
    'complaint_duplicate_candidates',
    jsonb_build_object('candidate_id', cand.id)
  );
end;
$$;

create or replace function public.accept_cleanup_evidence(target uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  evidence public.cleanup_evidence;
  task public.collection_tasks;
begin
  if not (public.is_administrator() or public.has_operational_role(array['supervisor'])) then
    raise exception 'forbidden';
  end if;
  select * into evidence from public.cleanup_evidence where id = target for update;
  if not found then
    raise exception 'missing_evidence';
  end if;
  select * into task from public.collection_tasks where id = evidence.task_id;
  if task.ward_id is null or not public.can_manage_operations(task.ward_id) then
    raise exception 'forbidden';
  end if;
  update public.cleanup_evidence
  set status = 'accepted',
      accepted_by = auth.uid(),
      accepted_at = now()
  where id = evidence.id;
  update public.complaints
  set status = 'resolved',
      citizen_visible_note = 'A supervisor accepted completion evidence for the linked cleanup requirement. That is not a municipal certification.'
  where cleanup_task_id = evidence.task_id
    and status in ('cleanup_task_created', 'linked');
  insert into public.audit_logs (actor_id, action, entity, snapshot)
  values (
    auth.uid(),
    'cleanup_evidence.accepted',
    'cleanup_evidence',
    jsonb_build_object('id', evidence.id, 'task_id', evidence.task_id)
  );
end;
$$;

revoke all on function public.confirm_complaint_duplicate(uuid, uuid) from public;
revoke all on function public.confirm_complaint_duplicate(uuid, uuid) from anon;
revoke all on function public.reject_complaint_duplicate(uuid, text) from public;
revoke all on function public.reject_complaint_duplicate(uuid, text) from anon;
revoke all on function public.accept_cleanup_evidence(uuid) from public;
revoke all on function public.accept_cleanup_evidence(uuid) from anon;
grant execute on function public.confirm_complaint_duplicate(uuid, uuid) to authenticated;
grant execute on function public.reject_complaint_duplicate(uuid, text) to authenticated;
grant execute on function public.accept_cleanup_evidence(uuid) to authenticated;

create or replace function public.complaints_guard()
returns trigger
language plpgsql
as $$
declare
  privileged boolean;
begin
  privileged := public.has_role('supervisor') or public.has_role('administrator');
  if tg_op = 'INSERT' then
    if new.reporter_id <> auth.uid() then
      raise exception 'Complaints can only be filed as the signed-in citizen';
    end if;
    if new.status <> 'submitted' then
      raise exception 'New complaints start as submitted';
    end if;
    if new.supervisor_notes is not null or new.verified_by is not null or new.cleanup_task_id is not null or new.incident_id is not null then
      raise exception 'Supervisor fields cannot be set on submission';
    end if;
    return new;
  end if;
  if tg_op = 'UPDATE' then
    if not privileged then
      if old.status <> 'needs_clarification' then
        raise exception 'Citizens cannot change this complaint';
      end if;
      if new.status <> old.status
         or new.supervisor_notes is distinct from old.supervisor_notes
         or new.verified_by is distinct from old.verified_by
         or new.cleanup_task_id is distinct from old.cleanup_task_id
         or new.incident_id is distinct from old.incident_id
         or new.assigned_ward_id is distinct from old.assigned_ward_id
         or new.waste_stream is distinct from old.waste_stream
         or new.rejection_reason is distinct from old.rejection_reason then
        raise exception 'Citizens can only add a clarification';
      end if;
      return new;
    end if;
    if new.status is distinct from old.status
       and not public.complaint_transition_allowed(old.status, new.status) then
      raise exception 'That complaint status change is not allowed';
    end if;
    if old.cleanup_task_id is not null and new.cleanup_task_id is distinct from old.cleanup_task_id then
      raise exception 'A cleanup task already exists for this complaint';
    end if;
    new.updated_at := now();
    return new;
  end if;
  return new;
end;
$$;
