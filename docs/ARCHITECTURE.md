# Architecture

SwachhaSetu is one web application with five roles. FastAPI owns optimization, validation, vision, and approvals. Supabase owns identity, rows, photographs, and row-level security. The browser does not solve routes.

```mermaid
flowchart LR
  citizen[Citizen browser] --> ui[React client]
  supervisor[Supervisor browser] --> ui
  ui --> auth[Supabase Auth]
  ui --> db[Postgres and PostGIS]
  ui --> files[Private Storage]
  ui --> api[FastAPI]
  api --> db
  api --> files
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

## What Stage 0 did not build

No frontend, backend, migration, container, hosted project, downloaded road graph, or trained weight file.
