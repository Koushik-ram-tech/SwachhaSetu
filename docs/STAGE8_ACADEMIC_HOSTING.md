# Stage 8 — Academic project hosting (not provisioned)

Date: **4 December 2026**. Academic prototype SwachhaSetu (ಸ್ವಚ್ಛ ಸೇತು). **No AWS, Render, Vercel, or hosted Supabase resources were created. No billing. No commit. No domain purchase.**

This pack supersedes the Stage 8.1 default of “Supabase Pro + t4g.medium + detection off” for a **class demonstration URL**. Stage 8.1 writings remain as the enterprise-shaped baseline. This revision keeps **actual ResNet-50 FPN CPU inference** where the licenses below allow it.

## Recommendation

**Configuration 3:** one AWS `t4g.small` (arm64, 2 GiB) in `ap-south-1` running Docker Compose (`web` + `api`), plus **Supabase Free**. Frontend and API share the instance. Public URL is the **EC2 public DNS** (`ec2-….ap-south-1.compute.amazonaws.com`) or the public IPv4. No purchased domain. No Kubernetes, NAT, ALB, or paid database.

Detection: `DETECTION_ENABLED=true` on that host only, with **privately mounted** `inference_only.pt` (not in the image, not on a public registry). `uvicorn` **workers = 1**. Complaint limit **20**. Synthetic seed only.

If Linux RSS is higher than this Mac measurement, step to **`t4g.medium` (4 GiB)** without changing the rest of the design.

**Do not use Render Free (512 MiB)** for the detection-on API. **Do not put OR-Tools or ResNet on Vercel** (serverless time, body size, and no long-lived model process).

## Measured memory (this Mac, 4 December 2026)

Source: `docs/stage8_memory_measurement.json`. Host `macOS-27.2.1-arm64`. Synthetic 640×480 JPEG. Frozen TACO test was not opened. Training `best.pt` was not overwritten.

| Process | Peak RSS | Notes |
| --- | --- | --- |
| OR-Tools hand-checked solve (`backend/.venv`) | **117.6 MiB** | `feasible` in 9 ms |
| ResNet-50 load + CPU inference (`ml/.venv`, `inference_only.pt`) | **1110.7 MiB** | load 609.0 MiB; inference 1110.7 MiB; 596 ms; 34 advisory boxes (not kilograms) |
| Sum of separate peaks | **1228.3 MiB** | overestimates one process |

Smallest instance that fits the measured peaks:

| Platform | Smallest type that fits | Why |
| --- | --- | --- |
| AWS EC2 | **t4g.small (2 GiB)** | 1.11 GiB inference + ~0.12 GiB solver; t4g.micro (1 GiB) would OOM |
| Render | **1 CPU / 2 GB ($25/mo)** | Free and Starter are **512 MiB** |
| Vercel Hobby | **not suitable for the API** | no persistent ResNet process |

Leave **workers=1**. A second uvicorn worker would roughly double the detector RSS.

Local Postgres (this development database, **not** a hosted seed): **112 MB**, 500 complaints, 192 scenarios. A hosted project must **not** clone that clutter. Seed only the demonstration scenarios. 112 MB plus synthetic JPEGs fits **Supabase Free 500 MB database / 1 GB storage**. Pause-after-7-days-inactivity remains a product limit, not a size problem.

## Three configurations

Prices fetched **4 December 2026**. AWS Mumbai compute still uses the **3 December aggregator** rates in `STAGE8_COST_ESTIMATE.md` (t4g.small **$0.0112/h** unofficial). Confirm in the AWS console before spend. INR uses the same FX placeholder as 8.1 (USDINR 92.9318, 2 Dec 2026). GST extra. **No Free Tier assumed.**

| | (1) Vercel + Render + Supabase Free | (2) Vercel + EC2 + Supabase Free | (3) EC2 all-in + Supabase Free |
| --- | --- | --- | --- |
| Frontend URL | `*.vercel.app` (Hobby $0) | `*.vercel.app` | EC2 public DNS / IPv4 |
| API | Render Docker web service | same EC2 as 8.1 API | same process/host as frontend reverse-proxy |
| ResNet | only on Render **≥2 GB** ($25) | on EC2 | on EC2 |
| OR-Tools | on Render | on EC2 | on EC2 |
| Cold start | Render **Free** spins down after 15 min (~1 min wake). Paid Render stays up. | none if instance running | none if instance running |
| Idle spin-down | Free yes | no | no |
| Monthly (detection **on**) | **~$25** Render 1c-2g + $0 Vercel + $0 Supabase | **~$13.7** t4g.small+IPv4+20 GiB gp3 | **~$13.7** same AWS lines, no Vercel |
| Monthly (detection **off**) | **$0** if Render Free hours last (750 h/mo, 512 MiB) | ~$13.7 still (instance size) | ~$13.7 still |
| Why not pick | Render 2 GB costs more than EC2 2 GiB; Free cannot hold ResNet | extra origin (Vercel) without lowering AWS RAM | — **recommended** |
| Why consider | no AWS account | CDN for static assets | one host, one URL, cheapest with ResNet |

Render compute (official [render.com/pricing](https://render.com/pricing), 4 Dec 2026): Free 512 MB $0; 0.5 CPU 512 MB $7; **1 CPU 2 GB $25**; 2 CPU 4 GB $85. Hobby workspace $0 + compute.

Vercel Hobby (official [vercel.com/docs/plans/hobby](https://vercel.com/docs/plans/hobby)): $0; 300 s function cap; 4.5 MB body (platform limits page). Static Vite frontend fits; this FastAPI stack does not.

Supabase Free (official [supabase.com/pricing](https://supabase.com/pricing)): $0; 500 MB DB; 1 GB file storage; 5 GB egress; **paused after ~1 week of low activity**; 2 active projects. Pro $25 is **not required** for the measured 112 MB development database if the hosted seed stays synthetic and small.

## Licensing reassessment (D37, revises D25)

Sources read again on 4 December 2026:

| Source | What it actually says | Used as |
| --- | --- | --- |
| Zenodo [10.5281/zenodo.3587843](https://doi.org/10.5281/zenodo.3587843) `TACO.zip` | Record labeled CC BY 4.0, object-detection training purpose. HTML 500 on this fetch; prior Stage 5 capture stands. | Dataset **bundle** licence, not a rewrite of per-image JSON |
| [tacodataset.org](http://tacodataset.org/) Terms | Annotations **CC BY 4.0**. Images may have **different public licences**; missing licence **defaults to CC BY 4.0**. “You can do whatever you want with TACO as long as you cite us.” | Primary site terms |
| arXiv [2003.06975](https://arxiv.org/abs/2003.06975) | Images under **free copyright licences**; Flickr-hosted originals | Supporting |
| [github.com/pedropro/TACO LICENSE](https://github.com/pedropro/TACO) | **MIT** for the **toolkit software** | Does **not** license photographs |
| [torchvision models](https://docs.pytorch.org/vision/stable/models.html) | Library BSD-3-Clause; **pretrained weights may carry dataset-derived terms**; user must decide permission | COCO_V1 init caution |
| [COCO terms](https://cocodataset.org/dataset/termsofuse.htm) | Annotations CC BY 4.0. Consortium **does not own** image copyright; Flickr ToU | Pretrained backbone, not TACO JPEGs |

D25 remains correct that JSON `null` / `"CC"` / ODbL strings are **not rewritten**, that **TACO photographs must not be redistributed**, and that **academic status does not override** a licence. D25 over-collapsed “public model deployment” with photograph redistribution.

Separated uses:

| Use | This prototype |
| --- | --- |
| **Private server-side model storage** | Allowed on a host the operator controls. `best.pt` and `inference_only.pt` stay gitignored, out of Docker layers, out of public registries. |
| **Restricted academic inference** | Allowed for this demo: run the privately stored ResNet on **user-uploaded** photographs (synthetic in the hosted seed), return advisory boxes, cite Proença & Simões 2020. This is **not** hosting TACO/Flickr JPEGs. Photograph licences do **not** automatically forbid that numerical use. They also do **not** grant a commercial SaaS right. |
| **Public weight distribution** | **Not done.** No GitHub release, no public S3, no image `COPY` of `*.pt`. |
| **Original dataset redistribution** | **Not done.** No `TACO.zip`, no Flickr rehost, no frozen-test access. |

Indian Copyright Act s.52(1)(a)(i) is still supporting context, not a blanket exemption.

Inference-only artifact (no retrain): `data/cache/stage5/runs/baseline_resnet50/inference_only.pt`, **165,726,828** bytes, file SHA-256 `e866b79b97750d1e149ac844c8c14f75c693446d55098a741f11fee7b55d0731`. Source `best.pt` unchanged (330,056,225 bytes, protocol SHA-256 `89b5bc45…`). Dropped keys: optimizer, scheduler, history, epoch fields. Runtime still reports the **source** SHA-256 so Stage 5.6 identity is unchanged.

Cite on any public demo page: Proença, P.F. & Simões, P. (2020). TACO: Trash Annotations in Context for Litter Detection. arXiv:2003.06975. Torchvision Faster R-CNN ResNet-50 FPN.

## Security (unchanged rules)

RLS on; private photographs; FastAPI JWT iss/aud; complaint daily limit **20**; roles unchanged; no `LocalDev-148` on a hosted Auth project; service-role key only on the API host; CORS = the public origin; API 8000 not published; Studio and Postgres port not public.

## Exact deployment steps (stop before doing them)

Nothing below has been executed.

### A. Shared preparation (local, already possible)

1. Keep `DETECTION_CHECKPOINT` pointing at `inference_only.pt` or `best.pt`. Default image remains detection-off.
2. Export weights if missing: `ml/.venv/bin/python scripts/export_inference_checkpoint.py` (does not train).
3. Seed a **new** hosted project with synthetic scenarios only (`hand-checked-1`, `ops-sync-demo-2`). Do not dump 192 local recovery rows.
4. Build images on the **target architecture** (Graviton arm64 or amd64). Do not copy a Mac-only image.
5. Confirm `backend/Dockerfile` does not `COPY` `*.pt`.

### B. Configuration 3 (recommended) — after budget approval

1. Create a **Free** Supabase org/project. New passwords. Not `LocalDev-148`.
2. `supabase link` + `migration up` + synthetic `seed.sql` only.
3. AWS account in `ap-south-1`: one VPC public subnet, SG 22/operator + 80/443 public, **no** 8000, **no** 5432.
4. Launch **t4g.small**, 20 GiB gp3, one in-use public IPv4.
5. Copy compose files and images. Mount `inference_only.pt` as a **host file** readable only by the API user.
6. Env on the instance: `DETECTION_ENABLED=true`, `DETECTION_DEVICE=cpu`, `COMPLAINT_DAILY_LIMIT=20`, hosted Supabase URL/keys, CORS = `http://<public-dns>` (HTTPS later).
7. Reverse-proxy `web` `/` and `api` `/` via Caddy or Nginx. Single `uvicorn` worker.
8. Health: `/health`. Create one simulated supervisor and one simulated citizen. Run the 17-step demo on synthetic data.
9. Set an AWS Budget alarm. Budgets **notify**; they do not stop instances.

### C. Configuration 1 — only if AWS is unavailable

1. Vercel Hobby: import `frontend/`, env `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_BASE_URL=https://<api>.onrender.com`. URL `*.vercel.app`.
2. Render: Docker `backend/Dockerfile` (detection-off) **or** `Dockerfile.inference` on **1c-2g ($25)** with a **secret file** for the checkpoint. Free 512 MiB is detection-off only.
3. Same Free Supabase project as above.
4. CORS = the Vercel origin.

### D. Configuration 2

Vercel as in C, API on the EC2 from B instead of Render. Two public origins; CORS must list the Vercel host.

## Cleanup if later provisioned

Follow `STAGE8_CLEANUP_AND_ROLLBACK.md`, plus: delete the Render service, delete the Vercel project, pause or delete the Free Supabase project, delete `inference_only.pt` from the VM. Stopping EC2 does not stop EBS, IPv4, or Supabase.

## Regression (4 December 2026)

| Suite | Result |
| --- | --- |
| Backend pytest | **122 passed** (including `test_stage82_hosting.py`) |
| ML unittest | **14 passed** (frozen TACO test not read) |
| Vitest | **15 passed** |
| Playwright `--workers=1 --retries=0` | **34 passed**, including mobile hand-checked planner in **2.2 s** |

## Files added locally

- `scripts/export_inference_checkpoint.py`
- `scripts/measure_hosting_memory.py`
- `backend/Dockerfile.inference`
- `compose.academic.yaml`
- `frontend/vercel.json`
- `render.yaml` (Free / detection-off default)
- `docs/stage8_memory_measurement.json`
