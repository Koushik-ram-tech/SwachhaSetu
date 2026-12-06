# Stage 8.1 — Deployment readiness

Date: 3 December 2026 (8.1). Academic revision 4 December 2026: see `STAGE8_ACADEMIC_HOSTING.md` (D37). Academic prototype SwachhaSetu (ಸ್ವಚ್ಛ ಸೇತು). **No AWS resources, hosted Supabase project, public deployment, commit, or push.**

## Original Stage 8 requirements

`IMPLEMENTATION_ROADMAP.md` Stage 8 is evaluation plus, only after a further approval, AWS hosting. Required in writing before any `terraform apply` or EC2 launch:

- Cost estimate from current public AWS and Supabase prices (EC2, EBS, ECR, CloudWatch, Budgets, data transfer, Supabase plan). NAT, load balancers, and Route 53 are excluded unless justified.
- Infrastructure specification: instance type, VPC, security groups, IAM, disk, CPU architecture.
- Security strategy: least-privilege IAM, no public database or Studio, TLS at Nginx or Caddy, secrets outside the image, RLS on, synthetic data only.
- Cleanup that destroys Terraform-managed resources and states what is retained.
- Deployment acceptance: health checks, a private Supabase project, development passwords absent.

The hosted stack remains **Supabase for data/auth/storage** and **EC2 for web + API**. OR-Tools and optional CPU PyTorch run on the API container. Training stays off the server.

This Stage 8.1 pack produces those writings and a regression snapshot. It does **not** implement shared-scenario ablation packaging, a 17-step Playwright mega-script, live GitHub Actions, or Docker image pushes. Those remain Stage 8.2 / evaluation packaging if separately approved.

## Current implementation assessment

Functional local development through Stage 7 is accepted. The 17-step demonstration exists as implemented pieces plus tests, not as one serialized Playwright file covering every numbered step on a shared scenario.

Two deployment profiles (D25/D37). Academic Configuration 3 may enable CPU inference with a **private** weight mount; it still must not ship `best.pt` in git or images:

Two deployment profiles (D25):

| Profile | Detection | Weights | Audience |
| --- | --- | --- | --- |
| A. Public application | `DETECTION_ENABLED=false` (default image) | Not copied into images or git | Synthetic demo only |
| B. Private local academic | Enabled CPU ResNet-50 FPN after SHA-256 check | gitignored `best.pt` | This machine / private lab |

Profile A still accepts photographs, verifies complaints, plans routes, recovers disruptions, and reviews duplicates. It does not draw detector boxes.

## Measured repository and resources (this machine, 3 December 2026)

| Item | Measure |
| --- | --- |
| Working tree | 8.3 GiB |
| `git ls-files` | 288 tracked |
| `git status --porcelain` | 130 lines (uncommitted Stage 5–8 implementation and docs) |
| `backend/` | 321 MiB (319 MiB `.venv`) |
| `frontend/` | 195 MiB (193 MiB `node_modules`; `dist` 948 KiB) |
| `ml/` | 1.1 GiB (almost all `.venv`) |
| `data/` | 6.4 GiB (`raw` 4.6 GiB, `cache` 1.8 GiB including checkpoints) |
| ResNet `best.pt` | 315 MiB under `data/cache/stage5/runs/baseline_resnet50/` |
| Python | 3.11.9 |
| Node | v24.12.0 |
| OR-Tools | 9.15.6755 (`macosx_11_0_arm64` locally; PyPI also publishes `manylinux` aarch64 and x86_64 cp311 wheels) |
| Torch / torchvision (ml venv) | 2.15.0 / 0.29.2 |
| Pillow | backend 11.3.0; `ml/requirements.lock.txt` 13.0.0; **ml venv currently imports Pillow 11.3.0** — lock/venv drift, not upgraded in this stage |
| Migrations on disk | **14 files** (11 through Stage 6.1 + 3 Stage 7) |
| `schema_migrations` | 14 rows. Statement text length 41 / 41 / 20 for 5.7, 5.8, Stage 6 (placeholders). Not rewritten. |

`.gitignore` covers `.env`, `data/raw/`, `data/cache/`, `*.pt`, venvs, `node_modules`, `dist`, Playwright reports, Stage 5–6 screenshots. `backend/.env` is ignored. Checkpoints match `*.pt`. Stage 1–4 and Stage 7 screenshots are **not** ignored.

Stage 8.1 added `/.dockerignore`, `backend/.dockerignore`, `frontend/.dockerignore` so `compose` / image builds do not copy venvs, `.env`, or weights. Backend Dockerfile already copies only `requirements.txt` and `app/`. Frontend `COPY . .` needed the ignore file.

No `.env` contents, service-role keys, or `best.pt` were added to git.

## Migration reproducibility

A second full local Supabase was **not** started: `config.jsonc` binds API **54321** and DB **54322**, which already serve the live prototype. Resetting that stack is forbidden.

A disposable PostGIS `postgis/postgis:17-3.5` container was attempted on `127.0.0.1:55432`. Docker reported **no linux/arm64/v8 manifest**. That is itself an architecture finding: Apple Silicon cannot assume amd64-only images.

Evidence that the 14-file sequence applies on **this** local Supabase: `schema_migrations` lists all 14 versions; objects from Stages 1–7 are in use by pytest.

A brand-new hosted project would still need Auth + Storage platform schemas, `seed.sql`, and `supabase migration up` — not a PostGIS-only container. That check is a Stage 8.2 step on a **new** project id and ports, after billing approval.

## Licensing (D25 unchanged)

Verified for **local non-commercial academic fitting** of official TACO via Zenodo CC BY 4.0 record and the paper’s “free copyright licences” statement. Unresolved for public hosting: per-image Flickr deeds not re-fetched; JSON `null` / `"CC"` / ODbL tags not rewritten; ODbL does not license JPEGs; checkpoints not cleared for redistribution or hosted inference. Public Profile A must keep detection off and must not ship `best.pt`.

## Remaining blockers before Stage 8.2

1. Explicit approval naming a **budget** and authorizing billing.
2. New **private** hosted Supabase project (not this local CLI stack).
3. Domain / TLS certificate choice (Caddy + public IPv4 vs excluded Route 53).
4. Confirm EC2 on-demand prices in the AWS console for `ap-south-1` (aggregator used for planning; official HTML table is region-scripted).
5. Multi-arch Docker build on Linux (this Mac is arm64; `python:3.11-slim` should be multi-arch; PostGIS 17-3.5 was not).
6. D25: no public weights.
7. Seeded password `LocalDev-148` must **not** appear in a hosted project.
8. Uncommitted tree: Stage 8.2 should not push until a human reviews gitignore and omits `data/`, `models/`, `.env`.

## Proposed Stage 8.2 (not authorized)

1. Pin compose/Docker to Profile A (`DETECTION_ENABLED=false`).
2. Non-root users, Caddy TLS, health checks, restart policies.
3. GitHub Actions: pytest subset that does not need GPU, `tsc`, oxlint, build — **no** AWS credentials, **no** image push until a manual environment approval.
4. Terraform for one VPC, one public subnet, one security group (22 from operator IP, 80/443 public), one `t4g.medium` (or `t3.medium` if amd64), 30 GiB gp3, one Elastic IP, optional ECR.
5. Fresh hosted Supabase + `migration up` + synthetic seed only.
6. Execute the cleanup plan in `STAGE8_CLEANUP_AND_ROLLBACK.md` after the demonstration window.

## Regression (Stage 8.1)

| Suite | Result |
| --- | --- |
| Backend pytest | **119 passed**, 0 failed, 0 skipped (112 baseline + 7 `test_stage81_consistency.py`) |
| ML unittest | **14 passed** (frozen TACO test not read) |
| Vitest | **15 passed** |
| `tsc -b` / oxlint / `vite build` | pass (existing oxlint warnings only) |
| Playwright `--workers=1 --retries=0` | **33 passed, 1 failed**, 0 skipped, 0 retries |

The Playwright failure was `[mobile] supervisor runs and approves a hand-checked plan` hitting its **intentional 60 s** budget. The snapshot showed the Route planner already open with a very large Simulated day list (`ops-recovery-*` rows from prior recovery tests). The same test was re-run once in isolation (`--project=mobile`, retries 0) and **passed in 2.4 s**. Timeout was not raised and the assertion was not weakened. Desktop of the same spec passed in the full run. This is shared-database list growth on Pixel 5, recorded historically in the spec comment.

**4 December 2026:** `GET /scenarios?for_picker=true` caps the operations combobox at 40 rows, omits `ops-recovery-*` unless `include_id` is the current day. Full Playwright then **34 passed**, including mobile planner in **2.2 s**. See `STAGE8_ACADEMIC_HOSTING.md`.
