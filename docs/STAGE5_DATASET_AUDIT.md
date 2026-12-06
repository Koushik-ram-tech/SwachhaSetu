# Stage 5.2 — TACO dataset audit

Date: 2 December 2026 (IST). Machine: MacBook Air M4, 16 GB. Counts below are from the files produced this stage, not from memory.

Scripts: `ml/scripts/license_audit.py`, `download_images.py`, `prepare_dataset.py`. Machine-readable totals: `ml/manifests/dataset_stats.json`. Photographs are gitignored under `data/raw/taco/images/`.

## 1. Official source

| Field | Value |
| --- | --- |
| Repository | https://github.com/pedropro/TACO |
| Paper | https://arxiv.org/abs/2003.06975 |
| Citation | Pedro F. Proença and Pedro Simões, *TACO: Trash Annotations in Context for Litter Detection*, arXiv:2003.06975, 2020 |
| Git revision cloned | `70479ad9adc3da971a8ae75ac97eb1026910eec7` (commit date 2026-10-20, message `Merge branch 'cloudflare-migration'`) |
| Official annotations | `data/annotations.json` in that revision |
| SHA-256 | `812c2e3f0d336b437f276597715de2abb08bb8a641599c45f593d233ec66457b` |
| Bytes | 2,988,946 |
| Official image count | **1,500** |
| Official annotation count | **4,784** |
| Categories | **60** (plus scene tags, unused here) |
| COCO `licenses` table | **empty** (length 0) |
| Toolkit licence | MIT (`LICENSE` in the TACO repo; code only) |
| Annotation licence | CC BY 4.0 as stated on tacodataset.org for annotations |
| Unofficial JSON | Present (`annotations_unofficial.json`, SHA-256 `eebe9c774fdf3918c130613d9336fb165bc32dd3ee07c9cc92bf1945e3a6fcf3`). **Not used.** |

The paper’s “about 1,500 images and 4,784 annotations” matches this official file. Image URLs in this revision point at `img.tacodataset.org`, not Flickr CDN.

## 2. Photograph licence policy

The MIT toolkit licence does **not** apply to photographs. Each image has a `license` field.

Stage 5.2 does **not** apply the website sentence that a missing field defaults to CC BY 4.0.

| JSON `license` | Count | Decision | Reason |
| --- | --- | --- | --- |
| `null` | 715 | excluded | Unknown. Not overridden. |
| `"CC"` | 319 | excluded | Unresolved: no version, no BY/SA/NC/ND deed. |
| `"ODBL (c) OpenLitterMap & Contributors"` | 466 | eligible | Named ODbL record with OpenLitterMap attribution. Local academic training only. |
| other | 0 | — | — |

Eligible photographs: **466**. Excluded: **1,034**. Manifest: `ml/manifests/taco_image_license_eligibility.csv`.

**Stage 5.2 training filter (historical):** only the 466 ODbL-tagged files were downloaded. That subset remains in `ml/manifests/historical_stage52/`.

**Stage 5.3 research-use (current):** all 1,500 official images are `research_use_local_academic`. Original JSON fields are **not** rewritten as CC BY 4.0. Basis: Zenodo v1.0 CC BY 4.0 DOI 10.5281/zenodo.3587843, paper free-licence statement, TACO T&C. ODbL still does not itself license JPEG copyright. s.52(1)(a)(i) is supporting only. CSV: `ml/manifests/v2/taco_image_license_eligibility.csv`. Narrative: `STAGE5_BASELINE_TRAINING.md` §1.

**Redistribution of photographs:** not from this repository. Files stay in gitignored `data/raw/`.

**Trained weights:** local gitignored checkpoints only. Public publication and FastAPI deployment are not cleared.

## 3. Download

| Field | Value |
| --- | --- |
| Eligible requested | 466 |
| Downloaded and decoded | 466 |
| Failed HTTP | 0 |
| Corrupt files | 0 |
| Stopped for disk | no |
| Free disk at start | 42.64 GiB |
| Free disk at end | 40.50 GiB |
| Floor enforced | 15 GiB |
| Bytes of usable JPEGs | 2,054,441,866 (~1.91 GiB) |
| Image root | `data/raw/taco/images/` (gitignored) |

No failed download was replaced with another image. Log: `ml/manifests/taco_download_log.json`.

## 4. Geometry and labels

- Official COCO `bbox` used. Polygon-derived boxes were compared; **0** pairs had IoU < 0.9.
- **0** images lacked a valid positive-area box after clipping.
- Two official annotation ids (`309`, `4040`) are duplicated on **excluded** images. They were remapped to ids ≥ 1,000,000 if retained; they did not enter the usable set.
- EXIF orientation: Pillow’s raw size swapped width/height on 152 files relative to JSON. Loaders apply `ImageOps.exif_transpose`. After transpose, **0** dimension mismatches remain.
- TACO-1 mapping: every kept box is class **1** (`litter`). Torchvision `num_classes = 2` (background 0 is not a waste class). Original category names are stored on each TACO-1 annotation for provenance.

## 5. Duplicates and splits

| Check | Result |
| --- | --- |
| Exact SHA-256 duplicate groups | 0 |
| Shared source-id groups | 0 |
| dHash Hamming ≤ 8 pairs (after EXIF transpose) | 0 |
| Split seed | 42 |
| Train / val / test images | **326 / 70 / 70** |
| Ratios | 0.700 / 0.150 / 0.150 |
| Train / val / test boxes | 1015 / 229 / 212 |
| Group leakage across splits | none |

These splits are **not** the TACO paper’s 4-fold 80/10/10 Mask R-CNN protocol. Do not compare mAP to that paper as if the data were the same.

Test ids are frozen in `ml/manifests/split_test_ids.json`. Do not use them for model selection or score-threshold tuning.

## 6. Distributions (usable 466 images, 1,456 boxes)

| Statistic | Value |
| --- | --- |
| Width min / p50 / max | 842 / 4032 / 6000 |
| Height min / p50 / max | 474 / 3120 / 4618 |
| Box area px min / p50 / max | 324 / 75,852 / 10,992,160 |
| Objects per image min / p50 / max / mean | 1 / 2 / 38 / 3.12 |

Most frequent original categories on the usable subset (not detector classes): Plastic film 181, Unlabeled litter 152, Other plastic wrapper 138, Cigarette 126, Other plastic 108, Plastic straw 88, Plastic bottle cap 73, Clear plastic bottle 61, Drink can 59, Broken glass 50. Full histogram: `dataset_stats.json`.

## 7. Visual inspection

Contact sheets with verified boxes (gitignored, regenerate with `prepare_dataset.py`):

- `data/cache/stage5/visualizations/sheet_small_objects.jpg`
- `data/cache/stage5/visualizations/sheet_large_objects.jpg`
- `data/cache/stage5/visualizations/sheet_multi_object.jpg`
- `data/cache/stage5/visualizations/sheet_cluttered.jpg`

These are real TACO JPEGs after EXIF transpose, not mock drawings.

## 8. Count reconciliation

```
1500 official images
- 1034 licence exclusions (715 null + 319 unspecified CC)
= 466 eligible
- 0 failed download
- 0 corrupt
- 0 empty/invalid boxes
= 466 usable

4784 official annotations
- 3328 on unused images
= 1456 usable boxes
1015 + 229 + 212 = 1456
326 + 70 + 70 = 466
```

Licence exclusions are counted once. Download failures were zero, so they are not a second subtraction.

## 9. Negative images and Indian roadside set

No licence-clear, human-verified **non-waste** photograph set was obtained. Unlabelled TACO URLs in `all_image_urls.csv` were **not** treated as negatives. See `STAGE5_DATA_PREPARATION.md` for the collection protocols. Those evaluation sets do not exist yet and were not fabricated.

## 10. Storage after Stage 5.2

| Item | Size (this machine) |
| --- | --- |
| Eligible JPEGs | 2.1 GB |
| Isolated `ml/.venv` | 896 MB |
| Manifests | 1.7 MB |
| Volume free | ~40.5 GiB (above 15 GiB floor) |
| FastAPI `backend/.venv` | unchanged; no torch there |

## 11. Stage 5.3 official-set expansion (v2)

| Field | Value |
| --- | --- |
| Zenodo | 10.5281/zenodo.3587843, v1.0, cc-by-4.0, TACO.zip 2,719,810,615 bytes, md5 `e9149407d883e21a8d224feef8210920` (metadata; archive not fetched) |
| Usable images / boxes | **1,500 / 4,784** |
| JSON license counts (unchanged strings) | null 715, `CC` 319, ODbL 466 |
| Split seed 42 | **1050 / 225 / 225** |
| Boxes | 3509 / 611 / 664 |
| JPEG bytes | ~4.42 GiB |
| Manifests | `ml/manifests/v2/` |
| Historical 466-image set | `ml/manifests/historical_stage52/` |
| Volume free after training | ~36 GiB (above 15 GiB floor) |

Count check: 1050+225+225=1500; 3509+611+664=4784.
