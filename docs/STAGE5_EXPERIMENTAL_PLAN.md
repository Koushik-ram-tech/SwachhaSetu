# Stage 5.1 — experimental plan

Date: 2 December 2026. Stage 5.2 prepared the first licence-filtered subset. Stage 5.3 reconsidered research-use of the official 1,500-image set and **executed** Faster R-CNN ResNet-50 FPN training. Measured numbers live in `STAGE5_BASELINE_TRAINING.md`. Do not invent further wall-clock figures.

See `STAGE5_VISION_RESEARCH.md`, `STAGE5_DATASET_COMPARISON.md`, `STAGE5_MODEL_SELECTION.md`. Shared experiment rules for the planner remain in `EXPERIMENTAL_METHODOLOGY.md`. Vision metrics stay in a **separate table** from routing metrics. TACO test scores are not Bengaluru accuracy.

## 1. Hardware feasibility (this machine, 2 December 2026)

Inspected with `system_profiler SPHardwareDataType`, `sw_vers`, `df`, and `python3`:

| Item | Observed |
| --- | --- |
| Computer | MacBook Air, identifier Mac16,12 |
| Chip | Apple M4, 10 cores (4 performance, 6 efficiency) |
| Memory | 16 GB unified |
| Disk | 228 GiB volume. **45 GiB free** at Stage 5.1. **~40.5 GiB free** after eligible TACO JPEGs (~1.91 GiB) and `ml/.venv` (~0.90 GiB) |
| OS | macOS 27.2.1 (build 26B131), Darwin arm64 |
| Python | 3.11.9 official universal/arm64 |
| PyTorch | **2.15.0** + torchvision **0.29.2** in `ml/.venv` only. CUDA not installed. Dummy Faster R-CNN train step passed on CPU and MPS |
| Local stack already running when development is active | Docker / local Supabase (Stage 1–4). That memory is not available to training if both run |

Implications:

- Unified 16 GB is shared by OS, browser, Docker, and training. Detection batches of 1 or 2 are the realistic starting point. Gradient accumulation substitutes for a large batch. That is a method choice, not a claim of equivalence to batch 16.
- 45 GiB free is enough for official TACO JSON plus a filtered Flickr subset **if** pLitterStreet’s 13.7 GB `images.zip` is not fetched. Do not download pLitterStreet, AerialWaste, or Geofabrik-scale extras in the same window as first TACO training.
- There is **no NVIDIA GPU**. Acceleration, if any, is PyTorch MPS. A dummy NMS / RoI Align / Faster R-CNN backward pass succeeded on MPS in Stage 5.2. Numerical parity with CPU on TACO images is **unmeasured**. CPU is the acceptance device for demonstration inference (`AI_STRATEGY.md`, Stage 8 CPU note).
- Fanless Air thermals will throttle. Overnight training is possible in principle; **wall-clock time is unmeasured**. Do not write “training finishes in N hours” until a logged run exists.
- Apple Silicon wheels: install an official `torch` / `torchvision` build that documents macOS arm64. Do not enable paid cloud billing to skip this.

### 1.1 If local training is unsuitable

Legitimate low-cost options, **not provisioned in Stage 5.1**:

- Google Colab free tier, if the user already has an account and accepts dataset upload rules. **No account was created here.**
- Kaggle notebooks, same caveat.
- A university GPU queue, if the student has one.

Do not create AWS, GCP, or hosted Supabase training boxes. Do not enable billing. Stage 8 AWS is inference-CPU and still gated.

If Colab is used later, the same frozen splits, seeds, and license filter apply. The report must name the runtime GPU SKU as observed, not as advertised.

## 2. Training methodology (Stage 5.3 ResNet-50 FPN and Stage 5.4 MobileNetV3-Large FPN executed)

### 2.1 Data

1. Implement the per-image license filter **before** any Flickr bulk fetch. Keep a CSV of image id, license string, keep/drop, reason.
2. Download kept images to gitignored `data/raw/taco/`. Record byte size and SHA-256 of the annotation file.
3. Convert polygons to `[x1, y1, x2, y2]` boxes. Drop boxes with zero area.
4. Map classes to TACO-1 (`litter`). Optionally build TACO-10 with the authors’ super-category grouping, only if each class still has a usable test count after the filter.
5. Group near-duplicates: Flickr id, source URL, and a perceptual hash on the downloaded file. Split **groups**, not files.
6. Historical Stage 5.2 grouped split remains **326 / 70 / 70** in `ml/manifests/historical_stage52/`. Stage 5.3 training used v2 **1050 / 225 / 225** (seed 42, about 70/15/15) in `ml/manifests/v2/split_*_ids.json`. The test file is read-only.
7. Do **not** claim comparability with the TACO paper’s 4-fold 80/10/10 Mask R-CNN numbers. Unofficial JSON remains unused.

### 2.2 Leakage controls

- No test id in train or val.
- No two frames of the same Flickr photograph (or hash cluster) across splits.
- No complaint photographs from SwachhaSetu in any TACO split.
- Augmentations only on train.
- Thresholds and best checkpoint chosen on **validation** only.

### 2.3 Optimization knobs (starting values, not results)

These are starting hypotheses for a 16 GB Air. They will be overwritten by the first non-OOM config.

| Knob | Starting hypothesis | Notes |
| --- | --- | --- |
| Transfer learning | COCO detection weights, freeze backbone run 1 | Required |
| Fine-tuning | Unfreeze last backbone stages in run 2 if val mAP improves and memory allows | Stop if val mAP falls |
| Input size | Constructor default, then reduce `min_size` if OOM | Record exact sizes |
| Batch size | 1 or 2, with accumulation to a nominal 8 | OOM → reduce, do not hide |
| Worker processes | 0 or 2 | macOS fork issues |
| Augmentation | Horizontal flip; modest colour jitter; **no** CutMix that invents waste geometry unless ablated | Photometric change is closer to street lighting than posterboard crops |
| Imbalance | TACO-1 avoids rare-class heads. If TACO-10 is run, report per-class AP and do not oversample test | Class-balanced sampler is train-only |
| Early stopping | Patience on val mAP50; keep last and best checkpoints | |
| Seeds | `python`, `numpy`, `torch` seeds stored in the run JSON | MPS determinism for bit-exact replay **unverified** |
| Checkpoints | gitignored `models/taco1/<run_id>/` with config JSON and val metrics | Never commit `.pt` until license list exists |
| Device | Train on MPS if a smoke batch matches CPU logits within a documented tolerance; else CPU | Demonstration inference: CPU |
| AMP | Try `float16` on MPS only after a smoke test | If loss diverges, disable |

Do not publish “we used batch 16” if accumulation was used without saying so.

### 2.4 Runs

1. Smoke: 8 images, 1 epoch, CPU, assert loss is finite.
2. Baseline: Faster R-CNN ResNet-50 FPN, TACO-1, frozen backbone.
3. Lightweight candidate: Faster R-CNN MobileNetV3-Large FPN, same split and seed. Call it improved only if val metrics support that.
4. Optional: unfreeze, or TACO-10, or SSDLite if OOM.
5. Stop. Do not tune on test.

Each run stores: git commit (when scripts exist), seed, filter counts, class map, transforms, device, OOM flags, epoch of best val, and whether the run was aborted.

## 3. Evaluation methodology

### 3.1 Official TACO test (model selection never uses this set)

After training, evaluate **once** on the frozen test ids.

| Metric | Use |
| --- | --- |
| Precision, recall, F1 | Detection, at a **validation-chosen** score threshold. Report the threshold |
| Confusion behaviour | For TACO-1: detections vs unmatched GT (false positives / false negatives). For TACO-10: per-class confusion among detections, with the caveat that unmatched boxes are not a 10-way classifier |
| mAP50 | Primary detection score |
| mAP50–95 | Stricter localization |
| Per-class AP | Mandatory if TACO-10 is trained; optional diagnostic for TACO-1 size bins (small/medium/large as defined in the run config) |
| IoU | Underlying overlap for AP; also report mean IoU of matched pairs at the val threshold |
| Inference latency | **CPU**, batch 1, after warmup, median and p95 on the test set (or a fixed 100-image subset if the test set is larger). MPS latency may be reported **in addition**, never instead |
| Model size | File bytes and parameter count |

Do **not** use classification accuracy as the headline for a detector.

Do **not** retune the score threshold on test. If a second threshold is needed for the UI (e.g. “uncertain band”), it is chosen on val and then frozen.

### 3.2 Domain-shift evaluation (separate table)

A legally collected Indian roadside set, if it exists later:

- Consent, no identifiable people, no private property without permission, no hazardous sites (`AI_STRATEGY.md`).
- Labels: waste visible / not visible / uncertain, plus a note when boxes are obviously wrong. Two annotators on a subset; agreement reported.
- **Never mixed into TACO train/val/test.**
- Metrics: the same detection metrics if boxes are drawn; otherwise image-level precision/recall for “waste visible”, clearly labelled as a different task.
- IURWDD or pLitterStreet may be used **only** with a verified license and a statement of domain (West Bengal mixed scenes; SE Asian dashcam). Those numbers are not Ejipura numbers.

Until that set exists, the report says the domain gap is **unmeasured**.

### 3.3 Near-duplicates in evaluation

If hash clusters were split correctly, test mAP is not inflated by twins of train images. After download, report how many test images had a near-duplicate in train (should be zero). If a leak is found, repair the split and **retrain**; do not only drop leaked test images after seeing scores.

### 3.4 Human-in-the-loop (application, later)

When FastAPI serves the model, log:

- fraction of complaints with at least one box above the val threshold
- fraction where the supervisor’s verify/reject disagrees with “any box above threshold”
- that disagreement is **not** a TACO metric and **not** a reason to auto-reject citizens

## 4. Potential research contribution (evaluation view)

What Stage 5 can support, if the runs complete:

- A documented, license-aware TACO-1 detector with frozen splits and CPU latency on this Air.
- A comparison of the ResNet-50 FPN accuracy reference vs the MobileNetV3 FPN lightweight candidate under the same split (hardware-limited, not a SOTA claim). Call the candidate better only if the numbers say so.
- A domain-gap statement that is either measured on a legal local set or explicitly unmeasured.

What Stage 5 cannot support:

- Novelty of garbage detection.
- Kilogram or staffing regression from pixels.
- A municipal accuracy figure for Bengaluru.
- Proof that the planner is better because mAP is higher, unless a later shared-scenario ablation isolates verification (see `EXPERIMENTAL_METHODOLOGY.md`).

## 5. Application integration plan (pointer)

Design constraints are in `STAGE5_VISION_RESEARCH.md` §4. Stage 5.2 trains and writes a report. Wiring FastAPI, `image_predictions`, and the supervisor overlay is a **later implementation step** after a weight file and a CPU smoke test exist. That step must not:

- change Stage 4 authorization
- auto-verify
- download complaint photos into `data/raw/` as extra TACO data

## 6. Risks and limitations

| Risk | Mitigation |
| --- | --- |
| OOM / thermal throttle | Batch 1, smaller `min_size`, MobileNet FPN, SSDLite fallback, CPU-only |
| MPS/CPU mismatch | Golden image test; CPU for demo |
| License-incompatible Flickr images | Filter first; report drop count |
| Unofficial TACO zips | Forbidden |
| Class imbalance | TACO-1 primary |
| Video/Flickr leakage | Group split + hash |
| Disk exhaustion | No pLitterStreet/AerialWaste in 5.2 |
| AGPL contamination | No Ultralytics unless user accepts it in the decision log |
| Over-claiming | Separate TACO vs local tables; no kg/staff |
| PyTorch install side effects | Use `backend/.venv`; do not train inside the API process |

## 7. Stage 5.3 training checklist

1. [x] User approval recorded (Stage 5.3, then licensing reconsideration).
2. [x] Free disk ≥ 15 GiB (~36 GiB after training).
3. [x] `ml/.venv` only. No Ultralytics. No torch in `backend/.venv`.
4. [x] Train `ml/manifests/v2/taco1_train.json`. Validate `taco1_val.json`. Test frozen.
5. [x] Real-data smoke; ResNet-50 FPN pilot; full baseline. [x] MobileNetV3-Large FPN (Stage 5.4).
6. [x] Best checkpoint on val mAP50–95 (ResNet epoch 7; MobileNet epoch 14).
7. [x] One **test** evaluation (Stage 5.6). CPU latency measured on test (median/p95). Thresholds were not retuned.
8. [x] Bengaluru accuracy: not measured.
9. [x] Weights gitignored; public publication not authorized.
10. [x] No complaint-schema change, no FastAPI inference, no Stage 6, no commit, no billing.

## 8. Stage 5.3 outcome

Local academic Faster R-CNN ResNet-50 FPN training completed. Best val mAP50–95 **0.4021** (epoch 7); early stop at epoch 12. Test unused. See `STAGE5_BASELINE_TRAINING.md`.

Stage 5.4 MobileNetV3-Large FPN completed on the same splits. Best val mAP50–95 **0.3247** (epoch 14). Faster on CPU/MPS val inference; weaker detection, especially small objects. See `STAGE5_MOBILENET_TRAINING.md`.

Stage 5.5 val-only comparison recommends ResNet-50 FPN as the intended advisory detector (recall 0.637 vs 0.468 at score 0.50) and writes a frozen-test protocol. See `STAGE5_COMPARATIVE_ANALYSIS.md`.

Stage 5.6 ran that protocol once. ResNet test mAP50–95 **0.3901**, recall @ 0.50 **0.608**. MobileNet **0.3050** / **0.455**. Primary detector unchanged. See `STAGE5_FROZEN_TEST_EVALUATION.md`.

Stage 5.7 attached that checkpoint to local FastAPI as advisory analysis. See `STAGE5_FASTAPI_INTEGRATION.md`. Frontend overlay remains gated.
