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

## D22. Stage 5.1 vision research (2 December 2026)

The essential task stays advisory litter object detection. It does not estimate kilograms, staff, or vehicle capacity. Training data, when Stage 5.2 is approved, is official TACO after a per-image license filter, with TACO-1 as the primary head. TrashNet, RealWaste, and AerialWaste are not mixed into that detector. AerialWaste remains blocked on the version license conflict. IURWDD is unused until a license file is read. pLitterStreet is not downloaded on this 16 GB / 45 GiB-free Air for the first run.

The accuracy-reference architecture is torchvision Faster R-CNN ResNet-50 FPN. The lightweight candidate is torchvision Faster R-CNN MobileNetV3-Large FPN. Do not call the candidate improved until TACO-1 experiments say so. Ultralytics YOLOv8 is not the default because AGPL-3.0 would couple FastAPI distribution. No weights or datasets were downloaded in Stage 5.1. Application code and schemas were not changed.

## D23. Stage 5.2 TACO-1 preparation (2 December 2026)

Official TACO `annotations.json` at git `70479ad9adc3da971a8ae75ac97eb1026910eec7`, SHA-256 `812c2e3f0d336b437f276597715de2abb08bb8a641599c45f593d233ec66457b`, 1,500 images and 4,784 annotations, matches the paper counts. Unofficial JSON was not used. Photograph `license` null (715) and unspecified `CC` (319) are excluded. 466 OpenLitterMap ODbL images were downloaded (0 failures, ~1.91 GiB). TACO-1 grouped split seed 42 is 326/70/70. Torch 2.15.0 and torchvision 0.29.2 are in `ml/.venv` only. Dummy Faster R-CNN forward+backward passed on CPU and MPS. FastAPI and complaint schemas were not changed.

## D24. Stage 5.3 first stop before fitting (2 December 2026)

ODbL 1.0 section 2.4 does not license copyright in individual photographs. OpenLitterMap terms license geographic fields under ODbL, not JPEG copyright. TACO’s `"ODBL (c) OpenLitterMap & Contributors"` image tag is therefore not, by itself, a photograph permission. Missing JSON licences are still not treated as CC BY 4.0. The token `"CC"` remains an incomplete SPDX field. This stop used only those JSON fields. It was revised in D25 after Zenodo and the paper were read as primary sources.

## D25. Stage 5.3 research-use of official TACO (2 December 2026)

Zenodo record 10.5281/zenodo.3587843 publishes TACO v1.0 (`TACO.zip`, CC BY 4.0, object-detection training purpose). arXiv:2003.06975 states that all images are under free copyright licences. Those sources support **local non-commercial academic fitting** of the official reviewed 1,500-image set. Original JSON `license` strings stay as `null`, `"CC"`, or ODbL; they are not rewritten as CC BY 4.0. Indian Copyright Act s.52(1)(a)(i) is supporting context, not a blanket exemption. Photograph redistribution, public model deployment, and commercial use remain unauthorized. `TACO.zip` was not downloaded; per-image hosts were used to keep the 15 GiB free-disk floor. Historical Stage 5.2 manifests remain under `ml/manifests/historical_stage52/`.

## D26. Stage 5.3 Faster R-CNN baseline measured (2 December 2026)

Torchvision Faster R-CNN ResNet-50 FPN with COCO V1 weights was trained on TACO-1 v2 (1050/225/225, seed 42) on Apple MPS. Smoke and one-epoch pilot passed. Full training early-stopped at epoch 12; best val mAP50–95 **0.4021** at epoch 7 (AP50 0.6033). Test set unused. MobileNetV3 not trained in this decision. App and schemas unchanged. Checkpoints gitignored. See `STAGE5_BASELINE_TRAINING.md`.

## D27. Stage 5.4 MobileNetV3-Large FPN measured (3 December 2026)

Faster R-CNN MobileNetV3-Large FPN (not the 320 FPN variant) was trained on the same TACO-1 v2 manifests and knobs as the ResNet-50 baseline. ResNet checkpoints were left unchanged. Best val mAP50–95 **0.3247** at epoch 14 (AP50 0.5014); early stop at epoch 19. Small-object AP **0.0005** (worse than ResNet 0.0111). On the same 225 val images, CPU median latency 165 ms vs 499 ms and MPS 76 ms vs 298 ms. This is not a deployment selection. Test unused. See `STAGE5_MOBILENET_TRAINING.md`.

## D28. Stage 5.5 val comparison and intended detector (3 December 2026)

Checkpoints and TACO-1 v2 train/val hashes were re-verified. Val metrics recomputed and match Stage 5.3/5.4. ResNet-50 FPN remains stronger on mAP50–95 (0.402 vs 0.325) and recall @ 0.5 (0.637 vs 0.468). MobileNet has fewer false positives and lower latency. For citizen-photo assistance that prefers missed-litter over extra boxes, the **intended advisory detector is ResNet-50 FPN** at display threshold 0.50 with an uncertain band 0.25–0.50. The frozen test set was not opened. FastAPI was not changed. See `STAGE5_COMPARATIVE_ANALYSIS.md`.

## D29. Stage 5.6 frozen test (3 December 2026)

Protocol SHA-256 `b0fb5c711a9b8f5099b2cbc0d7d68eeb5c69caa4f7a818f8eda3009b70856956` was locked before opening `taco1_test.json`. Test identity: 225 images, 664 boxes, COCO SHA-256 `a2e898d9…`, no split leakage. ResNet-50 FPN test mAP50–95 **0.3901**, recall @ 0.50 **0.608**; MobileNet **0.3050** / **0.455**. Val-to-test mAP drops were 1.19 and 1.97 pp. ResNet remains the primary advisory detector. See `STAGE5_FROZEN_TEST_EVALUATION.md`.

## D30. Stage 5.7 local FastAPI advisory detection (3 December 2026)

The locked ResNet-50 FPN checkpoint is loaded once per enabled worker process after SHA-256 verification. Complaint create stays independent of inference. Analysis lives in `image_predictions` / `detection_jobs`. Empty completed analysis is not “no waste.” Scores are not probabilities. MobileNet is not a runtime fallback. See `STAGE5_FASTAPI_INTEGRATION.md`.

## D31. Stage 5.8 frontend overlay and prediction privacy (3 December 2026)

Authenticated PostgREST must not return `image_predictions.detections`. FastAPI authorizes the complaint row, then reads predictions with a privileged connection. Job completions are bound to `claim_id` so a late worker cannot overwrite a recovered claim. The supervisor verify page shows advisory SVG boxes on `object-contain` photograph bounds; uncertain boxes stay collapsed. Detection-enabled processes use `ml/.venv` (torch present) after installing API requirements there; `backend/.venv` stays torch-free. See `STAGE5_FRONTEND_AND_E2E.md`.

## D32. Stage 6 constrained recovery (3 December 2026)

Disruption recovery reuses the Stage 3 sequential planner. Completed work is a supervisor declaration because the prototype has no GPS or load telemetry. A broken vehicle’s remaining load is not moved onto another vehicle unless the supervisor declares it at the transfer point. Repair is attempted before Baseline D remainder re-solve. Draft recoveries are invisible to field roles. See `STAGE6_DISRUPTION_RECOVERY.md`.

## D33. Stage 6.1 recovery stabilization (3 December 2026)

The Stage 6 mobile operational planner timeout was shared `ops-sync-demo-2` attendance, not a hidden control. Availability in the solver is a scenario-wide boolean; `expected_return_min` is stored only. Consecutive disruptions union unavailable resource codes and reject unapproved recovery proposals. Privileged disruption RPCs check supervisor/admin before plan lookup and revoke `anon` EXECUTE. Migration 6.1 was applied with `supabase migration up` after a disposable-database sequence check; 5.7/5.8/6 history placeholders were not rewritten. See `STAGE6_STABILIZATION.md`.

## D34. Stage 6.2 supervisor complaint Playwright isolation (3 December 2026)

The six remaining failures were the verify heading blocked on “Loading complaint…”. The detail page waited on the full scenario list, and the complaint list fetched every photograph. Tests now open the captured complaint id. The verify heading is unchanged. See `STAGE6_BROWSER_REGRESSION_CLOSURE.md`.

## D35. Stage 7 evidence and duplicate candidates (3 December 2026)

Duplicate suggestions reuse PostGIS geography, submission time, stored SHA-256, and optional dHash. Defaults 75 m / 48 h / Hamming 8 are unvalidated demonstration bounds. Supervisor confirmation is required before operational demand is shared. Two existing cleanup tasks are a 409, not a silent merge. Embeddings and paid APIs were not added. See `STAGE7_EVIDENCE_AND_DUPLICATES.md`.

## D36. Stage 8.1 deployment writings without provisioning (3 December 2026)

Stage 8.1 produced architecture, cost, security, cleanup, and acceptance documents. Public Profile A is detection-disabled and must not ship `best.pt` (D25). Recommended host is one `t4g.medium` in `ap-south-1` plus hosted Supabase Pro; NAT/ALB/Route 53 stay excluded. EC2 Mumbai unit prices were taken from a public aggregator and must be re-checked in the AWS console before spend. No `terraform apply`. See `STAGE8_DEPLOYMENT_READINESS.md`.

## D38. Stage 8.3 Configuration 3 preparation (4 December 2026)

Operator selected t4g.small in ap-south-1, Supabase Free, $20 AWS Budget, $100 Free-plan credits (plan end displayed 10 May 2027). Official Free-eligible types include t4g.small and not t4g.medium. Trusted HTTPS uses sslip.io/nip.io + Caddy; Let's Encrypt refuses compute.amazonaws.com. Hosted Postgres from IPv4 EC2 uses Supavisor session pooler. Inference allowlist and private weight mount added. No launch, no hosted project, no commit. See `STAGE8_3_DEPLOYMENT_PREPARATION.md`.

## D37. Academic hosting and TACO use split (4 December 2026)

Zenodo `TACO.zip` CC BY 4.0, tacodataset.org (annotations CC BY 4.0; missing image licence defaults to CC BY 4.0), arXiv:2003.06975, the MIT toolkit licence, torchvision’s pretrained-weight caution, and COCO Consortium terms were re-read. Photograph redistribution and public weight distribution stay unauthorized. Private storage of the locked ResNet-50 parameters, and academic CPU inference on user-uploaded (synthetic) photographs, are not the same as redistributing TACO JPEGs. Academic status does not override a licence. An inference-only artifact (165.7 MiB) was exported without retraining; `best.pt` is unchanged. Measured RSS: 117.6 MiB OR-Tools, 1110.7 MiB ResNet CPU inference. Recommended academic host: one `t4g.small` + Supabase Free, platform DNS, detection on with a private mount. Nothing was provisioned. See `STAGE8_ACADEMIC_HOSTING.md`.

## D39. Simple working workflow replaces the simulated operations UI (5 December 2026)

The project owner asked for a simple, working website with five roles and no technical or simulation detail on screen. The application now runs on real records. The administrator creates staff accounts and vehicles. A supervisor accepts a citizen report and assigns a worker, plus a driver and vehicle when the waste must be hauled, in one step. The worker uploads an after photo. The driver follows a nearest-neighbour stop order and opens it in Google Maps. The supervisor approves, and every linked report becomes "Cleaned" for the citizen. Disruption recovery is now direct. A driver's breakdown report, a vehicle marked under repair, a worker marked off duty, or a worker's "can't do it" returns the affected jobs to the supervisor as "Needs a new assignee".

Reports are accepted anywhere inside an approximate Bengaluru bounding box (12.80–13.20 N, 77.40–77.85 E), not only the Ejipura research rectangle. Supervisors see every report. Maps stay on OpenStreetMap tiles, with free Nominatim place search. Navigation uses keyless Google Maps URLs. No Google Cloud key or billing was set up.

Schema: migration `20261205120000_simple_workflow.sql` adds `fleet_vehicles`, `cleanup_jobs`, `vehicle_issues`, `profiles.phone/active/on_duty` and `complaints.duplicate_of`. `complaints.cleanup_task_id` now references `cleanup_jobs` (`NOT VALID`, so historical rows keep their old ids). A trigger restricts workers to their own status transitions and drivers to marking collection. Role checks in RLS policies are wrapped in sub-selects and duplicate-candidate lookups are indexed. The citizen report list fell from 19 s to 0.2 s on the local data set.

The API no longer mounts the Stage 2 scenario, Stage 3 optimizer, Stage 6 recovery or Stage 7 RPC routes. Their modules, migrations and tests stay in the repository for the research record and are skipped in `tests/conftest.py`. The OR-Tools model is not part of the running product. The 17-step demonstration in `PROJECT_SPECIFICATION.md` is superseded for the application by `backend/tests/test_workflow.py` and `frontend/e2e/workflow.spec.ts`.

## D40. Citizen feedback, crew suggestions, public map and guide (5 December 2026)

The project owner asked for a more complete, real-world website while keeping each role's workflow simple.

- **Report details.** Citizens may tap a waste type and a size when reporting. Both are optional and stored in the existing `complaints.waste_stream` and `complaints.quantity_category` columns. The types map to the `waste_streams` codes, so they follow the four streams of the Solid Waste Management Rules, 2026, plus construction debris and "not sure". The form also shows how many open reports already exist within 100 m (`GET /public/nearby`, signed-in users only, counts only).
- **"Is it clean now?"** After a cleanup is approved, the reporter can confirm it or say it is still dirty. "Still dirty" reopens the same cleanup job as *Needs a new assignee*, with the citizen's comment as the review note, and returns the report to *Cleanup assigned*. A report can be reopened at most twice, and only within 14 days of approval. Answers are stored in the new `report_feedback` table (migration `20261205180000_citizen_feedback.sql`). The API writes these rows on a server connection, so `complaints_guard` now trusts server-side maintenance with no signed-in user, as `cleanup_jobs_guard` already did.
- **Crew suggestion.** `GET /complaints/{id}/suggestion` proposes an on-duty worker, ranked by open jobs plus distance to their other open jobs. When the type or size calls for a vehicle, it also proposes an available vehicle with an on-duty driver. Construction debris prefers a tractor or other heavy vehicle over an auto tipper (`REGULATORY_FRAMEWORK.md`). The accept dialog fills in the suggestion and explains it; the supervisor can change any field. This is a transparent heuristic, not the research OR-Tools model.
- **Public pages.** `/map` shows report activity snapped to roughly 550 m grid cells, with counts only (`GET /public/map`, cached for 60 s). `/guide` explains the four streams and lists the BSWML helpline as recorded in `EXISTING_SYSTEMS_ANALYSIS.md`. `/about` states the non-affiliation and carries the photo credits.
- **Photographs.** Nine openly licensed Wikimedia Commons photographs (CC BY 2.0/4.0 and CC BY-SA 3.0/4.0) were resized to WebP in `frontend/public/photos/`. Each one is credited where it is shown and on `/about#credits` (`frontend/src/content/photos.ts`). These are licensed illustration images, not complaint photographs or dataset images. Whether to commit them alongside the code is the owner's decision, because the repository rule keeps photographs out of git.
- **No invented numbers.** The only figures quoted on the site are the 452 dump sites and the 41.3 percent construction debris share from Shwetmala et al. (2021), the SWM Rules 2026 dates, and live counts from the database. A search for a current tonnes-per-day figure for Bengaluru found only undated estimates, so none is shown.

## D41. Role guide and local demo sign-in (6 December 2026)

The project owner asked for a simple written guide to the roles, their responsibilities and each user's workflow, and for the project to stay simple. `docs/USER_GUIDE.md` is that guide. The same content is in the website at `/how-it-works`, from `frontend/src/content/roles.ts`, with an animated six-step loop and a role picker. Signed-in users reach it from the account menu under "Help: how my role works". The sign-in page shows one-tap demo buttons for the five accounts in `supabase/seed.sql`, only when `import.meta.env.DEV` is true. The production bundle was checked and does not contain the demo password. No workflow, schema or API change was needed. The research detector remains off by default (`DETECTION_ENABLED=false`), so the running product has no simulation or model step.

## D42. Demonstration readiness: pickup before approval, scenario tests, deployment plan (6 December 2026)

- **Defect fixed.** A supervisor could approve a cleanup, and so mark the citizen's report "Cleaned", while the driver had not yet collected the waste. Approval now returns 409 while `pickup_status = 'pending'`. The supervisor's Approve button is disabled with an explanation. Migration `20261206090000_pickup_before_approval.sql` adds the check constraint `status <> 'completed' or pickup_status <> 'pending'`, so no other path can do it. Existing local rows did not violate it.
- **Scenario tests.** `backend/tests/test_demo_scenarios.py` covers:
  - pickup before approval, including the database constraint
  - clarification, closing a report, worker refusal with reassignment, and send-back
  - a supervisor marking a vehicle under repair or a worker off duty
  - administrator management: create, sign in, change role, assign a vehicle, deactivate, retire a vehicle, and no self-lockout

  `frontend/e2e/workflow.spec.ts` now also checks the disabled Approve button and an administrator adding staff.
- **Caddy routes.** The deployed Caddyfiles forwarded only the Stage 2–7 API paths. They now use one `@api` matcher that matches the current FastAPI paths. The model-file block was a `respond`, which Caddy orders after `handle`, so it never fired; it is now the first `handle`. Both files pass `caddy validate`, and the routing was checked against a local container. AWS was not changed. See `DEPLOYMENT_UPDATE_PLAN.md`.
- **Checkpoint.** Local commit `cd5326a` captures the D39–D41 application. The Stage 5–7 screenshot folders, `.env` files, checkpoints and raw data are excluded. Nothing was pushed, and there is no remote.
- **Detector.** Assessed, not implemented. Restoring it as an optional supervisor card needs no schema or API change, but the 1.1 GiB inference memory is tight on the current `t4g.small`.

## D43. Optional photo check on the supervisor's report page; hosted detector off (6 December 2026)

The project owner asked to restore the Stage 5 Faster R-CNN analysis as a small, optional section, enabled locally only.

- **Card.** `frontend/src/pages/supervisor/PhotoCheck.tsx` sits under the photo on the supervisor's report details page. It reuses `GET /complaints/{id}/analysis` and `POST /complaints/{id}/analysis/retry` unchanged, with the locked ResNet-50 FPN checkpoint (hash-checked, not retrained). It is collapsed by default and shows one plain sentence: checking, didn't finish (with "Try again"), "Possible litter marked in N places", or "Nothing marked. That doesn't mean the spot is clean." Expanded, it draws the advisory boxes (score ≥ 0.50) over the photo, and the less certain boxes (0.25–0.50) only when the supervisor ticks a box. Scores, model names and checkpoints are not shown. The card states that it is a suggestion that does not change the report, the crew or the vehicle. When detection is off, the API answers `unavailable` and the card renders nothing, so the page looks the same as before.
- **Verified locally.** Run with `DETECTION_ENABLED=true` and the `ml/.venv` interpreter (Torch is not in `backend/.venv`). A real report photograph completed in about 6 s on CPU, with 24 advisory and 12 less certain boxes. No worker, driver or citizen screen changed.
- **Hosted site.** `compose.hosted.yaml` now sets `DETECTION_ENABLED=false` and no longer mounts the weights. This is because inference needs about 1.1 GiB against 1.8 GiB on the `t4g.small`, and the weights are licensed for private academic use only (D25, D37).
- **Defect fixed.** With the detector running, `test_full_cleanup_cycle` deadlocked intermittently in `POST /complaints/{id}/merge`. The duplicate scan for a new report takes foreign-key share locks on complaint rows, while the merge locked its two rows in no fixed order. The merge now locks in id order and retries up to twice on `DeadlockDetected`. After the fix, the backend suite passed 4 times out of 4 with the detection API running; before it, it failed about 2 runs in 3.

## D44. Bengaluru operating model: wards, routine duties, unloading, live location (7 December 2026)

This implements `docs/BENGALURU_REAL_OPERATIONAL_MODEL.md`. A first pass was written in Cursor; this entry records what was kept, corrected and verified.

- **Wards.** 5 corporations and 369 wards come from OpenStreetMap (`boundary=administrative`, `local_authority:IN=ward`, © OpenStreetMap contributors, ODbL). They are loaded by `backend/app/ops/import_boundaries.py`. OSM ward relations are built from open ways, so polygons are assembled with `ST_BuildArea` over all member lines. The first version built one ring per way and would have produced almost no wards. A ward belongs to the corporation that contains its `ST_PointOnSurface`. The per-corporation counts (West 112, North 72, South 72, Central 63, East 50) are checked on import. These are not official GBA ward polygons.
- **Placement.** A trigger (`complaints_place`, security definer) sets `location_match` to `matched`, `unmatched` or `ambiguous`. Unmatched and ambiguous reports are never assigned silently to a ward. They go to supervisors with `reviews_unassigned`.
- **Ward scoping replaces D39's city-wide supervisor.** Supervisors see and act only on reports, jobs, duties and vehicles in their `supervisor_wards`. This is enforced in the API and in RLS through `public.supervises_report()`.
- **Record classes.** Reports from `@swachhasetu.local`/`.example` accounts are `academic_test`. Public counts include only `operational` records. No rows were deleted.
- **Reference figures.** Published workforce, fleet and plant figures are stored with their source and date in `reference_figures`. They are shown on the administrator's Reference page as Current or Historical, and never as SwachhaSetu activity. 15 OSM dry-waste centres are `community_reference`, and the 7 historical plants are `historical_reference`.
- **Routine work.** Administrators define routine duties (sweeping, collection, transfer) with a ward, assignee, vehicle, days, times and mustering point. A run is created each day for every active duty, so an absent assignee is visible on the supervisor's day board with a suggested replacement. The ranking is: checked in, same ward, role fit, least work left. Workers and drivers check in (PPE; for drivers, vehicle ready and helper present), start, finish or hand back duties, and end duty.
- **Unloading before approval.** A job with a vehicle cannot be approved until the driver records an unloading at a facility that accepts the stream, or a named hand-over point.
- **Suggestions.** Worker and vehicle suggestions rank by check-in, ward, designation, current load, stream, readiness and fresh location. Reason text never states distances. OR-Tools (`stage3.workforce`) was not wired in, because it needs a road travel-time matrix and no routing engine is available. Feeding it straight-line times would present invented road times. NN+2-opt still orders extra pickups, and the driver page says that order is not a road distance. Google Maps links remain the navigation.
- **Live location.** Implemented as a browser feature: `watchPosition` with permission, only while checked in, server throttle 10 s, and only the latest position is stored (`vehicle_locations`). A trigger erases the position whenever sharing is off. States are live (≤45 s), stale (≤180 s) and offline. Accuracy worse than 100 m is flagged, and worse than 5 km is rejected. Supervisors see their wards' vehicles; citizens get 403. No coordinates are generated, and test coordinates exist only in tests.
- **Migrations.** `20261207010000_bengaluru_operations.sql`, `20261207020000_tracking_privacy.sql` and `20261207030000_place_reports_definer.sql` are additive, applied with `supabase migration up`. No reset, no AWS change and no new dependencies.
- **Verified.** Backend 79 passed, including 8 in `tests/test_operations.py`. Vitest 4 passed. Playwright 6 passed (desktop and mobile).

## D45. Administrator clean-up, Ejipura demonstration team, Setu AI operations agent (7 December 2026)

- **Record classes.** People, vehicles, duties, mustering points, contractors and facilities now carry `record_class`:
  - `operational`
  - `demonstration`
  - `automated_test`
  - `development` (the seven seed sign-ins)

  Classification is by email or name. The automated suites use the reserved patterns `stage1-`, `e2e.`, `absent.`, `test.` and `demo.worker.` for accounts, and a `TEST`/`Test ` prefix for resources. Demonstration accounts use `@demo.swachhasetu.local`. Existing test rows were labelled in place (migration `20261207040000`). Nothing was deleted. Reports from demonstration accounts are `demonstration` and stay out of public counts.
- **Account counts.** The earlier "active vs total" confusion came from mixing 145 test accounts with real ones. The overview now separates operational, demonstration, test and development accounts and prints the arithmetic: total = active + deactivated.
- **Administrator pages.**
  - Overview shows today from SQL, what is registered, test activity, and a pointer to published statistics.
  - People has Active, Deactivated and Test views, the operational fields on each row, and all fields at creation.
  - Vehicles hides retired and test vehicles unless asked, and shows crew, capacity, streams, contractor and GPS state.
  - Areas has tabbed sections with edit and deactivate, a ward picker filtered by corporation, a map coordinate picker, and facility search by source class. Community and historical facilities cannot be edited.
  - Reference shows source links and publication dates, and marks historical figures as not live.
- **Ejipura demonstration.**
  - Run `python -m app.ops.demo_setup`. It is idempotent (fixed uuid5 ids) and refuses non-local databases.
  - It covers Ward 26 Ejipura and the neighbouring Ward 25 National Games Village (longest shared boundary).
  - The team is 20 fictional people with realistic names: 2 supervisors, 7 pourakarmikas, 4 collection helpers, 6 drivers and 1 citizen.
  - Vehicles are 6 `DEMO-` registrations: 4 auto-tippers (one a standby), a tractor and a compactor. There are 2 fictional contractors.
  - Mustering points and a transfer point sit at real OSM landmarks. There are 12 daily duties on real OSM street names.
  - Practices follow G1, G10 and F2. The 06:00–14:30 sweeping shift is a demonstration choice, because no circular was found.
- **Breakdown cover.**
  - A duty whose vehicle is under repair, or was reported not ready at muster, now appears as uncovered.
  - A driver is only suggested with a working vehicle that carries the same streams.
  - Reassigning a driver duty moves the run to that driver's own vehicle.
- **Setu AI.**
  - The agent is open to supervisors and administrators. It uses OpenRouter function calling over the existing `httpx` client, with no framework.
  - The model comes from `OPENROUTER_MODEL` (default `google/gemma-4-31b-it:free`, picked from the public model list on 7 Dec 2026 as free with tool support). The id must end in `:free`, and every request sets `provider.max_price` to 0, so there is no paid fallback.
  - Nine read-only tools in `app/agent/data.py` reuse the day-board logic (`load_day_runs`, `run_problem`, `_replacement`) and `suggest_assignment`. They are scoped server-side to the caller's wards. Every proposal is re-validated against current check-ins, vehicle status and waste streams.
  - Staff names are replaced by `Staff-NN` tokens before sending and restored locally. No emails, phones, photos, coordinates or complaint text are sent.
  - Each question is bounded: up to 4 rounds, 4 calls per round, 6,000 characters per tool result, 900 output tokens and a 40 s timeout. There is a per-user rate limit.
  - An answer given without looking at data is discarded. If OpenRouter is unavailable, the deterministic standard report is returned instead.
  - Quick actions always use the deterministic reports. Plans are proposals; changes go through the existing screens.
- **Verified.** Backend 88 passed, including 9 in `tests/test_agent.py`. Vitest 4 passed. Playwright 8 passed.

## D46. Automatic daily work, coordinated cleanups and shared eligibility (7 December 2026)

- **Daily work.** Routine runs are created from active schedules for the Asia/Kolkata date by a background loop every 10 minutes. Every read path also creates them. Generation is idempotent and keeps finished runs. Helpers on a vehicle see its runs (`duty_runs.helper_id`).
- **Shared eligibility** (`backend/app/ops/eligibility.py`). One rule set serves complaint assignment, routine cover, the day board and Setu AI. It checks:
  - role, active status and attendance;
  - safety answers before work;
  - vehicle status, readiness and waste types;
  - pushcart size;
  - the helper that auto tippers and compactors need;
  - overlapping timed work.
  Confirmations are checked again; nothing infeasible is saved, and the work stays pending. A helper from another crew can only be proposed conditionally. Test/development work and demonstration/operational work never borrow each other's people.
- **Coordinated cleanups.** A transport cleanup books the worker, driver, vehicle and helper into one 90-minute window. The default is the earliest free slot between 06:00 and 18:00, a planning assumption, not a travel estimate.
  - The driver loads only after the worker has started at the spot.
  - The clean-site photo is accepted only after collection.
  - Approval needs the photo, the collection and a verified unloading.
  - Worker-only cleanups stay simple.
- **Unloading.** Mixed or unconfirmed waste needs a facility that takes both wet and dry. The driver confirms the type. A hand-written place stays `pending` until a supervisor verifies it. Completed jobs keep their records.
- **Attendance.** The states are not yet due, late (within 60 minutes of reporting time), absent, on duty and ended. Check-in answers have no defaults. A missing safety answer blocks work and can be corrected. `DEMO_CLOCK` sets a labelled local time of day; it is ignored unless Supabase is on localhost.
- **Record classes.** Test records are hidden from operational and demonstration accounts and from administrators' dashboards. Development and test accounts still see them. Setu AI uses the same rule.
- **Setu AI.** Tools add the generated daily work, booked cleanups with crew and window, delayed crews, cleanups needing reassignment, and unloading to verify. Proposals are marked "not applied"; with no valid crew the result says so. Cut-off answers are trimmed to whole lines and flagged. The footer names topics, not tool ids.
