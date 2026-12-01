-- Stage 4 citizen complaints, private photographs, and verified cleanup tasks.
-- Photographs live in a private Storage bucket. Coordinates are stored separately from EXIF.

create or replace function public.has_role(role_name text)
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
      and role_row.name = role_name
  );
$$;

revoke all on function public.has_role(text) from public;
grant execute on function public.has_role(text) to authenticated;

create table public.complaints (
  id uuid primary key default gen_random_uuid(),
  reference text not null unique,
  reporter_id uuid not null references public.profiles (id),
  idempotency_key uuid not null,
  description text,
  latitude double precision not null,
  longitude double precision not null,
  location_source text not null,
  in_research_extent boolean not null,
  location_verification text not null default 'citizen_selected',
  context_ward_id uuid references public.wards (id),
  assigned_ward_id uuid references public.wards (id),
  status text not null default 'submitted',
  citizen_visible_note text,
  supervisor_notes text,
  clarification_request text,
  citizen_clarification text,
  rejection_reason text,
  waste_stream text references public.waste_streams (code),
  quantity_category text,
  estimated_quantity_note text,
  urgency text,
  severity text,
  accessibility text,
  duration_minutes integer,
  team_size integer,
  required_qualification text,
  vehicle_category text references public.vehicle_categories (code),
  requires_synchronized_arrival boolean,
  safety_concerns text,
  hazard_review_confirmed boolean not null default false,
  service_earliest timestamptz,
  service_latest timestamptz,
  verified_by uuid references public.profiles (id),
  verified_at timestamptz,
  cleanup_task_id uuid,
  submitted_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (reporter_id, idempotency_key),
  constraint complaints_location_source check (location_source in ('device', 'map')),
  constraint complaints_location_verification check (
    location_verification in (
      'citizen_selected',
      'outside_study_area',
      'supervisor_assigned'
    )
  ),
  constraint complaints_status check (
    status in (
      'submitted',
      'under_review',
      'needs_clarification',
      'verified',
      'rejected',
      'cleanup_task_created'
    )
  ),
  constraint complaints_quantity_category check (
    quantity_category is null
    or quantity_category in ('small', 'medium', 'large', 'unknown')
  ),
  constraint complaints_urgency check (
    urgency is null or urgency in ('low', 'normal', 'high')
  ),
  constraint complaints_severity check (
    severity is null or severity in ('minor', 'moderate', 'severe')
  ),
  constraint complaints_coords check (
    latitude between -90 and 90 and longitude between -180 and 180
  ),
  constraint complaints_description_len check (
    description is null or char_length(description) <= 1000
  )
);

create index complaints_reporter_idx on public.complaints (reporter_id, submitted_at desc);
create index complaints_status_idx on public.complaints (status, submitted_at desc);
create index complaints_context_ward_idx on public.complaints (context_ward_id);
create index complaints_assigned_ward_idx on public.complaints (assigned_ward_id);

create table public.complaint_images (
  id uuid primary key default gen_random_uuid(),
  complaint_id uuid not null references public.complaints (id) on delete cascade,
  storage_path text not null unique,
  content_type text not null,
  byte_size integer not null check (byte_size > 0),
  width_px integer,
  height_px integer,
  sha256 text not null,
  exif_stripped boolean not null default true,
  perceptual_hash text,
  created_at timestamptz not null default now(),
  constraint complaint_images_type check (content_type in ('image/jpeg', 'image/png', 'image/webp'))
);

create index complaint_images_complaint_idx on public.complaint_images (complaint_id);

create table public.complaint_status_history (
  id bigint generated always as identity primary key,
  complaint_id uuid not null references public.complaints (id) on delete cascade,
  actor_id uuid references public.profiles (id),
  from_status text,
  to_status text not null,
  reason text,
  citizen_visible_note text,
  created_at timestamptz not null default now()
);

create index complaint_status_history_idx
  on public.complaint_status_history (complaint_id, created_at);

create table public.complaint_duplicate_candidates (
  id uuid primary key default gen_random_uuid(),
  left_complaint_id uuid not null references public.complaints (id) on delete cascade,
  right_complaint_id uuid not null references public.complaints (id) on delete cascade,
  signal text not null,
  score numeric,
  status text not null default 'candidate',
  reviewed_by uuid references public.profiles (id),
  created_at timestamptz not null default now(),
  check (left_complaint_id <> right_complaint_id),
  unique (left_complaint_id, right_complaint_id, signal),
  constraint complaint_duplicate_status check (status in ('candidate', 'dismissed', 'merged'))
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
    ('under_review', 'needs_clarification'),
    ('under_review', 'verified'),
    ('under_review', 'rejected'),
    ('needs_clarification', 'under_review'),
    ('needs_clarification', 'verified'),
    ('needs_clarification', 'rejected'),
    ('verified', 'cleanup_task_created'),
    ('verified', 'rejected')
  );
$$;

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
    if new.supervisor_notes is not null or new.verified_by is not null or new.cleanup_task_id is not null then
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

create trigger complaints_guard
  before insert or update on public.complaints
  for each row execute function public.complaints_guard();

alter table public.collection_tasks
  drop constraint collection_tasks_simulated;

alter table public.collection_tasks
  add column source_complaint_id uuid unique references public.complaints (id);

alter table public.collection_tasks
  add constraint collection_tasks_provenance check (
    provenance in ('synthetic_simulation', 'citizen_verified_complaint')
  );

alter table public.complaints
  add constraint complaints_cleanup_task_fk
  foreign key (cleanup_task_id) references public.collection_tasks (id);

alter table public.operational_locations
  drop constraint operational_locations_provenance;

alter table public.operational_locations
  add constraint operational_locations_provenance check (
    provenance in ('synthetic_simulation', 'citizen_verified_complaint', 'supervisor_verified')
  );

alter table public.optimization_demands
  drop constraint optimization_demands_provenance;

alter table public.optimization_demands
  add constraint optimization_demands_provenance check (
    provenance in ('synthetic_simulation', 'supervisor_confirmed')
  );

alter table public.complaints enable row level security;
alter table public.complaint_images enable row level security;
alter table public.complaint_status_history enable row level security;
alter table public.complaint_duplicate_candidates enable row level security;
alter table public.complaints force row level security;
alter table public.complaint_images force row level security;
alter table public.complaint_status_history force row level security;
alter table public.complaint_duplicate_candidates force row level security;

grant select, insert, update on public.complaints to authenticated;
grant select, insert on public.complaint_images to authenticated;
grant select, insert on public.complaint_status_history to authenticated;
grant usage, select on sequence public.complaint_status_history_id_seq to authenticated;
grant select on public.complaint_duplicate_candidates to authenticated;

create policy complaints_citizen_read on public.complaints
  for select to authenticated
  using (reporter_id = auth.uid());

create policy complaints_staff_read on public.complaints
  for select to authenticated
  using (
    public.has_role('administrator')
    or (
      (public.has_role('supervisor'))
      and (
        public.can_access_ward(coalesce(assigned_ward_id, context_ward_id))
        or (
          assigned_ward_id is null
          and context_ward_id is null
          and in_research_extent
          and public.can_access_ward('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1')
        )
      )
    )
  );

create policy complaints_citizen_insert on public.complaints
  for insert to authenticated
  with check (reporter_id = auth.uid() and public.has_role('citizen'));

create policy complaints_citizen_update on public.complaints
  for update to authenticated
  using (reporter_id = auth.uid() and public.has_role('citizen'))
  with check (reporter_id = auth.uid());

create policy complaints_staff_update on public.complaints
  for update to authenticated
  using (
    public.has_role('administrator')
    or (
      public.has_role('supervisor')
      and (
        public.can_access_ward(coalesce(assigned_ward_id, context_ward_id))
        or (
          assigned_ward_id is null
          and context_ward_id is null
          and in_research_extent
          and public.can_access_ward('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1')
        )
      )
    )
  )
  with check (
    public.has_role('administrator')
    or (
      public.has_role('supervisor')
      and (
        public.can_access_ward(coalesce(assigned_ward_id, context_ward_id))
        or (
          assigned_ward_id is null
          and context_ward_id is null
          and in_research_extent
          and public.can_access_ward('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1')
        )
      )
    )
  );

create policy complaint_images_read on public.complaint_images
  for select to authenticated
  using (
    exists (
      select 1 from public.complaints as complaint
      where complaint.id = complaint_images.complaint_id
    )
  );

create policy complaint_images_insert on public.complaint_images
  for insert to authenticated
  with check (
    exists (
      select 1 from public.complaints as complaint
      where complaint.id = complaint_images.complaint_id
        and complaint.reporter_id = auth.uid()
    )
    or public.has_role('supervisor')
    or public.has_role('administrator')
  );

create policy complaint_history_read on public.complaint_status_history
  for select to authenticated
  using (
    exists (
      select 1 from public.complaints as complaint
      where complaint.id = complaint_status_history.complaint_id
    )
  );

create policy complaint_history_insert on public.complaint_status_history
  for insert to authenticated
  with check (
    exists (
      select 1 from public.complaints as complaint
      where complaint.id = complaint_status_history.complaint_id
    )
  );

create policy complaint_duplicates_staff on public.complaint_duplicate_candidates
  for select to authenticated
  using (public.has_role('supervisor') or public.has_role('administrator'));

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'complaint-photographs',
  'complaint-photographs',
  false,
  5242880,
  array['image/jpeg', 'image/png', 'image/webp']
)
on conflict (id) do update
set public = false,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;

create policy complaint_photos_no_anon on storage.objects
  as restrictive
  for all to anon
  using (bucket_id <> 'complaint-photographs')
  with check (false);

create policy complaint_photos_no_direct_write on storage.objects
  as restrictive
  for insert to authenticated
  with check (bucket_id <> 'complaint-photographs');

create policy complaint_photos_no_direct_update on storage.objects
  as restrictive
  for update to authenticated
  using (bucket_id <> 'complaint-photographs');

create policy complaint_photos_no_direct_delete on storage.objects
  as restrictive
  for delete to authenticated
  using (bucket_id <> 'complaint-photographs');

create policy complaint_photos_select on storage.objects
  for select to authenticated
  using (
    bucket_id = 'complaint-photographs'
    and exists (
      select 1
      from public.complaint_images as image
      join public.complaints as complaint on complaint.id = image.complaint_id
      where image.storage_path = name
    )
  );
