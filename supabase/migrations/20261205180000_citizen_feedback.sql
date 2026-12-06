-- Citizen feedback after a cleanup (D40).
--
-- When a report is marked cleaned, the citizen can confirm the spot is clean
-- or say it is still dirty. "Still dirty" reopens the cleanup for the
-- supervisor. The API performs the reopen on a server connection, so the
-- complaint guard now trusts server-side maintenance (no signed-in user), in
-- the same way cleanup_jobs_guard already does.

create table if not exists public.report_feedback (
  id uuid primary key default gen_random_uuid(),
  complaint_id uuid not null references public.complaints (id) on delete cascade,
  job_id uuid references public.cleanup_jobs (id) on delete set null,
  reporter_id uuid not null references public.profiles (id),
  verdict text not null,
  comment text,
  created_at timestamptz not null default now(),
  constraint report_feedback_verdict check (verdict in ('clean', 'still_dirty')),
  constraint report_feedback_comment_len check (comment is null or char_length(comment) <= 500)
);

-- One answer per citizen per cleanup round is enforced by the API under a
-- row lock on the complaint. A reopened job keeps its id, so this index is not unique.
create index if not exists report_feedback_round_idx
  on public.report_feedback (complaint_id, job_id, reporter_id, created_at desc);
create index if not exists report_feedback_created_idx
  on public.report_feedback (verdict, created_at desc);

alter table public.report_feedback enable row level security;
alter table public.report_feedback force row level security;

drop policy if exists report_feedback_owner_read on public.report_feedback;
create policy report_feedback_owner_read on public.report_feedback
  for select to authenticated
  using (reporter_id = (select auth.uid()) or (select public.is_staff_manager()));

-- Inserts go through the API on a server connection, never directly.
revoke insert, update, delete on public.report_feedback from authenticated, anon;
grant select on public.report_feedback to authenticated;

-- Trust server-side maintenance in the complaint guard ----------------------

create or replace function public.complaints_guard()
returns trigger
language plpgsql
as $$
declare
  privileged boolean;
begin
  -- Server-side maintenance (no signed-in user) is trusted application code.
  if auth.uid() is null then
    if tg_op = 'UPDATE' then
      new.updated_at := now();
    end if;
    return new;
  end if;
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
