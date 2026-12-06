# SwachhaSetu — current project context

Audit date: 6 December 2026. Read-only inspection of the working tree at `/Users/koushikram/Documents/SwachhaSetu`. Application code, databases, configuration, and deployments were not changed. Nothing was committed or pushed.

This file describes the code that is actually on disk. `README.md` and the opening of `docs/PROJECT_STATUS.md` still describe the Stage 4 product and are behind decisions D39–D41 in `docs/DECISION_LOG.md`.

## How this tree relates to Git

| Fact | Value |
| --- | --- |
| Branch | `master` |
| HEAD | `a8895a2` (2 December 2026) — “Complete Stage 4 citizen complaints and security hardening” |
| Earlier commits | `a3780e6` Stage 0, `24f423b` Stage 1, `2c62190` Stage 2, `697cba8` Stage 3, `fb96676` Stages 3.1–3.3 |
| Remote | none |
| Working tree | 122 tracked paths changed versus HEAD (about 1,783 insertions and 9,488 deletions) plus a large untracked set: Stages 5–8, the D39 workflow, deploy files, and `ml/` |

Stages 5 through 8 and the current website exist only as uncommitted files. Git history stops at the Stage 4 complaint system.

---

## 1. Architecture and technology stack

SwachhaSetu (ಸ್ವಚ್ಛ ಸೇತು) is an academic prototype. The tagline is “Connecting citizens. Creating cleaner cities.” It is not a BBMP, BSWML, or Greater Bengaluru Authority system.

The running product is a five-role website. A citizen files a photo report. A supervisor accepts it and assigns people. A worker cleans and uploads an after photo. A driver collects when a vehicle was assigned. The supervisor approves. The citizen sees the spot as cleaned. Records are `complaints`, `cleanup_jobs`, `fleet_vehicles`, and `vehicle_issues`.

```text
Browser (React)
  ├─ Supabase Auth (email/password, JWT)
  └─ FastAPI on :8000
        ├─ stage4 complaint routes     still mounted
        ├─ stage5 analysis routes      still mounted; detector off by default
        ├─ workflow routes             the live product (D39)
        └─ community routes            feedback, map, suggestion (D40)
              │
              ▼
        Local or hosted Supabase
          PostgreSQL + PostGIS, Auth, private Storage, RLS
```

`backend/app/main.py` mounts only those four groups, plus `GET /health`, `GET /me`, and `GET /authorization/supervisor-probe`. Stage 2 scenario routes, Stage 3 `/optimization/*`, Stage 6 recovery routes, and Stage 7 duplicate-confirm routes are still in the repository and are not included by `main.py`.

### Frontend

| Piece | Where | Version in manifests |
| --- | --- | --- |
| React, React DOM | `frontend/src` | 19.3.1 |
| TypeScript | `frontend` | 7.0.2 |
| Vite | `frontend` | 8.4.0 |
| Tailwind CSS | `frontend/src/index.css` | 4.3.5 |
| React Router | `frontend/src/App.tsx` | 7.18.7 |
| Leaflet | `frontend/src/ui/MapView.tsx` | 1.9.4 |
| Supabase JS | `frontend/src/auth`, `frontend/src/lib` | 2.120.0 |
| Vitest | `frontend/src/test` | 5.1.2 |
| Playwright | `frontend/e2e`, `frontend/playwright.config.ts` | 1.65.1 |
| oxlint | `frontend/package.json` | 1.94.0 |

Routes are lazy-loaded. The shell is `frontend/src/ui/Shell.tsx`. Theme is light, dark, or system, stored in `localStorage` key `swachhasetu.theme` (`frontend/src/theme/theme.ts`). Palette is petroleum, ivory, sand, and bronze.

### Backend

| Piece | Where | Pinned version |
| --- | --- | --- |
| Python | `backend/Dockerfile` (`python:3.11-slim`); local notes say 3.11.9 | 3.11 |
| FastAPI | `backend/requirements.txt` | 0.165.0 |
| Uvicorn | same | 0.55.0 |
| Pydantic / settings | same | 2.14.4 / 2.16.3 |
| PyJWT | `backend/app/auth.py` | 2.15.1 |
| psycopg 3 | `backend/app/db.py` | 3.3.9 |
| Pillow | complaint and after-photo processing | 11.3.0 |
| OR-Tools | `backend/app/stage3` | 9.15.6755, installed, not called by the running API |
| NetworkX | `backend/app/stage3/graph.py` | 3.6.1 |
| httpx | admin user creation | 0.29.0 |

Torch is not in `backend/requirements.txt`. It lives in `ml/.venv` (documented torch 2.15.0, torchvision 0.29.2) and in `backend/Dockerfile.inference` plus `backend/requirements-vision.txt`.

### Data

Supabase PostgreSQL with PostGIS. Documented local versions: PostgreSQL 17.12, PostGIS 3.3, Supabase CLI 3.4.0. Ports: API 54321, Postgres 54322, Studio 54323. Schema history is the SQL files in `supabase/migrations/`. There is no Alembic.

Photographs go to the private Storage bucket `complaint-photographs`. The API uploads and downloads them with the service-role key after a JWT and row check (`backend/app/stage4/storage.py`). The browser never receives that key.

---

## 2. What changed after the Stage 4 commit

HEAD is the Stage 4 application: citizen photo complaints inside the Ejipura research box, supervisor verification, a cleanup *task* that did not dispatch, ward-scoped supervisors, and an operations UI for simulated scenarios, fleet, workforce, and the OR-Tools planner.

The working tree replaces that website. Decisions D22–D38 (2–4 December) added vision research, a local advisory detector, disruption recovery, duplicate candidates, and deployment writings on top of the Stage 4 app. Decisions D39–D41 (5–6 December) then retired that operations UI.

### Product change (D39, 5 December)

`docs/DECISION_LOG.md` D39:

- The operations screens were deleted: planner, fleet, workforce, facilities, blocks, datasets, provenance, simulated scenario home. See the `D` entries under `frontend/src/pages/operations/` and `frontend/src/pages/HomeLanding.tsx` in `git status`.
- New UI: `frontend/src/pages/{public,citizen,supervisor,worker,driver,admin}/` and `frontend/src/ui/`.
- New API: `backend/app/workflow/routes.py` (about 1,245 lines) and `backend/app/workflow/community.py`.
- New tables: `fleet_vehicles`, `cleanup_jobs`, `vehicle_issues`, later `report_feedback`.
- Reports are accepted anywhere in an approximate Bengaluru box, not only the Ejipura rectangle (`backend/app/area.py`).
- Supervisors see every report. Ward assignment no longer hides a complaint from another supervisor.
- The OR-Tools planner, Stage 6 recovery API, and Stage 7 confirm/reject API are not mounted. Their modules, migrations, and tests remain for the research record. `backend/tests/conftest.py` skips the route tests that call those endpoints.

### Follow-on product change (D40–D41, 5–6 December)

- Optional waste type and size on the report form.
- Citizen “Is it clean now?” with a limited reopen.
- A heuristic crew suggestion on the accept dialog.
- Public pages `/map`, `/guide`, `/about`, `/how-it-works`.
- Homepage counts from `GET /public/pulse`.
- Nine Wikimedia Commons WebP illustrations in `frontend/public/photos/`, credited in `frontend/src/content/photos.ts`.
- Local-only demo sign-in buttons, gated by `import.meta.env.DEV` (`frontend/src/pages/public/SignIn.tsx`).

### Research that landed in the same working tree, then left the screen

| Stage | What was added | What the running site does with it |
| --- | --- | --- |
| 5.1–5.6 | TACO-1 Faster R-CNN research under `ml/` | Training artifacts stay off the website. Checkpoints are gitignored (`*.pt`). |
| 5.7–5.8 | `backend/app/stage5/`, prediction tables, overlay UI | API and worker code remain. The overlay UI was deleted with the old supervisor page. Default `DETECTION_ENABLED=false`. |
| 6 / 6.1 | `backend/app/stage6/recover.py`, disruption tables | Not mounted. Field disruption is now a status change on `cleanup_jobs`. |
| 7 | dHash candidates, evidence RPCs | Scan still runs after a report is saved. Confirm/reject and evidence routes are not mounted. The supervisor merges from a simpler nearby list. |
| 8 / 8.3 | Compose, Caddy, Render and Vercel blueprints, AWS write-up | Documents and compose files exist. The public host checked on 6 December is an older build. See section 8. |

---

## 3. Website workflow of the five roles

Public pages need no account.

| Path | Screen | Source |
| --- | --- | --- |
| `/` | Landing, live city counts, SetuPulse illustration | `frontend/src/pages/public/Landing.tsx` |
| `/how-it-works` | Six-step loop and role picker | `frontend/src/content/roles.ts`, `HowItWorks.tsx` |
| `/map` | Coarse activity map | `CityMap.tsx` |
| `/guide` | Waste streams and the recorded BSWML helpline | `Guide.tsx` |
| `/about` | Non-affiliation and photo credits | `About.tsx` |
| `/sign-in`, `/register` | Auth | `SignIn.tsx`, `Register.tsx` |

Signed-in users are sent to `/app/{role}` by `homePath` in `frontend/src/auth/types.ts`. `RequireRole` in `frontend/src/App.tsx` sends anyone without that role to their own home.

### Citizen

Navigation: Home, Report waste, My reports. Account menu: profile, “Help: how my role works”, sign out.

1. **Report waste** (`/app/citizen/report`, `ReportWaste.tsx`, `LocationField.tsx`).
   - Photo required, client cap 5 MB. Server streams a 5 MB cap, re-encodes JPEG with Pillow, strips EXIF (`backend/app/stage4/images.py`).
   - Location from the device or a tap on the Leaflet map. Street search calls OpenStreetMap Nominatim, bounded to Bengaluru.
   - Optional type (`wet`, `dry`, `construction_demolition`, `sanitary`, `special_care`, `uncertain`) and size (`small`, `medium`, `large`). Stored in `complaints.waste_stream` and `complaints.quantity_category`.
   - While the pin is set, `GET /public/nearby` returns how many open reports are within 100 m in the last 30 days. Counts only.
   - `POST /complaints` with an idempotency key. A repeat of the same key returns the existing row.
   - Reference shape `SS-{YYYYMMDD}-{daily count}-{id prefix}` (`backend/app/stage4/routes.py`).
   - Outside the box 12.80–13.20 N, 77.40–77.85 E the API returns 422: “That location is outside Bengaluru.”
   - Default cap is 20 reports per citizen per 24 hours (`COMPLAINT_DAILY_LIMIT`). The e2e script raises it to 1000. Exceeding it returns 429.
2. **Track** (`/app/citizen`, `/app/citizen/reports`, `/app/citizen/reports/:id`).
   - The citizen sees only their own rows (API filter plus RLS `reporter_id = auth.uid()`).
   - Status titles: Received, In review, More details needed, Accepted, Closed, Cleanup assigned, Already reported, Cleaned (`STATUS_TITLES` in `stage4/routes.py`).
   - If the supervisor asks for details, the citizen replies with `POST /complaints/{id}/clarify`.
   - After approval, the detail page shows before and after photos. After photo: `GET /complaints/{id}/after-photo`, only when status is `resolved`.
3. **“Is it clean now?”** (`ReportDetail.tsx`, `community.py`).
   - `POST /complaints/{id}/feedback` with `clean` or `still_dirty`.
   - “Still dirty” sets the same `cleanup_jobs` row back to `needs_reassignment`, clears completion and collection timestamps, and returns linked complaints to `cleanup_task_created`.
   - At most two reopens, and only within 14 days of `completed_at`. After that the API tells the citizen to file a new report.

Registration always creates a citizen. `handle_new_user()` in `supabase/migrations/20261201120000_stage1_identity.sql` inserts the `citizen` role and ignores a requested staff role in user metadata.

### Supervisor

Navigation: Today, Reports, Cleanups, Team.

1. **Today** (`/app/supervisor`, `Today.tsx`) reads `GET /overview`: new reports, jobs to approve, jobs that need a new assignee, vehicle problems, workers on duty, vehicles available.
2. **Reports** (`Reports.tsx`, `ReportDetail.tsx`).
   - List and search every complaint in the city.
   - Open a report: photo, map, “Open in Google Maps”, waste chips.
   - **Same spot:** `GET /complaints/{id}/similar` returns up to five other reports within 150 m whose submission time is within 7 days, excluding `rejected` and `linked`. `POST /complaints/{id}/merge` sets this report to `linked`, points `duplicate_of` at the chosen report, and copies that report’s `cleanup_task_id` when one exists. If the main report is already `resolved`, the merged report becomes `resolved` too.
   - A list badge “Possible repeat” appears when a Stage 7 `complaint_duplicate_candidates` row with status `candidate` exists. The confirm/reject panel for those rows is not in this UI.
   - **Accept and assign** opens a dialog. `GET /complaints/{id}/suggestion` pre-fills a worker and, when the heuristic wants a vehicle, a driver and vehicle. The supervisor can change every field, then `POST /complaints/{id}/accept`.
   - **Ask for details:** `POST /complaints/{id}/request-clarification`.
   - **Close:** `POST /complaints/{id}/reject` with a reason the citizen can see.
3. **Cleanups** (`Jobs.tsx`, `JobDetail.tsx`).
   - `PATCH /jobs/{id}` reassigns worker, driver, and vehicle. A job in `needs_reassignment` returns to `assigned`. Driver and vehicle must be set together or both cleared.
   - `POST /jobs/{id}/approve` is allowed only from `awaiting_review`. The job becomes `completed`. Every complaint with that `cleanup_task_id` in `cleanup_task_created` or `linked` becomes `resolved` with the note “The spot has been cleaned.”
   - `POST /jobs/{id}/send-back` returns the job to `in_progress` with a note for the worker.
   - Approval does not wait for the driver to mark the stop collected. Worker finish and driver pickup are independent.
4. **Team** (`Team.tsx`).
   - `PATCH /staff/{id}/duty`. Turning duty off moves that worker’s `assigned` and `in_progress` jobs to `needs_reassignment` with the note “The assigned worker is off duty.”
   - A supervisor may mark a vehicle `available`, `under_repair`, or `retired`. `under_repair` and `retired` send pending pickups on that vehicle back to `needs_reassignment`. Marking it `available` resolves open `vehicle_issues`.
   - Editing registration, type, or the usual driver is administrator-only (`update_vehicle` in `workflow/routes.py`).

Acceptable report statuses for accept are `submitted`, `under_review`, `needs_clarification`, and `verified`. Accept first writes `verified`, then inserts one `cleanup_jobs` row and sets the complaint to `cleanup_task_created`. A second accept returns 409. Merged reports that pointed at this complaint and had no job of their own receive the new job id.

### Worker

Navigation: My jobs (`/app/worker`, `/app/worker/jobs/:id`).

`GET /jobs` for a non-manager returns only rows where `worker_id` or `driver_id` is the caller. RLS matches that.

1. Open the job. Before photo from `GET /jobs/{id}/before-photo`. “Get directions” is a keyless Google Maps directions URL (`frontend/src/lib/maps.ts`).
2. `POST /jobs/{id}/start` moves `assigned` to `in_progress`.
3. `POST /jobs/{id}/complete` with an after photo (same image pipeline as citizen photos) and an optional note. Status becomes `awaiting_review`. Storage path `jobs/{job_id}/{uuid}.jpg`.
4. `POST /jobs/{id}/cannot-complete` with a note of at least 3 characters. Status becomes `needs_reassignment`. The worker cannot approve their own job.

A database trigger, `cleanup_jobs_guard`, limits a worker to those status pairs. A worker cannot change assignee, vehicle, instructions, or review note through PostgREST.

### Driver

Navigation: My route, My vehicle.

1. **My route** (`MyRoute.tsx`). The page asks for the browser location, then `GET /driver/route?lat=&lng=`.
   - Stops are this driver’s jobs with `scheduled_for` on or before today (Asia/Kolkata) and status other than `completed` or `cancelled`, and `pickup_status = pending`.
   - Order is nearest-neighbour from the GPS point, then a 2-opt pass, both on haversine distance (`order_stops` in `workflow/routes.py`). There is no road graph and no live traffic in this path.
   - The map draws a dashed straight polyline between those points (`MapView.tsx`). It is not a road-following line.
   - “Start route in Google Maps” builds `https://www.google.com/maps/dir/?api=1&...`. The helper keeps at most 10 coordinates (destination plus up to 9 waypoints). Extra stops stay on the in-app list and are omitted from that one URL.
   - `POST /jobs/{id}/collected` sets `pickup_status` to `collected`. Only the assigned driver can do this.
2. **My vehicle** (`MyVehicle.tsx`). One non-retired vehicle whose `driver_id` is this user.
   - `POST /driver/vehicle/issue` inserts `vehicle_issues`, sets the vehicle to `under_repair`, and returns pending pickups on that vehicle to `needs_reassignment`.

A driver cannot change assignees or mark the cleanup finished.

### Administrator

Navigation: Overview, People, Vehicles. Created when the database is seeded. The site does not offer a public administrator registration.

1. **Overview** counts people, vehicles, and the same operational totals as the supervisor today page (`Overview.tsx` calls `/people`, `/vehicles`, and `/overview`).
2. **People** (`People.tsx`). `POST /people` calls Supabase Auth `POST /auth/v1/admin/users` with the service-role key, email already confirmed, then sets display name, phone, and exactly one role (`worker`, `driver`, `supervisor`, or `administrator`). `PATCH /people/{id}` can rename, change role, set phone, or deactivate. Deactivation moves that person’s open jobs to `needs_reassignment` and clears them as a vehicle’s usual driver. An administrator cannot remove their own administrator role.
3. **Vehicles** (`Vehicles.tsx`). `POST /vehicles` with registration, type (`auto_tipper`, `compactor`, `tractor`, `pushcart`, `other`), and an optional usual driver. Registration is stored uppercased. One non-retired vehicle per driver (unique partial index).

The API treats an administrator as a manager (`AuthenticatedUser.is_manager`), so the same account can call accept, approve, and duty endpoints even though those screens are not in the administrator navigation.

### Status machines

Complaint (`complaints.status`):

```text
submitted → under_review → needs_clarification → (citizen reply stays needs_clarification)
         ↘ verified → cleanup_task_created → resolved
         ↘ rejected
         ↘ linked (merge) → resolved if the main report is already cleaned
resolved → cleanup_task_created   only via citizen "still dirty" reopen
```

Job (`cleanup_jobs.status`):

```text
assigned → in_progress → awaiting_review → completed
   │            │              │
   └────────────┴──────────────┴→ needs_reassignment → assigned   (supervisor reassigns)
cancelled exists in the check constraint; the current API does not expose a cancel button.
```

Pickup (`cleanup_jobs.pickup_status`): `not_needed`, `pending`, `collected`.

### Seeded local accounts

From `README.md` and `SignIn.tsx`. Password `LocalDev-148`. Local database only.

| Email | Role |
| --- | --- |
| citizen@swachhasetu.local | citizen |
| citizen.b@swachhasetu.local | citizen, no ward |
| supervisor@swachhasetu.local | supervisor, Ejipura |
| supervisor.b@swachhasetu.local | supervisor, other fixture ward; can still read every report (D39) |
| worker@swachhasetu.local | worker |
| driver@swachhasetu.local | driver |
| administrator@swachhasetu.local | administrator |

Local run, from `README.md`: `supabase start`, `python3 scripts/write-local-env.py`, `scripts/start-api.sh`, `scripts/start-web.sh`. Site at `http://127.0.0.1:5173`, API at `http://127.0.0.1:8000/health`.

---

## 4. New, modified, and removed features

### New in the running product

- Direct cleanup jobs with a real worker, optional driver, and optional vehicle.
- After photo, supervisor approve / send back, citizen before/after view.
- Driver route, collected button, vehicle problem report.
- Duty toggle and “needs a new assignee” for breakdown, off-duty, deactivation, worker refusal, and citizen reopen.
- Administrator-created staff and vehicles.
- Bengaluru bounding box, Nominatim search, keyless Google Maps links.
- Waste type, size, nearby count, public pulse, public grid map, waste guide, how-it-works, crew suggestion, citizen feedback.
- Local demo sign-in buttons (development bundle only).

### Modified

- Complaint create accepts optional `waste_stream` and `quantity_category` and rejects coordinates outside Bengaluru. `in_research_extent` is written as `true` for every accepted report (`stage4/routes.py` insert), so that column no longer means “inside the Ejipura research rectangle.”
- Staff complaint reads are city-wide (`is_staff_manager()` in `20261205120000_simple_workflow.sql`). The old ward-scoped staff policy was replaced.
- `complaints.cleanup_task_id` now references `cleanup_jobs`. The foreign key is `NOT VALID`, so older simulated task ids are left in place and not checked.
- Citizen-visible status copy was rewritten for the assign-and-clean flow.
- Homepage and shell were rebuilt. The petroleum/ivory theme and SetuPulse diagram remain, on the new landing page.
- Playwright’s default run is only `frontend/e2e/workflow.spec.ts` (`playwright.config.ts` `testMatch`). Older specs stay on disk and are not selected.

### Removed from the running product

The code is still in the tree unless noted as deleted.

| Removed from the live app | Still on disk? |
| --- | --- |
| Simulated operations home, fleet, workforce, facilities, blocks, datasets, provenance | Pages deleted |
| Route planner UI and “Approve plan” | Page deleted. Solver remains in `backend/app/stage3/` |
| Stage 6 planner recovery (repair, then Baseline D re-solve, draft invisible to field roles) | `backend/app/stage6/` not mounted |
| Stage 7 supervisor duplicate panel, confirm/reject, cleanup-evidence upload | `backend/app/stage7/routes.py` not mounted |
| Advisory detection boxes on the verify page | Frontend calls to `/analysis` are gone. `GET/POST /complaints/{id}/analysis` is still registered |
| Ward-limited supervisor complaint access | Replaced by city-wide staff policy |
| “Cleanup task does not dispatch” | Replaced by an assigned job the worker and driver act on |
| Simulation labels and provenance on screen | D39. Research rows in older tables are unchanged |

### Research features that were built and then taken off the website

Faster R-CNN training, OR-Tools plans, OSM road routing for the planner, perceptual-hash duplicate candidates, and disruption re-solve. Section 5.

---

## 5. Faster R-CNN, inference, OR-Tools, workforce, duplicates, disruption

### Faster R-CNN

Documented in `docs/STAGE5_*.md`, `docs/DECISION_LOG.md` D22–D29, and `ml/manifests/v2/stage56_test_results.json`.

| Model | Role | Recorded val mAP50–95 | Recorded frozen-test mAP50–95 | Recall @ 0.50 (test) |
| --- | --- | --- | --- | --- |
| torchvision Faster R-CNN ResNet-50 FPN | Intended advisory detector | 0.4021 at epoch 7 (D26) | 0.3901 | 0.608 |
| torchvision Faster R-CNN MobileNetV3-Large FPN | Comparison only | 0.3247 at epoch 14 (D27) | 0.3050 | 0.455 |

Protocol lock: `backend/app/stage5/protocol.py`. Advisory threshold 0.50, uncertain band 0.25–0.50, label “litter”, checkpoint SHA-256 `89b5bc450462b90d0b26fe975c184c8f22eeeceacf14c3ae9eaae4c4f91b4f83`, version `taco1-v2-epoch-7`. MobileNet is not a runtime fallback (`MOBILENET_NOT_A_RUNTIME_FALLBACK = True`).

Training data is TACO-1 v2, 1050/225/225, seed 42. The frozen test was opened once under a hashed protocol (`b0fb5c71…`). Weights and photographs are gitignored under `data/cache/` and `*.pt`.

Ultralytics / YOLOv8 was not selected (AGPL-3.0), and this audit found no Ultralytics dependency.

D25 and D37 keep a licence split: local academic fitting was treated as allowed; public redistribution of TACO photographs and of the weight file was not. An inference-only file of about 165.7 MiB is described in D37. This audit did not open the weight files.

### ML inference in the API

`DETECTION_ENABLED` defaults to false (`backend/app/settings.py`).

When it is false, `start_worker()` returns immediately. `schedule_analysis()` still inserts an `image_predictions` row with status `unavailable` and error class `detection_disabled` (`backend/app/stage5/jobs.py`). Complaint creation does not wait on that insert; failures are swallowed.

When it is true, one background thread loads the ResNet-50 checkpoint after a SHA-256 check, runs CPU (or the configured device) inference off the request thread, and writes boxes to `image_predictions` / `detection_jobs`. Scores are not treated as probabilities. Empty completed analysis is not “no waste.” An optional email allowlist (`DETECTION_ALLOWED_EMAILS`) can mark other reporters `detection_not_authorized`. It does not grant a role.

`GET /complaints/{id}/analysis` and `POST .../analysis/retry` are mounted (`backend/app/stage5/routes.py`). The current React app does not call them and does not draw boxes. Turning detection on would fill database rows that the website does not show.

Measured latency on the 225 validation images, from `ml/manifests/v2/stage54_inference_comparison.json`: ResNet CPU median about 499 ms, MPS about 298 ms; MobileNet CPU about 165 ms, MPS about 76 ms. Process RSS for ResNet CPU inference was measured at about 1110.7 MiB (`docs/stage8_memory_measurement.json`, 4 December 2026). A Linux ARM64 container peak of about 974 MiB is recorded in `docs/stage83_linux_memory.json`.

### OR-Tools and workforce allocation

The research solver is intact and unused by HTTP.

- Workforce and crews: CP-SAT in `backend/app/stage3/workforce.py`. A person is on at most one vehicle. A cleanup that needs both a team and a vehicle is unassigned unless their windows overlap.
- Primary routes: OR-Tools routing in `backend/app/stage3/routing.py` (separate wet and dry auto-tipper tours, unload only at the transfer node).
- Secondary compactor haul: `backend/app/stage3/secondary.py`, after the primary route, not a joint optimum.
- Validator outcomes include `feasible`, `feasible_with_optional_unserved`, `infeasible_problem`, and `execution_failure` (`backend/app/stage3/validate.py`). Only the first two are approvable. That rule is in `.cursor/rules/plans-and-validation.mdc` and applies to this solver, not to the live website.
- Documented results (D18–D20), on synthetic or research scenarios, not on live complaints: hand-checked feasible tie at 17,500 m primary and 12,500 m secondary; shortage instance `infeasible_problem`; `ops-road-demo` feasible at 2,602 m primary and 1,785 m loaded secondary. Baselines that skipped a mandatory cleanup were not treated as better.

The live assignment heuristic is `suggest_assignment` in `backend/app/workflow/community.py`:

- Vehicle wanted when the stream is construction debris, or the size is `medium` or `large`. A small pile suggests no vehicle. Construction debris prefers `tractor`, then `other`, then `compactor`, and warns if the only free vehicle is an auto tipper.
- On-duty workers are scored as `open_jobs * 2000 + distance to their nearest open job` (or 1500 m if they have none). Lower score wins.
- Vehicles of the preferred type are ordered by the driver’s pending pickup count.
- The response includes a plain-language reason. The supervisor must submit the accept call. Nothing is auto-dispatched.

### Duplicate detection

Two mechanisms now exist.

1. **Still running in the background.** After `POST /complaints`, `schedule_duplicate_scan` (`backend/app/stage7/candidates.py`) starts a daemon thread. Defaults in settings: 75 m, 48 hours, dHash Hamming distance 8. Signals are PostGIS distance, time, SHA-256 equality, and 8×8 difference hash (`backend/app/stage7/hashing.py`). Embeddings and paid vision APIs were not added (D35). Candidates are rows the supervisor would confirm. Those confirm/reject routes are not mounted, so the thread can write `candidate` rows that the new UI only reflects as the “Possible repeat” badge.
2. **What the supervisor actually uses.** `GET /complaints/{id}/similar` is 150 m and 7 days, with no image hash. Merge is an explicit button. It does not delete the original report.

The 75 m / 48 h / Hamming 8 bounds are described in D35 as unvalidated demonstration settings.

### Disruption recovery

Stage 6 constrained re-solve (`backend/app/stage6/recover.py`) is not on the API. Completed work in that model was a supervisor declaration because there is no GPS or load telemetry. That code is covered by `backend/tests/test_stage6_recovery.py`, which `conftest.py` no longer collects.

The live behaviour is immediate and local:

| Event | Effect |
| --- | --- |
| Driver reports a problem | Vehicle `under_repair`; pending pickups on it → `needs_reassignment` |
| Supervisor or admin marks vehicle `under_repair` or `retired` | Same for pending pickups |
| Supervisor marks worker off duty | That worker’s `assigned` / `in_progress` jobs → `needs_reassignment` |
| Worker taps “Can’t do this cleanup” | That job → `needs_reassignment` |
| Admin deactivates the person | Their open jobs → `needs_reassignment`; usual-driver link cleared |
| Citizen says the spot is still dirty | Same job reopened, within the 14-day / two-reopen limits |

There is no automatic re-optimisation and no second vehicle inheriting a load.

---

## 6. Maps, coverage, and routing

### What the website uses

| Function | Implementation |
| --- | --- |
| Basemap | Leaflet, tiles `https://tile.openstreetmap.org/{z}/{x}/{y}.png` (`MapView.tsx`) |
| Place search | Nominatim `search`, `countrycodes=in`, viewbox of the Bengaluru box, `bounded=1` (`maps.ts`) |
| Turn-by-turn | Keyless Google Maps URLs. No Google API key and no billing client |
| In-app driver line | Straight dashed polyline through the ordered stops |
| Driver order | Haversine nearest neighbour, then 2-opt (`_distance_m`, Earth radius 6,371,000 m) |
| Public map | Counts in cells of 0.005 degrees, about 550 m (`CELL` in `community.py`). Cell centres only. `GET /public/map`, cached 60 s in process |
| Nearby hint | 100 m, 30 days, counts only, signed-in |

Service area in both `backend/app/area.py` and `frontend/src/lib/maps.ts`:

```text
south 12.80, west 77.40, north 13.20, east 77.85
centre 12.9716 N, 77.5946 E
```

That box is an approximate city extent. It is not an official ward or BBMP boundary. D4 still stands: no sourced ward polygon is stored. The Stage 3 research extent remains the Nominatim Ejipura box (south 12.9352450, west 77.6174776, north 12.9552450, east 77.6374776). The live report form does not use that smaller box.

### What the research router uses, and the website does not

`backend/app/stage3/osm_import.py` can read a local OSM XML file. D20 records a BBBike extract at `data/cache/stage3/ejipura.osm` (16,639,745 bytes, SHA-256 `514a7fa0…7b7e`, bounds slightly larger than the research extent): 4,651 drive nodes, 10,193 directed edges. Footways, paths, steps, tracks, construction, private, and prohibited motor access are dropped. Six turn restrictions were counted and not enforced. Travel time uses 30 km/h where `maxspeed` is absent. Shortest paths are NetworkX weighted paths, then OR-Tools. Unreachable pairs stay absent from the matrix.

If that file is missing, Stage 3 falls back to a 7-node hand-checked digraph or a 16-node synthetic grid. Neither is the Bengaluru road network. Those graphs are not consulted by `order_stops`.

Google’s web directions URL is the only turn-by-turn routing in the product. The server does not call the Google Directions API.

---

## 7. Database, authentication, authorization, security

### Migrations

Applied in filename order under `supabase/migrations/`:

| File | Purpose |
| --- | --- |
| `20261201120000_stage1_identity.sql` | Profiles, roles, wards, RLS, `handle_new_user` → citizen |
| `20261201183000_stage2_operations.sql` | Historical extract, simulated day, workforce, fleet, facilities |
| `20261202010000_stage3_optimization.sql` | Plans, routes, validator storage |
| `20261202023000_stage31_inputs.sql` | Scenario inputs, fingerprints |
| `20261202140000_stage4_complaints.sql` | Complaints, images, private bucket |
| `20261202150000_stage4_audit_insert.sql` | Audit trigger |
| `20261202160000_stage4_security_hardening.sql` | Hardening of history and audit inserts |
| `20261202220000_stage57_image_predictions.sql` | Predictions and detection jobs |
| `20261203010000_stage58_prediction_privacy.sql` | Hide detection JSON from PostgREST |
| `20261203020000_stage6_disruption.sql` | Disruption and recovery tables |
| `20261203030000_stage61_disruption_auth.sql` | Privileged RPC checks, revoke `anon` EXECUTE |
| `20261203040000_stage7_evidence.sql` | Duplicate candidates, evidence |
| `20261203041000_stage7_rls_fix.sql` | RLS fix |
| `20261203042000_stage7_reject_note.sql` | Reject note |
| `20261205120000_simple_workflow.sql` | `fleet_vehicles`, `cleanup_jobs`, `vehicle_issues`, duty columns, city-wide staff read, duplicate link |
| `20261205180000_citizen_feedback.sql` | `report_feedback`; complaint guard trusts a connection with no `auth.uid()` |

`docs/STAGE8_AWS_DEPLOYMENT.md` says the hosted project received migrations through `20261203042000` only. The two 5 December files are in this tree and were not recorded as applied on that host.

### Authentication

- Supabase Auth issues the access token. Local Auth is HS256 with the JWT secret. Hosted Auth in the Stage 8 notes is ES256 via JWKS.
- `backend/app/auth.py` accepts HS256, ES256, and RS256. It rejects `none`, a bad signature, expiry, and the wrong issuer or audience. `iss` must be `{SUPABASE_URL}/auth/v1`. `aud` defaults to `authenticated`.
- The React app keeps the session in the Supabase client and sends `Authorization: Bearer` to FastAPI (`frontend/src/lib/api.ts`). `GET /me` loads `profiles`, `user_roles`, and ward ids on a privileged connection (`backend/app/deps.py`).
- Inactive profiles receive 403 “This account has been deactivated.”
- Staff accounts are created only by an administrator through the Auth admin API. The service-role key is required. It is not in the frontend bundle by design.

### Authorization

Roles: `citizen`, `worker`, `driver`, `supervisor`, `administrator`.

| Capability | Who |
| --- | --- |
| File and read own reports, clarify, feedback | Citizen (must have the citizen role to create) |
| List all reports, accept, merge, approve, duty, vehicle status | Supervisor or administrator |
| Create people, edit vehicle identity, deactivate | Administrator |
| Start, finish, or refuse a job | Assigned worker |
| Mark collected, report vehicle issue | Assigned driver |
| Read a job | Assignee or a manager |

RLS is enabled and forced on the workflow tables. Policies are in `20261205120000_simple_workflow.sql`. Role checks are wrapped in sub-selects. `cleanup_jobs_guard` blocks workers and drivers from changing assignment fields. Direct inserts into `audit_logs` and `complaint_status_history` stay revoked from authenticated clients (Stage 4). `report_feedback` allows select for the reporter or a manager and revokes insert/update/delete from `authenticated` and `anon`; the API writes those rows on a server connection.

`complaints_guard` treats `auth.uid() is null` as trusted server maintenance, same as the job guard. That matches the privileged psycopg connection. A database role that can connect without setting `request.jwt.claim.sub` can update complaints without the citizen checks.

Prediction JSON is not granted to PostgREST (Stage 5.8). The API reads it with a privileged connection. The current UI does not display it.

Photographs: bucket is private. The API checks the complaint or job row, then downloads with the service role. Cross-citizen reads of another person’s complaint return 403 or 404 (`test_stage4_complaints.py`).

Other controls still in the complaint path: idempotency key, 5 MB streamed cap, Pillow decode, EXIF strip, daily cap, CORS limited to configured origins and to GET/POST/PATCH/DELETE/OPTIONS.

Secrets expected only in gitignored `.env` files. Examples: `backend/.env.example`, `backend/.env.hosted.example`. `scripts/write-local-env.py` writes the local file. Hosted demo passwords were documented as living outside the repo (`~/.config/swachhasetu/`). This audit did not open those files.

---

## 8. Local and AWS deployment status

### Local

The intended development stack is Docker Desktop, `supabase start`, FastAPI on 127.0.0.1:8000, Vite on 127.0.0.1:5173. `backend/Dockerfile` installs `requirements.txt` only and states that it does not copy checkpoints. Default image is detection-disabled.

This audit did not start Supabase, the API, or Vite, and did not apply migrations.

### AWS and hosted Supabase, as documented and as checked

`docs/STAGE8_AWS_DEPLOYMENT.md` (4 December 2026) records an operator-created deployment:

| Item | Recorded value |
| --- | --- |
| URL | `https://3-26-237-95.sslip.io/` |
| Instance | t4g.small, ARM64, Ubuntu 24.04, `ap-southeast-2`, public IPv4 3.26.237.95 |
| RAM | 1.8 GiB plus 2 GiB swap; API memory limit 1100m; one Uvicorn worker |
| Database | Hosted Supabase Free, project ref `kulvalxkgzctdbvaptkl`, Sydney, session pooler |
| Images | Built on the Mac from the then Stage 5–8 tree, loaded on the instance, not rebuilt there |
| Detection | `DETECTION_ENABLED=true` inside the private compose, email allowlist of hosted demo accounts. The note says the checkpoint was mounted and inference was not executed in that session |
| HTTPS | Let’s Encrypt for `3-26-237-95.sslip.io`, notAfter 4 March 2027. Caddy in front, port 8000 not public |
| Migrations on that host | Through `20261203042000` |
| Cost note | About USD 13–15 per month list, intended to sit inside Free-plan credits. The document says to confirm the billing console |

On 6 December 2026 at 07:51 UTC this audit sent two read-only GETs to that host:

- `GET /` returned HTTP 200, 1483 bytes, `last-modified: Thu, 03 Dec 2026 20:59:55 GMT`, `server: nginx/1.27.5`, `via: 1.1 Caddy`. The HTML title is `SwachhaSetu` and it loads `/config.js` plus a hashed `/assets/index-*.js`. The working tree’s `frontend/index.html` title is `SwachhaSetu · Report waste in Bengaluru` and loads `/src/main.tsx`. The public homepage is an older build.
- `GET /health` returned HTTP 200 `{"status":"ok","service":"swachhasetu-api"}` from Uvicorn via Caddy.

A follow-up probe of `/public/pulse`, `/jobs`, and `/scenarios` was not completed. From the HTML timestamp and the deployment note, that host is the pre-D39 application: planner and research UI, migrations without `cleanup_jobs` / `report_feedback`. Redeploying the current tree was not done.

`deploy/Caddyfile` still proxies the old prefixes (`/scenarios`, `/optimization`, `/fleet`, `/wards`, `/complaints`, and others) and does not list `/jobs`, `/staff`, `/people`, `/overview`, `/driver`, or `/public`. A request to those paths would fall through to the web container. The current SPA calls those paths on the API origin. Shipping this Caddyfile with the new API would break the five-role flows unless the browser and API are not split that way.

Other deployment files, none of which this audit applied:

- `compose.hosted.yaml`, `compose.hosted.private.yaml`, `compose.hosted.public.yaml`, `compose.academic.yaml`
- `deploy/swachhasetu.service`, `deploy/Caddyfile.private`
- `render.yaml` — blueprint, detection off, Render free plan. Comment says not to apply until a budget is approved. ResNet CPU does not fit a 512 MiB free instance.
- `frontend/vercel.json` — SPA rewrite. No evidence in this audit that a Vercel project was created.
- No Terraform files in the repository.

D14’s “no AWS until a separate approval” was later followed by the 4 December operator deployment. D39–D41 were not part of that deployment record.

---

## 9. Feature status

| Feature | Status |
| --- | --- |
| Citizen report with photo, pin, optional type and size, reference number | Implemented in the working tree. Covered by `test_workflow.py` and `workflow.spec.ts` |
| Citizen tracking, clarification, before/after, clean / still dirty | Implemented. Reopen limits in `community.py` |
| Supervisor review, merge by distance, accept-and-assign, approve, send back | Implemented |
| Crew suggestion | Implemented heuristic. Supervisor confirms |
| Worker start, after photo, cannot-complete, Google directions link | Implemented |
| Driver nearest-neighbour route, Google Maps URL, collected, breakdown | Implemented. URL capped at 10 points. Map line is straight |
| Administrator people and vehicles | Implemented, needs service-role key |
| Public landing counts, `/map`, `/guide`, `/about`, `/how-it-works` | Implemented |
| Local demo sign-in | Implemented, `import.meta.env.DEV` only |
| Auth, RLS, private photos, daily cap, image re-encode | Implemented since Stage 4, still on the complaint path |
| Bengaluru box gate | Implemented. Not an official boundary |
| Advisory Faster R-CNN on screen | Removed from the UI. API remains. Off unless `DETECTION_ENABLED=true` and a verified checkpoint is configured |
| Faster R-CNN training and frozen-test numbers | Done in research files and gitignored checkpoints. Not part of the website |
| MobileNet runtime | Not used. Comparison artifact only |
| OR-Tools plans, baselines, validator, OSM drive graph | Code and unit tests remain. HTTP routes and UI removed from the product |
| Research workforce CP-SAT | Same. Live staffing is the suggestion heuristic plus a human choice |
| Stage 6 disruption re-solve | Code remains, routes not mounted, tests not collected |
| Live disruption (reassign on breakdown, absence, refusal, reopen) | Implemented as job status changes |
| Stage 7 duplicate confirm, evidence accept, embeddings | Confirm/evidence routes not mounted. No embeddings. Background candidate scan still scheduled. Supervisor merge is the 150 m list |
| Ward polygon, live municipal roster, official dispatch | Not in the product. 2017 Ward 148 figures stay historical research data |
| Google Directions API / billed Google Maps | Not integrated |
| Road-following routes for drivers | Not in the product path. Research importer exists for the unmounted planner |
| Current website on the public AWS host | The 6 December homepage check does not match this tree |
| Hosted schema for `cleanup_jobs` and `report_feedback` | Not recorded as applied on the hosted project |
| Git history of Stages 5–8 and D39–D41 | Uncommitted. No remote |

---

## 10. Testing, known bugs, and limitations

### What this audit ran

No pytest, Vitest, or Playwright run was started. Those suites write to the local database or the dev server. Two GETs against the already-public host are described in section 8.

### Results recorded on this machine

Playwright `frontend/test-results/.last-run.json`, file time 6 December 2026 12:48 local, contents:

```json
{ "status": "passed", "failedTests": [] }
```

`playwright.config.ts` selects only `workflow.spec.ts`, on Desktop Chrome and Pixel 5, `workers: 1`, `retries: 0`. That spec signs in as citizen, supervisor, worker, and driver; files a report; assigns a worker plus vehicle; uploads an after photo; marks collected; approves; and confirms “Yes, it's clean.” It does not cover merge, clarification, breakdown, reopen, admin user creation, or the public map. The pass file does not list test names. It is the newest automated result in the tree and it matches the current spec selector.

Pytest cache `backend/.pytest_cache/v/cache/lastfailed` is timestamped 5 December 2026 02:12. It lists failures in Stage 2 import tests, Stage 3 API tests, Stage 4 tests whose names are no longer in `test_stage4_complaints.py`, Stage 6, Stage 7 duplicate tests, and Stage 8.1 consistency tests. `conftest.py` now `collect_ignore`s most of those modules, and the Stage 4 file has since been rewritten. `test_workflow.py` and `test_community.py` appear in the collected node id list and do not appear in `lastfailed`. That cache is not a result for the tree as of this audit. Do not treat it as a current pass or a current fail.

Historical write-ups in `docs/PROJECT_STATUS.md` report, among other figures, backend 55 passed at Stage 4, Playwright 30/30 at Stage 6.2, and Stage 7 duplicate scenarios passing. Those numbers describe the pre-D39 application. The top of that file still says Stage 3 has not started. Use D39–D41 and this note for the website.

### Tests that match the current product

Collected by default (not in `collect_ignore`):

- `backend/tests/test_workflow.py` — full cycle, concurrent accept creates one job, worker cannot tamper via PostgREST, breakdown returns pickups, off-duty worker cannot be assigned, nearest stop is first.
- `backend/tests/test_community.py` — waste type and size, debris vehicle suggestion, nearby counts, coarse public map, still-dirty reopen.
- `backend/tests/test_public_pulse.py` — unsigned counts.
- `backend/tests/test_stage4_complaints.py` — create, image rejection, citizen isolation, city-wide supervisor read, forged REST, outside Bengaluru, audit forge, daily limit.
- `backend/tests/test_stage4_images.py`, `test_authorization.py`, `test_jwt.py`, `test_health.py`.
- `backend/tests/test_stage3_solver.py` and `test_stage3_sync.py` — in-process OR-Tools, no HTTP. Still collected.
- `backend/tests/test_stage7_hashing.py` — dHash unit tests. Still collected.
- `backend/tests/test_stage57_unit.py` and `test_stage57_smoke.py` — detector units and an optional real checkpoint. Still collected. Live Stage 5.7 API tests are ignored.

Ignored because the routes are unmounted: `test_stage2.py`, `test_stage31_operations.py`, `test_stage32_roads.py`, `test_stage3_api.py`, `test_stage6_recovery.py`, `test_stage61_stabilization.py`, `test_stage7_duplicates.py`, `test_stage81_consistency.py`, `test_stage82_hosting.py`, `test_stage57_live.py`.

Frontend unit tests now on disk: `frontend/src/test/maps.test.ts`, `frontend/src/test/env.test.ts`. The old foundation and complaint component tests were deleted.

Browser specs left in `frontend/e2e/` but excluded by `testMatch`: `foundation.spec.ts`, `operations.spec.ts`, `planner.spec.ts`, `complaints.spec.ts`, `analysis.spec.ts`, `recovery.spec.ts`, `duplicates.spec.ts`, and the responsive twins. They still look for “Route planner”, “Supervisor overview”, and analysis boxes. Running them against the current UI would fail. They are the record of the retired screens.

### Limitations and defects visible in the source

1. **Public host is stale.** Homepage `Last-Modified` is 3 December 2026. Current `index.html` is different. Hosted migrations are documented only through Stage 7. `cleanup_jobs` and citizen feedback are local-tree features until those migrations are applied on a host and the new images are deployed.
2. **Caddyfile does not proxy the new API paths** (`/jobs`, `/staff`, `/people`, `/overview`, `/driver`, `/public`). `/complaints` is proxied. A deploy that uses this file as written would not serve the workflow API.
3. **`complaints.cleanup_task_id` foreign key is `NOT VALID`.** Historical simulated ids are not checked. New writes go through the API to `cleanup_jobs`.
4. **`in_research_extent` is stored true for every report inside the Bengaluru box**, including points far from Ejipura. The study-area endpoint now returns the Bengaluru box labelled “Bengaluru”.
5. **Driver routing is not the road network.** Order is haversine nearest neighbour plus 2-opt. The Leaflet line is straight. Google Maps does the road route in the user’s Google session, and only for the first 10 points of the URL.
6. **Jobs scheduled after today are omitted from the driver route** (`scheduled_for <= today` in `driver_route`).
7. **Approval does not require collection.** A supervisor can mark a job done while `pickup_status` is still `pending`.
8. **Detection can run and still be invisible.** The UI never reads `/analysis`. With the flag off, each new report still attempts an `unavailable` prediction insert.
9. **Duplicate scan and the merge button use different rules** (75 m / 48 h / hash versus 150 m / 7 days / human choice). Stage 7 confirm is unreachable over HTTP. The badge can appear with no review panel.
10. **No embeddings, no GPS trace, no load telemetry, no live traffic.** Disruption does not re-solve a route.
11. **Service area is a rectangle.** Points inside the numbers and outside the real city, or the reverse, are not corrected against a municipal polygon.
12. **One usual driver per non-retired vehicle.** A driver with two vehicles is rejected by the unique index.
13. **Public counts are cached in the API process** (pulse 30 s, map 60 s) and are not a shared cache across workers.
14. **Server connections with `auth.uid()` null bypass the complaint guard.** That is how feedback reopen works. It is also the trust boundary of `DATABASE_URL`.
15. **README is wrong about the current tree.** It says no vision model was trained and no AWS or hosted Supabase project exists. Training is recorded in Stage 5, and the 4 December document plus the 6 December health check show a public host.
16. **Nothing after Stage 4 is in Git, and there is no remote.** Losing the working tree loses Stages 5–8 and the five-role site. Photographs, checkpoints, and `.env` files are gitignored on purpose. `frontend/public/photos/` is untracked and is not matched by the photograph gitignore; D40 leaves the commit decision to the owner.
17. **Stage 3.3 visual acceptance** was still marked “in review” in `PROJECT_STATUS.md`. The D39 rebuild replaced those authenticated screens again.
18. **Ejipura binary PDF remains blocked** (HTTP 403, D3). Block totals stay unreconciled. That does not affect the live report flow.
19. **Turn restrictions on the research OSM graph are not enforced** (D20). Irrelevant to the live driver order, relevant if the planner is mounted again.
20. **Free Supabase pause and t4g credit limits** are called out in the Stage 8 notes. This audit did not open the AWS or Supabase consoles.

### Practical reading order

For the website: `docs/DECISION_LOG.md` D39–D41, `docs/USER_GUIDE.md`, `frontend/src/App.tsx`, `backend/app/main.py`, `backend/app/workflow/routes.py`, `backend/app/workflow/community.py`, `supabase/migrations/20261205120000_simple_workflow.sql`, `supabase/migrations/20261205180000_citizen_feedback.sql`.

For the research that is no longer on screen: `backend/app/stage3/`, `backend/app/stage5/`, `backend/app/stage6/`, `backend/app/stage7/`, `ml/`, and the `docs/STAGE5_*.md` through `docs/STAGE8_*.md` files.
