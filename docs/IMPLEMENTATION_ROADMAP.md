# Implementation roadmap

Stage 0 is documentation. Stages 1–7 are implemented locally. Stage 8 is not started. The planner uses OR-Tools. The Ejipura OSM extract is documented in `DECISION_LOG.md` D20. The locked detector is not retrained in Stage 7.

## Stage 1 — foundation

Implemented locally on 1 December 2026. The checks below were the Stage 1 acceptance bar.

Create:

- `frontend/` with Vite, React, TypeScript, and Tailwind. Show SwachhaSetu, ಸ್ವಚ್ಛ ಸೇತು, the tagline, and a visible academic-prototype and simulation notice.
- `backend/` FastAPI app with a health route and JWT validation that rejects a missing or foreign token.
- `supabase/config.toml` and the first SQL migration: PostGIS, the Stage 1 tables in `DATA_MODEL.md`, deny-by-default RLS, and the role policies required by the Stage 1 tests.
- Seeded test users for citizen, supervisor, worker, driver, and administrator.
- `.env.example` with placeholders only.
- A project virtual environment. Do not rely on the system site-packages that already contain FastAPI.

Do not import the microplan, train a model, or call a solver in Stage 1.

### Stage 1 acceptance

- The app boots locally with the name, Kannada name, tagline, and both notices.
- Each of the five test users can sign in.
- A citizen cannot change their role or read another user's complaint row.
- A supervisor cannot read a ward they are not assigned.
- FastAPI rejects a missing or foreign JWT.
- The migration applies on local Supabase and enables PostGIS.
- The frontend bundle contains no service-role key.
- The README records the Python, Node, Docker, and Supabase CLI versions that were actually used.

## Stage 2 — historical operations

Implemented locally on 1 December 2026. The binary PDF still returned HTTP 403 and is recorded as `blocked`. The audited text extract is imported as `text_extract_unreconciled`. Simulated workers, vehicles, facilities, and routine tasks are generated per scenario. No official polygon is stored. Stage 3 has not started.

## Stage 3 — planner

Road matrix for a documented extent. Sanitation assignment, auto-tipper routes, compactor hauls, validator outcomes, and baselines A through D on the hand-checked instances and one pilot day.

## Stage 4 — complaints

Citizen photograph upload, private storage, supervisor verification, team-requirement confirmation, and creation of a cleanup task.

## Stage 5 — essential detector

Stage 5.1–5.8 are written. Frozen TACO-1 v2 test results are in `STAGE5_FROZEN_TEST_EVALUATION.md`. Local FastAPI advisory wiring is in `STAGE5_FASTAPI_INTEGRATION.md`. Citizen and supervisor overlays are in `STAGE5_FRONTEND_AND_E2E.md`. ResNet-50 FPN remains the detector. Photographs and checkpoints stay gitignored.

## Stage 6 — disruption

Implemented locally on 3 December 2026. Stage 6.1 stabilized recovery. Stage 6.2 closed the remaining supervisor complaint Playwright failures (`STAGE6_BROWSER_REGRESSION_CLOSURE.md`). Field views stay ward-wide synthetic codes.

## Stage 7 — evidence and duplicates

Implemented locally on 3 December 2026. Completion photographs, supervisor acceptance, citizen linked/resolved status, and supporting duplicate-candidate review. See `STAGE7_EVIDENCE_AND_DUPLICATES.md`. Do not start Stage 8 until explicitly authorized.

## Stage 8 — evaluation and, only after a further approval, AWS hosting

Stage 8.1 (3 December 2026) wrote the cost, architecture, security, cleanup, and acceptance pack. Stage 8 academic hosting (4 December 2026) compared Vercel/Render/EC2 with measured RAM and a D37 licence split; recommended `t4g.small` + Supabase Free. **No AWS, Render, Vercel, or hosted Supabase resources.** Apply still needs a separate approval that names a budget.

Shared-scenario comparison, duplicate ablation, Playwright coverage of the 17 steps, Docker images, and GitHub Actions remain later packaging unless 8.2 includes them.

AWS hosting is part of this stage and does not start until these exist in writing:

- A cost estimate from current public AWS and Supabase prices, covering EC2, EBS, ECR, CloudWatch, Budgets, data transfer, and the Supabase plan. NAT gateways, load balancers, and Route 53 are excluded unless the estimate says why they are required.
- An infrastructure specification: instance type, VPC layout, security-group rules, IAM actions, disk size, and container CPU architecture.
- A security strategy: least-privilege IAM, no public database or Studio, TLS at Nginx or Caddy, secrets outside the image, RLS still enabled, synthetic data only.
- A cleanup procedure that destroys the Terraform-managed resources and states what is retained.
- Deployment acceptance criteria, including health checks, a private Supabase project, and a check that development passwords are absent.

Explicit approval is required before any `terraform apply`, EC2 launch, or hosted Supabase project. Billing stays off until that approval names a budget. The hosted stack is still Supabase for data and auth, with EC2 running the web and API containers. OR-Tools and PyTorch inference run on the API container with a CPU build. Training stays off the server.

A stage starts when the previous stage's acceptance checks pass. UI decoration does not pull a later stage forward.
