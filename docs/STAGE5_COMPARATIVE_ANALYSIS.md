# Stage 5.5 — comparative error analysis and model-selection preparation

Date: 2–3 December 2026 (IST). Status: **validation-only analysis complete**. No new training. Checkpoints were not modified. The frozen test set was **not opened**. FastAPI, schemas, and the frontend were not changed. Nothing was committed. Overlays and photographs remain gitignored.

This stage **prepares** a model choice and a frozen-test protocol. It does **not** evaluate test images and does **not** attach a detector to the application.

Machine-readable results: `ml/manifests/v2/stage55_val_analysis.json`. Plots and side-by-side overlays: gitignored `data/cache/stage5/runs/stage55/`. Script: `ml/scripts/stage55_val_analysis.py` (refuses `taco1_test.json` on the command line).

## 1. Verification

| Artifact | Expected SHA-256 | Match |
| --- | --- | --- |
| `ml/manifests/v2/taco1_train.json` | `5ad441a71c901fa0ee38593942c7825c85ff7d7c51d90bf18e78ac2f5133aa2c` | yes |
| `ml/manifests/v2/taco1_val.json` | `bac704809df2261450531c691f19229d214a338b4c94108dccc146108546ea69` | yes |
| ResNet-50 `best.pt` | `89b5bc450462b90d0b26fe975c184c8f22eeeceacf14c3ae9eaae4c4f91b4f83` | yes |
| MobileNetV3-L `best.pt` | `bf92438cf381c615b12963957fa2d25ba912d32a6a720de2a679ee62588f7339` | yes |

`taco1_test.json` was not hashed or loaded in this stage.

Shared evaluation config (same as training): torchvision `min_size` 640, `max_size` 1024; greedy PRF IoU **0.5**; COCOeval bbox; TACO-1 class 1 = litter. Detections dumped on Apple MPS; matching on CPU.

Recomputed val metrics vs published Stage 5.3 / 5.4 (epoch-7 ResNet, epoch-14 MobileNet):

| Model | mAP50–95 recompute | Δ vs published | PRF @ 0.5 tp/fp/fn | Δ tp |
| --- | --- | --- | --- | --- |
| ResNet-50 FPN | 0.40208677 | −1.3e-5 | 389 / 403 / 222 | 0 |
| MobileNetV3-L FPN | 0.32468182 | −1.8e-5 | 286 / 124 / 325 | 0 |

Published rounded figures stand. mAP drift is floating-point noise.

## 2. Verified comparative metrics (val, 225 images / 611 GT)

| Metric | ResNet-50 FPN | MobileNetV3-Large FPN |
| --- | --- | --- |
| mAP50–95 | **0.4021** | 0.3247 |
| AP50 | **0.6033** | 0.5014 |
| AP75 | **0.4436** | 0.3468 |
| AP small / medium / large | 0.0111 / 0.1477 / 0.4971 | 0.0005 / 0.0274 / 0.4375 |
| AR maxDets 100 | 0.5216 | 0.3854 |
| P / R / F1 @ 0.5 | 0.491 / **0.637** / 0.555 | **0.698** / 0.468 / 0.560 |
| Predictions @ 0.5 | 792 | 410 |
| Images with any FN | 101 | 120 |
| Images with any FP | 150 | 77 |
| Images with FN=0 and FP=0 | 56 | 83 |

F1 at 0.5 is essentially tied. **Recall and mAP favor ResNet.** Precision and “clean” images favor MobileNet because it predicts fewer boxes.

## 3. Threshold sweep (greedy IoU 0.5)

Thresholds **0.10–0.90 step 0.05**. Same matcher as training PRF.

### ResNet-50 FPN

| thr | P | R | F1 | tp | fp | fn |
| --- | --- | --- | --- | --- | --- | --- |
| 0.10 | 0.215 | 0.723 | 0.331 | 442 | 1617 | 169 |
| 0.15 | 0.260 | 0.707 | 0.381 | 432 | 1227 | 179 |
| 0.20 | 0.300 | 0.692 | 0.419 | 423 | 985 | 188 |
| 0.25 | 0.334 | 0.682 | 0.449 | 417 | 830 | 194 |
| 0.30 | 0.369 | 0.673 | 0.476 | 411 | 704 | 200 |
| 0.35 | 0.401 | 0.666 | 0.501 | 407 | 607 | 204 |
| 0.40 | 0.429 | 0.656 | 0.519 | 401 | 533 | 210 |
| 0.45 | 0.460 | 0.646 | 0.538 | 395 | 463 | 216 |
| **0.50** | **0.491** | **0.637** | **0.555** | **389** | **403** | **222** |
| 0.55 | 0.511 | 0.624 | 0.562 | 381 | 365 | 230 |
| 0.60 | 0.536 | 0.614 | 0.572 | 375 | 325 | 236 |
| 0.65 | 0.567 | 0.607 | 0.587 | 371 | 283 | 240 |
| 0.70 | 0.599 | 0.589 | 0.594 | 360 | 241 | 251 |
| 0.75 | 0.647 | 0.583 | 0.613 | 356 | 194 | 255 |
| 0.80 | 0.680 | 0.563 | 0.616 | 344 | 162 | 267 |
| 0.85 | 0.720 | 0.538 | 0.616 | 329 | 128 | 282 |
| 0.90 | 0.773 | 0.519 | 0.621 | 317 | 93 | 294 |

Val F1 is highest at **0.90** (0.621). That **raises false negatives** (294 vs 222 at 0.50). F1-max is therefore **not** the complaint operating point if missed litter is the costlier error.

### MobileNetV3-Large FPN

| thr | P | R | F1 | tp | fp | fn |
| --- | --- | --- | --- | --- | --- | --- |
| 0.10 | 0.368 | 0.556 | 0.443 | 340 | 585 | 271 |
| 0.15 | 0.456 | 0.535 | 0.492 | 327 | 390 | 284 |
| 0.20 | 0.521 | 0.520 | 0.521 | 318 | 292 | 293 |
| 0.25 | 0.571 | 0.512 | 0.540 | 313 | 235 | 298 |
| 0.30 | 0.593 | 0.498 | 0.541 | 304 | 209 | 307 |
| 0.35 | 0.627 | 0.494 | 0.553 | 302 | 180 | 309 |
| 0.40 | 0.646 | 0.486 | 0.555 | 297 | 163 | 314 |
| 0.45 | 0.664 | 0.476 | 0.555 | 291 | 147 | 320 |
| **0.50** | **0.698** | **0.468** | **0.560** | **286** | **124** | **325** |
| 0.55 | 0.720 | 0.463 | 0.564 | 283 | 110 | 328 |
| 0.60 | 0.747 | 0.453 | 0.564 | 277 | 94 | 334 |
| 0.65 | 0.775 | 0.445 | 0.565 | 272 | 79 | 339 |
| 0.70 | 0.791 | 0.440 | 0.566 | 269 | 71 | 342 |
| 0.75 | 0.797 | 0.430 | 0.559 | 263 | 67 | 348 |
| 0.80 | 0.813 | 0.421 | 0.554 | 257 | 59 | 354 |
| 0.85 | 0.843 | 0.414 | 0.555 | 253 | 47 | 358 |
| 0.90 | 0.877 | 0.398 | 0.547 | 243 | 34 | 368 |

MobileNet val F1 peaks near **0.70** (0.566) with recall still **0.440**. Even at 0.10, recall **0.556** is below ResNet at 0.50 (**0.637**).

Plots (gitignored): `pr_operating_points.png`, `pr_curve_score_sorted.png`, `f1_vs_threshold.png`.

## 4. Error analysis @ score 0.5 / IoU 0.5

### 4.1 False positives vs false negatives

Unmatched predictions split by max IoU with any GT: **background** if max IoU < 0.10, **localization/duplicate** otherwise.

| | ResNet | MobileNet |
| --- | --- | --- |
| FP total | 403 | 124 |
| FP background | **285** (71%) | 51 (41%) |
| FP localization | 118 | 73 |
| FN total | **222** | **325** |

ResNet’s extra errors are mostly background boxes (example overlay `resnet_fp_bg_361.jpg`: 1 GT, 11 FP, 10 background). MobileNet misses more GT.

TP scores are high on both (median ~0.99). FP scores are lower but still confident (ResNet FP median 0.74; MobileNet 0.79). A 0.5 cutoff does **not** separate TP from FP cleanly.

### 4.2 Original COCO size bins (annotation area)

COCO small < 32², medium < 96², else large. Counts on val: **20 / 148 / 443**.

| Bin | ResNet recall | MobileNet recall |
| --- | --- | --- |
| small (n=20) | 0.20 (4/20) | **0.00** (0/20) |
| medium (n=148) | 0.42 | 0.047 |
| large (n=443) | 0.73 | 0.63 |

### 4.3 Crowded scenes (≥ 8 GT; 16 images, 166 boxes)

| | ResNet | MobileNet |
| --- | --- | --- |
| Recall | 0.482 | 0.289 |
| Precision | 0.559 | 0.600 |
| F1 | 0.518 | 0.390 |

Sparse images (< 8 GT, 209 images): ResNet recall 0.694 vs MobileNet 0.535.

Both degrade on piles. Overlay `both_miss_1032.jpg`: 14 GT, **2 TP each**, ResNet 12 FN + 8 FP, MobileNet 12 FN + 2 FP. Overlay `most_112.jpg`: ResNet 8/14 TP, MobileNet 4/14.

### 4.4 Representative overlays

Green = GT, red = ResNet @ 0.5, blue = MobileNet @ 0.5. Gitignored `data/cache/stage5/runs/stage55/overlays/`.

| File | What it shows |
| --- | --- |
| `first_8.jpg` / `fewest_8.jpg` | 1 GT; both TP; ResNet 3 background FP |
| `middle_805.jpg` | MobileNet 2 TP vs ResNet 1 TP |
| `last_1499.jpg` | both miss 2 of 3 |
| `most_112.jpg` | crowded; ResNet finds more |
| `resnet_more_tp_1240.jpg` | 7 vs 2 TP |
| `mobile_more_tp_35.jpg` | MobileNet 2 vs 1 TP (rare) |
| `both_miss_1032.jpg` | pile failure |
| `resnet_fp_bg_361.jpg` | ResNet background clutter |

## 5. Small-object investigation

**Measured**

1. Only **20 / 611** val boxes are COCO-small in **original** pixels (median original area 36,288 px² — already “large” by COCO).
2. After the same 640/1024 resize the detector uses, scale is **0.16–0.67** (median **0.261**). Scaled areas: **207** COCO-small, 243 medium, 161 large. Median scaled area **2,616** px².
3. Boxes that are medium/large on disk become network-small. Example: image 89, original area 11,004 (COCO large) → scaled 752 (COCO small) at scale 0.261 on a 3264×2448 photograph.
4. ResNet recall on **scaled-small** GT is 0.41 (85/207); MobileNet **0.08** (17/207).
5. AP_small (COCOeval, original-area small, n=20) is 0.011 vs 0.0005. The sample is tiny; AP_small is unstable.
6. Histogram: `gt_area_hist.png`.

**Hypothesis (not measured)**

- FPN strides and FrozenBatchNorm on early backbone stages may discard fine texture.
- No extra small-object augment (copy-paste, multi-scale jitter beyond min/max) was used.
- TACO-1 merges cigarettes and large bags into one class; that does not by itself explain size AP.

Do **not** treat a future larger `min_size` or unfrozen backbone as a measured gain.

## 6. Computational comparison (Stage 5.4, same val photographs)

Timing boundary (already recorded; not re-run here): `EvalTransform` (EXIF transpose, RGB, float32 / 255) → model `GeneralizedRCNNTransform` 640/1024 → batch 1 → **5 warm-up images excluded** → 220 timed images. MPS uses `torch.mps.synchronize()` before and after the forward. CPU has no extra sync. This is **end-to-end model forward**, not JPEG decode + EXIF in the timed interval.

| | ResNet-50 | MobileNetV3-L |
| --- | --- | --- |
| Parameters (total / trainable) | 41.30 M / 41.08 M | 18.93 M / 18.87 M |
| Inference `state_dict` | 165.7 MB | 76.0 MB |
| Training checkpoint | 315.0 MB | 144.5 MB |
| CPU median / p95 | **499 / 593 ms** | 165 / 215 ms |
| MPS median / p95 | 298 / 343 ms | 76 / 126 ms |

Both are under one second CPU per image at this resolution. Complaint upload is asynchronous; **~0.5 s CPU is compatible** with advisory overlay generation. MobileNet is faster; that was measured, not assumed from parameter count.

## 7. Model-selection recommendation (not a deployment)

SwachhaSetu needs: citizen still photographs; **assistance** not automation; reasonable CPU; **avoid excessive false negatives**; supervisor fallback when uncertain. Boxes must not set kilograms, staff, or urgency.

**Recommend ResNet-50 FPN (`best.pt`, epoch 7) as the intended advisory detector** if Stage 5.6+ is later approved.

Rationale (measured):

- Higher val mAP50–95 (0.402 vs 0.325) and AP50 (0.603 vs 0.501).
- Higher recall at the shared 0.50 threshold (0.637 vs 0.468): **103 more TP, 103 fewer FN**.
- Better crowded-scene recall (0.48 vs 0.29) and original-small recall (0.20 vs 0.00).
- CPU ~500 ms median is acceptable for a post-upload advisory path.

MobileNet is the **latency-oriented alternative**, not the primary: fewer background FP, more missed objects. Do not call it improved.

**Proposed operating policy (declared on val, frozen for a future test):**

| Band | Score | UI / supervisor |
| --- | --- | --- |
| Display as detection | ≥ **0.50** | show box, label advisory |
| Uncertain | **0.25–0.50** | show faintly or list as “low confidence”; require human review |
| Suppress | < 0.25 | do not show |

Do **not** switch the display threshold to 0.90 even though val F1 is higher: FN increases. Dual-band review is how extra ResNet FPs are handled without dropping recall.

This is **not** FastAPI integration and **not** a claim that TACO val equals Bengaluru citizen photos.

## 8. Proposed frozen-test protocol (do not run yet)

Lock **before** any process opens `taco1_test.json`:

1. **Model:** ResNet-50 FPN `data/cache/stage5/runs/baseline_resnet50/best.pt` (SHA-256 `89b5bc45…`). MobileNet may be scored **once** as a paired comparison, same rules, not for selection.
2. **Split:** `ml/manifests/v2/taco1_test.json` only. 225 images / 664 boxes. No retraining, no threshold search, no architecture change.
3. **Preprocessing:** EXIF transpose, 640/1024, batch 1, seed unused at eval.
4. **Primary metrics (must report):** COCOeval mAP50–95, AP50, AP75, AP s/m/l, AR; greedy PRF at **score 0.50 / IoU 0.50** (tp, fp, fn, P, R, F1).
5. **Secondary, pre-declared (not for selection):** greedy PRF at 0.25 and 0.75 only. If numbers look nicer at some other cut, **do not adopt it**.
6. **Latency (optional, after metrics):** CPU then MPS, same warm-up/sync as Stage 5.4, on test images or a documented subset. Do not choose the model from latency.
7. **Fail the test stage if** test ids appear in train/val, unofficial JSON is used, or any threshold is changed after seeing test scores.
8. **Language:** “TACO-1 v2 held-out test”, not Bengaluru accuracy. No kg/staff/urgency.

## 9. Licensing status (unchanged)

Local academic research-use of official TACO stands (D25). Original JSON licence strings are not rewritten. Unresolved: Flickr page deeds not re-fetched; `null` / `"CC"` incomplete as SPDX; ODbL does not license JPEGs by itself; s.52(1)(a)(i) is supporting only; checkpoints not cleared for public release or commercial use. FastAPI inference is still **not** authorized by this analysis.

Torchvision COCO weights: BSD-3-Clause library; pretrained weight terms as in the torchvision notice. Used only for this local experiment.

## 10. Remaining limitations

- TACO val ≠ citizen complaint photos (domain shift unmeasured).
- No negative (clean-street) set: background FP rate on true-empty images is unknown.
- AP_small rests on 20 original-small boxes.
- Dual-threshold UI is specified, not implemented.
- Boxes are not mass, volume, or cleanup priority.

## 11. Stop

Stage 5.6 executed the frozen-test protocol (`STAGE5_FROZEN_TEST_EVALUATION.md`). Application integration still needs a separate approval.
