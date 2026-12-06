# Architecture

SwachhaSetu is one web application with five roles. FastAPI owns optimization, validation, vision, and approvals. Supabase owns identity, rows, photographs, and row-level security. The browser does not solve routes.

```mermaid
flowchart LR
  citizen[Citizen browser] --> ui[React client]
  supervisor[Supervisor browser] --> ui
  ui --> auth[Supabase Auth]
  ui --> db[Postgres and PostGIS]
  ui --> api[FastAPI]
  api --> db
  api --> files[Private Storage]
  api --> solver[OR-Tools planner]
  api --> vision[PyTorch detector]
  solver --> matrix[Cached road matrix]
```

## Components

- `frontend/`: React, TypeScript, Vite, Tailwind CSS, Leaflet. Stage 1 creates this shell. It is not in the repository yet.
- `backend/`: FastAPI and Pydantic. Optimization code stays in a planner package, not in route handlers.
- `supabase/migrations/`: SQL history once Stage 1 starts. No Alembic project.
- `data/raw/` and `data/cache/`: gitignored extracts and matrices.
- `models/`: gitignored weights.

## Geospatial rules

Store coordinates as WGS84 (EPSG:4326). Compute local distances in UTM zone 43N (EPSG:32643) or with geography distance for short proximity tests. Road distance comes from a directed OpenStreetMap graph that respects one-way roads. The solver reads a cached matrix. Ward 148 has no approved polygon, so Stage 1 does not run containment queries. A later approximate study area must be labelled approximate.

Map tiles, when added, attribute OpenStreetMap contributors.

## Roles

Citizen, sanitation worker, driver, ward supervisor, and administrator. A user cannot grant themselves a privileged role. Supervisors are limited to assigned wards. Stage 1 ships the role shell and the authorization tests, not the planner.

## 17-step demonstration

This is the authoritative acceptance workflow for the finished essential system.

1. Import the historical Ejipura extract with its reconciliation flag.
2. Create a labelled simulated roster and fleet.
3. Generate routine collection and sweeping tasks from that extract and the scenario.
4. Build the initial sanitation, auto-tipper, and compactor plan.
5. Submit a citizen photograph and location.
6. Run the waste-object detector and store the advisory prediction.
7. Supervisor verifies the complaint, stream, and priority.
8. Supervisor confirms team size, roles, duration, equipment, and whether a vehicle is required.
9. Allocate workers and vehicles together when both are required.
10. Sequence the auto-tipper stops on the road matrix.
11. Validate the plan independently.
12. Supervisor approves a plan only if the validator allows it.
13. Inject a worker absence or a vehicle breakdown.
14. Produce a revised plan that freezes completed work.
15. Record completion and cleanup evidence.
16. Update the citizen's complaint status.
17. Export the comparison against baselines A through D.

Duplicate review sits beside steps 6 and 7 as a supporting feature. It is not an automatic merge and it is not a substitute for any numbered step.

## Stage 8 host

Local development uses the Supabase CLI and Docker on this machine. The intended production host is AWS, added in Stage 8 only after the cost, security, cleanup, and acceptance notes in `IMPLEMENTATION_ROADMAP.md` are approved.

EC2 runs the web and API containers behind Nginx or Caddy. VPC security groups limit ingress. IAM is least privilege. EBS holds disk that must survive a reboot. ECR is used if images are not pulled from a public registry. CloudWatch holds logs. AWS Budgets watches spend. Terraform and GitHub Actions reproduce the setup. Hosted Supabase remains the database, Auth, private Storage, and Realtime service. RDS and Cognito are not substitutes.

S3, CloudFront, and Route 53 are optional. Kubernetes is not used.

Configuration is environment-driven. Frontend and API URLs come from environment variables, with a runtime `config.js` for the web container so a built image is not tied to one host. Health is `GET /health` on the API. Secrets stay out of images and out of the frontend bundle. Inference is a CPU path. Training is a separate job. Demonstration data on a hosted project is synthetic. Studio, the database port, and development accounts are not published.

`frontend/Dockerfile`, `backend/Dockerfile`, and `compose.yaml` describe that packaging. Stage 8.1 documented a detection-disabled public profile and a single-EC2 compose host. Images were not pushed. No AWS resources were created. See `STAGE8_AWS_ARCHITECTURE.md`.

## Stage 3 local path

The supervisor route planner calls FastAPI. The solver runs inside the request threadpool, with a time limit, and does not use Redis or Celery. OR-Tools CP-SAT assigns crews. OR-Tools Routing builds one tour per waste stream. A bounded insertion step places a vehicle-required cleanup on that tour and books the sanitation workers for the same interval. Remaining sweeps are assigned around those bookings. Compactor trips then walk from the vehicle's current location, including empty repositioning. `validate.py` checks the plan without reading the solver status.

`POST /optimization/scenarios/{id}/prepare` and `POST /optimization/scenarios/{id}/solve` use the selected Stage 2 scenario. `POST /optimization/benchmarks/{case}` remains the research path. Leaflet 1.9.4 draws a polyline only when the stored network kind is `openstreetmap` and the API has returned the imported edge geometry. A synthetic network is listed as a stop sequence and is not drawn over map tiles. The stop table remains available if the background tiles do not load.

## Stage 4 complaints

Citizen reports go through FastAPI. The browser does not write to Storage. Photographs are decoded, re-encoded as JPEG, and stored in the private `complaint-photographs` bucket using the service-role key on the API. Confirmed coordinates are columns on `complaints`, not EXIF. Membership of the Nominatim Ejipura box is `in_research_extent`. It is not an official Ward 148 assignment. A supervisor assigns `assigned_ward_id` at verification.

Permitted statuses are `submitted`, `under_review`, `needs_clarification`, `verified`, `rejected`, `cleanup_task_created`, `linked`, and `resolved`. After verification, `POST /complaints/{id}/cleanup-task` inserts a `roadside_cleanup` collection task with provenance `citizen_verified_complaint`. That insert refreshes the scenario fingerprint. It does not dispatch a crew and it does not approve a plan. Duplicate-candidate rows are generated from geography, time, SHA-256, and optional dHash. A supervisor must confirm a relationship before operational demand is shared.

## Stage 5.7 advisory vision

Demonstration step 6 stores an `image_predictions` row after photograph storage. A Postgres-backed job, not Redis, runs Faster R-CNN ResNet-50 FPN on CPU when `DETECTION_ENABLED=true`. Failure writes `failed` or `unavailable` and leaves the complaint `submitted`. The detector does not verify the complaint. Supervisors see advisory SVG overlays on the existing verify page; uncertain boxes stay collapsed. Citizens see analysis status and advisory boxes only.

## Stage 6 disruption recovery

An authorized supervisor records a simulated breakdown or absence against an approved plan. The event is transactional: availability changes, the plan becomes `disrupted`, and completed work is preserved from an explicit declaration. Recovery reuses the Stage 3 planner. A revised proposal is not operational until approval. Workers and drivers see only `approved` assignments. Detection boxes never set recovery priority. Positions remain plan geometry, not GPS.

## Stage 7 evidence and duplicates

Duplicate review sits beside steps 6 and 7. Candidates are explainable measurements, not probabilities. Confirmation creates a `waste_incidents` row and `incident_complaint_links` without deleting citizen reports. Completion photographs use the same private bucket. Supervisor acceptance of `cleanup_evidence` may set linked complaints to `resolved`. Conflicting cleanup tasks are not merged; Stage 6 recovery remains the path for approved work.

## What Stage 0 did not build

Stage 0 stopped at documentation. Stage 1 adds the local shell, Auth, and identity schema. It does not add AWS resources.
