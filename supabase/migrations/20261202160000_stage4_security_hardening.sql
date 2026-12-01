-- Stage 4 acceptance: authoritative audit and status history are database-owned.
-- Authenticated clients lose direct insert on those tables.

drop policy if exists audit_insert_self on public.audit_logs;
revoke insert on table public.audit_logs from authenticated;
revoke usage, select on sequence public.audit_logs_id_seq from authenticated;

revoke insert on table public.complaint_status_history from authenticated;
drop policy if exists complaint_history_insert on public.complaint_status_history;

create or replace function public.complaints_record_audit()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  actor uuid;
begin
  actor := coalesce(auth.uid(), new.reporter_id);
  if tg_op = 'INSERT' then
    insert into public.complaint_status_history (
      complaint_id, actor_id, from_status, to_status, citizen_visible_note
    ) values (
      new.id,
      new.reporter_id,
      null,
      new.status,
      'Report received. This is not a municipal 1533 filing.'
    );
    insert into public.audit_logs (actor_id, action, entity, snapshot)
    values (
      new.reporter_id,
      'complaint_submitted',
      'complaints',
      jsonb_build_object('id', new.id, 'reference', new.reference)
    );
    return new;
  end if;
  if tg_op = 'UPDATE' and new.status is distinct from old.status then
    insert into public.complaint_status_history (
      complaint_id, actor_id, from_status, to_status, reason, citizen_visible_note
    ) values (
      new.id,
      actor,
      old.status,
      new.status,
      case
        when new.status = 'rejected' then new.rejection_reason
        when new.status = 'needs_clarification' then new.clarification_request
        else null
      end,
      new.citizen_visible_note
    );
    insert into public.audit_logs (actor_id, action, entity, snapshot)
    values (
      actor,
      'complaint_status_changed',
      'complaints',
      jsonb_build_object(
        'id', new.id,
        'reference', new.reference,
        'from', old.status,
        'to', new.status
      )
    );
  end if;
  return new;
end;
$$;

revoke all on function public.complaints_record_audit() from public;
grant execute on function public.complaints_record_audit() to authenticated;

drop trigger if exists complaints_record_audit on public.complaints;
create trigger complaints_record_audit
  after insert or update on public.complaints
  for each row execute function public.complaints_record_audit();
