# Implementation roadmap

Stage 0 is documentation. Stages 1 through 8 are not started.

## Stage 1 — foundation

Authorized only after a fresh user approval, and only when Docker Desktop is running. The Supabase CLI is not installed on this machine and may be installed in that stage.

Create:

- `frontend/` with Vite, React, TypeScript, and Tailwind. Show SwachhaSetu, ಸ್ವಚ್ಛ ಸೇತು, the tagline, and a visible academic-prototype and simulation notice.
- `backend/` FastAPI app with a health route and JWT validation that rejects a missing or foreign token.
- `supabase/config.toml` and the first SQL migration: PostGIS, the Stage 1 tables in `DATA_MODEL.md`, deny-by-default RLS, and the role policies required by the Stage 1 tests.
- Seeded test users for citizen, supervisor, worker, driver, and administrator.
- `.env.example` with placeholders only.
- A project virtual environment. Do not rely on the system site-packages that already contain FastAPI.

Do not import the microplan, train a model, or call a solver in Stage 1.

### Stage 1 acceptance

- The app boots locally with the name, Kannada name, tagline, and both notices.
- Each of the five test users can sign in.
- A citizen cannot change their role or read another user's complaint row.
- A supervisor cannot read a ward they are not assigned.
- FastAPI rejects a missing or foreign JWT.
- The migration applies on local Supabase and enables PostGIS.
- The frontend bundle contains no service-role key.
- The README records the Python, Node, Docker, and Supabase CLI versions that were actually used.

## Stage 2 — historical operations

Parse the Ejipura PDF if a direct download succeeds. If it still returns 403, import the audited text extract and keep `text_extract_unreconciled`. Create synthetic workers and vehicles, transfer and facility rows labelled as simulated or sourced, and routine collection and sweeping tasks. No official polygon.

## Stage 3 — planner

Road matrix for a documented extent. Sanitation assignment, auto-tipper routes, compactor hauls, validator outcomes, and baselines A through D on the hand-checked instances and one pilot day.

## Stage 4 — complaints

Citizen photograph upload, private storage, supervisor verification, team-requirement confirmation, and creation of a cleanup task.

## Stage 5 — essential detector

Download TACO only after the per-image license filter is implemented. Train and evaluate the litter detector selected in `AI_STRATEGY.md`. CPU inference must run. Do not download AerialWaste in this stage.

## Stage 6 — disruption

Insert a verified cleanup. Recover from worker absence and vehicle breakdown. Freeze completed work. Re-plan the secondary haul.

## Stage 7 — evidence and duplicates

Completion photographs, supervisor acceptance, citizen status, and the supporting duplicate-candidate review.

## Stage 8 — evaluation

Shared-scenario comparison, duplicate ablation, Playwright coverage of the 17 steps, Docker Compose, and GitHub Actions. Hosted Supabase requires another approval. Billing stays off.

A stage starts when the previous stage's acceptance checks pass. UI decoration does not pull a later stage forward.
