# Security and privacy

Security starts in Stage 1. Stage 4 complaint rows and photographs follow the rules below. They are implemented in local migrations and FastAPI.

## Access

- Supabase Auth issues the session. FastAPI validates the JWT and checks the role and ward again. RLS is not the only control.
- Policies deny by default.
- A citizen reads and updates only their own complaints and permitted status fields. Citizens cannot set supervisor fields or raise their role.
- A worker and a driver cannot list complaints. Cross-ward supervisors cannot read Ejipura complaints.
- A supervisor reads complaints in an assigned ward, or research-extent reports with no ward yet if they can access the Ejipura pilot ward.
- An administrator is seeded. Profile updates cannot insert a privileged role.
- Service-role credentials and database passwords are server environment variables. `.env.example` contains placeholders. Secrets are gitignored. The production frontend bundle does not contain the service-role key.
- `SUPABASE_SERVICE_ROLE_KEY` is used only to upload, download, or delete objects in `complaint-photographs` after FastAPI has validated the JWT, role, and complaint-row authorization. It is not used to write complaint, history, or audit rows.

## Photographs

Citizen images are untrusted. FastAPI limits size to 5 MB, decodes JPEG/PNG/WebP with Pillow, rejects other formats, applies EXIF orientation, bounds 32–4096 px with a decompression-bomb cap, re-encodes JPEG, and drops EXIF. Confirmed coordinates are stored on `complaints`, not in the file. Bucket `complaint-photographs` is private. Authenticated clients cannot insert, update, or delete objects in that bucket. The API uploads and downloads with the service-role key. Photograph bytes are returned only after a complaint-row authorization check. Failed complaint inserts delete the uploaded object. Direct anonymous public URLs are refused. Detector jobs read the same private object; they do not fetch citizen-supplied URLs. Authenticated clients cannot select or insert `image_predictions` over PostgREST. FastAPI returns advisory boxes to the reporting citizen and uncertain boxes only to authorized supervisors.

## Complaint lifecycle

Illegal status jumps are rejected by a BEFORE trigger and by the API. Status history and `audit_logs` rows for complaints are written by a SECURITY DEFINER trigger. Authenticated clients cannot insert, update, or impersonate those records. Cleanup-task creation locks the complaint row, is unique on `source_complaint_id`, and is idempotent. Citizens cannot verify their own reports.

## Abuse and consistency

Complaint creation uses an idempotency key per reporter and a 24-hour cap (`COMPLAINT_DAILY_LIMIT`, default 20). Exceeding the cap returns HTTP 429. Uploads stop at 5 MB plus a small multipart allowance and return HTTP 413. Approvals remain conditional on the plan fingerprint. Adding a verified cleanup task changes scenario inputs, so an existing approved plan becomes stale. That is required. Stage 6 records disruptions through `record_operational_disruption` and recovers into a new proposed plan. Citizens cannot write disruption rows. Workers and drivers cannot approve recoveries or read draft proposals. Authenticated clients cannot INSERT `disruption_events` over PostgREST. `record_operational_disruption` is `SECURITY DEFINER` with `search_path=public`, a supervisor/admin check before plan lookup, and ward `can_manage_operations`. `anon` cannot EXECUTE that RPC. Stage 7 duplicate confirm/reject and cleanup-evidence accept use the same pattern. Hosted Profile A (Stage 8.1) must keep `COMPLAINT_DAILY_LIMIT=20` and `DETECTION_ENABLED=false`; the Playwright cap of 1000 is confined to `scripts/run-api-e2e.sh` and pytest `conftest.py`.

## People and places

Demonstration workers have synthetic names. Test photographs are synthetic color blocks. The prototype does not submit complaints to 1533, WhatsApp, Fix My Street, or any government endpoint. It does not send SMS. It does not call a live municipal GPS or attendance system.

## Tests that must fail closed

A citizen reading another citizen's complaint, a citizen writing their own role, a worker listing complaints, a supervisor opening another ward, an anonymous storage read, a forged audit or status-history insert, a self-verification PATCH, an invalid complaint transition, a second cleanup task for the same complaint, and a report after the daily cap.
