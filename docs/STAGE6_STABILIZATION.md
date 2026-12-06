# Stage 6.1 — recovery stabilization and regression closure

Date: 3 December 2026. Stage 6 remained functionally complete. This pass closed measured recovery-edge and regression issues. Stage 7 was not started. No commit, AWS, hosted Supabase, public inference, checkpoint change, or frozen TACO access.

## Root cause of the mobile planner failure

The Stage 6 Playwright failure `[mobile] supervisor plans an operational scenario…` was **not** a slow solver, a hidden CSS control, or a missing backend. The 30 s timeout waited for **Mark Simulated pourakarmika 3 absent** after the Workforce page had already loaded.

Evidence from the retained failure `error-context.md` / snapshot:

- Heading **Workforce** was visible.
- Scenario `ops-sync-demo-2` was selected.
- Simulated pourakarmika 3 attendance was already **absent**.
- The control on screen was **Mark Simulated pourakarmika 3 present**.

Cause: the operational demo reused a **shared** scenario code (`ops-sync-demo-2`). Desktop and mobile projects, plus leftover Stage 5.8/6 runs, mutated the same attendance row. The test locator required the absent button even when the worker was already marked absent.

A related Stage 5.8 mobile planner timeout (60 s on the hand-checked plan) is a **different** flake family (Pixel 5 budget / parallel load). It is preserved below and was not “fixed” by raising that timeout.

## Implemented corrections

- `POST /optimization/operational-demo?fresh=true` creates `ops-sync-{8 hex}` instead of reusing `ops-sync-demo-2`. `ensure_sync_demo(..., code=)` looks up that code.
- Planner UI uses `fresh=true` for the operations and recovery demonstration buttons.
- Playwright operational test waits for **absent or present**, clicks absent only if present, then asserts present. Default 30 s timeout unchanged. `retries: 0` unchanged.
- Playwright `workers: 1` after a full-suite run with the default five workers contaminated shared rows (see regression). This is serialization, not a sleep or retry.
- Recovery combines all recorded `resource_code` values (`unavailable_codes`) so consecutive disruptions stay unavailable together.
- `record_operational_disruption` / `set_disruption_event_status` reject non-managers **before** plan lookup; `REVOKE EXECUTE` from `anon`.
- Field copy states ward-wide synthetic codes, not a personal roster.
- Disruption UI: availability is scenario-wide; `expected_return_min` is stored, not scheduled; `effective_min` freezes completed work.

## Five consecutive mobile operational tests (`retries: 0`)

Command: `npx playwright test e2e/planner.spec.ts --project=mobile --retries=0 -g "supervisor plans an operational scenario"` (sequential loop, not `--repeat-each` with retries).

| Run | Result | Duration |
| --- | --- | --- |
| 1 | **passed** | 8.0 s (8.6 s wall) |
| 2 | **passed** | 7.0 s (7.3 s wall) |
| 3 | **passed** | 7.0 s (7.3 s wall) |
| 4 | **passed** | 6.4 s (6.8 s wall) |
| 5 | **passed** | 6.9 s (7.2 s wall) |

No retries. Global timeout not increased.

## Disruption time semantics

Inspected: `DisruptionSpec`, `_remaining_problem`, `workers.available` / `vehicles.available` (boolean), `worker_attendance`, `vehicles.availability`, `record_operational_disruption`, recovery routes.

| Field | Supported behaviour |
| --- | --- |
| `effective_min` | Freeze completed work at or before this minute; remaining resources get `release_min` ≥ that minute. |
| `expected_return_min` | Persisted on `disruption_events`. **Not** an input to `recover()`. Availability stays `unavailable` for the rest of the scenario. |
| Worker / vehicle availability | Scenario-wide boolean. No interval calendar in the solver. |
| Completed work | Frozen assignments/stops with `frozen=true` are not re-issued. |

The solver does **not** implement temporary return-to-service. UI wording matches that. Tests: `test_availability_is_scenario_wide_not_an_interval`, `test_completed_work_before_effective_min_stays_frozen`, `test_expected_return_min_is_stored_and_does_not_restore_availability`.

## Consecutive disruptions (live API + database)

| Case | Result |
| --- | --- |
| Vehicle breakdown then worker absence | Both events stored; both resources unavailable; recovery omits them from new live assignments |
| Worker absence then vehicle breakdown | Same |
| Second event before recovery proposal | Allowed on `approved` then `disrupted`; both codes in `unavailable_codes` |
| Second event after proposal, before approval | Unapproved `proposed` recoveries are **rejected** by `record_operational_disruption`; approve returns **422** `invalid_plan` (or **409** if the proposal were still proposed with a stale hash) |
| Disruption after a revised plan is approved | New event attaches to the new `plan_id`; parent event rows remain |

Stale proposals cannot be approved. Provenance (`plan_id`, `kind`, `resource_code`) is preserved. Idempotency is per `(scenario, actor, idempotency_key)`.

## Privileged database functions

| Check | Result |
| --- | --- |
| `SECURITY DEFINER` | `record_operational_disruption`, `set_disruption_event_status`, `approve_operational_plan` |
| `search_path` | `SET search_path TO public` on those functions |
| Auth inside function | Manager role first, then `can_manage_operations(ward_id)` |
| EXECUTE | `authenticated` yes; **`anon` no** after Stage 6.1; `service_role` still yes (platform default, not granted by this file) |
| PostgREST RPC | Citizen/worker: `forbidden`. Supervisor missing plan: `missing_plan`. Direct `INSERT disruption_events` denied. |
| RLS on `disruption_events` | Enabled, forced; supervisor read vs field read of `accepted` only. No INSERT policy for clients. |
| Rollback | Single PL/pgSQL function; exception aborts the transaction. |

## Field assignment limitations

Worker and driver views remain **ward-wide** approved-plan rows keyed by **synthetic codes**. Seeded `worker@` / `driver@` accounts are not bound 1:1 to `SIM-PK-*` or a vehicle. Copy on `AssignmentsPage`, `RoleHomePage`, and `active-assignments.notice` states that. Approved-plan-only visibility is unchanged (draft recoveries 403 for field roles).

Remaining work (not this stage): bind an authenticated field user to one simulated resource if a later experiment needs personalized task lists. That is identity work, **not** Stage 7 evidence/duplicates. Stage 7 must not be started from this note.

## Migration reproducibility

### Commands

1. Inspect file `supabase/migrations/20261203030000_stage61_disruption_auth.sql` (function replace, grants, no RLS/table changes).
2. Compare live `postgres` objects (`prosecdef`, `proconfig`, `proacl`, function body guards, `disruption_events` RLS from Stage 6).
3. Disposable database `stage61_migration_verify` on the **same cluster** (not a reset of `postgres`): stub `auth`/`storage`, apply **all** migration files in filename order. Function body MD5 matched live. Then `DROP DATABASE stage61_migration_verify`. The project database `postgres` was not dropped.
4. History listed `20261203030000` as local-only. Function bodies already matched; **anon EXECUTE** still present (Supabase default ACLs; `REVOKE … FROM public` does not remove `anon`).
5. File updated to `REVOKE … FROM anon`, then **`supabase migration up`** (local). CLI executed the SQL and wrote history. Not a manual `INSERT` into `schema_migrations`.
6. `supabase migration list`: all 11 files aligned. Live `anon` EXECUTE is false.

### Verified order (fresh local path)

`20261201120000` → `183000` → `02010000` → `02023000` → `02140000` → `02150000` → `02160000` → `02220000` (5.7) → `03010000` (5.8) → `03020000` (6) → `03030000` (6.1).

### Remaining discrepancies

- History rows for **5.7, 5.8, and Stage 6** store a one-line placeholder in `statements` (`applied outside supabase migration up` / `applied via psql`), not the full file text. **Objects** (`image_predictions`, `detections`, `detection_jobs.claim_id`, `disruption_events`) match those files. Placeholders were **not** rewritten.
- Stage 6.1 history has **8** statements from `migration up`.
- A brand-new `supabase start` still depends on Auth/Storage schemas the CLI provides; the disposable run used stubs for those platform schemas.

## Complete regression results

| Suite | Result |
| --- | --- |
| Backend pytest | **98 passed**, 0 failed, 0 skipped (153.41 s). 5 warnings (Starlette/httpx, Swig, JWT test key). |
| ML unittest `ml.tests.test_split_guard` + `ml.tests.test_error_analysis` | **14 passed**, 0 failed. Frozen TACO test not opened. |
| Vitest | **14 passed** (5 files), 0 failed |
| `tsc -b` | pass |
| oxlint | **0 errors**, **14 warnings**. **No `DisruptionPanel` hook-deps warning** after dropping `resourceId` from the load effect. Remaining warnings: `AppShell`, `live-orb`, `ReportWastePage`, `setu-vehicles`, `collection-route-demo`, `maroon-fintech-landing` (reference). |
| `vite build` | pass (chunk-size warning unchanged) |
| Playwright isolated mobile operational ×5 | 5 passed, 0 failed, 0 retries |
| Playwright full suite, `retries: 0`, **5 workers** (before `workers: 1`) | **17 passed**, **13 failed**, 0 retries. Parallel projects shared the local API/DB. Failures included analysis/complaints verify headings, operations copy, desktop operational attendance buttons, mobile hand-checked 60 s approve click, recovery-responsive panel without a loaded plan. |
| Playwright full suite after `workers: 1` and recovery-responsive setup | **24 passed**, **6 failed**, 0 retries (3.8 min, 1 worker). Planner + recovery (desktop and mobile) all passed, including the operational scenario. Remaining failures: supervisor **Verify complaint** heading not found in analysis-responsive, analysis supervisor review, and complaints (desktop and mobile). Citizen analysis submit passed. |

### Historical failures (not concealed)

- Stage 5.8: mobile hand-checked planner **timed out at 60 s**, then passed on an immediate extra run. Documented in `STAGE5_FRONTEND_AND_E2E.md`. Timeout not raised further.
- Stage 6: mobile operational planner **30 s** timeout on “Mark … absent” with attendance already absent. Documented in `STAGE6_DISRUPTION_RECOVERY.md`.

## Changed files (this stabilization)

- `supabase/migrations/20261203030000_stage61_disruption_auth.sql`
- `backend/app/stage3/adapt.py`, `backend/app/stage3/routes.py`
- `backend/app/stage6/recover.py`, `backend/app/stage6/routes.py`
- `backend/tests/test_stage61_stabilization.py`
- `frontend/src/pages/operations/PlannerPage.tsx`, `DisruptionPanel.tsx`, `AssignmentsPage.tsx`
- `frontend/src/pages/RoleHomePage.tsx`
- `frontend/e2e/planner.spec.ts`, `frontend/e2e/recovery-responsive.spec.ts`, `frontend/playwright.config.ts`
- `docs/STAGE6_STABILIZATION.md` (this file), `STAGE6_DISRUPTION_RECOVERY.md`, `PROJECT_STATUS.md`, `IMPLEMENTATION_ROADMAP.md`, `DECISION_LOG.md`, `TEST_STRATEGY.md`, `AGENTS.md`, `SECURITY_AND_PRIVACY.md`

## Remaining limitations

- Solver availability is scenario-wide, not interval-based.
- Field assignments are not personalized.
- 5.7/5.8/6 migration **statement text** in history is a placeholder; objects exist.
- `service_role` still has EXECUTE on the disruption RPCs.
- Playwright must run **one worker** against this shared local stack.
- Stage 6.1 full Playwright after `workers: 1` was **24 passed / 6 failed** (supervisor **Verify complaint**). Closed in Stage 6.2 (`STAGE6_BROWSER_REGRESSION_CLOSURE.md`) without concealing that count.
- No GPS, no load cells, no Stage 7.

## Stage 6 final acceptance assessment

Stage 6 constrained recovery plus Stage 6.1 stabilization is **accepted for this local academic prototype** with the Playwright remainder above: consecutive disruptions, honest time semantics, privileged RPC guards, isolated operational mobile planner (5/5), serialized planner/recovery green, and backend/ML/unit/build green. Stage 7 (evidence and duplicates) and Stage 8 (AWS) require **separate approval**.
