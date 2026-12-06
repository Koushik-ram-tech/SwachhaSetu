-- Local development identities only. Never copy these accounts to a hosted project.
-- The password is LocalDev-148. Registration always grants citizen; this script
-- then replaces that role for the privileged fixtures.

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
  ),
  (
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2',
    null,
    'Stage 1 cross-ward fixture',
    'stage1-test-fixture',
    'none',
    null,
    'synthetic ward used only to test supervisor isolation',
    'synthetic_simulation'
  );

create or replace function pg_temp.insert_local_user(
  user_id uuid,
  user_email text,
  user_name text
)
returns void
language plpgsql
as $$
begin
  insert into auth.users (
    instance_id,
    id,
    aud,
    role,
    email,
    encrypted_password,
    email_confirmed_at,
    raw_app_meta_data,
    raw_user_meta_data,
    created_at,
    updated_at,
    confirmation_token,
    email_change,
    email_change_token_new,
    recovery_token
  ) values (
    '00000000-0000-0000-0000-000000000000',
    user_id,
    'authenticated',
    'authenticated',
    user_email,
    extensions.crypt('LocalDev-148', extensions.gen_salt('bf')),
    now(),
    '{"provider":"email","providers":["email"]}'::jsonb,
    jsonb_build_object('display_name', user_name),
    now(),
    now(),
    '',
    '',
    '',
    ''
  );

  insert into auth.identities (
    id,
    user_id,
    identity_data,
    provider,
    provider_id,
    last_sign_in_at,
    created_at,
    updated_at
  ) values (
    user_id,
    user_id,
    jsonb_build_object('sub', user_id::text, 'email', user_email),
    'email',
    user_id::text,
    now(),
    now(),
    now()
  );
end;
$$;

select pg_temp.insert_local_user(
  '11111111-1111-4111-8111-111111111111',
  'citizen@swachhasetu.local',
  'Dev Citizen'
);
select pg_temp.insert_local_user(
  '11111111-1111-4111-8111-111111111112',
  'citizen.b@swachhasetu.local',
  'Dev Citizen B'
);
select pg_temp.insert_local_user(
  '22222222-2222-4222-8222-222222222222',
  'supervisor@swachhasetu.local',
  'Dev Supervisor'
);
select pg_temp.insert_local_user(
  '22222222-2222-4222-8222-222222222223',
  'supervisor.b@swachhasetu.local',
  'Dev Supervisor B'
);
select pg_temp.insert_local_user(
  '33333333-3333-4333-8333-333333333333',
  'worker@swachhasetu.local',
  'Dev Worker'
);
select pg_temp.insert_local_user(
  '44444444-4444-4444-8444-444444444444',
  'driver@swachhasetu.local',
  'Dev Driver'
);
select pg_temp.insert_local_user(
  '55555555-5555-4555-8555-555555555555',
  'administrator@swachhasetu.local',
  'Dev Administrator'
);

delete from public.user_roles
where user_id in (
  '22222222-2222-4222-8222-222222222222',
  '22222222-2222-4222-8222-222222222223',
  '33333333-3333-4333-8333-333333333333',
  '44444444-4444-4444-8444-444444444444',
  '55555555-5555-4555-8555-555555555555'
);

insert into public.user_roles (user_id, role_id, granted_by)
select user_id, role_row.id, '55555555-5555-4555-8555-555555555555'
from (
  values
    ('22222222-2222-4222-8222-222222222222'::uuid, 'supervisor'),
    ('22222222-2222-4222-8222-222222222223'::uuid, 'supervisor'),
    ('33333333-3333-4333-8333-333333333333'::uuid, 'worker'),
    ('44444444-4444-4444-8444-444444444444'::uuid, 'driver'),
    ('55555555-5555-4555-8555-555555555555'::uuid, 'administrator')
) as wanted(user_id, role_name)
join public.roles as role_row on role_row.name = wanted.role_name;

insert into public.user_ward_assignments (id, user_id, ward_id, assigned_by)
values
  (
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1',
    '11111111-1111-4111-8111-111111111111',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
    '55555555-5555-4555-8555-555555555555'
  ),
  (
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2',
    '22222222-2222-4222-8222-222222222222',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
    '55555555-5555-4555-8555-555555555555'
  ),
  (
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb3',
    '22222222-2222-4222-8222-222222222223',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2',
    '55555555-5555-4555-8555-555555555555'
  ),
  (
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb4',
    '33333333-3333-4333-8333-333333333333',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
    '55555555-5555-4555-8555-555555555555'
  ),
  (
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb5',
    '44444444-4444-4444-8444-444444444444',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
    '55555555-5555-4555-8555-555555555555'
  );

-- Local demo supervisor reviews reports that match no single ward (D44). Ward
-- assignments are added by backend/app/ops/import_boundaries.py after the import.
update public.profiles set reviews_unassigned = true
where id = '22222222-2222-4222-8222-222222222222'::uuid;
