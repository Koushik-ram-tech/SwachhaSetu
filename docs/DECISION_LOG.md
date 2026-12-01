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

Application code, dependency installation, Docker, hosted Supabase, model training, and large downloads were not done during Stage 0. Stage 1 was authorized afterwards.

## D14. Eventual AWS deployment, decided during Stage 1

The application stack stays React, TypeScript, FastAPI, Supabase PostgreSQL, PostGIS, Supabase Auth, Supabase Storage, OR-Tools, and PyTorch. AWS is the intended Stage 8 host. Supabase is not replaced by Amazon RDS or Cognito.

Stage 8 target, after a separate approval and a written cost estimate:

- Amazon EC2 for the containerized application.
- Amazon VPC and security groups.
- AWS IAM with least privilege.
- Amazon EBS for server disk that must persist.
- Amazon ECR when a private image registry is justified.
- Amazon CloudWatch for logs and health.
- AWS Budgets for cost alerts.
- Terraform for infrastructure.
- GitHub Actions for CI/CD.
- Docker images for the web and API processes, including ARM64 and AMD64.
- Nginx or Caddy for reverse proxy and HTTPS.
- Hosted Supabase for the database, Auth, private Storage, and authorized Realtime.

Amazon S3, CloudFront, and Route 53 stay unused unless a later note justifies them. Kubernetes is not part of the design.

Stage 1 does not create AWS accounts, IAM users, keys, instances, or hosted databases, and it does not enable billing. Local Supabase remains the development system of record. Hosted demonstration data stays synthetic. Development accounts and Studio stay off the public internet.

## D15. Stage 1 complaint tests

Cross-user isolation is tested on `profiles`. A full complaint table waits for Stage 4. Complaint-row RLS is not marked passed in Stage 1.

## D16. Local Supabase CLI 3.4

`supabase init` wrote `supabase/config.jsonc`, not `config.toml`. The running local Auth service signs access tokens with HS256. The API accepts HS256 with the local JWT secret and ES256 or RS256 through the Auth JWKS endpoint. It rejects the `none` algorithm, a bad signature, expiry, and the wrong issuer or audience.

## D17. Stage 2 historical import and simulated day

The Ejipura PDF was requested once more on 1 December 2026 and returned HTTP 403. That retrieval is stored as an import run with status `blocked`. It is not a successful import.

The audited text extract is imported as `official_historical` with verification `text_extract_unreconciled`. Twenty block rows are stored. Their household counts sum to 12,801. Blocks 21 and 22 are not created. Only the two auto-tipper registrations and three compactor registrations retained in `DATASET_AUDIT.md` are stored. The summary cells are stored beside those rows, and the disagreements stay in `data_discrepancies` with status `unresolved`.

The simulated working day uses assumption set `stage2-demo-1`: four pourakarmikas, two auto-tippers, one compactor, and no kilogram estimate from household counts. That roster is not a resolution of 22 versus 20 vehicles or 165 sweepers. Facilities are synthetic and are not named Bengaluru plants. Collection-block geometry stays null.

## D18. Stage 3 road graph, demand, and sequential solver

The study extent is the OpenStreetMap Nominatim place box for Ejipura (place id 252700449, node 429921855): south 12.9352450, west 77.6174776, north 12.9552450, east 77.6374776. It is a locality box, not an official ward polygon.

A bounded Overpass request to overpass-api.de timed out after 25 seconds. One request to overpass.kumi.systems returned HTTP 504. No road extract was stored. Routing uses a 7-node hand-checked digraph or a 16-node synthetic grid inside that box. Neither is the Bengaluru road network.

Travel time uses a simulation speed of 30 km/h, so one minute is 500 metres. There is no live traffic model. Unreachable pairs stay absent from the matrix. They are not replaced by a large finite cost.

Wet and dry waste use separate auto-tipper tours. A vehicle unloads only at the transfer node, and the load is reset only there. Secondary haulage cannot start before that unload. The coordinated plan is sequential CP-SAT, then routing, then a compactor assignment. It is not claimed to be jointly optimal.

Pilot demand is assumption `stage3-pilot-1`: 100 kg and 15 minutes per synthetic collection task. That quantity is not derived from the 2017 household counts. `collection_tasks.estimated_quantity` stays null.

Historical routes were not available, so Baseline A is a synthetic fixed order. On the hand-checked instance, Baseline A, Baseline B, and the proposed method all validated as `feasible` with the same 17,500 m primary and 12,500 m secondary distance. That tie is not evidence that the methods differ. The shortage instance validated as `infeasible_problem`.

## D19. Stage 3.1 roads, synchronization, and approval

The failed Overpass endpoints were not requested again. On 1 December 2026 a BBBike city extract URL for Bengaluru returned HTTP 404. The BBBike city index lists New Delhi and does not list Bengaluru. Geofabrik's India extract redirected to `india-261129.osm.pbf` with Content-Length 1,718,626,461 bytes. That file was not downloaded. A custom BBBike extract at https://extract.bbbike.org/ asks for an email address. No address was submitted. The real road network stays blocked. A local OSM XML importer in `backend/app/stage3/osm_import.py` can read a file placed at `data/cache/stage3/` without a further network request. Until such a file is stored, routes use the labelled synthetic graph and are not drawn as road-following lines on map tiles.

Vehicle-required cleanups are inserted into a crewed route and given the same service interval as the required pourakarmikas. Compactor trips keep the previous ending location and record empty repositioning. Metric version 2 is stored beside the older field-service ratio. Approval compares the plan hash with `scenario_input_fingerprint`, which reads live attendance, shifts, crews, vehicles, facilities, demands, tasks, locations, and requirements. Editing only `scenario_input_snapshots` does not make a plan stale.

The hand-checked distance tie was rerun and still holds. On a synchronized-cleanup instance the baselines miss the mandatory cleanup, so their shorter distance is not an improvement. On the pilot, Baseline B and the proposed method both served every task at 18,930 m primary and 4,332 m loaded secondary. Baseline A served the same tasks at 33,459 m.

## D20. Stage 3.2 imported road extract

A BBBike OSM XML extract was placed at `data/cache/stage3/ejipura.osm` on 1 December 2026. It is 16,639,745 bytes. SHA-256 `514a7fa00ed0b155e6394a86b4821d8307955e247bb212c9d86f8fa0b3717b7e`. The file bounds are south 12.932, west 77.613, north 12.958, east 77.642. The research extent is unchanged. Neither box is an official ward boundary.

The drive graph keeps 4,651 nodes and 10,193 directed edges. Footways, paths, steps, tracks, construction, private roads, and prohibited motor access are excluded. Six turn restrictions are counted and not enforced. This extract has no `junction=roundabout` tag. One-way roads, including a roundabout tag when present, stay directed. Contributor usernames are not copied into the graph. Travel time uses 30 km/h where maxspeed is absent. It is not live traffic.

Synthetic benchmarks stay on their own graphs. Scenario `ops-road-demo` snaps simulated tasks to accessible nodes in the largest strongly connected component. On that scenario the proposed method validated as `feasible` with primary distance 2,602 m and loaded secondary distance 1,785 m. Baseline A and Baseline B missed the mandatory cleanup, so their 2,364 m primary distance is not an improvement. The earlier synthetic experiment numbers are unchanged.

## D21. Stage 4 complaints and private photographs

Citizen reports are research records. They are not 1533 filings. The Nominatim Ejipura box is stored as `in_research_extent` only. A supervisor must assign a ward. Photographs never set kilograms, team size, or dispatch. Optional kilograms, if typed by a supervisor, go to `optimization_demands` and leave `collection_tasks.estimated_quantity` null. Duplicate-candidate storage exists and is unused. Vision training is not part of this stage.

The API owns Storage I/O. The frontend never receives the service-role key. Creating a verified cleanup task is allowed to stale an approved plan because the scenario inputs changed. Replanning remains Stage 6.
