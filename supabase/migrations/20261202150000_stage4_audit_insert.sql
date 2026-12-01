-- Citizens and supervisors may write their own complaint audit rows.

grant insert on table public.audit_logs to authenticated;
grant usage, select on sequence public.audit_logs_id_seq to authenticated;

create policy audit_insert_self
  on public.audit_logs
  for insert
  to authenticated
  with check (actor_id = auth.uid());
