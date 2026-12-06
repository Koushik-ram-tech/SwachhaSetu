# Stage 5.2 — data preparation and environment

Date: 2 December 2026 (IST). Stage 5.2 prepared the 466-image subset. Stage 5.3 expanded to the official 1,500-image set (`ml/manifests/v2/`) and trained Faster R-CNN (`STAGE5_BASELINE_TRAINING.md`). FastAPI, complaint schemas, and the frontend were not changed.

## 1. Isolated ML environment

Path: `ml/.venv` (gitignored). Not `backend/.venv`.

| Package | Version |
| --- | --- |
| Python | 3.11.9 |
| torch | 2.15.0 (`macosx_14_0_arm64`) |
| torchvision | 0.29.2 (`macosx_14_0_arm64`) |
| pillow | 13.0.0 |
| numpy | 2.4.6 |
| pycocotools | 2.0.11 |
| matplotlib | 3.11.2 |
| requests | 2.34.2 |

Pin files: `ml/requirements.txt`, `ml/requirements.lock.txt`. CUDA wheels were not installed.

### Operator check (`ml/scripts/verify_environment.py`)

Recorded in `ml/manifests/environment_verification.json`.

| Check | CPU | MPS |
| --- | --- | --- |
| `torch.backends.mps.is_available()` | — | True (outside the sandbox) |
| `nms` | pass | pass |
| `roi_align` | pass | pass |
| Faster R-CNN ResNet-50 FPN, `num_classes=2`, `weights=None`, one forward + backward | pass | pass |
| Faster R-CNN MobileNetV3-Large FPN, same | pass | pass |

This is a dummy 240×240 tensor, not an epoch on TACO and not a memory-profile of 6000 px photographs. CPU remains the demonstration inference path. Full-dataset training is Stage 5.3.

## 2. Scripts (reproducible)

From the repo root, with `ml/.venv`:

```text
ml/.venv/bin/python ml/scripts/verify_environment.py
ml/.venv/bin/python ml/scripts/license_audit.py
ml/.venv/bin/python ml/scripts/download_images.py
ml/.venv/bin/python ml/scripts/prepare_dataset.py
```

`download_images.py` is resumable (skip existing verified files, `.part` then replace, timeout 20/120 s, three retries). It stops if free disk would fall below 15 GiB.

## 3. TACO-1 targets

Torchvision Faster R-CNN:

- class 0: background (no box)
- class 1: litter
- `num_classes = 2`

Dataset class: `ml/swachhasetu_vision/dataset.py` (`TacoLitterDetection`, `collate_detection`). Images are opened with EXIF transpose so JSON boxes match pixels.

COCO-style JSON (no photographs):

- `ml/manifests/taco1_train.json`
- `ml/manifests/taco1_val.json`
- `ml/manifests/taco1_test.json`
- `ml/manifests/taco1_all_usable.json`

Immutable id lists: `split_train_ids.json`, `split_val_ids.json`, `split_test_ids.json`, seed **42**.

Loader check (`dataloader_verification.json`): all three splits yield `float32` CHW tensors, labels `{1}` only, variable box counts in a batch of 2, empty-target shape `(0, 4)` represented in code, and boxes inside the image after EXIF transpose.

Training augmentations are **not** applied to val/test. No fitting was run.

## 4. Negative-image evaluation protocol

**Status:** no eligible negative set was downloaded. Unannotated TACO URLs are not negatives.

When a set is collected later, keep it in `ml/manifests/negative_eval_ids.json` and **never** mix it into TACO-1 train/val/test or use it to pick a score threshold (use TACO val for thresholds; use negatives only as a frozen extra table).

### Allowed sources

- Photographs the student takes of public streets, pavements, vegetation, ordinary building façades, and parked vehicles, with consent where a person or private interior is involved.
- Public-domain or CC BY / CC BY-SA still photographs whose licence is a **specific** deed, recorded per file.
- Not: random web scrapes, unannotated TACO, AerialWaste, or SwachhaSetu complaint photographs.

### Labelling

Two people independently mark: `no_visible_litter` | `contains_litter` | `uncertain`. Only items both mark `no_visible_litter` enter the negative manifest. Disagreements are dropped or sent to a third reader.

### Scene mix (targets, not quotas)

Clean road; pavement; vegetation; building frontage; parked vehicles; indoor household scene with no waste; dusk/night if safe.

### Privacy

No faces, number plates, or house numbers that identify a household. Crop or omit. No GPS in EXIF for the evaluation pack (strip EXIF, as Stage 4 already does for complaints).

### Metrics later

False-positive boxes per image and the share of images with any box above the **validation-chosen** threshold. This is not TACO mAP.

## 5. Indian roadside evaluation protocol

**Status:** no Bengaluru or other Indian roadside evaluation photographs were collected or downloaded in Stage 5.2. IURWDD remains licence-unverified. The IEEE 234-image dump is auto-labelled and is not gold.

### Purpose

Measure domain shift from licence-filtered TACO-1 (OpenLitterMap / ODbL scenes) to ground-level Indian roadside waste as seen in citizen-style photographs. This table is **not** a municipal accuracy for Ward 148.

### Collection (when authorized)

- Public roadside only. Student or volunteer camera. Research extent around Ejipura may be used if the photographer is present; it is not an official ward sample.
- Consent if a person is recognizable. Do not collect names, phone numbers, or complaint accounts.
- Strip EXIF. Store hashes, not public URLs.

### Coverage (label each photo with one or more tags)

- accumulated roadside waste
- mixed garbage pile
- small isolated litter
- cluttered street
- strong sun / shade / dusk
- occluded waste
- clean scene (may overlap the negative protocol)
- uncertain / cannot tell

### Annotation

Boxes or image-level `waste_visible` / `waste_not_visible` / `uncertain`. Two annotators on a subset; report agreement. No kilograms, staff, or vehicle labels.

### Splits

This entire set is **evaluation only**. No training, no threshold tuning, no architecture selection.

### Storage

Gitignored `data/raw/indian_roadside_eval/` plus a CSV manifest of ids, tags, and licences. Do not commit JPEGs.

## 6. Git hygiene

Ignored: `data/raw/`, `data/cache/`, `ml/.venv/`, `models/`, `*.pt`. Kept: scripts, requirements, licence CSV, split ids, TACO-1 JSON without pixels, environment and loader JSON, this documentation.

No commit or push was made in Stage 5.2.

## 7. Stage 5.3 v2 preparation

Scripts (same as §2) wrote `ml/manifests/v2/`. Stage 5.2 outputs were copied to `ml/manifests/historical_stage52/` and left in `ml/manifests/` as historical evidence.

| Item | v2 |
| --- | --- |
| Eligibility | 1,500 `research_use_local_academic` |
| Downloads | 1,500/1,500 (466 reused, 1,034 new), 0 failures |
| Split | 1050 / 225 / 225, seed 42, grouped |
| Near-dup groups | 20 dHash pairs → 1,488 groups |
| EXIF | transpose; 0 remaining JSON size mismatches |
| Id remaps | 2 (official collisions 309 and 4040) |
| Disk | ~4.42 GiB JPEGs; free still above 15 GiB |

Loader check: `ml/manifests/v2/dataloader_verification.json`.

## 8. Remaining limitations

- Per-image JSON licences remain incomplete (`null`, unspecified `CC`); research use rests on Zenodo/paper, not a silent CC BY rewrite.
- Domain is still not Bengaluru citizen piles.
- No negative-image benchmark yet.
- No Indian evaluation photographs yet.
- Public redistribution of photos and checkpoints is not authorized.
- High-resolution images (v2 width p50 2448) still stress 16 GB unified memory; this run used batch 2, min 640, max 1024 on MPS.
