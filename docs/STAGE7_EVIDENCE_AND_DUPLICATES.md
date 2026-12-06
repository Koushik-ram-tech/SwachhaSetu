# Stage 7 — Evidence management and duplicate complaint detection

Date: 3 December 2026. Academic prototype SwachhaSetu (ಸ್ವಚ್ಛ ಸೇತು). Not a BBMP, BSWML, or Greater Bengaluru Authority system. No commit. No AWS. No hosted Supabase. No new neural network. Frozen TACO test set not opened.

## Original roadmap requirements

`IMPLEMENTATION_ROADMAP.md` Stage 7 is: completion photographs, supervisor acceptance, citizen status, and supporting duplicate-candidate review.

`ARCHITECTURE.md` places duplicate review beside demonstration steps 6–7. It is not an automatic merge. Steps 15–16 are completion evidence and citizen status.

`AI_STRATEGY.md` / D8: PostGIS distance and a time window propose candidates; perceptual hash is a pixel-level signal; embeddings are not in this stage; a supervisor merges; recurrence after cleanup is not an unresolved duplicate.

This stage extends those tables. It does not add a second evidence system.

## Architecture reused

- Existing `complaints`, `complaint_images` (SHA-256, private `complaint-photographs` bucket, EXIF stripped), `complaint_status_history`, `complaint_duplicate_candidates` stub, JWT FastAPI, RLS, `audit_logs`.
- PostGIS geography on complaint coordinates with a GiST index.
- Cleanup tasks remain `collection_tasks` with unique `source_complaint_id`. Supervisor kilograms stay on `optimization_demands`. Detection boxes still do not set kilograms.
- Scenario fingerprint and Stage 6 recovery are unchanged. Duplicate confirmation does not rewrite approved assignments.
- Stage 6.2 complaint detail still loads the verify heading before `/scenarios` and duplicate photographs.

## Candidate-generation algorithm

After a citizen submit returns, a background thread (and an optional supervisor `POST /complaints/{id}/duplicate-scan`) runs `generate_candidates`:

1. Load the new complaint’s coordinates, `submitted_at`, SHA-256, and 64-bit dHash.
2. Spatial-temporal query: `ST_DWithin(geom, src.geom, distance_m)` and `|Δt| ≤ time_window`, excluding the same id and `rejected` rows.
3. Indexed SHA-256 lookup for identical stored JPEGs at any distance.
4. Union those ids. Do not scan every photograph.
5. For each pair, record distance (metres, geography), time delta (minutes), exact SHA-256 equality, Hamming distance of dHash when both hashes exist, and the other complaint’s status.
6. Insert one row per unordered pair (`spatial_hash`). Existing `candidate` rows may be refreshed. `confirmed` / `dismissed` rows are not overwritten.

Submission is not blocked on this work.

Reason codes (not a probability): `nearby`, `within_time_window`, `exact_sha256`, `perceptual_similar`, `distant_identical_image`, `near_resolved`.

Identical photographs at distant coordinates remain reviewable as `distant_identical_image`. They are not auto-merged.

## Threshold definitions and rationale

Configurable in `Settings` (defaults):

| Setting | Default | Use |
| --- | --- | --- |
| `duplicate_distance_m` | 75 | Geography `ST_DWithin` in metres |
| `duplicate_time_hours` | 48 | Submission window |
| `duplicate_hamming_max` | 8 | Inclusive dHash Hamming for `perceptual_similar` |

These are demonstration bounds for a small research extent. They are **not** validated as optimal, scientific, or calibrated. The UI and API say so.

dHash is a lightweight gradient fingerprint of the re-encoded JPEG. It is not proof that two photographs show the same physical location.

## Evidence integrity

- Complaint id, reporter, timestamp, location, description, storage path, SHA-256, history, supervisor fields, and advisory analysis are retained. Duplicate confirmation does not delete a report.
- Photographs stay in the private bucket. FastAPI authorizes reads. Direct Storage writes remain denied.
- EXIF stripping is unchanged.
- This is not tamper-proof, blockchain-backed, or legally certified.

## Supervisor review workflow

The existing Verify complaint page shows the heading first, then a **Possible related reports** panel (`DuplicateReview`). Photographs load only when Compare is opened (lazy `ComplaintPhoto`). Confirm / reject call SECURITY DEFINER functions.

Confirm: supervisor chooses the primary complaint. The other becomes `linked` with a privacy-safe citizen note. One `waste_incidents` row plus `incident_complaint_links`. No automatic fraud label.

Reject: candidate becomes `dismissed`. Both complaints stay independent.

If both already have **different** `cleanup_task_id` values, confirm returns 409 and tells the supervisor to use Stage 6 recovery. Work is not silently merged or cancelled.

Repeated confirm of the same candidate is idempotent.

## Operational consolidation

Confirmed members share the primary’s cleanup task when that task already exists. Creating a task on the primary copies `cleanup_task_id` to linked members. A second `collection_tasks` row is not created for the member. Kilograms from duplicate reports are not summed. Box counts are not used as quantity.

Independent verified complaints that were rejected as duplicates keep their own tasks.

## Plan protection

Linking a member onto an existing task does not insert operational rows, so `scenario_input_fingerprint_internal` is unchanged (scenario K). Unapproved proposals are therefore not stale from this action.

If both reports already have tasks (scenario L), confirmation is refused. Approved assignments are not edited. Stage 6 remains the recovery path.

Automatic conversion of duplicate confirmation into a Stage 6 disruption event is **out of scope**. The 409 response is the safe conflict.

## Citizen experience

Citizens can always submit. Nearby existing reports do not block filing.

`linked`: “This report is linked to an existing cleanup requirement. Other people's photographs are not shown.”

`resolved`: only after a supervisor **accepts** cleanup evidence. That copy is not a municipal certification and does not claim cleanup occurred without that acceptance.

Citizens do not see other people’s photographs, names, candidate scores, or supervisor review controls.

## Security and authorization

- Citizens cannot confirm or list candidates (403).
- Workers and drivers cannot open supervisor duplicate review (403 / unauthorized shell).
- Supervisors remain ward-scoped (`can_manage_operations`).
- Direct PostgREST cannot insert candidates or bypass FastAPI photograph checks. `confirm_complaint_duplicate` EXECUTE is granted to `authenticated` and denied to `anon`; the function still raises `forbidden` without a supervisor/admin JWT.
- Confirmation is transactional (`FOR UPDATE` on the candidate and both complaints).
- Cross-citizen photograph GET uses complaint RLS.

## Database changes

Applied with `supabase migration up` (no fabricated `schema_migrations` insert, no database reset):

- `20261203040000_stage7_evidence.sql` — `complaints.geom` (geography, GiST), `incident_id`, statuses `linked`/`resolved`, candidate evidence columns, `waste_incidents`, `incident_complaint_links`, `cleanup_evidence`, confirm/reject/accept functions.
- `20261203041000_stage7_rls_fix.sql` — remove circular RLS between incidents and links.
- `20261203042000_stage7_reject_note.sql` — unambiguous `review_note` assignment (`$2`).

## Demonstration scenarios (functional, not an accuracy benchmark)

No precision, recall, or duplicate-classification accuracy is claimed.

| Id | Input | Candidates | Supervisor | Outcome |
| --- | --- | --- | --- | --- |
| A | Nearby, identical stored JPEG | `nearby`, `exact_sha256`, `within_time_window` | none required | Pair stored; both complaint rows kept |
| B | Nearby, dHash Hamming ≤ 8 after re-encode | `perceptual_similar` | none | Suggestion only |
| C | Nearby, different patterns | `nearby` without perceptual/exact | reject in F/G fixture | Reviewable false suggestion |
| D | Identical JPEG, ~1.1 km apart | `distant_identical_image`, `exact_sha256` | none | Conflicting evidence, not auto-merge |
| E | New report near accepted completion | `near_resolved` | none | Recurrence-style label, not auto-duplicate of closed work |
| F | Confirm nearby identical pair | confirmed | confirm | Member `linked`; identities preserved |
| G | Reject different nearby pair | dismissed | reject | Independent complaints |
| H | Confirm after one cleanup task | confirmed | confirm | One `collection_tasks` row, shared `cleanup_task_id` |
| I | Concurrent + repeated confirm | one `confirmed` row | two parallel POSTs | 200/200 or 200+409; one incident |
| J | Citizen/worker/other ward/anon RPC | — | denied | 403/404; other citizen photo denied |
| K | Confirm onto existing task | fingerprint unchanged | confirm | Demand not doubled; no silent stale |
| L | Two distinct cleanup tasks | 409 `existing_cleanup_conflict` | confirm refused | Both tasks remain; Stage 6 copy |

Pytest wall time for `test_stage7_duplicates.py` plus hashing: **14 passed in 13.09s** on this machine (includes live HTTP). Individual scans use indexed `ST_DWithin` + SHA-256 equality, not a full image table walk.

## Screenshots

Playwright writes to `docs/stage7-screenshots/`:

- `{desktop,mobile}-duplicate-compare.png`
- `{desktop,mobile}-duplicate-confirmed.png`
- `{desktop,mobile}-w{320,390,768,1024,1440,1920}.png`

## Test results

Recorded on 3 December 2026 after Stage 7:

| Suite | Result |
| --- | --- |
| Backend pytest | **112 passed**, 0 failed, 0 skipped |
| ML unittest (`test_split_guard`, `test_error_analysis`) | **14 passed**, frozen test set not read |
| Vitest | **15 passed** (14 prior + duplicate review panel) |
| TypeScript `tsc -b` | pass |
| Lint (`oxlint`) | pass (existing warnings only; no new Stage 7 warnings) |
| Production `vite build` | pass |
| Playwright `--workers=1 --retries=0` | **34 passed**, 0 failed, 0 skipped, 0 retries |

Stage 6.2 tests were not removed. Complaint daily limit in Settings remains 20; e2e uses `scripts/run-api-e2e.sh` with `COMPLAINT_DAILY_LIMIT=1000`.

## Changed files (principal)

- `supabase/migrations/20261203040000_stage7_evidence.sql`, `20261203041000_stage7_rls_fix.sql`, `20261203042000_stage7_reject_note.sql`
- `backend/app/stage7/*`, `backend/app/stage4/routes.py`, `backend/app/stage4/images.py`, `backend/app/settings.py`, `backend/app/main.py`
- `backend/tests/test_stage7_hashing.py`, `backend/tests/test_stage7_duplicates.py`
- `frontend/src/components/DuplicateReview.tsx`, `ComplaintsPage.tsx`, `CitizenComplaintsPage.tsx`, `complaints.ts`
- `frontend/src/test/duplicateReview.test.tsx`, `frontend/e2e/duplicates.spec.ts`, `frontend/e2e/duplicates-responsive.spec.ts`
- This document and status/roadmap/architecture/decision updates

## Remaining limitations

- Thresholds are unvalidated.
- dHash misses different camera angles of the same pile (expected; spatial candidates remain).
- No embedding model.
- Duplicate confirmation does not emit a Stage 6 disruption event when two approved tasks exist; supervisors must recover explicitly.
- Completion photographs are authorized uploads, not GPS-verified field capture.
- Relationship reversal is not implemented; dismissed/confirmed history is retained.
- Playwright duplicate review can list other nearby stored reports from earlier tests on the shared local database.

## Stage 7 acceptance assessment

**Accepted for this local academic prototype** against the original Stage 7 roadmap and the Stage 7 evidence/duplicate brief: original complaints preserved, explainable candidates, supervisor confirm/reject, one operational task after confirm, privacy-safe citizen linked/resolved copy, additive migrations, Stage 6 plan protection, Stage 6.2 navigation behaviour kept.

Stage 8 (evaluation packaging / AWS) requires a separate explicit approval.
