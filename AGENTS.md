# SwachhaSetu agent instructions

Work only in `/Users/koushikram/Documents/SwachhaSetu`. Do not create a nested project folder.

## Current application (D39)

The running product is the simple five-role workflow in `docs/DECISION_LOG.md` D39: citizen reports, supervisor accepts and assigns, worker cleans and uploads an after photo, driver collects, supervisor approves, citizen sees it cleaned. Staff, vehicles and jobs are real records (`cleanup_jobs`, `fleet_vehicles`, `vehicle_issues`). Do not show simulation labels, provenance, solver or model details to users. Keep each role's navigation to a few plain-language items. Reports are accepted anywhere in Bengaluru. Maps use OpenStreetMap tiles plus keyless Google Maps links; do not add a Google API key or billing unless the user asks. The end-to-end checks are `backend/tests/test_workflow.py` and `frontend/e2e/workflow.spec.ts`. The stage notes below describe the earlier research track and apply only when that code is touched.

## Stage gate

Stage 5.1 vision research is written in `docs/STAGE5_VISION_RESEARCH.md`, `docs/STAGE5_DATASET_COMPARISON.md`, `docs/STAGE5_MODEL_SELECTION.md`, and `docs/STAGE5_EXPERIMENTAL_PLAN.md`. Stage 5.3–5.6 detector work is in `docs/STAGE5_BASELINE_TRAINING.md`, `docs/STAGE5_MOBILENET_TRAINING.md`, `docs/STAGE5_COMPARATIVE_ANALYSIS.md`, and `docs/STAGE5_FROZEN_TEST_EVALUATION.md`. Stage 5.7 local FastAPI advisory wiring is in `docs/STAGE5_FASTAPI_INTEGRATION.md`. Stage 5.8 supervisor/citizen analysis UI is in `docs/STAGE5_FRONTEND_AND_E2E.md`. Stage 6 disruption recovery is in `docs/STAGE6_DISRUPTION_RECOVERY.md`. Stage 6.1 stabilization is in `docs/STAGE6_STABILIZATION.md`. Stage 6.2 browser regression closure is in `docs/STAGE6_BROWSER_REGRESSION_CLOSURE.md`. Stage 7 evidence and duplicates is in `docs/STAGE7_EVIDENCE_AND_DUPLICATES.md`. Stage 8.1 deployment writings are in `docs/STAGE8_DEPLOYMENT_READINESS.md` and related Stage 8 files. Academic hosting comparison is in `docs/STAGE8_ACADEMIC_HOSTING.md` (D37). Stage 8.3 Configuration 3 preparation is in `docs/STAGE8_3_DEPLOYMENT_PREPARATION.md` (D38). Do not provision Vercel, Render, EC2, or hosted Supabase, reopen the frozen test set, install Ultralytics, or enable billing unless the user explicitly authorizes that step. Do not treat the Ejipura text extract as a page-verified PDF import. The binary retrieval remains blocked. The road graph used for routing is synthetic unless a later run stores an OpenStreetMap extract with its own checksum. Photographs, overlays, and checkpoints stay gitignored. Do not commit those files.

The 17-step demonstration in `docs/PROJECT_SPECIFICATION.md` was the research-track acceptance path. D39 replaces it for the application.

## Identity

Use the name SwachhaSetu and the Kannada name ಸ್ವಚ್ಛ ಸೇತು. The tagline is "Connecting citizens. Creating cleaner cities." Never present the prototype as an official municipal system. Never use government logos.

## Evidence

- Do not invent statistics, citations, journal quartiles, ward polygons, worker names, or vehicle counts.
- Historical 2017 counts are calibration records. They are not today's attendance or fleet.
- Simulated rows carry provenance `synthetic_simulation` and a visible simulation label.
- If a source is blocked, record the error once. Do not bypass HTTP 403 or a missing license.
- Solver execution failure and mathematical infeasibility are different statuses. Neither is a successful plan.
- A mandatory task that is omitted makes the schedule infeasible. Listing it as unserved does not make that plan a success.

## Optimization and AI

- Sanitation workers and cleanup teams are planned with vehicles, not after them.
- Primary auto-tipper routes and secondary compactor hauls are separate assignments.
- Team size comes from the supervisor's confirmation plus a documented assumption file. Do not cite an official staffing standard that was not read.
- The essential vision task is lightweight litter/waste object detection. Predictions are advisory. They do not set kilograms or staffing.
- Duplicate complaints are candidates. A person approves a merge.

## Data and secrets

Raw downloads belong in `data/raw/`, which is gitignored. Do not commit `.env` files, service-role keys, photographs, model weights, or unresolved municipal PDFs. Schema changes go in Supabase SQL migrations when implementation starts. Do not add Alembic.

## Design references

Follow `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, `docs/OPTIMIZATION_MODEL.md`, `docs/AI_STRATEGY.md`, and `docs/SECURITY_AND_PRIVACY.md`. If a document and the code disagree during implementation, stop and update the decision log rather than silently changing the research design.
