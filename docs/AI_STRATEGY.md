# AI strategy

One ground-level model is essential. Training and benchmarking wait for Stage 5. This document selects the task. It does not report an accuracy number.

## Selected task

Lightweight object detection of litter or waste objects in a citizen photograph.

Why this task:

- TACO publishes instance outlines, so bounding boxes can be derived without a new labelling scheme. The paper's count is about 1,500 images and 4,784 annotations ([arXiv:2003.06975](https://arxiv.org/abs/2003.06975)).
- Detection can be evaluated with precision, recall, F1, and mAP.
- A presence classifier would need a credible set of non-waste images. TACO is a litter collection. A negative corpus was not verified in Stage 0, so presence classification is not the essential task.
- Instance segmentation uses the same outlines and is heavier to train on this Mac. Boxes answer the operational question, which is whether recognizable waste is visible and where it is in the frame. Segmentation can be reconsidered only after the detector is evaluated.
- Severity, volume, and weight are not labels in TACO. They are not model outputs.

Class policy at training time, after the official JSON is counted:

- Start with one class, `litter`, if the official counts confirm the imbalance the authors describe.
- Use a small super-category set, following the authors' TACO-10 grouping, only if each retained class has enough instances for a held-out test.
- Do not invent municipal stream names as detector classes. Wet, dry, sanitary, special care, and construction debris are supervisor fields.

## What the model must not do

- Estimate kilograms or volume.
- Set team size or vehicle type.
- Decide that a dump is illegal.
- Identify hazardous composition.
- Approve a complaint or dispatch a worker.

Every prediction stores model version, input image id, class list, score, timestamp, and review status. A score is not described as a calibrated probability unless a calibration check is later reported. Uncertain and special-care cases go to the supervisor.

CPU inference must work. MPS may be used when a tested PyTorch build on this Mac matches CPU results on a fixed image batch.

## Datasets

TACO is the training source if each selected image license allows research use. Annotations are described by the project as CC BY 4.0. Images keep individual licenses. Stage 5 drops images with a missing or incompatible license and records how many were dropped.

TACO does not supply clean negatives, large mixed piles, severity, or Indian street validation. A local validation set is required before any sentence about Bengaluru photographs:

- Consent for public-street photographs.
- No identifiable people and no private property without permission.
- No hazardous sites.
- Labels limited to waste visible, waste not visible, and uncertain, plus a note when the detector's boxes are obviously wrong.
- Two annotators on a subset, with agreement reported.
- This set is a domain-shift report. It is not mixed into the TACO test split.

AerialWaste stays extended. Version 3 states CC BY-NC-ND 4.0 while version 2 stated CC BY. Neither archive is downloaded until that conflict is resolved. Public images have no coordinates and will not be placed on a Bengaluru map.

No public Bengaluru daily demand series was found. Forecasting is extended and is not part of the essential model.

## Duplicate images

Duplicate detection is supporting, not the essential model.

- PostGIS distance and a time window propose spatial-temporal candidates.
- Incident status separates an open incident from one that was closed after verified cleanup.
- Perceptual hash measures pixel-level near-duplicates.
- A pretrained embedding is added only if a labelled pair set shows a gain. It is a different signal from the hash.
- The evaluation set, when built, includes pairs of the same pile from different angles. If the hash misses them, the report says so. Spatial candidates remain for the supervisor.
- A merge requires supervisor approval. Each citizen complaint keeps its own history.
- A new report after confirmed cleanup is a recurrence candidate, not an automatic duplicate of the closed incident.

## Evaluation, later

Held-out TACO split written before training. Report precision, recall, F1, confusion behaviour for the chosen classes, mAP at the usual detection threshold used by the chosen tool, CPU latency per image, and the local-photo domain gap. Do not publish a Bengaluru accuracy from the TACO test split.
