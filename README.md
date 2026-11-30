# SwachhaSetu

ಸ್ವಚ್ಛ ಸೇತು

Connecting citizens. Creating cleaner cities.

Academic title: SwachhaSetu: Citizen-Assisted Dynamic Workforce and Fleet Optimization for Municipal Solid Waste Management — A Bengaluru Case Study.

SwachhaSetu is an independent MCA research prototype. It is not a BBMP, BSWML, Greater Bengaluru Authority, or Government of Karnataka service. It does not dispatch municipal workers and it does not submit complaints to a government system.

## Current stage

Stage 0 (research, audit, and design) is recorded in `docs/`. Stage 1 has not started. No application code, dependencies, Docker stack, hosted database, or trained model is included.

Read these first:

- [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) — what is verified, partial, or blocked.
- [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) — Stage 1 scope and acceptance criteria.
- [docs/DATASET_AUDIT.md](docs/DATASET_AUDIT.md) — which municipal files can actually be used.
- [docs/OPTIMIZATION_MODEL.md](docs/OPTIMIZATION_MODEL.md) — workforce, primary routing, secondary haul, and a hand-checked example.
- [docs/AI_STRATEGY.md](docs/AI_STRATEGY.md) — the essential vision task.
- [AGENTS.md](AGENTS.md) — instructions for coding agents.

## Study area

Provisional pilot: historical BBMP Ward 148, Ejipura, January 2017 microplan. The extracted figures are historical and do not reconcile internally. They are not current municipal resources. No official ward polygon is stored.

## Stack reserved for later stages

React, TypeScript, Vite, Tailwind CSS, and Leaflet. FastAPI and Pydantic. Supabase PostgreSQL, PostGIS, Auth, Storage, and RLS. OR-Tools, NetworkX, and OSMnx. PyTorch for one ground-level detector. Local Supabase via Docker is a Stage 1 task and was not started here.
