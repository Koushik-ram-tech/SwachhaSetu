-- Stage 5.8: analysis rows are FastAPI-mediated. RLS row access is not column security.
-- Authenticated PostgREST must not return uncertain (or any) detection coordinates.

revoke select on public.image_predictions from authenticated;
drop policy if exists image_predictions_read on public.image_predictions;

alter table public.detection_jobs
  add column if not exists claim_id uuid;
