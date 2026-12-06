-- complaints_place() reads auth.users (to mark demo accounts as academic test records)
-- and the ward tables. A citizen's own session may read neither, so the placement runs
-- with the owner's rights and a fixed search path (D44).
alter function public.complaints_place() security definer;
alter function public.complaints_place() set search_path = public, extensions, pg_temp;
revoke all on function public.complaints_place() from public;

-- Ward scope checks run with the owner's rights: supervisor_wards has no client policy,
-- so a subquery from the supervisor's own session would always be empty.
create or replace function public.supervises_report(ward uuid, match text)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
  select public.has_role('administrator')
    or (
      public.has_role('supervisor')
      and (
        (ward is not null and exists (
          select 1 from public.supervisor_wards where user_id = auth.uid() and ward_id = ward
        ))
        or (
          match in ('unmatched', 'ambiguous')
          and exists (select 1 from public.profiles where id = auth.uid() and reviews_unassigned)
        )
      )
    );
$$;

revoke all on function public.supervises_report(uuid, text) from public;
grant execute on function public.supervises_report(uuid, text) to authenticated;

drop policy if exists complaints_staff_read on public.complaints;
create policy complaints_staff_read on public.complaints
  for select to authenticated
  using ((select public.supervises_report(gba_ward_id, location_match)));

drop policy if exists complaints_staff_update on public.complaints;
create policy complaints_staff_update on public.complaints
  for update to authenticated
  using ((select public.supervises_report(gba_ward_id, location_match)))
  with check ((select public.has_role('administrator')) or (select public.has_role('supervisor')));

drop policy if exists cleanup_jobs_read on public.cleanup_jobs;
create policy cleanup_jobs_read on public.cleanup_jobs
  for select to authenticated
  using (
    worker_id = (select auth.uid())
    or driver_id = (select auth.uid())
    or exists (
      select 1 from public.complaints as complaint
      where complaint.id = cleanup_jobs.complaint_id
        and public.supervises_report(complaint.gba_ward_id, complaint.location_match)
    )
  );

drop policy if exists cleanup_jobs_update on public.cleanup_jobs;
create policy cleanup_jobs_update on public.cleanup_jobs
  for update to authenticated
  using (
    worker_id = (select auth.uid())
    or driver_id = (select auth.uid())
    or exists (
      select 1 from public.complaints as complaint
      where complaint.id = cleanup_jobs.complaint_id
        and public.supervises_report(complaint.gba_ward_id, complaint.location_match)
    )
  );
