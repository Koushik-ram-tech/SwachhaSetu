# Project status

Date: 1 December 2026. Stage 0 documentation remains. Stage 1 local foundation and Stage 2 operations are implemented. Stage 3 has not started. No AWS resources, hosted database, or billing change was made.

## Environment, rechecked in the planning session on this machine

- Directory: `/Users/koushikram/Documents/SwachhaSetu`.
- Git: repository on `master`, no commits at the start of Stage 0, no remote.
- macOS 27.2.1, Darwin 27.2.0, arm64, Apple Silicon.
- About 65 GiB free of 228 GiB.
- Python 3.11.9, universal binary, arm64. Imports present: numpy, pandas, scikit-learn, fastapi. Imports absent: torch, ortools, osmnx, cv2.
- Node v24.12.0 and npm 11.6.2, arm64.
- Docker CLI 29.9.3 and Compose v5.7.0. The daemon is running for local Supabase.
- Supabase CLI 3.4.0. Local API port 54321, database port 54322, Studio port 54323.
- PostgreSQL 17.12 and PostGIS 3.3 inside the local database.
- Project Python 3.11.9 in `backend/.venv`, FastAPI 0.165.0. System site-packages were not used for the API.

Stage 0 itself did not install or start these tools. Stage 1 did, locally only.

## Stage 0 checklist

| Criterion | Result | Evidence |
| --- | --- | --- |
| Environment record for this folder | PASS | This file and `README.md`. |
| Existing-systems note keeps unknowns empty | PASS | `EXISTING_SYSTEMS_ANALYSIS.md` records HTTP 504 and does not describe unopened systems as absent. |
| Regulatory note for the 2026 rules, with bye-laws marked unfinished | PASS | `REGULATORY_FRAMEWORK.md`. Bye-law comparison is explicitly blocked. |
| Dataset inventory fields for each source touched | PASS | `DATASET_AUDIT.md`. Unknown fields are marked unknown. |
| Five-way license classification | PASS | Permission table in `DATASET_AUDIT.md`. Several cells are unresolved on purpose. |
| Ejipura page-level verification, checksum, and reconciled totals | PARTIAL | Text extract cross-checked. Binary GET returned HTTP 403. Page numbers and checksum are missing. Summary and block sheets disagree. |
| Pilot score for wards 117, 147, and 148 | PARTIAL | Only Ward 148 text was retrieved. 117 and 147 microplans were not retrieved. Street-map listings exist and were not opened. |
| Boundary decision without an invented polygon | PASS | `geometry_type = none` for Stage 1. Documented in `DECISION_LOG.md`. |
| Literature matrix with the four evidence labels and blank rankings where SCImago was not opened | PASS | `RESEARCH_MATRIX.md`. |
| Research gap limited to the approved sentence | PASS | `RESEARCH_GAP.md`. |
| Formulation for teams, synchronized tasks, primary routes, secondary hauls, and hand-checked examples | PASS | `OPTIMIZATION_MODEL.md`. |
| One essential vision task chosen from the available labels | PASS | Object detection. `AI_STRATEGY.md`. Training not run. |
| Duplicate design separates hash, embeddings, human merge, and recurrence | PASS | `AI_STRATEGY.md`. |
| Shared experimental inputs and distinct solver failure versus infeasibility | PASS | `EXPERIMENTAL_METHODOLOGY.md` and `OPTIMIZATION_MODEL.md`. |
| 17-step demonstration written as the acceptance workflow | PASS | `ARCHITECTURE.md` and `PROJECT_SPECIFICATION.md`. |
| Decision log at the end of Stage 0 | PASS | `DECISION_LOG.md`. Application code was added later, in Stage 1. |

## Blockers that remain

- Ejipura binary PDF: HTTP 403. Checksum, page numbers, and a settled block count are unavailable.
- OpenCity license: not stated. Raw redistribution is not allowed.
- No sourced ward polygon.
- No public complaint series, facility coordinate list, or live roster.
- AerialWaste license conflict. The archive was not downloaded.
- Docker and the local Supabase CLI are now in use for Stage 1. They do not remove the dataset blockers above.
- BBMP statistics page and Fix My Street: HTTP 504.
- Bye-laws and the 26 August 2025 collection SOP: not read.
- SCImago not opened for several journals. Those rankings stay blank.

## Stage 1 checklist

| Criterion | Result | Evidence |
| --- | --- | --- |
| React app runs with branding and both notices | PASS | Playwright landing tests, desktop and Pixel 5. Screenshots in `docs/stage1-screenshots/`. |
| FastAPI runs | PASS | `GET /health` returned ok. Uvicorn on 127.0.0.1:8000. |
| Local Supabase runs | PASS | `supabase start` applied the migration and seed. |
| Migration applies and PostGIS is enabled | PASS | `20261201120000_stage1_identity.sql`. PostGIS 3.3. Ejipura geometry is null. |
| Citizen registration | PASS | API test rejects a metadata role of administrator. Playwright registration lands on the citizen overview with no ward. |
| Five seeded roles sign in | PASS | Playwright signs in citizen, supervisor, worker, driver, and administrator on desktop and mobile. |
| Role navigation and unauthorized role rejected | PASS | Each role is sent away from another role's workspace. |
| Unauthorized ward rejected | PASS | Supervisor A receives 403 for the fixture ward. Supervisor B receives 403 for Ejipura. |
| Backend JWT validation | PASS | Missing, malformed, foreign, expired, wrong audience, wrong issuer, and `none` tokens return 401. |
| RLS tests on the real database | PASS | `backend/tests/test_authorization.py`, including `SET ROLE authenticated`. |
| Complaint-row RLS | NOT EXECUTED | No complaint table in Stage 1. See decision D15. |
| No privileged credential in the frontend bundle | PASS | The production bundle has the public anon key. It does not contain the JWT secret, database URL, or a service-role key. |
| Typecheck and production build | PASS | `tsc -b` and `vite build`. |
| Backend tests | PASS | 11 passed. |
| Frontend unit tests | PASS | 4 passed. |
| Browser tests | PASS | 6 Playwright tests: landing, five-role boundary, and registration, each on desktop and mobile. |
| Reproducible run instructions | PASS | `README.md` and `scripts/`. |
| Stage 0 documents preserved | PASS | The `docs/` research files are still present. |
| Stage 1 stopped before the solver | PASS | No route optimizer or model training was added in Stage 1. Stage 2 later imported the audited extract. |

## Stage 2 checklist

| Criterion | Result | Evidence |
| --- | --- | --- |
| Stage 1 sign-in, roles, and health still work | PASS | Backend 21 passed, including the original 11. Playwright foundation tests passed on desktop and Pixel 5. |
| Audited Ejipura text extract imported with provenance | PASS | 20 blocks, household sum 12,801, status `imported_with_unresolved_discrepancies`. |
| Binary PDF import | BLOCKED | One GET returned HTTP 403. The import run status is `blocked`. |
| Unresolved discrepancies remain visible | PASS | Five `data_discrepancies` rows stay `unresolved`. |
| Missing blocks and plates were not invented | PASS | No block 21 or 22. Five historical vehicle references: the two retained auto-tipper plates and three compactor identifiers. |
| Import is idempotent and rejects bad rows | PASS | `backend/tests/test_stage2.py`. |
| Simulated days are reproducible and isolated | PASS | Same seed and assumptions do not duplicate tasks. A second scenario does not replace the first. |
| Workforce, attendance, fleet, crews, and waste rules | PASS | Database checks and API tests. Special-care waste is not allowed on ordinary vehicles. |
| Facilities and secondary loads | PASS | Synthetic facilities, provenance `synthetic_simulation`, geometry null. Pending secondary loads are stored and not routed. |
| Dashboard counts come from stored rows | PASS | Playwright changes attendance and compactor availability and the overview counts follow. |
| Cross-ward and citizen denial | PASS | Supervisor B receives no Ejipura blocks. A citizen receives 403 on workforce. |
| Frontend typecheck, lint, and production build | PASS | `tsc -b`, oxlint, and `vite build`. Bundle has no service-role key, database URL, or JWT secret. |
| Stage 3 later started | SUPERSEDED | Stage 3 was authorized after this checklist and is recorded below. |

## Stage 3 checklist

| Criterion | Result | Evidence |
| --- | --- | --- |
| Stage 1 and Stage 2 tests still pass | PASS | Backend 32 passed. Frontend unit 4 passed. Playwright 12 passed. |
| Real road-network extract | BLOCKED | Overpass timed out, then HTTP 504. The stored graph is synthetic. |
| Hand-checked benchmark | PASS | Validator outcome `feasible`. Primary distance 17,500 m. Secondary distance 12,500 m. |
| Pilot research scenario | PASS | 20 synthetic collection tasks served. Runtime about 16 s. Not an official ward route. |
| Resource shortage | PASS | Validator outcome `infeasible_problem`. Not approvable. |
| Invalid and stale approval | PASS | API returns 422 and 409. |
| Citizen optimization denial | PASS | API 403 and the planner route stays outside the citizen workspace. |
| Stage 4 not started | PASS | No complaint photos, no model training, no disruption recovery. |

## Stage 3.1 checklist

| Criterion | Result | Evidence |
| --- | --- | --- |
| Existing functionality | PASS | Backend 41 passed. Frontend unit 4 passed. Playwright 14 passed. Typecheck, lint, and production build passed. |
| Local OSM importer | PASS | `backend/app/stage3/osm_import.py` reads a local XML file and keeps one-way edges. |
| Real road acquisition | BLOCKED | BBBike has no Bengaluru extract. The India PBF is about 1.7 GB and was not downloaded. No email was submitted to the custom-extract form. |
| Road provenance | PASS | Synthetic graphs stay labelled. Map tiles are not treated as the routing network. |
| General scenario optimization | PASS | The planner solves `ops-sync-demo-2` from stored Stage 2 rows. |
| Stored availability affects the solver | PASS | An absent pourakarmika is marked unavailable and is not assigned. |
| Synchronized cleanup | PASS | A mandatory two-person vehicle cleanup is generated and validated. |
| Mandatory coverage | PASS | A mandatory cleanup without a vehicle is `infeasible_problem`. |
| Compactor continuity and repositioning | PASS | Consecutive trips use the previous end location. Empty legs are stored. |
| Secondary mass balance | PASS | The cleanup kilograms are in the unload and the haul. |
| Role-specific utilization | PASS | Metric version 2. The old field-service ratio is unchanged in meaning. |
| Solver status mapping | PASS | Named OR-Tools enums. `ROUTING_FAIL` is `no_solution_found`. |
| Stale plans | PASS | Attendance and capacity changes through the API return 409 on approval. |
| Fair baselines | PASS | The hand-checked tie remains. The pilot and cleanup comparisons are recorded without a manufactured win. |
| Supervisor planner | PASS | Operational scenario, preparation, generation, synthetic stop list, and stale approval are in the browser test. |
| Documentation | PASS | The listed research documents record the blocked road download and the new metric version. |
| Stage 4 not started | PASS | No complaint submission, model training, or disruption recovery. |

## Stage 3.2 checklist

| Criterion | Result | Evidence |
| --- | --- | --- |
| Real road extract imported | PASS | BBBike OSM XML, checksum `514a7fa0…7b7e`, 4,651 drive nodes and 10,193 directed edges. |
| Extract used for a validated plan | PASS | `ops-road-demo` proposed result `feasible`, primary 2,602 m, loaded secondary 1,785 m. |
| Synthetic benchmarks retained | PASS | Hand-checked and research-grid scenarios are unchanged. |
| Road-following map | PASS | The planner draws imported edge geometry and keeps the stop table if tiles fail. |
| Stage 4 not started | PASS | No complaint submission, training, or hosted resources. |

## Stage 3.3 checklist

| Criterion | Result | Evidence |
| --- | --- | --- |
| Existing workflows kept | PASS | Backend 44 passed. Frontend unit 4 passed. Playwright 16 passed. Typecheck, lint, and production build passed. |
| Visual system | PASS | Petroleum, ivory, sand, and bronze tokens in `frontend/src/index.css`. Manrope and Noto Sans Kannada. |
| SetuPulse | PASS | Homepage diagram with pointer shift, travelling signals, click pulse, reduced motion, and an off-screen pause. It is labelled as an illustration. |
| Theme | PASS | Light, dark, and system. Choice stored in `swachhasetu.theme` and applied before paint. |
| Public homepage | ACCEPTED | Fintech composition, LiveOrb, truck, miniature vehicles, and collection-route demonstration. Not redesigned in Step 5. |
| Authenticated application | IN REVIEW | Sign-in, registration, role shells, and the five role workspaces were rebuilt in Step 5. Final verification captures are in `docs/stage3.3-screenshots/final/`. Stage 3.3 is not marked complete until explicit user approval. This Stage 4 security pass did not change that status and did not redesign those screens. |
| Viewport check 320–1920 | PASS | Public, auth, five roles, tables, and planner inspected in light (and dark at 390/1440). A 30 px public-header overflow at 320 px was fixed. Remaining table and strip overflow is intentional horizontal scroll. |
| Stage 4 not started | SUPERSEDED | Stage 4 complaint capture is implemented. Stage 3.3 remains awaiting explicit user approval. |

## Stage 4 checklist

| Criterion | Result | Evidence |
| --- | --- | --- |
| Existing Stage 3.3 identity kept | PASS | Homepage, LiveOrb, truck, palette, and role shells unchanged except complaint copy and routes. Stage 3.3 is still not marked complete. |
| Complaint schema | PASS | `20261202140000_stage4_complaints.sql`, `20261202150000_stage4_audit_insert.sql`. |
| Private photograph bucket | PASS | `complaint-photographs` is not public. API uses the service-role key. Restrictive storage policies block client writes. |
| Citizen report | PASS | Working form with photograph, Leaflet location, review, stored reference. |
| Citizen tracking | PASS | My complaints lists stored rows and status history without supervisor notes. |
| Supervisor verification | PASS | Review, clarification, rejection, requirement form, hazard confirmation. |
| Cleanup task | PASS | Unique `source_complaint_id`. No dispatch. Scenario fingerprint can go stale. |
| Location labelling | PASS | Research-extent flag is not an official Ward 148 claim. |
| Authorization | PASS | Citizen isolation, cross-ward denial, worker/driver 403, anon 401, rest insert denied. |
| Automated tests | PASS | Backend 55 passed. Frontend unit 6 passed. Playwright 18 passed (`--workers=1`). Typecheck, oxlint warnings-only, production build passed. |
| Screenshots | PASS | `docs/stage4-screenshots/` desktop and Pixel 5. |
| Audit log integrity | PASS | Direct authenticated insert on `audit_logs` and `complaint_status_history` is revoked. A SECURITY DEFINER trigger writes those rows. Forged REST inserts are refused. |
| Service-role scope | PASS | Storage I/O only, after JWT/role/row checks. Key absent from gitignored `.env` tracking and from the production bundle. |
| Transaction / concurrency | PASS | Complaint and task writes share a transaction. Cleanup-task uses `FOR UPDATE` and unique `source_complaint_id`. Concurrent creates leave one task. |
| Photograph limits | PASS | Streamed 5 MB cap (HTTP 413), Pillow decode, EXIF strip, cross-citizen and cross-ward denial. |
| Submission cap | PASS | `COMPLAINT_DAILY_LIMIT` (default 20 / 24 hours). HTTP 429 when exceeded. |
| Stage 5 not started | PASS | No TACO, no PyTorch, no fabricated detector. |
| Stage 6 not started | PASS | No dynamic insertion or disruption recovery. |

## Next step

Stage 5 (vision training) starts only with an explicit approval. AWS hosting remains Stage 8 and still requires a cost estimate, infrastructure specification, security strategy, cleanup procedure, acceptance criteria, and a separate approval before any resource is created.
