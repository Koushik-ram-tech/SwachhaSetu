# Stage 5.8 — detection frontend and end-to-end validation

Date: 3 December 2026 (IST). Status: **Stage 5 closed locally**. No retraining. No frozen-test access. No public deployment. No commit.

## 1. Runtime environments

| Mode | Interpreter | Torch | Command |
| --- | --- | --- | --- |
| Detection **disabled** (default) | `backend/.venv` | absent | `scripts/run-api-disabled.sh` |
| Detection **enabled** | `ml/.venv` after `ml/.venv/bin/pip install -r backend/requirements.txt` | torch 2.15.0, torchvision 0.29.2 | `scripts/run-api-detection.sh` |

`backend/.venv` does **not** contain PyTorch. Torch was not copied into that venv. Enabling detection uses the existing ML interpreter plus FastAPI packages installed there once. That install pinned Pillow 11.3.0 in `ml/.venv` to match the API extra (it had been 13.0.0). Training is finished; do not treat this as a new experiment.

Frontend: `cd frontend && npm run dev`. Detection stays off unless `DETECTION_ENABLED=true`.

## 2. Security correction (Stage 5.7 leftover)

`image_predictions.detections` is one JSON column. Row-level RLS would have let a citizen with complaint access read **uncertain coordinates** through PostgREST.

Fix (migration `20261203010000_stage58_prediction_privacy.sql`):

- Revoke `SELECT` on `image_predictions` from `authenticated`.
- Drop the select policy.
- FastAPI checks complaint authorization, then reads predictions on a privileged connection.
- Citizens still receive advisory boxes from `GET /complaints/{id}/analysis`; scores are omitted; uncertain coordinates are empty.

Direct REST `GET /rest/v1/image_predictions?select=*` returns no rows for citizen and supervisor tokens (pytest).

## 3. Worker correction

Each claim writes a new `claim_id`. Completions update only `status = processing AND claim_id = <this claim>`. A recovered job that is claimed again cannot be overwritten by a late earlier worker. PyTorch threads are **not** killable; timeout marks the claim failed/pending and leaves the semaphore at one.

## 4. UI (reused shells)

Reused: `RoleShell`, complaint list cards, `ComplaintPhoto` thumbnails, supervisor verify form, Leaflet location, palette/theme, report form.

Added:

- `AnalysisPanel` on citizen detail and supervisor verify.
- `DetectionOverlay` SVG on `object-contain` photograph bounds (`containRect` + `oriented_normalized_xyxy`).
- Bounded polling (`useAnalysis`, 2.5 s, max 48, stop on terminal / unmount).
- Hide/show boxes, enlarge dialog, staff-only uncertain expand and retry, staff-only model details.

Advisory stroke `#CDBA96`. Uncertain dashed `#8A9A96`, hidden by default. No neon green. No “AI confirmed” badge.

Empty advisory copy: “No advisory detections were generated. The photograph still requires manual assessment.”

Submit still returns immediately (`submit_ms` 115–245 ms in the live demo).

## 5. Actual inference (not a new benchmark)

No original locally captured litter photograph with documented household permission was available in this workspace. That is a **blocker for a Bengaluru-street demo**, not an excuse to open the frozen test set.

Permitted substitutes:

| Case | Provenance | Submit | Analysis | Advisory | Uncertain | Model ms |
| --- | --- | --- | --- | --- | --- | --- |
| `batch_1/000006.jpg` | Official TACO v1.0, image id 0, **train** split, D25 research-use. Not frozen test. Not a Bengaluru capture. | 200 in 245 ms, status `submitted` | `completed` | **1** | 1 | 544 |
| Synthetic 96×96 green | Generated in-process | 200 in 124 ms | `completed` | **0** | 5 | 449 |
| EXIF portrait 48×96, orientation 6 | Generated in-process | 200 in 115 ms | `completed` | **0** | 1 | 482 |

Uncertain boxes on the synthetic negative are an unfavorable finding. They stay collapsed for citizens. Supervisors can expand them. Empty advisory results still require manual assessment.

Screenshots (gitignored): `docs/stage5-screenshots/` — citizen analysis, supervisor analysis, widths 320 / 390 / 768 / 1024 / 1440 / 1920.

## 6. Tests (mocked vs live vs browser)

**Mocked UI (Vitest):** overlay geometry (landscape letterbox, portrait pillarbox, square), advisory copy, citizen hides uncertain, empty completed copy, polling stops on terminal/unmount. **14 passed** (5 files).

**Backend pytest (includes REST isolation, late-claim protection, existing complaints/routing):** **79 passed**.

**ML unittest:** **14 passed**. Frozen test COCO not opened.

**Playwright:**

- `analysis.spec.ts` + `complaints.spec.ts`: **6 passed** (desktop+mobile).
- `analysis-responsive.spec.ts` desktop: **1 passed**.
- Remaining foundation/operations/planner: **15 passed** in one run; **1** mobile hand-checked planner **timed out at 60 s**, then **passed in 1.7 s** on immediate retry. Not skipped.

Typecheck (`tsc -b`): pass. oxlint: existing warnings only (no new errors). Production `vite build`: pass.

## 7. Licensing

D25 unchanged. Default API has detection off. Checkpoints and TACO JPEGs stay gitignored. No public inference.

## 8. Stage 5 completion

Demonstration step 6 is wired: store photograph, run advisory detector, supervisor still verifies by hand (step 7). Frontend does not dispatch, set kilograms, or approve plans.

Remaining limitations: domain shift; uncertain false positives on empty synthetic frames; no original local litter photo; CPU-only portable path; Pillow 11.3 in the detection-enabled venv.

Stage 6 disruption recovery is documented in `STAGE6_DISRUPTION_RECOVERY.md`. Stage 7 needs a separate approval.
