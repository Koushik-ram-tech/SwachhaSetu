# Stage 8.1 — Deployment security checklist

Nothing below is enabled on AWS today. Local prototype already implements JWT validation, RLS, private photographs, and complaint caps.

## Transport and edge

- [ ] HTTPS only in public Profile A (Caddy or equivalent). Current `frontend/nginx.conf` is HTTP/80.
- [ ] CORS allowlist = the public origin only (`CORS_ORIGINS`). No `*`.
- [ ] Security group: 22 from operator IP; 80/443 public; API port 8000 not on 0.0.0.0.
- [ ] No public Studio, database port, or PostgREST except through Supabase’s HTTPS API.

## Auth and data

- [ ] FastAPI validates JWT **issuer** (`{SUPABASE_URL}/auth/v1`) and **audience** `authenticated` (`backend/app/auth.py`).
- [ ] Hosted project uses a new JWT secret. Development `LocalDev-148` and local anon/service keys are forbidden in that project.
- [ ] RLS remains **FORCE** on complaints, images, incidents, evidence, audit, disruptions.
- [ ] `anon` EXECUTE remains revoked on privileged RPCs (`confirm_complaint_duplicate`, `reject_complaint_duplicate`, `accept_cleanup_evidence`, `record_operational_disruption`).
- [ ] Photograph bucket private; FastAPI size 5 MB; EXIF stripped; no public object URLs.
- [ ] Service-role key only on the API host (Secrets Manager / SSM), never in the frontend bundle or Docker layers.
- [ ] Database URL not in git (`.env` ignored).

## Application limits

- [ ] **`COMPLAINT_DAILY_LIMIT=20`** in hosted `.env` and image env. Default in `Settings` is 20. `.env.example` and `scripts/start-api.sh` do not set 1000.
- [ ] **1000 is test-only**: `backend/tests/conftest.py` `setdefault` and `scripts/run-api-e2e.sh`. Compose and Dockerfile must not copy that value (checked in `test_stage81_consistency.py`).
- [ ] `DETECTION_ENABLED=false` for Profile A (detection-off image). Academic Configuration 3 may set `true` only with a private weight mount and no public `*.pt` URL.

## Logging and IAM

- [ ] No photograph bytes, JWTs, or passwords in logs.
- [ ] Instance role least privilege (ECR pull, logs). Terraform user separate.
- [ ] AWS Budget alert (informational; **does not stop spend by itself**).

## Dependencies

- [ ] Rebuild images from lockfiles (`package-lock.json`, `backend/requirements.txt`).
- [ ] Do not install `ml/requirements.txt` into the public API image (torch).
- [ ] Pillow: API uses 11.3.0; ML lock lists 13.0.0 — do not “fix” by copying ML env into production.

## Backup

- [ ] Supabase Pro daily backups if that plan is used; not a legal archive.
- [ ] EC2 snapshots optional and billed until deleted.

## Acceptance before go-live

- [ ] `GET /health` through HTTPS.
- [ ] Production bundle grep: no `service_role`, no database password, no `LocalDev-148`.
- [ ] Citizen cannot GET another citizen’s photograph (existing tests).
- [ ] Worker cannot accept cleanup evidence (Stage 8.1 tests).
