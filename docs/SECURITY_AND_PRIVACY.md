# Security and privacy

Security starts in Stage 1. The design below is the requirement. It is not yet implemented.

## Access

- Supabase Auth issues the session. FastAPI validates the JWT and checks the role and ward again. RLS is not the only control.
- Policies deny by default.
- A citizen reads and updates only their own complaints and permitted status fields.
- A worker reads their approved assignments. A driver reads their approved route.
- A supervisor reads one assigned ward.
- An administrator is seeded. Profile updates cannot insert a privileged role.
- Realtime subscriptions use the same policies.
- Service-role credentials and database passwords are server environment variables. `.env.example` will contain placeholders when Stage 1 starts. Secrets are gitignored.

## Photographs

Citizen images and cleanup evidence are untrusted. The pipeline limits size and declared type, decodes the image, removes EXIF, and stores the supervisor-confirmed location separately from any GPS that was embedded in the file. Buckets are private. URLs are signed and short-lived.

## Abuse and consistency

Complaint creation is rate-limited when the API exists. Approvals are conditional updates on the plan version so two concurrent approvals cannot both succeed. Task assignment is idempotent on the plan version and task id.

## People and places

Demonstration workers have synthetic names. The prototype does not submit complaints to 1533, WhatsApp, Fix My Street, or any government endpoint. It does not send SMS. It does not call a live municipal GPS or attendance system.

## Tests that must fail closed

A citizen reading another citizen's complaint, a citizen writing their own role, a worker editing another worker's assignment, a driver opening another route, a supervisor opening another ward, an approval of an invalid plan, an anonymous storage read, and an unauthorized realtime subscription.
