# Stage 6 — disruption recovery

Academic prototype. Synthetic staff and vehicles. Not BBMP operations. No GPS tracking. D25 licensing is unchanged. No public inference, no AWS, no commit.

## Architecture reused

The Stage 3 sequential planner (`assign_crews` → primary routing → synchronized cleanup → field sweeps → secondary hauls) and independent `validate.py`. Recovery does not add a second routing engine. Availability still flows through `workers.availability`, `worker_attendance`, and `vehicles.availability`, which already participate in `scenario_input_fingerprint`.

## Disruption data model

Migration `supabase/migrations/20261203020000_stage6_disruption.sql`.

- `disruption_events`: kind `vehicle_breakdown` | `worker_absence`, synthetic `resource_code`, `effective_min`, optional `expected_return_min`, supervisor-declared `completed_task_keys` / `in_progress_task_keys`, `completed_secondary`, `load_declared_at_transfer`, `remaining_load_kg`, idempotency unique on `(scenario_id, created_by, idempotency_key)`, provenance `synthetic_simulation`.
- `operational_plans` adds `parent_plan_id`, `disruption_ids`, `preserved_completed`, and status `disrupted`.
- Assignment/stop/secondary rows add `frozen` for preserved completed work.

## State transitions

`approved` → `disrupted` (atomic with the event). Open `proposed` plans on the scenario are `rejected`. Recovery is stored as a new `proposed` plan. Independent validator outcomes are unchanged. Only `feasible` and `feasible_with_optional_unserved` can be approved. Rejection leaves the parent `disrupted`. Approval of a recovery makes it the unique `approved` plan; the parent stays `disrupted`. Field roles see only `approved` rows.

## Solver integration and objective

`app/stage6/recover.py` freezes completed work from the supervisor declaration, marks the disrupted resource unavailable, then:

1. `recovery_repair`: keep pending work that does not use the disrupted resource; re-solve only orphaned tasks.
2. If that merged plan fails the validator, `recovery_resolve` (Baseline D) re-solves the remainder.

Objective order matches `OPTIMIZATION_MODEL.md`. Tie-break: fewer changed remaining assignments, then the existing distance metrics. Completed stops are never repeated. A loaded broken vehicle does not silently transfer waste; without `load_declared_at_transfer` the outcome is `infeasible_problem` / `stranded_vehicle_load`. In-progress work on the disrupted resource without a completion declaration is `in_progress_requires_supervisor_resolution`. No GPS positions are invented.

## Independent validation

Existing checks plus: no non-frozen assignment of completed tasks; unavailable resources cannot receive live work; frozen historical stops on a now-unavailable vehicle are allowed; pending secondary loads from frozen unloads still require a compatible compactor.

## Transaction and concurrency

`record_operational_disruption` is `SECURITY DEFINER`, locks the plan and resource, updates availability, writes the event, marks the plan `disrupted`, rejects other proposals, and inserts `audit_logs`. Duplicate idempotency keys return the existing event. Failed statements roll back with the FastAPI connection. Status updates on events use `set_disruption_event_status` (authenticated has no table UPDATE).

## Security

Citizens cannot call disruption or recovery endpoints (403). Workers and drivers cannot approve or record disruptions. Supervisors are still ward-scoped via `can_manage_operations`. Direct PostgREST INSERT on `disruption_events` is revoked. Field GET of a non-approved plan is 403. Draft recoveries are not listed on `/optimization/active-assignments`.

## Supervisor interface

Integrated into the existing route planner (`DisruptionPanel`). Actions: record breakdown, record absence, generate recovery, compare preserved/reassigned/unserved, approve or reject. Palette unchanged. No new map library. Simulated stop playback remains plan geometry, not GPS. Detection boxes are not used.

## Worker and driver

`/optimization/active-assignments` and `/app/worker/tasks`, `/app/driver/routes` show the approved simulated plan only.

## Local startup

Detection remains off by default.

```
scripts/run-api-disabled.sh
scripts/start-web.sh
```

Recovery demonstration: supervisor → Route planner → Create recovery demonstration → Generate plan → Approve → Record disruption → Generate recovery proposal.

## Demonstration scenarios (synthetic)

Hand-checked remainder, not a live BBMP day. Times are solver milliseconds on this machine (3 December 2026).

| ID | Trigger | Original | Recovered | ms | Notes |
| --- | --- | --- | --- | --- | --- |
| A | AT1 breakdown at minute 0, spare AT2 | feasible | feasible | 6 | Remaining collection reassigned. No completed work. |
| B | AT1 after collection B completed | feasible | feasible | 6 | B frozen; not repeated. |
| C | S1 absent, S2 present | feasible | feasible_with_optional_unserved | 5 | Sweep A covered; optional U unserved `insufficient_workers`. |
| D | S1 absent, no second sweeper | feasible_with_optional_unserved | mandatory_constraint_violation | 2 | Mandatory sweep A unserved. Not approvable. |
| E | S1 already unavailable + AT1 breakdown | feasible | feasible_with_optional_unserved | 5 | Optional U unserved. |
| F | Remaining demand 4, AT2 capacity 1 | feasible | mandatory_constraint_violation | 2 | `vehicle_unavailable` / capacity. |
| G | Live: recover then mark a pourakarmika absent | — | 409 stale_plan | — | Pytest `test_g_i_j_stale_reject_and_field_visibility`. |
| H | B completed, C1 unavailable | feasible | mandatory_constraint_violation | 5 | `no_compatible_compactor` on pending dry load. |
| I | Live: reject proposal | — | rejected | — | Parent stays disrupted. |
| J | Live: approve recovery | — | worker sees new `plan_id` | — | Draft proposal 403 for worker. |

These are functional demonstrations, not a new formal benchmark.

## Measured performance

In-memory recoveries above finished in 2–6 ms after the original solve. Live `ops-recovery-*` prepare+solve+recover is dominated by the existing Stage 3 OR-Tools call (seconds), not the disruption transaction.

## Database migrations

`20261203020000_stage6_disruption.sql` applied locally with `psql` after Stage 5.7/5.8 were already present but missing from `schema_migrations`. Stage 6.1 added `20261203030000_stage61_disruption_auth.sql` via `supabase migration up`. History placeholders for 5.7/5.8/6 were not rewritten. See `STAGE6_STABILIZATION.md`.

## Changed files (principal)

- `backend/app/stage6/` recover + routes
- `backend/app/stage3/` model, validate, secondary, persist, metrics, routes, adapt
- `backend/app/main.py`
- `backend/tests/test_stage6_recovery.py`
- `frontend/src/pages/operations/{PlannerPage,DisruptionPanel,PlanMap,AssignmentsPage,OperationsHome}.tsx`
- `frontend/src/App.tsx`, `nav.ts`, `RoleHomePage.tsx`, `AboutPage.tsx`
- `frontend/e2e/recovery.spec.ts`, `recovery-responsive.spec.ts`
- docs listed below

## Test results (this machine)

Mocked/unit vs live are distinct.

- Backend pytest: **90 passed**, 0 failed, 0 skipped (includes live Supabase Stage 6 tests)
- ML unittest: **14 passed**
- Vitest: **14 passed** (5 files) — UI state tests remain mocked; no fabricated detections
- `tsc -b`: pass
- oxlint: warnings only (including a then-current DisruptionPanel hook-deps warning; Stage 6.1 removed that warning)
- Frontend production build: pass
- Playwright recovery + responsive: **6 passed**, 0 failed (desktop and mobile; widths 320–1920)
- Playwright foundation + planner: **13 passed**, **1 failed**, 0 retries (`retries: 0`)
  - Fail: `[mobile] supervisor plans an operational scenario…` default **30 s** timeout waiting for “Mark Simulated pourakarmika 3 absent”. Timeout not increased. Same flake family as the earlier mobile planner budget; the planner page now also loads disruption data.

## Screenshots

Gitignored under `docs/stage6-screenshots/` (desktop/mobile disruption, recovery, 320–1920). Not committed.

## Known limitations

- No live GPS, load cells, or automatic stop completion. Completed work is a supervisor declaration.
- Stranded on-vehicle load is infeasible unless declared at transfer.
- Combined multi-resource unavailability is applied through persisted availability and `unavailable_codes` on recovery. `expected_return_min` is stored and is not interval scheduling.
- Repair may fall through to full remainder re-solve; it is not a proved minimum-change optimum.
- Scenario D/F/H can return `mandatory_constraint_violation` rather than proved `infeasible_problem` when the sequential heuristic omits a mandatory remainder. Neither is approvable.
- Worker/driver views are ward-wide approved plans keyed by synthetic codes, not a 1:1 link from the seeded auth user to a simulated pourakarmika.
- Stage 5 detector, thresholds, and frozen TACO test were not reopened.

## Stage 6 completion assessment

Local academic recovery of approved simulated plans is implemented: atomic disruption recording, constrained remainder planning, independent validation, supervisor approval, and field visibility of approved assignments only. Stage 6.1 closed the shared-demo mobile flake and privileged RPC gap (`STAGE6_STABILIZATION.md`). Stage 7 (evidence/duplicates) and Stage 8 (AWS) were not started.
