# Stage 5.3 — baseline Faster R-CNN (executed)

Date: 2 December 2026 (IST). Status: **local academic baseline completed**. Faster R-CNN ResNet-50 FPN was fit on official TACO-1 v2 (1,500 images). The frozen test set was not used. MobileNetV3 was not trained. FastAPI, complaint schemas, and the frontend were not changed. Photographs, overlays, and checkpoints remain gitignored. Nothing was committed or pushed. No cloud resources or billing were used.

This document supersedes the 2 December **pre-fitting stop** on photograph copyright. That stop remains historical evidence (`ml/manifests/historical_stage52/`, decision D24). The reversal is D25. Measured training is D26.

## Attribution

Pedro F. Proença and Pedro Simões, *TACO: Trash Annotations in Context for Litter Detection*, arXiv:2003.06975, 2020. Official repository https://github.com/pedropro/TACO (MIT for toolkit **code**). Official annotations CC BY 4.0 as stated by the authors. Zenodo dataset publication v1.0, DOI [10.5281/zenodo.3587843](https://doi.org/10.5281/zenodo.3587843), Creative Commons Attribution 4.0, file `TACO.zip` (2,719,810,615 bytes, md5 `e9149407d883e21a8d224feef8210920`). OpenLitterMap & Contributors are named where JSON records `"ODBL (c) OpenLitterMap & Contributors"`.

## 1. Licensing reconsideration (not a silent CC BY relabel)

### 1.1 Scope of this experiment

SwachhaSetu is a non-commercial MCA academic prototype. This run is **local model fitting, validation metrics, and academic demonstration**. It is not commercial distribution, public model hosting, or photograph redistribution.

Indian Copyright Act, 1957, section 52(1)(a)(i) (fair dealing for research, https://copyright.gov.in/Copyright_Act_1957/chapter_xi.html) is **supporting context only**. It is not treated as a blanket exemption for every copyrighted JPEG.

### 1.2 Primary sources added after D24

| Source | What was read | Use here |
| --- | --- | --- |
| Zenodo 10.5281/zenodo.3587843 | Authors Pedro F. Proença, Pedro Simões; version **v1.0**; `TACO.zip` ~2.7 GB; `license.id` **cc-by-4.0**; purpose train/evaluate object detection | Licence **publication of record** for the official reviewed compilation |
| arXiv:2003.06975 | Authors state that **all images are under free copyright licences** | Corroborates research-use of the official set; does not rewrite per-image JSON |
| github.com/pedropro/TACO | Official JSON, empty `licenses` table, per-image `license` strings, MIT toolkit licence | Annotations and image URLs; unofficial JSON unused |
| TACO site T&C | Annotations CC BY 4.0; images may have public licences recorded in JSON | Supporting; missing JSON fields still **not** overwritten |
| ODbL 1.0 §2.4 | Database licence does not itself grant JPEG copyright | Unchanged: ODbL tag is **not** the photo licence |
| OpenLitterMap terms | Geographic fields under ODbL | Unchanged |
| s.52(1)(a)(i) | Fair dealing for research | Supporting only |

`TACO.zip` was **not** downloaded, to avoid a second ~2.7 GiB copy under the 15 GiB free-disk floor. Photographs already on disk from Stage 5.2 were reused; the remaining official URLs were fetched from `img.tacodataset.org`. Zenodo remains the licence publication of record (DOI, version, CC BY 4.0, checksum above).

### 1.3 Eligibility decision (original metadata preserved)

Original JSON `license` strings are stored verbatim in `ml/manifests/v2/taco_image_license_eligibility.csv`. They are **not** rewritten as `CC BY 4.0`.

| JSON `license` | n | Eligibility for **this** local academic fit | Basis (not a rewrite) |
| --- | --- | --- | --- |
| `null` | 715 | `research_use_local_academic` | Official reviewed image in the Zenodo v1.0 compilation + paper free-licence statement + T&C. Field left empty. |
| `"CC"` | 319 | same | Same compilation basis. Token still has no deed/version. |
| `"ODBL (c) OpenLitterMap & Contributors"` | 466 | same | ODbL still does not license the JPEG; research use of the official TACO file rests on Zenodo CC BY 4.0 compilation + paper. OpenLitterMap attribution retained. |

All **1,500** official images: `research_use_local_academic`. Policy: `ml/swachhasetu_vision/license_policy.py`. Source record: `ml/manifests/v2/taco_source.json`.

**Not authorized by this decision:** public redistribution of photographs; public model deployment; commercial use; committing JPEGs, overlays, or `.pt` files; FastAPI inference integration.

### 1.4 Unresolved rights (precise, not a blanket missing-metadata stop)

1. Per-image Flickr page licences were **not** re-fetched (hosts are now `img.tacodataset.org`).
2. JSON `null` and `"CC"` remain incomplete as SPDX fields.
3. ODbL does not, by itself, license JPEG copyright.
4. s.52(1)(a)(i) is not a substitute for those gaps outside this local research fit.
5. Derived checkpoints are **not** cleared for public release or product use.
6. `TACO.zip` md5 was recorded from Zenodo metadata; the archive was not hashed locally because it was not fetched.

No concrete prohibition against **local academic fitting of the official reviewed set** remained after Zenodo + paper + T&C were read. Training therefore continued.

## 2. Dataset used (TACO-1 v2)

Stage 5.2 326/70/70 manifests are frozen under `ml/manifests/` and `ml/manifests/historical_stage52/` as historical evidence. Training used **v2**:

| Item | Value |
| --- | --- |
| Official images / boxes | 1,500 / 4,784 |
| Licence exclusions | 0 (research-use policy) |
| Download failures / corrupt | 0 / 0 |
| Dimension mismatch after EXIF transpose | 0 |
| Exact SHA-256 duplicate groups | 0 |
| dHash ≤ 8 near-dup pairs (grouped) | 20 pairs, 1,488 groups |
| Annotation id remaps (collisions 309, 4040) | 2, ids ≥ 1,000,000 |
| Split seed | 42, grouped 70/15/15 |
| Train / val / **frozen test** | **1050 / 225 / 225** images |
| Boxes | 3509 / 611 / 664 |
| JPEG storage | ~4.42 GiB |
| Free disk at prepare | ~39.7 GiB; after training ~36 GiB (floor 15 GiB held) |
| Unofficial JSON | unused |

Test ids: `ml/manifests/v2/split_test_ids.json`. Never opened by `train_baseline.py`.

## 3. Specification actually run

| Knob | Actual |
| --- | --- |
| Architecture | `torchvision.models.detection.fasterrcnn_resnet50_fpn` |
| Pretrained weights | `FasterRCNN_ResNet50_FPN_Weights.COCO_V1` |
| Local COCO file SHA-256 | `258fb6c638b15964ddcdd1ae0748c5eef1be9e732750120cc857feed3faac384` |
| Classes | 2 (background 0, litter 1). Backbone **not** frozen |
| Input | `min_size` 640, `max_size` 1024 |
| Batch / workers | 2 / 0 (no gradient accumulation) |
| Optimizer | SGD lr 0.0025, momentum 0.9, weight decay 0.0005 |
| LR schedule | step at epochs 12 and 16, γ 0.1 (early stop hit at 12; first decay applied that epoch) |
| Train aug | horizontal flip p=0.5 only |
| Max epochs / patience | 20 / 5 on val **mAP50–95** |
| Score/IoU for greedy PRF | 0.5 / 0.5 (not used for checkpoint choice) |
| Seed | 42 (`python`, `numpy`, `torch`). MPS bit-exact determinism **unverified** |
| Device | Apple MPS (`auto_mps`). PyTorch 2.15.0, torchvision 0.29.2, Python 3.11.9, macOS 27.2.1 arm64, MacBook Air M4 16 GB |
| AMP | not used |
| Config | `ml/configs/baseline_resnet50.json` |

Commands (repo root, `ml/.venv`):

```text
ml/.venv/bin/python ml/scripts/train_baseline.py --mode smoke --device auto
ml/.venv/bin/python ml/scripts/train_baseline.py --mode pilot --device auto
ml/.venv/bin/python ml/scripts/train_baseline.py --mode full --device auto
ml/.venv/bin/python ml/scripts/visualize_val.py data/cache/stage5/runs/baseline_resnet50/best.pt
```

Resume if needed (not used after completion):

```text
ml/.venv/bin/python ml/scripts/train_baseline.py --mode resume --resume data/cache/stage5/runs/baseline_resnet50/latest.pt
```

## 4. Smoke test (real TACO-1 v2 data)

Four train batches, then full val (225 images, 611 instances). Untrained replaced head.

| Item | Measured |
| --- | --- |
| Mean train loss | 1.506 |
| Parameters updated | true |
| Val mAP50–95 / AP50 | 0.012 / 0.031 |
| PRF @ 0.5 | tp 0, fp 0, fn 611 (no boxes above 0.5) |
| Raw detections | 9,988 |
| MPS allocated | ~499 MB |
| Artifact | `data/cache/stage5/runs/baseline_resnet50/smoke/smoke.json` |

## 5. One-epoch pilot

| Item | Measured |
| --- | --- |
| Train loss | 0.4395 |
| Val mAP50–95 / AP50 | 0.3433 / 0.5456 |
| Train seconds | 962.1 |
| Device | MPS |
| Checkpoints | `.../pilot/best.pt` SHA-256 `08e832f325265ed1d30b8335f0e366089a5ad6f3186f25c3e8d253f855e97693` |

## 6. Full baseline (validation-selected)

Stopped after epoch **12** (`early stop patience=5 best_epoch=7`). Interrupted flag **false**.

**Selected checkpoint: epoch 7** (highest val mAP50–95).

| Metric (val, epoch 7) | Value |
| --- | --- |
| mAP50–95 | **0.4021** |
| AP50 | 0.6033 |
| AP75 | 0.4436 |
| AP small / medium / large | 0.0111 / 0.1477 / 0.4971 |
| AR (maxDets 100) | 0.5216 |
| Precision / recall / F1 @ 0.5 | 0.491 / 0.637 / 0.555 |
| tp / fp / fn | 389 / 403 / 222 |
| n_gt / n_pred | 611 / 792 |
| Train mean loss | 0.2242 |
| Train seconds that epoch | 1,217.8 |
| Val seconds | 106.5 |
| MPS allocated | ~498 MB |

Epoch table (val mAP50–95 is the selection metric):

| Epoch | Train loss | mAP50–95 | AP50 | F1@0.5 | Train s | LR |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 0.4388 | 0.3435 | 0.5406 | 0.442 | 1125 | 0.0025 |
| 2 | 0.3478 | 0.3681 | 0.5763 | 0.452 | 1175 | 0.0025 |
| 3 | 0.3038 | 0.3758 | 0.5590 | 0.554 | 1154 | 0.0025 |
| 4 | 0.2805 | 0.3746 | 0.5625 | 0.497 | 1176 | 0.0025 |
| 5 | 0.2576 | 0.3912 | 0.5869 | 0.574 | 1215 | 0.0025 |
| 6 | 0.2404 | 0.3838 | 0.5896 | 0.527 | 1214 | 0.0025 |
| **7** | **0.2242** | **0.4021** | **0.6033** | **0.555** | **1218** | **0.0025** |
| 8 | 0.1995 | 0.3874 | 0.5951 | 0.578 | 1224 | 0.0025 |
| 9 | 0.1968 | 0.3948 | 0.5931 | 0.530 | 1220 | 0.0025 |
| 10 | 0.1837 | 0.3949 | 0.5938 | 0.500 | 1228 | 0.0025 |
| 11 | 0.1707 | 0.3679 | 0.5564 | 0.589 | 1307 | 0.0025 |
| 12 | 0.1642 | 0.3974 | 0.5933 | 0.524 | 1338 | 0.00025 |

Train loss kept falling after epoch 7 while val mAP50–95 did not beat 0.4021; early stopping therefore kept epoch 7.

Wall-clock note: epoch 11 val finished 2026-12-02T02:30:16Z; epoch 12 finished 2026-12-02T12:03:36Z (~9.5 h gap). Epoch 12 train time in-process was 1,338 s. The gap is consistent with the machine sleeping or stalling; the run then completed without `interrupted=true`.

Curves (gitignored): `data/cache/stage5/runs/baseline_resnet50/curve_loss.png`, `curve_ap.png`. History: `history.json`. Summary: `summary.json`.

### Checkpoints (gitignored)

| File | SHA-256 | Role |
| --- | --- | --- |
| `best.pt` | `89b5bc450462b90d0b26fe975c184c8f22eeeceacf14c3ae9eaae4c4f91b4f83` | Epoch 7, used for overlays |
| `latest.pt` | `726fac433ecb393e1a1748f13945fc8d1ba5e69ef48418833089d804dc041b57` | Epoch 12 |

~315 MB each. Not for public release.

## 7. Validation overlays (not the test set)

Green = ground truth, red = prediction score ≥ 0.5. Gitignored `data/cache/stage5/runs/baseline_resnet50/val_overlays/`.

| Pick | Val image id | File |
| --- | --- | --- |
| fewest / first | 8 | `fewest_8.jpg`, `first_8.jpg` |
| middle | 805 | `middle_805.jpg` |
| most boxes | 1032 | `most_1032.jpg` |
| last | 1499 | `last_1499.jpg` |

These are qualitative. They are not a test-set score.

## 8. What these numbers are not

- Not TACO paper Mask R-CNN 4-fold 80/10/10 numbers (different protocol, TACO-1 boxes, grouped 70/15/15).
- Not Bengaluru or Ward 148 accuracy. No Indian roadside eval set.
- Not a kilogram, staffing, or dispatch signal. Advisory detection only.
- Not a frozen-test result. **Do not evaluate test until a later authorized stage.**
- MobileNetV3-Large FPN val comparison is Stage 5.4 (`STAGE5_MOBILENET_TRAINING.md`), not this file.

Small-object AP stayed near 0.01. That is a measured limitation of this baseline, not a reason to touch the test set.

## 9. Model card (draft, local academic only)

- **Name:** `baseline_fasterrcnn_resnet50_fpn_taco1_v2`
- **Intended use:** local MCA research on TACO-1 litter boxes.
- **Out of scope:** production complaints, public API, commercial products, weight publication, photo sharing.
- **Data:** official TACO 1,500 images as in §2, research-use policy in §1.
- **Metrics:** §6 val only.
- **Risks:** false positives on clutter; missed small litter; domain shift to citizen photographs unmeasured.
- **Hardware:** this M4 Air, MPS.

## 10. Still gated

Stage 5.4 MobileNet training is recorded in `STAGE5_MOBILENET_TRAINING.md`. Stage 5.5 val comparison is in `STAGE5_COMPARATIVE_ANALYSIS.md`. Frozen-test evaluation and FastAPI integration need a **separate user approval**. Do not commit. Do not enable billing.
