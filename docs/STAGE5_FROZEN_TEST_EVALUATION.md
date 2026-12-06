# Stage 5.6 — frozen TACO-1 v2 test evaluation

Date: 3 December 2026 (IST). Status: **one locked test pass completed**. No retraining. Checkpoints unmodified. No extra thresholds. ResNet-50 FPN remains the preselected primary detector. Stage 5.7 later attached this detector to FastAPI; **published test metrics in this document and in `stage56_test_results.json` were not recomputed**. Nothing was committed.

**Pass structure (clarification, no rerun):** Stage 5.6 ran **one metrics-evaluation pass per model** (`collect_detections` + COCOeval / greedy PRF) and a **separate CPU benchmarking pass** (`cpu_latency`: 5 warm-up images, 220 timed forwards). Benchmarking is not a second metrics evaluation and was not used for model or threshold selection.

Protocol hashed **before** `taco1_test.json` was opened for evaluation:

- `ml/manifests/v2/stage56_test_protocol.json`
- SHA-256 `b0fb5c711a9b8f5099b2cbc0d7d68eeb5c69caa4f7a818f8eda3009b70856956` (`stage56_test_protocol.sha256`)

Results: `ml/manifests/v2/stage56_test_results.json`. Overlays: gitignored `data/cache/stage5/runs/stage56/overlays/`. Script: `ml/scripts/stage56_test_evaluation.py`.

## 1. Locked protocol (summary)

| Item | Locked value |
| --- | --- |
| Primary | ResNet-50 FPN epoch 7, `best.pt` `89b5bc45…` |
| Comparative | MobileNetV3-Large FPN epoch 14, `best.pt` `bf92438c…` |
| Primary score | **0.50** (advisory) |
| Secondary scores | **0.25**, **0.75** only |
| Uncertain band | ≥ 0.25 and < 0.50 |
| Suppressed | < 0.25 |
| Greedy IoU | 0.50 |
| Input | min 640, max 1024, batch 1 |
| Post-test selection / tuning | **forbidden** |

Score ≥ 0.50 is an **advisory box**, not a calibrated probability and not a waste-present decision for empty results.

## 2. Verification (before inference)

Regression: `ml/.venv/bin/python -m unittest ml.tests.test_split_guard ml.tests.test_error_analysis -v` — **14 passed** after Stage 5.7 added synthetic cross-split near-duplicate abort tests (Stage 5.6 originally recorded 11). Stage 5.5 now uses `ensure_not_test_manifest` / `command_line_forbids_test` instead of the inert `if False` guard.

| Check | Result |
| --- | --- |
| Protocol SHA-256 | match |
| Both checkpoint hashes | unchanged |
| Train/val COCO SHA-256 | match Stage 5.3–5.5 |
| Split id file hashes | match |
| Test COCO first SHA-256 | **preserved** `a2e898d97d54ce4bc71aceded992aa7adec652337ecbe366300b8fe60b0cd2e1` |
| Test size | **225 images, 664 boxes** |
| Test image ids vs `split_test_ids.json` | identical |
| Image-id overlap train/val/test | none |
| `file_name` overlap | none |
| JPEG SHA-256 overlap | none |
| Prepare-time dHash pairs crossing splits | none (Stage 5.7: future evals **abort** if any pair is found; guard tested with synthetic fixtures only) |
| Matching module | `swachhasetu_vision.error_analysis.greedy_match` (same as Stage 5.5 after extraction) |

**Area definition:** size bins use axis-aligned **bbox** width×height after EXIF transpose. On this prepared test JSON, COCO `area` equals bbox area (mean |bbox−seg| = 0). That is a property of the TACO-1 conversion, not a claim that polygons were unused upstream.

## 3. Test metrics (225 images / 664 GT)

COCOeval uses all model outputs. Greedy PRF uses the predeclared scores only.

### 3.1 Headline

| Metric | ResNet-50 FPN (primary) | MobileNetV3-L (comparative) |
| --- | --- | --- |
| mAP50–95 | **0.3901** | 0.3050 |
| AP50 | **0.5740** | 0.4768 |
| AP75 | **0.4139** | 0.3262 |
| AP small / medium / large | 0.0087 / 0.1360 / 0.5075 | 0.0000 / 0.0105 / 0.4367 |
| AR maxDets 100 | 0.5164 | 0.3622 |

### 3.2 Greedy PRF (IoU 0.5)

**ResNet-50**

| thr | P | R | F1 | tp | fp | fn |
| --- | --- | --- | --- | --- | --- | --- |
| 0.25 | 0.346 | 0.663 | 0.455 | 440 | 832 | 224 |
| **0.50** | **0.490** | **0.608** | **0.543** | **404** | **421** | **260** |
| 0.75 | 0.640 | 0.551 | 0.592 | 366 | 206 | 298 |

**MobileNetV3-L**

| thr | P | R | F1 | tp | fp | fn |
| --- | --- | --- | --- | --- | --- | --- |
| 0.25 | 0.545 | 0.488 | 0.515 | 324 | 271 | 340 |
| **0.50** | **0.704** | **0.455** | **0.553** | **302** | **127** | **362** |
| 0.75 | 0.804 | 0.426 | 0.557 | 283 | 69 | 381 |

No other thresholds were computed for selection.

### 3.3 Errors @ 0.50

| | ResNet | MobileNet |
| --- | --- | --- |
| FP background / localization | 311 / 110 | 64 / 63 |
| Original-small recall (n=38) | 0.053 (2/38) | **0.000** (0/38) |
| Original-medium recall (n=171) | 0.392 | 0.041 |
| Original-large recall (n=455) | 0.736 | 0.648 |
| Scaled-small recall (n=251) | 0.351 | 0.068 |
| Crowded ≥8 GT (14 images) recall | 0.423 | 0.274 |
| Images with no raw outputs | 2 | 3 |
| Images with no advisory (score≥0.50) boxes | 5 | 17 |
| Score-band counts advisory / uncertain / suppressed | 825 / 447 / 1745 | 429 / 166 / 870 |

### 3.4 CPU latency (test photographs, batch 1, 5 warm-up, 220 timed)

Timed interval: model forward after `EvalTransform` tensor; JPEG decode not included. min/max 640/1024.

| | median | p95 |
| --- | --- | --- |
| ResNet-50 | 613 ms | 799 ms |
| MobileNetV3-L | 177 ms | 263 ms |

### 3.5 Overlays (gitignored)

Examples include ResNet `success_100` (7/7 TP, 6 FP), crowded `1314` (25 GT, 12 TP / 13 FN both models at 0.50), MobileNet `missed_351` (16 GT, 1 TP / 15 FN).

## 4. Validation vs test (percentage points)

| | ResNet mAP50–95 | ResNet R@0.5 | MobileNet mAP50–95 | MobileNet R@0.5 |
| --- | --- | --- | --- | --- |
| Val | 0.4021 | 0.637 | 0.3247 | 0.468 |
| Test | 0.3901 | 0.608 | 0.3050 | 0.455 |
| Δ pp | **−1.19** | **−2.82** | **−1.97** | **−1.33** |

ResNet AP50 fell 2.93 pp; precision @ 0.5 was nearly unchanged (−0.15 pp). MobileNet precision @ 0.5 **rose** 0.64 pp on test.

These gaps are ordinary split differences on 225 images. They are **not** by themselves proof of overfitting. Ranking is unchanged: ResNet still higher mAP and recall. **Primary detector is not replaced.**

## 5. Application readiness

Local advisory FastAPI wiring is Stage 5.7 (`STAGE5_FASTAPI_INTEGRATION.md`). This section is unchanged as a research constraint list.

Suitable for **later local academic advisory integration**, not for public deployment.

Must keep:

- Complaint create/store independent of detector output.
- Empty detections ≠ “no waste.”
- Uncertain band (0.25–0.50) collapsed by default, available to a reviewer.
- Boxes never set kg, volume, urgency, staff, or vehicles.
- Detector failure must not block submission.
- Scores are not calibrated probabilities.
- No public weights or hosted inference until licensing is resolved (D25).

Stage 5.6 did **not** implement these; Stage 5.7 implements the local API constraints without changing these test numbers.

## 6. Limitations

- TACO test ≠ Bengaluru citizen photographs.
- No clean-negative set; background FP on empty streets unknown.
- AP_small still rests on few original-small boxes (38).
- CPU latency is forward-only at 640/1024, from the separate benchmarking pass.
- Licensing unresolved items unchanged.

## 7. Stop

Stage 5.6 remains closed. Published metrics must not be edited after the locked pass. Stage 5.7 is a separate integration stage.
