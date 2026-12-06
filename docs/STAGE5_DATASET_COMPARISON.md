# Stage 5.1 — dataset comparison

Date: 2 December 2026. No dataset file was downloaded in this stage. Counts below are those stated by the cited official paper, repository, or archive record. Where those sources disagree, both figures are kept. Fields not read in an official source are marked **unverified**.

Companion notes: `STAGE5_VISION_RESEARCH.md`, `STAGE5_MODEL_SELECTION.md`, `STAGE5_EXPERIMENTAL_PLAN.md`. Stage 0 inventory of TACO and AerialWaste remains in `DATASET_AUDIT.md`.

## 1. Recommendation

**Train (Stage 5.2, after approval):** official TACO only, after a per-image license filter, converting instance polygons to boxes, with **TACO-1** (single class `litter`) as the primary taxonomy.

**Optional ablation on the same images:** TACO-10, only if the official JSON, after the license filter, still has enough instances per retained class for a held-out test. Do not invent municipal stream names as classes.

**Do not mix into the TACO training set:** TrashNet, RealWaste, AerialWaste, MJU-Waste, or any auto-labelled Indian dump without a documented label map and a compatible license.

**Do not download in Stage 5.2 unless a later approval names the purpose:** AerialWaste (license conflict), pLitterStreet (13.7 GB images; dashcam domain), IURWDD (license unverified), IEEE DataPort 234-image set (login; auto-labels).

**Domain-shift evaluation, later:** a small consented local street set (not collected in 5.1). IURWDD only if a license file is read and allows academic detection research. pLitterStreet only if disk headroom is re-checked and the evaluation is labelled as vehicle-mounted South-East Asian streets, not Bengaluru citizen photos.

## 2. Comparison table

Storage sizes are archive sizes when an official record states them. Uncompressed size is **unverified** unless stated.

| Dataset | Official sources | Publication | License (as read) | Images | Instances | Classes | Annotation | Task fit | Capture | Ground vs aerial | Piles vs isolated | Negatives | Geography | Size | Imbalance | Citizen-phone fit | Train / redistribute |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TACO | [github.com/pedropro/TACO](https://github.com/pedropro/TACO), [tacodataset.org](http://tacodataset.org/), [arXiv:2003.06975](https://arxiv.org/abs/2003.06975), Zenodo [10.5281/zenodo.3587843](https://doi.org/10.5281/zenodo.3587843) | Proença and Simões, 2020 preprint | Toolkit MIT. Annotations CC BY 4.0 (site). **Each image has its own license** in the JSON; empty license defaults to CC BY 4.0 (site). Third-party mirrors may differ — do not use unofficial TACO | Paper: about **1,500** images. Repository states the set is growing. **Count the official JSON at download** | Paper: **4,784** annotations. Later mirrors differ — **unverified** until JSON count | **60** categories in **28** super-categories, plus unlabeled litter (paper) | COCO JSON, instance polygons | Detection and instance segmentation. Classification only after collapsing classes | Mostly mobile phones, outdoor, Flickr-hosted (paper) | Ground-level | In-context litter; not a pile-volume dataset | Not a clean-negative benchmark | Mixed outdoor; examples are not an Indian municipal sample (paper / Stage 0 audit) | Image bytes **unverified** (Flickr). Not downloaded | Authors describe class imbalance and unlabeled litter | Partial: phone photos of litter in context. Weak on large mixed Indian roadside piles | Academic use of annotations under CC BY 4.0. **Drop images with missing or incompatible licenses.** Trained weights are derived artefacts; keep out of git until the training-image license list exists |
| AerialWaste | Paper [10.1038/s41597-023-01976-9](https://doi.org/10.1038/s41597-023-01976-9); Zenodo v2 [7991872](https://zenodo.org/records/7991872); Zenodo v3 [12607190](https://zenodo.org/records/12607190) | Torres and Fraternali, *Scientific Data*, 31 Jan 2023 | **Conflict:** v2 record text CC BY (plus Google Earth terms on those tiles). v3 and project site CC BY-NC-ND 4.0 (`DATASET_AUDIT.md`) | Paper: **10,434** (3,478 positive, 6,956 negative). Site later **11,703**. Versions differ | Not an instance-detection count in the paper summary used here | Binary landfill presence; subsets with type or mask (audit) | Images + JSON metadata | Aerial presence / type. **Not** citizen-photo detection | Aerial and satellite, Lombardy campaigns | Aerial | Landfills, not roadside piles at street level | Yes, in the paper split | Lombardy, Italy. Public images **not georeferenced** (paper) | Multi-gigabyte; **not downloaded** | **Unverified** until a version is chosen | Poor | **Blocked** until one version and its license file are read. ND terms would forbid a trained derivative |
| TrashNet | [github.com/garythung/trashnet](https://github.com/garythung/trashnet) (MIT LICENSE file) | Thung and Yang, Stanford CS 229 project report (“Classification of Trash for Recyclability Status”) | Repository **MIT**. Whether MIT covers the Google Drive original ~3.5 GB zip as well as the git data is **taken as the authors’ repo license**; do not assume Hugging Face mirrors match the official 2,527 count | Official README: **2,527** | Image-level (one object per image in the collection protocol) | glass 501, paper 594, cardboard 403, plastic 482, metal 410, trash 137 | Folders of JPEGs, 512×384 resized set | Classification only | White posterboard, sunlight/room light, iPhone 7 Plus / 5S / SE (README) | Ground, studio | Isolated objects | No street negatives | Not stated as a city sample | Original ~3.5 GB on Drive (README). Resized zip in repo | trash class 137 vs paper 594 | Poor for roadside piles | Code and dataset in that repo under MIT. **Domain mismatch** rules it out of detector training |
| RealWaste | [github.com/sam-single/realwaste](https://github.com/sam-single/realwaste); UCI [10.24432/C5SS4G](https://doi.org/10.24432/C5SS4G); paper DOI [10.3390/info14120633](https://doi.org/10.3390/info14120633) | Single, Iranmanesh, Raad, 2023 | GitHub and IEEE DataPort text: **CC BY-NC-SA 4.0**. IEEE DataPort header also shows “Creative Commons Attribution” — **treat the 4.0 NC-SA statement on the GitHub/DataPort body as the dataset license** | **4,752** (UCI; class counts sum to 4,752) | Image-level | 9 materials: cardboard 461, food organics 411, glass 420, metal 790, miscellaneous trash 495, paper 500, plastic 921, textile 318, vegetation 436 | 524×524 RGB (UCI) | Classification | Whyte’s Gully landfill reception, Wollongong, NSW | Ground, landfill | Authentic items, not citizen street piles | Not a street-negative set | Australia | IEEE DataPort zip **656.65 MB** (record text) | Plastic 921 vs textile 318 | Poor for Ejipura citizen photos | **NC-SA**: non-commercial share-alike. Academic prototype may analyse; mixing into a deployed detector and redistributing weights needs a license review. **Not used for essential training** |
| pLitterStreet | Zenodo [10.5281/zenodo.8288500](https://doi.org/10.5281/zenodo.8288500); [github.com/gicait/pLitter](https://github.com/gicait/pLitter); [arXiv:2401.14719](https://arxiv.org/abs/2401.14719) | Mandhati et al., 2024 preprint | Third-party review and Zenodo open dataset; GitHub describes the dataset as open-source. **Exact SPDX string on the Zenodo record was not copied in this session — treat license as CC BY 4.0 only as reported by [waste-datasets-review](https://github.com/AgaMiko/waste-datasets-review); re-read Zenodo metadata before download** | Paper: more than **13,064** | Paper: nearly **78,333** litter instances and **768** trash-bin instances | Plastic-litter oriented; 4-class and 10-class splits exist in the annotation zip names. **Class names not fully enumerated in the abstract** | COCO JSON boxes | Detection | Vehicle-mounted GoPro, street-side, GPS-tagged video frames | Ground, dashcam / tuk-tuk | Includes roadside **piles** (GitHub: Mekong subset “contains only piles”) | **Unverified** | Thailand, Vietnam, Sri Lanka (named cities in GitHub) | `images.zip` **13.7 GB**; `annotations.zip` 8.8 MB (Zenodo) | **Unverified** beyond litter vs bins | Partial: urban roadside litter, but **not** handheld citizen composition. Consecutive video frames risk leakage | Open dataset. **Too large** for the 45 GiB free disk observed on 2 Dec 2026 if Docker/OSM remain. Optional later eval only |
| IURWDD | [github.com/asfakali/IURWDD](https://github.com/asfakali/IURWDD); Google Drive files linked from README | README BibTeX title: *IURWDD: Indian Urban and Rural Waste Detection Dataset and Benchmark* (2023). A separate SSRN record exists (DOI 10.2139/ssrn.4777240) — **not opened here** | **Unverified.** GitHub README has no LICENSE file in the fetch used here. A LinkedIn note of Indian copyright registration 19667/2022-CO/L is **not an open-data license** | README: **6,000** | README: **15,884** | 21 named classes (plastic carry, paper, paper_cup, plastic, plastic_coantainer, paper_cardboard, cigarette_packet, plastic_bottle, newspaper, thermocol, match_Box, metal, cloth, plastic_sack, medicine_wrapper, glass_bottle, glass, nylon, cotton, aluminium_foil, rubber) | README: LabelImg, Pascal VOC and YOLO. README also says “waste segmentation”. **LabelImg is a box tool; mask quality is unverified** | Detection if boxes are valid | Streets, parks, lawns; rain/sun; morning/evening/night; majority West Bengal (README) | Ground | Indoor and outdoor scenes claimed; pile vs object mix **unverified** | **Unverified** | India (West Bengal majority) | Drive size **unverified** | **Unverified** | Potentially closer than TACO geographically; still not Bengaluru-labelled | **Do not download** until a license allowing academic training is on file |
| IEEE DataPort “Indian Waste Image Dataset…” | [ieee-dataport.org/documents/indian-waste-image-dataset-for-multi-class-object-detection-and-instance-segmentation](https://ieee-dataport.org/documents/indian-waste-image-dataset-for-multi-class-object-detection-and-instance-segmentation) | DataPort record (created 4 Nov 2026 per page). **No journal paper opened** | DataPort header: Creative Commons Attribution. Login required to fetch files | Record: **234** photographs, Eluru, Andhra Pradesh | Auto-generated boxes/masks; instance count **unverified** | 15 primary / 25 fine classes (record) | COCO / YOLO / masks, produced by OWLv2, YOLOv8-World, SAM 2 (record) | Not gold-standard detection | Urban, semi-urban, roadside, institutional (record) | Ground | Dense piles claimed (record) | Unknown class present | Eluru, not Bengaluru | Zip **14.17 MB** (record) | Small-n | Geographic India, but **auto-labels are not human gold** | Login wall. **Not a training source.** Not a substitute for consented Ejipura photos |
| “Waste in the Wild” | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | No separately published dataset with that product name was verified. TACO’s site describes itself as waste in the wild. **Not a second corpus** |
| MJU-Waste v1 | Listed in [waste-datasets-review](https://github.com/AgaMiko/waste-datasets-review) as GitHub, MIT, 2,475 RGB-D pairs, indoor plain background | Primary paper **not opened in this session** | Review says MIT — **re-verify on the official repo before any use** | Review: 2,475 | Single class | 1 | RGB-D segmentation | Indoor bin-like objects | Indoor | Ground, studio/plain | Isolated | **Unverified** | **Unverified** | **Unverified** | n/a | Poor | Not used. Review figures only |
| RoLID-11K | Mentioned in the same review (Lincolnshire dashcam) | Primary paper **not opened** | **Unverified** | Review: 11,565 frames | One class `litter` | 1 | Boxes | Detection | 4K dashcam | Ground, vehicle | Small roadside litter | **Unverified** | UK | **Unverified** | **Unverified** | Dashcam, not citizen phone | **Not selected.** Paper not opened |

Hugging Face `garythung/trashnet` showing ~5,054 rows is a **mirror count**, not the official README’s 2,527. Do not treat the mirror as TACO or TrashNet official.

## 3. Domain mismatch

### 3.1 Isolated objects (TrashNet, MJU-Waste)

A bottle on a white board is not a mixed pile against an Ejipura kerb. Features that fire on clean backgrounds fail on occlusion, dirt, and bags. Combining TrashNet images with TACO boxes would require converting classification images into detection labels (full-frame boxes). That mapping is scientifically weak: the background distribution would dominate. **Rejected for training.**

### 3.2 Landfill reception (RealWaste)

RealWaste is closer to “authentic material” than TrashNet, but the camera is at a Wollongong landfill, classes are sorting streams, and the license is NC-SA. It does not label roadside accumulation for a supervisor. **Rejected for essential detection training.**

### 3.3 Aerial landfills (AerialWaste)

Nadir or oblique landfill tiles do not transfer to ground-level smartphone views. Public images have no coordinates and must not be drawn on a Bengaluru map (`DATASET_AUDIT.md`). License conflict plus ND terms. **Rejected. Do not download.**

### 3.4 Dashcam / vehicle-mounted (pLitterStreet, RoLID)

These are the closest *public* sets to “roadside litter in Asia” (pLitterStreet) but:

- camera height, motion blur, and repeating frames differ from a citizen standing over a pile
- 13.7 GB exceeds comfortable free disk on this MacBook Air alongside Docker and OSM
- consecutive frames from one drive leak across naive random splits

They may support a **labelled domain-shift experiment** later, not a silent mix into TACO.

### 3.5 TACO versus the product photo

TACO is still the best **licensed, instance-annotated, phone-captured, in-context** public set reviewed here. Limits, already in `AI_STRATEGY.md`:

- not Bengaluru
- not a pile-volume or severity label
- not a negative-image benchmark
- fine classes rare and ambiguous
- Flickr licenses must be filtered one by one

That is why TACO-1 is the primary head, and why a local evaluation set is required before any sentence about Indian roadside photographs.

### 3.6 Indian sets

IURWDD is geographically relevant on paper and has box formats, but **license unverified** and the segmentation wording conflicts with LabelImg. The 234-image IEEE set is auto-labelled and login-gated. Neither is a Stage 5.2 training source.

No public, license-clear, human-annotated **Bengaluru** citizen-waste set was found in this session. Absence of a file is not evidence that none exists; it is evidence that none was verified here.

## 4. Combining datasets

Combining is justified only with:

1. a written class map (source class → `litter` or a TACO-10 super-category)
2. compatible geometry (boxes or polygons, same coordinate convention)
3. compatible licenses for the **union** (NC or ND on any subset contaminates redistribution of weights)
4. split by **scene / video / Flickr id**, not by random file name
5. a statement of which test images came from which source

No pair of the rejected sets meets all five with TACO for essential training. The only combination authorized as a plan is:

- TACO images that pass the license filter
- optional later **evaluation** images that are never trained on (local consented set, and/or IURWDD/pLitterStreet if licensed)

Do not map TACO “Cigarette” to municipal “sanitary waste” or RealWaste “Vegetation” to “wet waste”. Those are different ontologies.

## 5. Negatives, leakage, near-duplicates

- TACO does not supply a verified clean-street negative class. Empty detections on TACO test images are not a false-positive rate on Bengaluru streets.
- Flickr and video sources produce near-duplicates. Stage 5.2 must group by source image id / video / perceptual hash **before** the split, then freeze train / val / test ids in a file. Related images of the same scene must not sit on both sides of the split.
- The application’s duplicate-complaint feature is separate (hash + optional embedding + human merge). Do not train the detector on complaint photographs.

## 6. What Stage 5.2 may download

Only after explicit approval:

1. Official TACO annotation JSON from the pedropro repository or the project’s documented channel.
2. Flickr (or listed) images **whose JSON license field is compatible**, logged in a dropped-image report (count dropped vs kept).
3. Nothing else in the first training run.

Raw files go to gitignored `data/raw/`. Checksums and the license tally go in the training report. Unofficial “TACO” zips from random Drive folders are out of scope.
