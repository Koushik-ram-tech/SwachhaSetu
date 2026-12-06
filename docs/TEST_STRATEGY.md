# Test strategy

Stage 0 has no application tests because there is no application. The tests below are the requirement for later stages. A failing test stays enabled. A solver test must not stub a successful plan.

## Unit tests

- Parsers preserve the Ejipura discrepancy instead of forcing the block sum to equal 14151.
- Complaint, incident, task, and plan transitions reject illegal jumps.
- Priority does not rank a ward by complaint volume alone.
- Capacity, stream compatibility, and shift remainder.
- Travel feasibility uses the matrix. A missing path is inaccessible.
- The seven hand-checked cases in `OPTIMIZATION_MODEL.md` match the expected validator outcome.
- Additional cases: overlapping cleanup assignments, a cleanup that collides with a mandatory sweep, a primary unload with no compactor, and a timeout that produces no approvable plan.
- `execution_failure` stays distinct from `infeasible_problem`.

## Database tests

- A citizen cannot read another citizen's complaint.
- A citizen cannot insert a privileged role.
- A worker cannot edit another worker's assignment.
- A driver cannot read an unrelated route.
- A supervisor cannot read an unassigned ward.
- Approval of a plan with a forbidden validator outcome fails.
- Anonymous storage and unauthorized realtime subscriptions fail.

## Browser tests

When the essential path exists, Playwright walks the 17-step demonstration, then a breakdown, a worker absence, a duplicate review that does not auto-merge, an infeasible mandatory case, and an unauthorized read.

The interface is checked in the browser for the flows that stage actually ships. A screenshot of a shell is not enough once interactions exist.

## Small-instance check

At least one instance of at most 12 tasks is solved by the heuristic and by the integrated CP-SAT model. Agreement is recorded. Disagreement is recorded. The heuristic is not renamed optimal because the two agreed on a larger ward instance.

Stage 3 tests are in `backend/tests/test_stage3_solver.py` and `backend/tests/test_stage3_api.py`, plus `frontend/e2e/planner.spec.ts`. They cover the directed shortest path, a missing demand, the hand-checked feasible and infeasible cases, an overloaded stop, a missed synchronized arrival, execution failure, the pilot, the shortage case, citizen and cross-ward denial, and rejection of an invalid approval. The coordinated result is not labelled optimal.

Stage 3.1 adds `backend/tests/test_stage3_sync.py` and `backend/tests/test_stage31_operations.py`. The first covers a generated synchronized cleanup, an optional cleanup without enough workers, a mandatory cleanup without a vehicle, incompatible times, preserved collection work, crew double-booking, mass balance, compactor continuity, and metric version 2. The second creates the stored `ops-sync-demo-2` scenario, solves it, marks a pourakarmika absent through the attendance API, expects approval 409, solves again, and checks that the absent person is not offered as available. A capacity change through the fleet API also rejects the previous plan. The browser test prepares that scenario, generates a plan, shows the synthetic stop list, rejects the stale approval, and generates a replacement.

Stage 3.2 adds `backend/tests/test_stage32_roads.py`. It imports the local Ejipura extract, checks one-way and prohibited roads, and solves `ops-road-demo` on that graph. The synthetic hand-checked tests do not read the extract. The browser test generates a plan and expects road-following geometry with OpenStreetMap attribution.

Stage 4 adds `backend/tests/test_stage4_images.py`, `backend/tests/test_stage4_complaints.py`, `frontend/src/test/complaints.test.tsx`, and `frontend/e2e/complaints.spec.ts`. They cover image decode and size rejection, citizen create and idempotency, photograph GET, citizen isolation, worker/driver/anon denial, cross-ward supervisor denial, invalid transitions, hazard review, verification, unique cleanup tasks, rest/storage denial, forged audit and history inserts, a 24-hour submission cap, concurrent cleanup-task creation, and a browser walk from citizen submit to supervisor task to citizen status update. Screenshots are in `docs/stage4-screenshots/`.

Stage 5.7 adds `backend/tests/test_stage57_unit.py`, `test_stage57_live.py`, and `test_stage57_smoke.py`. They cover score bands, EXIF, corrupt uploads, disabled and failed detection, duplicate jobs, retry/timeout/recovery, stale image hashes, unauthorized analysis reads, and a real ResNet checkpoint pass on a synthetic JPEG (not the frozen TACO test set).

Stage 5.8 adds PostgREST denial of `image_predictions`, late-claim overwrite protection, Vitest overlay geometry and analysis-panel copy, and Playwright coverage of citizen/supervisor analysis panels plus widths 320–1920. Screenshots are gitignored under `docs/stage5-screenshots/`.

Stage 6 adds `backend/tests/test_stage6_recovery.py` and Playwright `recovery.spec.ts` / `recovery-responsive.spec.ts`. They cover atomic recording, idempotency, completed-task freeze, capacity and secondary infeasibility, stale recovery approval, reject, worker draft isolation, and supervisor recovery UI. The mobile operational planner test keeps its original 30 s timeout; a timeout is reported, not retried.

Stage 6.1 adds `backend/tests/test_stage61_stabilization.py` (scenario-wide availability, consecutive disruptions, RPC authorization) and isolates operational demos with `fresh=true`. Playwright uses `workers: 1` and `retries: 0` against the shared local stack. Historical Stage 5.8/6 mobile timeouts stay in `STAGE5_FRONTEND_AND_E2E.md` and `STAGE6_DISRUPTION_RECOVERY.md`.

Stage 6.2 isolates complaint/analysis Playwright fixtures (`e2e/complaint-flow.ts`) and loads supervisor verification without waiting on the full scenario catalog. Historical 24/6 Playwright counts stay in `STAGE6_STABILIZATION.md` and `STAGE6_BROWSER_REGRESSION_CLOSURE.md`.

Stage 7 adds `backend/tests/test_stage7_hashing.py`, `test_stage7_duplicates.py`, Vitest duplicate review, and Playwright `duplicates.spec.ts` / `duplicates-responsive.spec.ts`.

Stage 8.1 adds `backend/tests/test_stage81_consistency.py` (three-complaint incidents, concurrent overlapping confirms, linked-task idempotency, evidence acceptance and authorization, approved-assignment immutability, deployment complaint cap of 20). It does not add AWS resources or a 17-step single browser epic.
