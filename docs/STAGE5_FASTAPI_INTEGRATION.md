# Stage 5.7 — local FastAPI advisory detection

Date: 3 December 2026 (IST). Status: **local academic integration completed**. No retraining. Checkpoints unmodified. Frozen TACO-1 v2 test was not reopened. No frontend detection UI. No public endpoint, no AWS, no commit.

This stage wires the Stage 5.6 **ResNet-50 FPN epoch 7** detector into FastAPI as an **advisory** analysis that cannot reject a complaint or assign work.

## 1. Existing architecture reused

Citizen reports already go through FastAPI (`POST /complaints`), private bucket `complaint-photographs`, and JWT + RLS. Photographs are decoded, re-encoded as JPEG, and stored with a SHA-256. Supervisors verify through existing Stage 4 endpoints. There was no Redis/Celery worker.

Stage 5.7 adds:

- Optional process-level detector (CPU default, MPS only if `DETECTION_DEVICE=mps`).
- Postgres tables `image_predictions` and `detection_jobs`.
- A daemon thread that claims jobs with `FOR UPDATE SKIP LOCKED`.
- `GET /complaints/{id}/analysis` and supervisor `POST /complaints/{id}/analysis/retry`.

Complaint submission still returns after storage. Inference is not on the FastAPI event loop.

## 2. Locked model

| Item | Value |
| --- | --- |
| Architecture | torchvision Faster R-CNN ResNet-50 FPN |
| Epoch | 7 |
| Path | `data/cache/stage5/runs/baseline_resnet50/best.pt` (gitignored) |
| SHA-256 | `89b5bc450462b90d0b26fe975c184c8f22eeeceacf14c3ae9eaae4c4f91b4f83` |
| min_size / max_size | 640 / 1024 |
| Class | litter (label 1) |
| Advisory | score ≥ 0.50 |
| Uncertain | 0.25 ≤ score < 0.50 |
| Suppressed | score < 0.25 |

Hash is checked **before** `torch.load`. Weights are never downloaded. MobileNet is **not** a runtime fallback. Thresholds are constants in `backend/app/stage5/protocol.py`, not environment knobs.

The training checkpoint contains optimizer state, so `weights_only=True` is attempted and, if incompatible, the hashed local file is loaded with `weights_only=False`. User-supplied checkpoint paths are not accepted as uploads.

## 3. Database

Migration `supabase/migrations/20261202220000_stage57_image_predictions.sql` (applied on local Supabase).

- `image_predictions`: one row per complaint image. Status `pending` / `processing` / `completed` / `failed` / `unavailable`. Zero detections with `status=completed` is valid and distinct from `failed` / `unavailable`.
- `detection_jobs`: unique on `complaint_image_id`. Duplicate enqueue is `ON CONFLICT DO NOTHING`. Interrupted `processing` rows are returned to `pending` after the timeout window.

RLS: authenticated clients may **select** predictions only when they can select the parent complaint. Inserts/updates are revoked. `detection_jobs` is not granted to `authenticated`. FastAPI writes with the privileged database URL used for local API jobs, not the citizen JWT.

## 4. API contract

`GET /complaints/{id}/analysis` (JWT required)

- Citizen (own complaint): status, advisory boxes, uncertain **count** only (boxes collapsed).
- Supervisor / administrator (authorized ward): advisory and uncertain boxes.
- Worker / driver: 403 or 404.
- Other citizen: 403 or 404.

Every payload includes:

- `advisory: true`
- `empty_result_does_not_mean_no_waste: true`
- `score_is_not_a_calibrated_probability: true`
- `does_not_set_weight_staff_or_dispatch: true`
- `does_not_change_complaint_status: true`

Coordinates: `oriented_normalized_xyxy` in `[0,1]` on the EXIF-oriented photograph (the same orientation now applied at upload). Pixel boxes are stored for overlay later.

`POST /complaints/{id}/analysis/retry` — supervisor/admin, only for `failed` / `unavailable`.

`GET /complaints/{id}` includes `analysis_status` without boxes.

Detection results are **not** read by verify, cleanup-task, or the solver.

## 5. Image security

Upload still caps 5 MB, JPEG/PNG/WebP only (format from decode, not the filename), 32–4096 px, decompression-bomb limit `4096²`, truncated files rejected. EXIF orientation is applied, then EXIF is stripped on re-encode. The worker decodes stored bytes again and does not fetch citizen-supplied URLs. Storage paths and credentials are not returned.

## 6. Worker lifecycle

1. Citizen submit persists complaint + image.
2. `schedule_analysis` inserts prediction + job, or `unavailable` if `DETECTION_ENABLED=false`.
3. If enqueue fails, the complaint response is still 200.
4. Background thread claims due jobs, downloads via service-role storage, runs `torch.inference_mode()` under a process semaphore, writes results only if `image_sha256` still matches.
5. Timeouts, missing torch, missing checkpoint, and hash mismatch become `failed` or `unavailable` without mock boxes.

Default: `DETECTION_ENABLED=false`. The API process does not import torch unless a worker actually loads the model.

## 7. Local Apple Silicon startup

Detection **off** (default):

```text
supabase start
python3 scripts/write-local-env.py
cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
```

Detection **on** (same machine, after Stage 5.3 checkpoint exists). Torch is not in `backend/requirements.txt`. Use the existing `ml/.venv` interpreter **or** install the pinned torch/torchvision from Stage 5.2 into a private local extra — do not publish an image that contains `best.pt`.

```text
export DETECTION_ENABLED=true
export DETECTION_DEVICE=cpu
export DETECTION_CHECKPOINT=/Users/koushikram/Documents/SwachhaSetu/data/cache/stage5/runs/baseline_resnet50/best.pt
cd backend && PYTHONPATH=. .venv/bin/uvicorn app.main:app --port 8000
```

`DETECTION_DEVICE=mps` is allowed only when explicitly set and MPS is available. CPU remains the portable baseline.

The compose API image still installs `backend/requirements.txt` only and does **not** copy checkpoints.

## 8. Smoke-test measurements (synthetic JPEG, not TACO test)

Checkpoint SHA-256 matched. Image: 96×96 solid RGB JPEG generated in-process. Frozen `taco1_test.json` was not opened.

| Check | Result |
| --- | --- |
| Direct CPU `ResNetDetector.analyze` | completed; **417 ms** forward; 0 advisory, 0 uncertain, 11 suppressed |
| Empty advisory result | `completed_with_zero_detections` semantics; **not** “no waste” |
| E2E `POST /complaints` then worker + `GET .../analysis` | **passed** (`test_real_checkpoint_e2e_when_supabase_live`) |

Stage 5.6 test-set CPU median **613 ms** (separate benchmarking pass on TACO photographs at 640/1024) is not replaced by this 96×96 smoke timing.

## 9. Tests

| Suite | Result |
| --- | --- |
| `ml/.venv/bin/python -m unittest ml.tests.test_split_guard ml.tests.test_error_analysis` | **14 passed** (3 new synthetic near-duplicate abort tests; no test COCO read) |
| `backend/.venv` `pytest` | **77 passed** |

Covered: disabled detection, enabled fake inference, load failure, zero detections, score bands 0.25/0.50, EXIF, corrupt/truncated/unsupported/oversize images, citizen isolation, worker/driver denial, REST insert denial, duplicate jobs, timeout + interrupted recovery, stale SHA-256, verification not driven by boxes, model-disabled `/health`, checkpoint missing/hash mismatch, real checkpoint smoke.

Routing/complaint regressions included in the same 77.

## 10. Licensing (D25 unchanged)

Local academic use of the TACO-trained checkpoint only. No public inference URL, no weight distribution, no Docker image with `best.pt`, no commercial use, original JSON licence strings not rewritten.

## 11. Limitations

- TACO ≠ Bengaluru citizen photographs.
- Scores are ranking scores, not probabilities.
- Default API has no torch; enabling detection needs a local extra environment.
- Frontend overlay is Stage 5.8.
- Interrupted torch forwards cannot be hard-killed; the semaphore keeps concurrency at one.

## 12. Remaining frontend work

Completed in Stage 5.8 (`STAGE5_FRONTEND_AND_E2E.md`): supervisor overlay, collapsed uncertain list, empty-analysis copy, no citizen “AI confirmed” badge.

## 13. Changed files

- `backend/app/stage5/*`, `backend/app/main.py`, `backend/app/settings.py`, `backend/app/stage2/db.py`, `backend/app/stage4/images.py`, `backend/app/stage4/routes.py`
- `backend/tests/test_stage57_*.py`, `backend/tests/fakes.py`
- `supabase/migrations/20261202220000_stage57_image_predictions.sql`
- `ml/swachhasetu_vision/split_guard.py`, `ml/scripts/stage56_test_evaluation.py`, `ml/tests/test_split_guard.py`
- `docs/STAGE5_FROZEN_TEST_EVALUATION.md` (clarification only; metrics unchanged)
- this document and status/decision/roadmap updates
