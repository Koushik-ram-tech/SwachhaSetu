# Stage 5.1 — computer vision research

Date: 2 December 2026. Status: research and planning only. No dataset download, no weight download, no training, no application or schema change.

This note defines the vision problem for SwachhaSetu (ಸ್ವಚ್ಛ ಸೇತು). Dataset tables live in `STAGE5_DATASET_COMPARISON.md`. Architecture choice lives in `STAGE5_MODEL_SELECTION.md`. Training, evaluation, hardware, and the Stage 5.2 checklist live in `STAGE5_EXPERIMENTAL_PLAN.md`.

The essential task remains the one already selected in `AI_STRATEGY.md`: lightweight object detection of litter or waste objects in a citizen photograph. Predictions are advisory. They do not set kilograms, team size, or dispatch.

## 1. Actual computer vision problem

SwachhaSetu receives a private JPEG of accumulated roadside waste, submitted by a citizen together with a location. A supervisor later reviews the complaint. The 17-step demonstration in `ARCHITECTURE.md` requires step 6 to run a waste-object detector and store an advisory prediction before step 7 (human verification) and step 8 (human confirmation of team size, duration, equipment, and vehicle need).

The operational question the detector can honestly try to answer is:

> Are there recognizable waste objects in this photograph, and where in the frame are they?

It cannot honestly answer, from a single uncalibrated smartphone image:

- exact mass in kilograms
- volume in litres or cubic metres
- how many pourakarmikas are required
- which vehicle type or capacity is required
- whether the dump is illegal
- hazardous composition
- whether the complaint should be verified, rejected, or dispatched

Those quantities are not labels in the datasets reviewed here. Depth, camera pose, object density, occlusion, and bagging are unknown. Stage 4 already stores optional kilograms only when a supervisor types them, and only on `optimization_demands` with provenance `supervisor_confirmed`. Vision must not fill `collection_tasks.estimated_quantity`.

### 1.1 Task inventory

| Candidate task | What a model would output | Support from reviewed datasets | Stage 5 decision |
| --- | --- | --- | --- |
| Waste object detection (boxes) | Class (or single `litter` class), box, score | TACO instance outlines convert to boxes (paper: ~1,500 images, 4,784 annotations). pLitterStreet has COCO boxes (paper: more than 13,064 images). | **Essential task.** Train on license-filtered official TACO. |
| Waste presence (image-level yes/no) | Binary label | TACO is a litter collection, not a balanced negative corpus (`AI_STRATEGY.md`). AerialWaste has negatives, but they are aerial Italian landfills, not citizen street photos, and the archive license is unresolved. | Not the essential model. A detector score threshold is not a calibrated presence classifier. |
| Material / stream classification | Plastic, paper, wet, dry, sanitary, C&D, … | TrashNet and RealWaste are classification of isolated or landfill items. TACO fine classes are imbalanced and visually ambiguous (authors). Municipal wet/dry/sanitary/special-care/C&D names are supervisor fields, not detector classes. | Out of essential scope. Do not invent municipal stream names as classes. |
| Instance or semantic segmentation | Pixel masks | TACO supplies instance polygons. Mask training is heavier on this Mac. Boxes already answer “visible waste, where”. | Deferred until a detector is evaluated. |
| Visible extent estimation | Pixel area, relative coverage | Masks or boxes give pixel area. Pixel area is not mass or volume. | Optional diagnostic only. Never map to kg or staff. |
| Non-waste / off-topic rejection | Reject empty streets, selfies, documents | No verified dedicated negative set of Indian street photographs. | Supervisor handles rejection. Optional later negative set with consent. |
| Mixed and uncertain waste | Ambiguous bags, unlabeled litter | TACO includes an “unlabeled litter” category and notes class ambiguity. | Collapse to `litter` (TACO-1) or keep an `uncertain` review flag in the application, not a fabricated material class. |
| Duplicate-image detection | Near-duplicate of another complaint photo | Perceptual hash and embeddings are supporting signals (`AI_STRATEGY.md`). | Not the essential model. Merge stays human. |

### 1.2 Domain of the photograph

Target images are ground-level, citizen smartphone photographs of accumulated roadside waste in an Indian urban setting (research extent around historical Ejipura, not an official Ward 148 polygon). Typical properties, inferred from the product design rather than from a local labelled set that does not yet exist:

- mixed piles, bags, and scattered objects
- occlusion, dirt, vegetation, parked vehicles, and people who must not be identified
- uncontrolled lighting
- no camera calibration
- private storage in `complaint-photographs` after decode, re-encode, and EXIF strip

Public training images that match this domain only in part. That mismatch is analysed in `STAGE5_DATASET_COMPARISON.md`.

## 2. What literature already covers

Garbage and litter detection is not a novel computer vision problem. Inspected sources include:

- Proença and Simões, *TACO: Trash Annotations in Context for Litter Detection*, arXiv:2003.06975 (2020 preprint). Ground-level litter, instance segmentation, TACO-1 and TACO-10.
- Torres and Fraternali, AerialWaste, *Scientific Data*, DOI 10.1038/s41597-023-01976-9. Aerial/satellite landfill imagery, Lombardy.
- Thung and Yang, TrashNet, Stanford CS 229 project and [github.com/garythung/trashnet](https://github.com/garythung/trashnet). Isolated objects on a white posterboard.
- Single, Iranmanesh, and Raad, RealWaste, *Information* 2023, DOI 10.3390/info14120633; UCI DOI 10.24432/C5SS4G. Landfill reception classification.
- Mandhati and co-authors, *pLitterStreet: Street Level Plastic Litter Detection and Mapping*, arXiv:2401.14719. Vehicle-mounted street litter mapping.
- Routing and workforce papers listed in `RESEARCH_MATRIX.md` (Hashemi-Amiri, Zhao, Negreiros Gomes, Parsons, Priyadarshi, Hess). Those papers do not substitute for a detector, and TACO/AerialWaste do not substitute for an operations plan.

No inspected source claims that a detector may set workforce size or vehicle capacity from one photograph. Shwetmala, Chanakya, and Ramachandra quantify unauthorized dumps around Bengaluru as a field study, not as a trained citizen-photo detector (`RESEARCH_GAP.md`).

A sentence of the form “this project invents garbage detection” is not supported.

## 3. Research contribution that can be claimed later

The candidate contribution, already written in `RESEARCH_GAP.md`, is verification-aware coordination of sanitation workforce and heterogeneous vehicles under dynamic citizen-generated cleanup demand. Vision is a component of that workflow, not the claim.

What can be evaluated, after Stage 5.2 and later stages, without fabricating a vision gap:

| Claim | Can it be supported? | What would support it |
| --- | --- | --- |
| A license-filtered TACO detector produces boxes and scores on a held-out TACO split | Yes, as a methods result | Precision, recall, F1, mAP50, mAP50–95, latency, model size |
| Those TACO scores equal Bengaluru accuracy | No | Forbidden. Requires a separate local evaluation set |
| Predictions are stored and shown to a supervisor without changing complaint status | Yes, as a system result | Stage 4 states unchanged; `image_predictions` advisory |
| Human verification remains required | Yes, by design | Code and tests, not a metric |
| Detection quality improves planner quality | Only as an ablation after Stage 6 | Same scenario with/without the detector, identical verification rules unless verification is the experimental variable (`EXPERIMENTAL_METHODOLOGY.md`) |
| Detection estimates kg or staff | No | Not labelled; not claimed |

Falsifiers already listed in `RESEARCH_GAP.md` concern planning, not mAP. A weak detector does not falsify the coordination claim if the supervisor still verifies. A detector that silently verifies complaints would violate the research design.

## 4. Application integration (design only)

Stage 4 already exists. Integration is deferred to a later implementation stage after training. This section is a design constraint, not a schema change.

### 4.1 Where inference runs

FastAPI owns vision (`ARCHITECTURE.md`). The browser does not download weights. The API already reads private objects from `complaint-photographs` with the service-role key after JWT, role, and row checks. Inference must use the same path: the worker process loads bytes that the API is already authorized to read. Signed URLs stay short-lived and are not a training corpus.

### 4.2 When it runs

Demonstration step 6 is after photograph storage and before supervisor verification. A failed inference must not block complaint `submitted`. Store an `inference_failed` (or equivalent) prediction row with the error class, and leave the complaint in its Stage 4 state. The supervisor still reviews the photograph.

### 4.3 What is stored

`DATA_MODEL.md` already names `image_predictions`. When a migration is later authorized, each row should record at least:

- complaint image id (not a public URL)
- model name, architecture, weight checksum, training run id, class list
- boxes or a serialized prediction payload
- per-box scores (not described as calibrated probabilities unless a calibration study is reported)
- inference device (`cpu` or `mps`), latency, timestamp
- review status: `unreviewed`, `accepted`, `corrected`, `rejected_as_noise`

Human corrections are a separate payload. They do not silently overwrite the model output. Both remain in the audit trail.

### 4.4 What the supervisor sees

Overlay or list of boxes, class, score, model version, and a plain-language note that the result is advisory. Uncertain cases (low score, empty detection on an image the citizen described as waste, or many overlapping boxes) are highlighted for review. The supervisor’s verify / reject / needs_clarification / cleanup-task actions stay the only status writers.

### 4.5 What the model must not do

- auto-verify or auto-reject a citizen
- auto-create a cleanup task
- write kilograms, team size, vehicle type, or `collection_tasks.estimated_quantity`
- dispatch workers
- merge duplicate complaints
- bypass Stage 4 authorization (citizen isolation, ward scope, worker/driver 403, photograph size and type limits, daily cap)

### 4.6 Failure and audit

Timeouts, OOM, corrupt JPEG after the Stage 4 decode path, and missing weights are failures, not “no waste”. Log them. CPU inference must work even if MPS is available (`AI_STRATEGY.md`). MPS may be used only after a fixed-image batch matches CPU outputs within a documented tolerance.

## 5. Risks and limitations (vision problem)

- Public datasets under-represent Indian accumulated roadside piles photographed by citizens.
- TACO class imbalance and “unlabeled litter” make fine-grained material heads unreliable.
- A high TACO mAP can coexist with poor local photographs; the report must say so.
- Pixel coverage is not mass.
- People may appear in street photos; Stage 4 already strips EXIF. The detector must not be used for person identification. Training images with identifiable people, if present in a public set, follow that set’s license and are not a biometric system.
- AGPL detection libraries would constrain how FastAPI is distributed; see `STAGE5_MODEL_SELECTION.md`.

## 6. Stage 5.1 outcome

The computer vision component is an advisory litter detector, trained later on license-filtered official TACO, evaluated on a frozen TACO test split and, separately, on any legally collected local photographs. It assists supervisors. It does not replace them. It is not the research novelty.

Stop. Stage 5.2 (download, license filter, training) requires explicit user approval.
