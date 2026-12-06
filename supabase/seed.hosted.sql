-- Hosted synthetic seed. Do NOT copy the local development seed file.
-- Create Auth users in the hosted dashboard first, disable public sign-ups,
-- then replace the UUIDs below with those hosted user ids and run this file
-- in the SQL editor. Wards stay historical/synthetic labels, not a live roster.

insert into public.wards (
  id,
  historical_ward_number,
  name,
  boundary_version,
  geometry_type,
  geom,
  fixture_label,
  provenance
) values
  (
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
    148,
    'Ejipura',
    'bbmp-198-2017',
    'none',
    null,
    null,
    'official_historical'
  )
on conflict (id) do nothing;

-- After dashboard users exist:
-- insert into public.user_roles (user_id, role_id, granted_by)
-- select '<supervisor-uuid>', id, '<admin-uuid>' from public.roles where name = 'supervisor';
-- insert into public.user_ward_assignments (user_id, ward_id, assigned_by)
-- values ('<supervisor-uuid>', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1', '<admin-uuid>');
-- Repeat for one citizen, one worker, one driver, one administrator.
-- Generate simulated scenarios through the app (hand-checked-1 / ops-sync-demo-2).
-- Do not dump local recovery rows.
