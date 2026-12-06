-- Break RLS cycles between waste_incidents and incident_complaint_links.
-- Staff updates of incidents are ward-scoped. Citizens read only incidents they reported.

drop policy if exists waste_incidents_citizen_read on public.waste_incidents;
drop policy if exists incident_links_staff_read on public.incident_complaint_links;
drop policy if exists incident_links_citizen_read on public.incident_complaint_links;

create policy waste_incidents_citizen_read on public.waste_incidents
  for select to authenticated
  using (
    exists (
      select 1 from public.complaints as complaint
      where complaint.id = waste_incidents.primary_complaint_id
        and complaint.reporter_id = auth.uid()
    )
  );

create policy waste_incidents_staff_update on public.waste_incidents
  for update to authenticated
  using (public.has_role('administrator') or public.can_manage_operations(ward_id))
  with check (public.has_role('administrator') or public.can_manage_operations(ward_id));

create policy incident_links_staff_read on public.incident_complaint_links
  for select to authenticated
  using (
    public.has_role('administrator')
    or exists (
      select 1 from public.complaints as complaint
      where complaint.id = incident_complaint_links.complaint_id
        and public.can_manage_operations(coalesce(complaint.assigned_ward_id, complaint.context_ward_id))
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
