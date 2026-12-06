-- Stage 5.7 advisory image predictions and a Postgres job row.
-- Detector output never writes complaint status, kilograms, urgency, or assignments.

create table public.image_predictions (
  id uuid primary key default gen_random_uuid(),
  complaint_id uuid not null references public.complaints (id) on delete cascade,
  complaint_image_id uuid not null references public.complaint_images (id) on delete cascade,
  image_sha256 text not null,
  status text not null,
  model_name text,
  model_version text,
  checkpoint_sha256 text,
  image_width_px integer,
  image_height_px integer,
  coordinate_space text,
  detections jsonb not null default '[]'::jsonb,
  advisory_count integer not null default 0,
  uncertain_count integer not null default 0,
  suppressed_count integer not null default 0,
  duration_ms integer,
  error_class text,
  error_message text,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (complaint_image_id),
  constraint image_predictions_status check (
    status in ('pending', 'processing', 'completed', 'failed', 'unavailable')
  ),
  constraint image_predictions_counts check (
    advisory_count >= 0 and uncertain_count >= 0 and suppressed_count >= 0
  )
);

create index image_predictions_complaint_idx on public.image_predictions (complaint_id);

create table public.detection_jobs (
  id uuid primary key default gen_random_uuid(),
  complaint_id uuid not null references public.complaints (id) on delete cascade,
  complaint_image_id uuid not null references public.complaint_images (id) on delete cascade,
  prediction_id uuid not null references public.image_predictions (id) on delete cascade,
  image_sha256 text not null,
  status text not null,
  attempts integer not null default 0,
  max_attempts integer not null default 3,
  run_after timestamptz not null default now(),
  locked_at timestamptz,
  locked_by text,
  last_error_class text,
  last_error_message text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (complaint_image_id),
  constraint detection_jobs_status check (
    status in ('pending', 'processing', 'completed', 'failed', 'unavailable')
  ),
  constraint detection_jobs_attempts check (attempts >= 0 and max_attempts >= 1)
);

create index detection_jobs_due_idx on public.detection_jobs (status, run_after);

alter table public.image_predictions enable row level security;
alter table public.detection_jobs enable row level security;
alter table public.image_predictions force row level security;
alter table public.detection_jobs force row level security;

grant select on public.image_predictions to authenticated;
revoke all on public.detection_jobs from authenticated;
revoke insert, update, delete on public.image_predictions from authenticated;

create policy image_predictions_read on public.image_predictions
  for select to authenticated
  using (
    exists (
      select 1
      from public.complaints as complaint
      where complaint.id = image_predictions.complaint_id
    )
  );
