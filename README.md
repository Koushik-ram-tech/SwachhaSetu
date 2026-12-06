# SwachhaSetu

ಸ್ವಚ್ಛ ಸೇತು

Connecting citizens. Creating cleaner cities.

Academic title: SwachhaSetu: Citizen-Assisted Dynamic Workforce and Fleet Optimization for Municipal Solid Waste Management — A Bengaluru Case Study.

SwachhaSetu is an independent MCA research prototype. It is not a BBMP, BSWML, Greater Bengaluru Authority, or Government of Karnataka service. It does not dispatch municipal workers and it does not submit complaints to a government system.

## How the app works

| Role | What they do |
| --- | --- |
| Citizen | Reports waste with a photo and a map pin, then follows it to "Cleaned" with before and after photos. |
| Supervisor | Reviews reports, merges repeats, accepts and assigns a worker (plus driver and vehicle if needed), approves finished cleanups, and marks staff on or off duty. |
| Worker | Sees assigned cleanups, gets Google Maps directions, uploads an after photo, or hands a job back. |
| Driver | Sees today's pickups in the best order, opens the whole route in Google Maps, marks stops collected, and reports vehicle problems. |
| Administrator | Creates staff accounts, sets roles, and manages vehicles. |

Any breakdown, off-duty worker, or job a worker can't do goes back to the supervisor as "Needs a new assignee". See D39 in [docs/DECISION_LOG.md](docs/DECISION_LOG.md).

Checks: `cd backend && .venv/bin/python -m pytest -q` and `cd frontend && npm test && npx playwright test`.

## Research history

Stage 0 research remains in `docs/`. Stage 1 is the local application foundation. Stage 2 adds the Ejipura text extract, simulated working days, workforce, fleet, facilities, and routine tasks. Stage 3 adds a synthetic road graph, OR-Tools workforce and routing, a separate compactor step, and an independent validator. Stage 3.1 solves a selected operational scenario, generates a synchronized cleanup, and keeps compactor trips continuous. Stage 3.2 routes one simulated scenario on a local OpenStreetMap extract from BBBike. Synthetic benchmarks remain. Stage 3.3 restyles the interface with the petroleum and ivory palette, light and dark themes, and the SetuPulse diagram. Stage 4 adds citizen photograph complaints, private storage, supervisor verification, and a verified cleanup task that does not dispatch. No vision model is trained, and no AWS or hosted Supabase project exists.

Read these first:

- [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) — what is verified, partial, or blocked.
- [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) — Stage 1 scope and acceptance criteria.
- [docs/DATASET_AUDIT.md](docs/DATASET_AUDIT.md) — which municipal files can actually be used.
- [docs/OPTIMIZATION_MODEL.md](docs/OPTIMIZATION_MODEL.md) — workforce, primary routing, secondary haul, and a hand-checked example.
- [docs/AI_STRATEGY.md](docs/AI_STRATEGY.md) — the essential vision task.
- [AGENTS.md](AGENTS.md) — instructions for coding agents.

## Study area

Provisional pilot: historical BBMP Ward 148, Ejipura, January 2017 microplan. The extracted figures are historical and do not reconcile internally. They are not current municipal resources. No official ward polygon is stored.

## Run it locally

Docker Desktop must be running. These commands do not create cloud resources.

```sh
supabase start
python3 scripts/write-local-env.py
scripts/start-api.sh
scripts/start-web.sh
```

Open http://127.0.0.1:5173. The API health route is http://127.0.0.1:8000/health. Local Supabase API is on port 54321, Postgres on 54322, and Studio on 54323. Studio is for this machine only.

`scripts/reset-db.sh` reapplies the migrations and seed for this project only. It drops local scenarios. After a reset, import the audited extract again:

```sh
cd backend && .venv/bin/python -m app.stage2.importer
```

That command records `imported_with_unresolved_discrepancies` for the text extract and leaves the binary PDF run as `blocked`. `scripts/stop-supabase.sh` stops this project's Supabase containers and leaves unrelated Docker containers alone.

### Local accounts

These accounts exist only in the local database. The shared password is `LocalDev-148`. Do not copy them to a hosted project.

| Email | Role | Ward |
| --- | --- | --- |
| citizen@swachhasetu.local | citizen | Ejipura |
| citizen.b@swachhasetu.local | citizen | none |
| supervisor@swachhasetu.local | supervisor | Ejipura |
| supervisor.b@swachhasetu.local | supervisor | Stage 1 cross-ward fixture |
| worker@swachhasetu.local | worker | Ejipura |
| driver@swachhasetu.local | driver | Ejipura |
| administrator@swachhasetu.local | administrator | all wards |

Registration on the site creates a citizen and ignores any requested role.

### Checks

```sh
cd frontend && npm test && npm run build && npm run test:e2e
cd ../backend && .venv/bin/pytest
```

The browser tests need the local stack and the API. Playwright covers a desktop Chrome profile and a Pixel 5 profile. Keep `workers` at 1 on this shared database. For Playwright, start the API with `scripts/run-api-e2e.sh` (detection off, **test-only** `COMPLAINT_DAILY_LIMIT=1000`). `scripts/start-api.sh` and `.env.example` keep the default cap of 20. Do not use frozen TACO images.

### Versions used for Stage 1

Python 3.11.9, FastAPI 0.165.0, Node v24.12.0, npm 11.6.2, React 19.3.1, TypeScript 7.0.2, Vite 8.4.0, Tailwind CSS 4.3.5, Docker 29.9.3, Compose v5.7.0, Supabase CLI 3.4.0, PostgreSQL 17.12, PostGIS 3.3. The machine is Apple Silicon. Container Dockerfiles are present for a later host and were not run in this stage.

## Stack still waiting

Leaflet, OR-Tools, NetworkX, and Pillow are in use locally. OSMnx and PyTorch are not installed. Inference, when it arrives, is a CPU path. Training stays a separate job. A later stage may host the containers on AWS and keep the database on hosted Supabase. That needs a written cost estimate and a separate approval. Amazon RDS and Cognito are not substitutes for Supabase.
