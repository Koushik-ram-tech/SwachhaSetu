# Stage 5.4 — Faster R-CNN MobileNetV3-Large FPN (executed)

Date: 2–3 December 2026 (IST). Status: **local academic lightweight run completed**. This is a **validation comparison**, not a deployment choice. Stage 5.5 val analysis (`STAGE5_COMPARATIVE_ANALYSIS.md`) recommends ResNet-50 as the intended advisory detector. Frozen-test evaluation and FastAPI integration still need a separate approval.

The Stage 5.3 ResNet-50 experiment was **not** overwritten. Baseline `best.pt` / `latest.pt` SHA-256 still `89b5bc45…` / `726fac43…`. FastAPI, schemas, and the frontend were not changed. Photographs, overlays, and checkpoints remain gitignored. Nothing was committed or pushed. No cloud resources or billing were used. Idle sleep during training was blocked with `caffeinate -i` only; global macOS power settings were not changed.

Research-use restrictions from Stage 5.3 still apply: local non-commercial MCA fitting only; no photograph redistribution; no public model deployment; no commercial use. Attribution: Pedro F. Proença and Pedro Simões, *TACO*, arXiv:2003.06975; Zenodo 10.5281/zenodo.3587843 (CC BY 4.0 compilation).

## 1. Dataset (unchanged TACO-1 v2)

Manifests were **not** regenerated. Checksums match Stage 5.3 `run_meta.json`.

| Split | Images | Boxes | SHA-256 |
| --- | --- | --- | --- |
| Train | 1,050 | 3,509 | `5ad441a71c901fa0ee38593942c7825c85ff7d7c51d90bf18e78ac2f5133aa2c` |
| Val | 225 | 611 | `bac704809df2261450531c691f19229d214a338b4c94108dccc146108546ea69` |
| Test | 225 | 664 | **not opened** |

Seed 42. `train_detector.py` never loads `taco1_test.json`. Free disk after this run: **~26 GiB** (15 GiB floor held).

## 2. Architecture and parameters (actual)

| Item | ResNet-50 FPN (baseline) | MobileNetV3-Large FPN (this stage) |
| --- | --- | --- |
| Constructor | `fasterrcnn_resnet50_fpn` | `fasterrcnn_mobilenet_v3_large_fpn` |
| **Not used** | — | `fasterrcnn_mobilenet_v3_large_320_fpn` |
| COCO weights | `FasterRCNN_ResNet50_FPN_Weights.COCO_V1` | `FasterRCNN_MobileNet_V3_Large_FPN_Weights.COCO_V1` |
| Publisher COCO box mAP | 37.0 | 32.8 |
| Local weight SHA-256 | `258fb6c6…` | `fb6a3cc702b1df54c18a44b26708cd083614211062d0c36d2ca7bf9270df3533` |
| Head | `FastRCNNPredictor`, classes 0 background / 1 litter | same |
| torchvision `trainable_backbone_layers` | default **3** (is_trained) | default **3** (is_trained) |
| Frozen backbone body | `conv1`, `layer1` | MobileNet stages `0`–`6` |
| Trainable backbone body | `layer2`–`layer4` | stages `7`–`16` |
| Total parameters | 41,299,161 | 18,930,229 |
| Trainable parameters | 41,076,761 | 18,871,333 |
| Frozen parameters | 222,400 | 58,896 |
| Backbone params | 26,799,296 | 4,414,944 |
| RoI heads params | 13,905,930 | 13,905,930 (same two-class head size) |

Torchvision’s default of three trainable backbone stages was **kept on both models** so the comparison matches the completed ResNet run. That default **does** freeze early backbone weights (FrozenBatchNorm2d on those stages). Stage 5.3’s prose “backbone not frozen” is therefore slightly loose: `conv1`/`layer1` were frozen there too. This stage does not unfreeze extra MobileNet stages.

RoI heads are the same size on both detectors (~13.9 M). MobileNet is not “small” in the box head; only the backbone is.

Report: `ml/manifests/v2/detector_parameter_report.json`.

## 3. Training configuration (matched unless noted)

Config: `ml/configs/lightweight_mobilenet_v3_large_fpn.json`. Output: `data/cache/stage5/runs/lightweight_mobilenet_v3_large_fpn/` (separate from `baseline_resnet50/`).

| Knob | Value | vs ResNet-50 |
| --- | --- | --- |
| Device | Apple MPS (`auto_mps`) | same |
| min/max size | 640 / 1024 | same (overrides torchvision MobileNet default 800/1333) |
| Batch / workers | 2 / 0 | same |
| SGD | lr 0.0025, μ 0.9, wd 0.0005 | same |
| LR steps | epochs 12, 16; γ 0.1 | same |
| Flip p | 0.5 | same |
| Max epochs / patience | 20 / 5 on val mAP50–95 | same |
| Seed | 42 | same |
| AMP | off | same |
| Evaluator | `coco_map` + `greedy_prf` @ 0.5/0.5 | same functions |

**Documented adjustment:** input sizes are the ResNet experiment’s 640/1024, not MobileNet’s torchvision recipe 800/1333. Purpose: comparable pixels, not a silent accuracy boost.

Script: `ml/scripts/train_detector.py` (refuses to write into the ResNet output directory). `train_baseline.py` was left as the Stage 5.3 entry point.

```text
caffeinate -i ml/.venv/bin/python ml/scripts/train_detector.py --mode smoke --device auto
caffeinate -i ml/.venv/bin/python ml/scripts/train_detector.py --mode pilot --device auto
caffeinate -i ml/.venv/bin/python ml/scripts/train_detector.py --mode full --device auto
ml/.venv/bin/python ml/scripts/visualize_val.py data/cache/stage5/runs/lightweight_mobilenet_v3_large_fpn/best.pt
ml/.venv/bin/python ml/scripts/compare_inference.py
```

Resume (not needed; run finished):

```text
ml/.venv/bin/python ml/scripts/train_detector.py --config ml/configs/lightweight_mobilenet_v3_large_fpn.json --mode resume --resume /Users/koushikram/Documents/SwachhaSetu/data/cache/stage5/runs/lightweight_mobilenet_v3_large_fpn/latest.pt
```

## 4. Smoke and pilot

Smoke (4 train batches, then full val): mean loss **0.922**, params updated, val mAP50–95 **0.0239**, AP50 **0.072**, MPS allocated ~218 MB. Artifact: `.../smoke/smoke.json`.

Pilot epoch 1: loss **0.3297**, val mAP50–95 **0.2812**, AP50 **0.4845**, train **357.8 s**. Device MPS.

## 5. Full training history

Stopped after epoch **19** (`early stop patience=5 best_epoch=14`). `interrupted: false`.

**Selected checkpoint: epoch 14** (highest val mAP50–95 **0.3247**).

| Epoch | Train loss | mAP50–95 | AP50 | F1@0.5 | Train s | LR after step |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 0.3305 | 0.2811 | 0.4780 | 0.546 | 407 | 0.0025 |
| 2 | 0.2666 | 0.2838 | 0.4885 | 0.548 | 415 | 0.0025 |
| 3 | 0.2571 | 0.2808 | 0.4749 | 0.537 | 426 | 0.0025 |
| 4 | 0.2514 | 0.2925 | 0.4872 | 0.546 | 479 | 0.0025 |
| 5 | 0.2460 | 0.2929 | 0.4862 | 0.553 | 473 | 0.0025 |
| 6 | 0.2361 | 0.2970 | 0.4905 | 0.548 | 479 | 0.0025 |
| 7 | 0.2344 | 0.2953 | 0.4937 | 0.551 | 438 | 0.0025 |
| 8 | 0.2344 | 0.3002 | 0.4973 | 0.547 | 399 | 0.0025 |
| 9 | 0.2402 | 0.2991 | 0.4914 | 0.531 | 382 | 0.0025 |
| 10 | 0.2266 | 0.3036 | 0.5008 | 0.555 | 383 | 0.0025 |
| 11 | 0.2254 | 0.2937 | 0.4943 | 0.560 | 452 | 0.0025 |
| 12 | 0.2308 | 0.2682 | 0.4781 | 0.543 | 387 | 0.00025 |
| 13 | 0.1997 | 0.3189 | 0.5006 | 0.552 | 519 | 0.00025 |
| **14** | **0.1973** | **0.3247** | **0.5014** | **0.560** | **449** | **0.00025** |
| 15 | 0.1952 | 0.3224 | 0.5031 | 0.562 | 412 | 0.00025 |
| 16 | 0.1941 | 0.3226 | 0.5031 | 0.557 | 374 | 0.000025 |
| 17 | 0.1858 | 0.3223 | 0.5016 | 0.565 | 341 | 0.000025 |
| 18 | 0.1886 | 0.3213 | 0.5009 | 0.560 | 311 | 0.000025 |
| 19 | 0.1834 | 0.3206 | 0.4998 | 0.556 | 304 | 0.000025 |

Epoch 12 LR drop temporarily hurt mAP (0.268); epochs 13–14 recovered. Epochs 15–19 did not beat 0.3247.

Active training time (sum of logged train+val seconds, 19 epochs): **8,750 s** (~2.43 h). Mean train seconds/epoch: **412 s**. Curves (gitignored): `curve_loss.png`, `curve_ap.png`.

### Epoch 14 validation (selection)

| Metric | MobileNetV3-Large FPN |
| --- | --- |
| mAP50–95 | **0.3247** |
| AP50 | 0.5014 |
| AP75 | 0.3468 |
| AP small / medium / large | 0.0005 / 0.0274 / 0.4375 |
| AR (maxDets 100) | 0.3854 |
| Precision / recall / F1 @ 0.5 | 0.698 / 0.468 / 0.560 |
| tp / fp / fn | 286 / 124 / 325 |
| n_gt / n_pred | 611 / 410 |
| Train loss | 0.1973 |
| MPS allocated (model) | ~217 MB |

### Checkpoints (gitignored)

| File | SHA-256 | Bytes | Role |
| --- | --- | --- | --- |
| `best.pt` | `bf92438cf381c615b12963957fa2d25ba912d32a6a720de2a679ee62588f7339` | 145 MB | epoch 14 weights + optimizer |
| `latest.pt` | `4707d937c38a9539f7ae08396aab460c6eab5dff22c8cd552f734e61ee8e3a70` | 145 MB | epoch 19 |

`best.pt` includes optimizer/scheduler (resumable). Inference-only `state_dict` is **76.0 MB** (see §7).

## 6. Validation overlays

Green = GT, red = score ≥ 0.5. Gitignored `.../lightweight_mobilenet_v3_large_fpn/val_overlays/`. Same first/middle/last/fewest/most ids as the ResNet overlays (8, 805, 1499, 8, 1032) plus success/failure picks.

| Pick | Image id | PRF @ 0.5 |
| --- | --- | --- |
| fewest / first | 8 | tp 1, fp 0, fn 0 |
| middle | 805 | 2 / 1 / 1 |
| most boxes | 1032 | 2 / 2 / 12 |
| last | 1499 | 1 / 0 / 2 |
| success (max tp, fn=0) | 485 | 9 / 2 / 0 |
| missed (tp=0, max fn) | 1248 | 0 / 5 / 10 |
| false_positives (max fp) | 112 | 4 / 5 / 10 |

Crowded scenes (1032, 1248, 112) lose many small instances. The all-matched success still has two extra boxes.

## 7. Computational comparison (same 225 val photographs)

Warm-up 5 images, then 220 timed images, batch 1. CPU and MPS separately. `torch.mps.synchronize()` before/after each timed MPS forward. Memory below is **model-allocated** (`torch.mps.current_allocated_memory` after load), not the 16 GB unified total.

| Quantity | ResNet-50 FPN best | MobileNetV3-Large FPN best |
| --- | --- | --- |
| Total / trainable params | 41.30 M / 41.08 M | 18.93 M / 18.87 M |
| Inference `state_dict` | 165.7 MB | 76.0 MB |
| Resumable training `.pt` | 315.0 MB | 144.5 MB |
| MPS allocated after load | 158 MB | 72 MB |
| CPU median / p95 latency | 499 / 593 ms | 165 / 215 ms |
| MPS median / p95 latency | 298 / 343 ms | 76 / 126 ms |
| Mean train s / epoch (full run) | 1,216 s (12 epochs) | 412 s (19 epochs) |
| Active train+val time | ~4.4 h (12 epochs) | ~2.43 h (19 epochs) |

MobileNet was **measured faster** on this Air at the same 640/1024 resize. That is not assumed from parameter count. RoI heads still dominate MobileNet parameter count, so the speedup is smaller than a naive backbone-only ratio.

JSON: `ml/manifests/v2/stage54_inference_comparison.json` and gitignored `data/cache/stage5/runs/stage54_inference_comparison.json`.

## 8. Preliminary comparison vs ResNet-50 (validation only)

Baseline reference (epoch 7, unchanged): mAP50–95 **0.4021**, AP50 0.6033, AP75 0.4436, AP s/m/l 0.0111 / 0.1477 / 0.4971, P/R/F1 0.491 / 0.637 / 0.555.

| Val metric | ResNet-50 | MobileNetV3-L | Direction |
| --- | --- | --- | --- |
| mAP50–95 | 0.4021 | 0.3247 | ResNet higher |
| AP50 | 0.6033 | 0.5014 | ResNet higher |
| AP75 | 0.4436 | 0.3468 | ResNet higher |
| AP small | 0.0111 | 0.0005 | both near floor; MobileNet worse |
| AP medium | 0.1477 | 0.0274 | ResNet higher |
| AP large | 0.4971 | 0.4375 | ResNet higher |
| Recall @ 0.5 | 0.637 | 0.468 | ResNet finds more |
| Precision @ 0.5 | 0.491 | 0.698 | MobileNet more conservative |
| F1 @ 0.5 | 0.555 | 0.560 | essentially tied |
| CPU median ms | 499 | 165 | MobileNet faster |
| MPS median ms | 298 | 76 | MobileNet faster |

**Small objects:** MobileNet did **not** improve small-object AP. Both fail on TACO-1 small litter at this input size; MobileNet is worse (0.0005 vs 0.0111). Missed overlay `1248` is the qualitative match: ten GT boxes, zero TP, five FPs.

Do **not** pick a deployment model from this table. Do **not** treat F1 tie as overall parity: mAP50–95 is the selection metric and favors ResNet-50.

## 9. Failure analysis

- Small and medium AP remain the weak bins.
- At score 0.5 MobileNet emits fewer boxes (410 vs 792) → higher precision, lower recall.
- Crowded piles (image 1032: 14 GT, 2 TP) are under-detected.
- LR step at epoch 12 caused a val dip before the lower LR recovered; early stopping still used mAP50–95, not train loss.

## 10. Limitations

- Frozen test unused. No Bengaluru eval.
- No claim that MobileNet is the production detector.
- Input 640/1024 is a comparability choice, not an optimized MobileNet recipe.
- MPS allocated memory ≠ whole-system RAM.
- Checkpoints are not cleared for public release.
- `best.pt` payload field `best_epoch` can lag the epoch whose weights were saved (same trainer save order as Stage 5.3). The weights in MobileNet `best.pt` are from epoch 14 (`selected_epoch_in_file`).

## 11. Still gated

Stage 5.5 comparative test evaluation, deployment pick, and FastAPI integration need a **separate approval**.
