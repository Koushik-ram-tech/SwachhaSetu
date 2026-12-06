# SwachhaSetu

ಸ್ವಚ್ಛ ಸೇತು · Connecting citizens. Creating cleaner cities.

Academic title: *SwachhaSetu: Citizen-Assisted Dynamic Workforce and Fleet Optimization for Municipal Solid Waste Management — A Bengaluru Case Study.*

SwachhaSetu is an independent MCA research prototype for Bengaluru. It is not a BBMP, BSWML, Greater Bengaluru Authority or Government of Karnataka service. It does not send reports to any government system.

## What it does

A simple five-role website that takes a waste report from a citizen's photo to a clean street:

1. **Citizen** reports waste with a photo and a map pin. Type and size are optional.
2. **Supervisor** accepts it and assigns a worker, plus a driver and vehicle when the waste must be taken away. A suggested crew is filled in.
3. **Worker** cleans the spot and uploads an after photo.
4. **Driver** collects the waste, following a short route that opens in Google Maps.
5. **Supervisor** approves. This is only possible once a required pickup is marked collected.
6. **Citizen** sees before and after photos, and confirms it's clean or reopens it.

Anything that goes wrong returns the job to the supervisor as **Needs a new assignee**: a worker who can't do it, a worker marked off duty, a vehicle breakdown or repair, or a citizen saying it's still dirty.

The **administrator** creates staff accounts and vehicles.

| Role | Screens |
|---|---|
| Citizen | Home, Report waste, My reports |
| Supervisor | Today, Reports, Cleanups, Team |
| Worker | My jobs |
| Driver | My route, My vehicle |
| Administrator | Overview, People, Vehicles |

The public pages are Home, How it works (role guide), Live map (counts in about 550 m squares), Waste guide and About (sources and photo credits).

**Read next:**
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): every role's responsibilities and step-by-step workflow.
- [docs/DECISION_LOG.md](docs/DECISION_LOG.md), D39–D43: why the app looks like this.
- [docs/DEPLOYMENT_UPDATE_PLAN.md](docs/DEPLOYMENT_UPDATE_PLAN.md): updating the AWS site.
- [AGENTS.md](AGENTS.md): instructions for coding agents.

## Stack

- **Frontend:** React 19, Vite, Tailwind CSS 4, Leaflet with OpenStreetMap tiles. Navigation uses keyless Google Maps links; there is no Google API key.
- **Backend:** FastAPI (Python 3.11) with psycopg.
- **Database, sign-in and photo storage:** Supabase (Postgres + PostGIS), with row-level security. Schema changes go in `supabase/migrations/` as SQL only.
- **Tests:** pytest, Vitest and Playwright (desktop Chrome and Pixel 5).

## Run it locally

Docker Desktop must be running. Nothing here creates cloud resources.

```sh
supabase start                     # local Postgres, Auth and Storage
python3 scripts/write-local-env.py # writes backend/.env and frontend/.env
supabase migration up              # applies any new migrations, keeps data
scripts/start-api.sh               # API on http://127.0.0.1:8000
scripts/start-web.sh               # website on http://127.0.0.1:5173
cd backend && .venv/bin/python -m app.ops.import_boundaries   # once: 5 corporations, 369 wards (OSM)
```

The ward import reads OpenStreetMap through the public Overpass API (© OpenStreetMap contributors, ODbL). It is safe to rerun. It places every existing report in a ward. For the local demo, it gives `supervisor@swachhasetu.local` every ward and the unassigned-report queue. `supervisor.b` has no wards, which the authorization tests rely on.

### Ejipura demonstration team

```sh
cd backend && .venv/bin/python -m app.ops.demo_setup   # safe to rerun; local database only
```

This creates a small, fictional team for Ward 26 Ejipura and Ward 25 National Games Village. It has 2 supervisors, 7 pourakarmikas, 4 helpers, 6 drivers, 6 `DEMO-` vehicles, a citizen, mustering points, a transfer point and 12 daily duties. Accounts are `firstname.lastname@demo.swachhasetu.local` with the local password, and the script prints the list. These records are labelled "Demo" everywhere and are not municipal staff. On the development server, the sign-in page has one-tap buttons for the main demo roles.

### Setu AI (optional)

Supervisors and administrators get a "Setu AI" page. Its quick reports work without any key. To let it answer free-text questions, add a free OpenRouter key to `backend/.env` and restart the API:

```sh
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_MODEL=google/gemma-4-31b-it:free   # must end in :free; paid models are refused
```

Staff names are replaced by codes before anything is sent. Photos, phone numbers, emails and locations never leave the server.

### Live vehicle location

The driver turns on "Share my location" after checking in. The browser asks for permission first. Positions are sent at most every 10 seconds, and only the latest one is stored. It is erased when sharing stops, the driver ends duty or signs out, or the vehicle breaks down or is reassigned. Supervisors see only vehicles in their wards; citizens never see them. Browsers allow location only on `https://` or `localhost`, so a phone opening the site by a LAN IP over plain HTTP will be refused. Mobile browsers also pause tracking when the screen is locked or the tab is in the background. This is a web app, not a background GPS tracker.

`scripts/start-api.sh` does not auto-reload. Restart it after pulling backend changes.

`scripts/reset-db.sh` wipes the local database and reapplies every migration and the seed. It deletes all local reports, so use it only on purpose.

### Local accounts

These exist only in the local database (`supabase/seed.sql`). The password for all of them is `LocalDev-148`. When the website runs with the development server, the sign-in page shows one-tap buttons for these accounts. They never appear in a production build.

| Email | Role |
|---|---|
| citizen@swachhasetu.local | Citizen |
| citizen.b@swachhasetu.local | Second citizen (privacy tests) |
| supervisor@swachhasetu.local | Supervisor |
| worker@swachhasetu.local | Worker |
| driver@swachhasetu.local | Driver |
| administrator@swachhasetu.local | Administrator |

Registering on the site always creates a citizen. Staff accounts are created by the administrator.

## Checks

```sh
cd backend && .venv/bin/pytest -q
cd frontend && npm test && npm run build && npx playwright test
```

Playwright needs the local Supabase stack and the API. It reuses a dev server on port 5173 if one is running. Point it elsewhere with `E2E_BASE_URL`. Keep `workers` at 1, because the tests share one database.

What is covered:
- **Backend:** the full cycle, plus the demo scenarios in `tests/test_demo_scenarios.py`:
  - pickup before approval
  - clarification, closing a report and merging repeats
  - worker refusal, send-back and reassignment
  - vehicle breakdown and repair, off duty
  - citizen reopening
  - administrator management
  - Bengaluru operations in `tests/test_operations.py`: ward placement, ward-scoped supervisors, the unassigned queue, public figures that exclude test records, routine duties with an absence and reassignment, unloading stream rules, live location privacy, and a breakdown that stops sharing
- **Browser:** the five-role cycle (including unloading before approval) and the day screens in `e2e/workflow.spec.ts`, on desktop and mobile.

## Research history

Stages 0–8 are kept for the record in `docs/`, along with their code in `backend/app/stage*` and `ml/`:
- Stages 0–3: dataset audit, simulated days and OR-Tools planning.
- Stage 4: complaints.
- Stages 5–8: a Faster R-CNN litter detector, disruption recovery, duplicate evidence and deployment.

D39 replaced the simulated operations interface with the simple workflow above. The running product shows no simulation output.

**Optional photo check (D43).** When the API runs with `DETECTION_ENABLED=true`, the supervisor's report page shows a collapsed "Photo check" card that marks possible litter on the photo. It is a suggestion only. It is off by default and on the hosted site, and the card is hidden when it is off. To try it locally, run the API with the `ml/.venv` interpreter, which has Torch:

```sh
cd backend && DETECTION_ENABLED=true DETECTION_DEVICE=cpu \
  DETECTION_CHECKPOINT=../data/cache/stage5/runs/baseline_resnet50/best.pt \
  ../ml/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Photographs, model checkpoints, raw data and `.env` files are gitignored and must not be committed. The site photos in `frontend/public/photos/` are openly licensed Wikimedia Commons images, credited on the About page.
