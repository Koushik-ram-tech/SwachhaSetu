# Stage 6.2 — targeted browser regression closure

Date: 3 December 2026. Stage 6 and 6.1 recovery remain accepted. This pass closed the remaining supervisor complaint Playwright failures. Stage 7 was not started. No commit, AWS, frozen TACO access, migration rewrite, or database reset.

## Historical Playwright counts (preserved)

| Run | Result |
| --- | --- |
| Stage 6.1 full suite, 5 workers | **17 passed**, **13 failed**, 0 retries |
| Stage 6.1 after `workers: 1` | **24 passed**, **6 failed**, 0 retries |
| This pass, `workers: 1`, `retries: 0` | **30 passed**, 0 failed, 0 skipped, 0 retries |

The six Stage 6.1 failures were desktop and mobile: `analysis-responsive`, analysis supervisor review, and complaints supervisor verification.

## Root cause (shared family, confirmed from traces)

All six error-context snapshots showed the supervisor **detail** route with **Loading complaint…** and **no** “Verify complaint” heading. The heading exists in `SupervisorComplaintDetailPage` only after the complaint JSON is set.

The same heading is still the intended workflow. It was not renamed.

Measured API times (supervisor token, live local API) were **not** slow in isolation: `GET /complaints` 208 rows in 0.16 s; `GET /complaints/{id}` 0.10 s; `GET /scenarios` 136 rows in 0.10 s.

Two defects combined:

1. **Product.** The detail page used `Promise.all` of complaint, study-area, **and the full `/scenarios` list** before rendering. The heading could not appear until that bundle finished. After Stage 6 created many `ops-recovery-*` / `ops-sync-*` rows, that wait sat on the critical path.
2. **Product + tests.** The supervisor **list** mounted `ComplaintPhoto` for every row. Each photo calls `GET /complaints/{id}/photograph`. With **208** stored complaints, opening the list queued hundreds of authenticated downloads. Analysis tests then clicked `a[href*="/app/supervisor/complaints/"].first()` (generic first row, not the complaint under test). Browser connection limits delayed the detail `GET`, so the page stayed on **Loading complaint…** past 5 s (complaints) or 20 s (analysis).

They are one failure **family** (heading never rendered), not six unrelated bugs. Desktop and mobile snapshots matched.

**Complaints.spec extra:** after a unique submit, the supervisor still opened the **list**. It also created a new simulated day (`Scenario identifier` + Enter) while 136 days already existed; that POST/generate did not finish in 5 s. Cleanup-task creation only needs an existing ward scenario.

**Not the cause:** wrong ward, verified-only heading, role guard (except one intermediate run that navigated as citizen before supervisor session settled), detection-off blocking verification, or a missing heading in the product.

## Corrections

### Application (smallest)

- Load complaint + study-area first; render **Verify complaint**. Load `/scenarios?ward_id=` afterward for the cleanup-task dropdown.
- List thumbnails use `ComplaintPhoto lazy` (IntersectionObserver). Off-screen photographs are not fetched.
- List links expose `data-testid={complaint-${reference}}`.

### Tests

- Shared helper `frontend/e2e/complaint-flow.ts`: unique description marker, capture **id** from the “Open this complaint” href, `signIn` waits for `/app/`, `signOut` waits for **Sign in**.
- Supervisor opens `/app/supervisor/complaints/{id}` directly. No `.first()` / `nth()` on the shared list.
- Worker is denied both the list and that exact detail URL.
- Complaints test no longer creates a new simulated day.

Heading assertions remain **Verify complaint**. Verification and duplicate cleanup-task checks are unchanged.

### Test-only environment

| Path | Cap | Detection |
| --- | --- | --- |
| `Settings.complaint_daily_limit` / `.env.example` / `scripts/start-api.sh` | **20** | off unless enabled |
| `backend/tests/conftest.py` `setdefault` | 1000 | pytest only |
| `scripts/run-api-e2e.sh` | 1000, `DETECTION_ENABLED=false` | Playwright documented startup |
| `scripts/run-api-disabled.sh` | default 20 | false |

Playwright `workers: 1`, `retries: 0`. Frozen TACO images are not used (`e2e/fixtures/simulated-waste.jpg`).

## Focused results (`retries: 0`)

Individual (after the sign-in wait and direct detail navigation):

| # | Test | Result |
| --- | --- | --- |
| 1 | desktop analysis-responsive | passed 3.1 s |
| 2 | desktop analysis supervisor | passed 2.2 s |
| 3 | desktop complaints | passed 5.2 s |
| 4 | mobile analysis-responsive | passed 5.0 s |
| 5 | mobile analysis supervisor | passed 2.4 s |
| 6 | mobile complaints | passed 5.9 s |

Group `analysis.spec.ts` + `analysis-responsive.spec.ts` + `complaints.spec.ts` (8 tests, both projects):

- Run 1: **8 passed** (26.4 s)
- Run 2: **8 passed** (25.9 s)

## Full regression

| Suite | Result |
| --- | --- |
| Playwright `workers: 1` `retries: 0` | **30 passed**, 0 failed, 0 skipped, 0 retries (2.9 min) |
| Backend pytest | **98 passed**, 0 failed, 0 skipped |
| ML unittest (split guard + error analysis) | **14 passed**. Frozen set not opened |
| Vitest | **14 passed** (5 files) |
| `tsc -b` | pass |
| oxlint | 0 errors, 14 existing warnings (no new errors) |
| `vite build` | pass |

No tests were removed. Count remains 30 Playwright tests.

## Changed files

- `frontend/src/pages/operations/ComplaintsPage.tsx`
- `frontend/src/components/ComplaintPhoto.tsx`
- `frontend/e2e/complaint-flow.ts` (new)
- `frontend/e2e/complaints.spec.ts`, `analysis.spec.ts`, `analysis-responsive.spec.ts`
- `frontend/playwright.config.ts` (comment only)
- `scripts/run-api-e2e.sh` (new), `scripts/run-api-disabled.sh`, `README.md`
- `docs/STAGE6_BROWSER_REGRESSION_CLOSURE.md` (this file), status/decision/test strategy, `AGENTS.md`

## Remaining limitations

- The local database still holds many simulated complaints and scenarios from earlier stages. Lazy list loading and direct URLs avoid that; a reset was not performed.
- Playwright stays single-worker on this shared stack.
- Field assignments are still ward-wide synthetic codes (Stage 6.1).
- Stage 7 is not authorized.

## Acceptance

Stage 6.2 is accepted for this local prototype: the six supervisor verification failures are explained from traces, corrected without weakening assertions, and the 30 Playwright tests pass with retries disabled. Stage 7 still requires a separate approval.
