# SwachhaSetu agent instructions

Work only in `/Users/koushikram/Documents/SwachhaSetu`. Do not create a nested project folder.

## Stage gate

Stage 4 complaint capture is the current baseline. Do not start Stage 5, train a vision model, install PyTorch, download TACO or AerialWaste, create a hosted Supabase project, create AWS resources, or enable billing unless the user explicitly authorizes that step. Do not treat the Ejipura text extract as a page-verified PDF import. The binary retrieval remains blocked. The road graph used for routing is synthetic unless a later run stores an OpenStreetMap extract with its own checksum.

The authoritative end-to-end test is the 17-step demonstration in `docs/PROJECT_SPECIFICATION.md`. Later stages implement that path in order. Do not add dashboards ahead of it.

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
