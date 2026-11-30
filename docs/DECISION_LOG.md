# Decision log

Dates are 1 December 2026 unless noted.

## D1. Workspace

The project stays in `/Users/koushikram/Documents/SwachhaSetu`. No nested repository.

## D2. Pilot

Historical BBMP Ward 148, Ejipura, January 2017, is the pilot because it is the only one of Wards 117, 147, and 148 whose microplan text was retrieved. Ward 117 and Ward 147 street-map files are listed and were not opened. Their microplan PDFs were not in the index excerpts returned this session.

## D3. Figures stay unresolved

The text extract's ward summary and its 20 block sheets disagree. Implementation imports both and flags `text_extract_unreconciled`. It does not invent blocks 21 and 22, and it does not choose between two and three compactors. The binary PDF returned HTTP 403, so there is no checksum or page number.

## D4. No official polygon

No sourced ward polygon was opened. Stage 1 stores `geometry_type = none`. An approximate polygon will not be drawn from memory.

## D5. Sanitation teams are essential

Sweepers and cleanup teams are decision variables. Vehicle crews are a second decision. A task that needs both is served only when the people and the vehicle overlap for the service interval.

## D6. Secondary haul is essential and separate

Auto-tipper unloading creates a compactor task. Full two-echelon optimization remains extended. A mandatory haul that cannot move makes the schedule infeasible.

## D7. Vision task

The essential model is a lightweight litter/waste object detector trained later from TACO boxes. Presence classification was not selected because a negative-image corpus was not verified. Severity, forecasting, and AerialWaste are extended. AerialWaste is also blocked by a license conflict.

## D8. Duplicates

Supporting feature. Perceptual hash and embeddings are different signals. A supervisor merges. Recurrence after cleanup is not an unresolved duplicate.

## D9. Validator

Six outcomes are defined in `OPTIMIZATION_MODEL.md`. Solver `execution_failure` is not mathematical infeasibility. Only two outcomes can be approved.

## D10. Licenses

Gitignore does not grant a license. OpenCity microplans have no stated license. Raw files and derived redistributable datasets stay out of Git while permission is unresolved. OSM use follows ODbL.

## D11. Baselines

Baseline D is a full re-solve and is meant to be strong. The project will not claim to outperform Zhao and co-authors' QLHPSO.

## D12. Stack

Unchanged: React, TypeScript, Vite, Tailwind, Leaflet, FastAPI, Supabase PostgreSQL with PostGIS, Auth, private Storage, RLS, OR-Tools, and PyTorch. SQL migrations are the schema history. Local Supabase first. No billing and no hosted project until a separate approval.

## D13. Stage 0 stop line

Application code, dependency installation, Docker, hosted Supabase, model training, and large downloads were not done.
