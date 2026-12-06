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
      review_note = $2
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
