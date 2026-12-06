# Updating the AWS website to the current application (D42)

Prepared 6 December 2026. **Nothing here has been applied.** AWS, the EC2 instance and the hosted Supabase project were not touched. Each step below needs the owner's go-ahead.

## What is live now

From `STAGE8_AWS_DEPLOYMENT.md` (4 December 2026):

- **Site:** https://3-26-237-95.sslip.io on one `t4g.small` (ARM64, 1.8 GiB RAM plus 2 GiB swap) in ap-southeast-2. It runs Docker Compose (`compose.hosted.yaml` + `compose.hosted.public.yaml`) and Caddy for HTTPS.
- **Database and sign-in:** a hosted Supabase Free project (Sydney).
- **Migrations:** 14 applied, `20261201120000` to `20261203042000`.
- **Images:** `swachhasetu-api-inference:arm64` and `swachhasetu-web:arm64`, built on the Mac from the Stage 5–8 tree and loaded on the instance. The instance does not rebuild them.
- **Demo users:** five, named `hosted-*@swachhasetu.example`. Their passwords are kept outside the repository.

The live site is therefore the Stage 8 interface, not the current five-role website.

## What the update needs

### 1. Database: three new migrations, in order

| File | What it does | Risk |
|---|---|---|
| `20261205120000_simple_workflow.sql` | Adds `fleet_vehicles`, `cleanup_jobs` and `vehicle_issues`. Adds staff phone, active and on-duty fields. Repoints `complaints.cleanup_task_id` to `cleanup_jobs` (`NOT VALID`, so old rows stay). Adds the job guard trigger and RLS. | Additive. Old tables stay. |
| `20261205180000_citizen_feedback.sql` | Adds the `report_feedback` table. Lets server-side code (no signed-in user) update complaints in `complaints_guard`. | Additive. The guard change matches `cleanup_jobs_guard`. |
| `20261206090000_pickup_before_approval.sql` | A check constraint, so a job cannot be completed while its pickup is pending. | Fails only if such a row already exists. The hosted data is a small synthetic seed, so check first: `select count(*) from cleanup_jobs where status='completed' and pickup_status='pending'` (the table is new, so expect 0). |

Procedure:
1. Back up the hosted database first: `supabase db dump` with the project linked, or `pg_dump` through the session pooler.
2. Apply with `supabase db push` against the linked hosted project, or with `psql` through the pooler, one file at a time and in order.
3. Confirm with `supabase migration list`.

Do not reset the hosted project.

### 2. Caddy: new API routes (already updated in the repository)

The old Caddyfiles forwarded only the Stage 2–7 API paths. The current app also calls `/jobs`, `/driver`, `/overview`, `/people`, `/public`, `/staff` and `/vehicle-issues`. Without these routes, the live Caddy sends those requests to the web container, and the new screens would break.

`deploy/Caddyfile` and `deploy/Caddyfile.private` now use one matcher, kept in step with the FastAPI OpenAPI paths:

```
@api path /health* /me* /authorization* /complaints* /jobs* /driver* /overview* /people* /public* /staff* /vehicles* /vehicle-issues*
```

The retired Stage 2–7 paths were removed. The model-file block (`*.pt`, `/weights*`, `/models*`) is now a `handle` placed first. Before, it was a `respond`, which Caddy runs after `handle` blocks, so it never fired; nginx still refused `.pt` files, so nothing was exposed.

Both files pass `caddy validate`. A local Caddy container proved the routing:
- every API prefix reaches FastAPI;
- `/map`, `/how-it-works`, `/app/...` and `/photos/...` reach the web container;
- `/weights/x.pt`, `/models/a` and `*.onnx` return 404.

On the instance, copy the new `deploy/Caddyfile` to `/opt/swachhasetu/deploy/Caddyfile` and restart only the `caddy` service.

### 3. Images: rebuild both on the Mac, then transfer

- **`swachhasetu-api-inference:arm64`:** rebuild from `backend/` (`Dockerfile.inference`). The image copies `app/`, so it picks up `app/workflow/` (the D39–D42 routes).
- **`swachhasetu-web:arm64`:** rebuild from `frontend/`. The build includes `public/photos/` (the licensed site photos) and the new pages. nginx already returns `index.html` for client routes.
- **Transfer:** use the same method that worked on 4 December. Run `docker save` into one gzip archive, check its SHA-256 on both machines, copy it with `scp`, then `docker load`. Last time the archive was about 383 MiB. Keep the previous images tagged (for example `:arm64-stage8`) for rollback.
- **Check:** the production web bundle must not contain `LocalDev-148`. This was checked locally on 6 December, because the demo sign-in buttons are development-only.

### 4. Environment on the instance

- **`backend/.env.hosted`:** must include `SUPABASE_SERVICE_ROLE_KEY`, used for staff account creation and photo storage. It already exists for photo uploads. No new variables are needed.
- **Web container:** keeps `API_BASE_URL=same-origin`.
- **CORS:** no change is needed, because the browser calls the API on the same origin through Caddy.

### 5. After the switch

1. `curl https://3-26-237-95.sslip.io/health` and `/public/pulse` should both return JSON.
2. Sign in as each hosted demo role. As **hosted-administrator**, add a vehicle and set **hosted-driver** as its usual driver. Without a vehicle, the driver's route is empty.
3. Run the short demo from `USER_GUIDE.md`: report, assign with a vehicle, after photo, collected, approve, citizen confirms.

### 6. Rollback

1. Retag and start the previous images, and restore the previous Caddyfile.
2. The migrations are additive, so the old interface keeps working with the new tables present. Do not roll SQL back by resetting the project.

### Cost

There is no new AWS or Supabase resource and no paid service. The instance, IPv4 address and disk are unchanged.

## Photo check: restored locally, off on the hosted site (D43)

The supervisor card described below now exists (`PhotoCheck.tsx`) and was verified locally. `compose.hosted.yaml` sets `DETECTION_ENABLED=false` and mounts no weights, so the hosted site shows no card. The memory and licensing reasons below still apply.

## Assessment: restoring the Faster R-CNN photo check

**Verdict: feasible as a small, optional supervisor-only card, with no schema or API change.** The cost is runtime memory on the current instance, not code complexity.

**What already exists**

- **Backend:** `backend/app/stage5/` is still mounted. On each new report, `schedule_analysis` queues a job when `DETECTION_ENABLED=true`. A background worker runs the locked Faster R-CNN ResNet-50 FPN checkpoint on the CPU (hash-checked before loading). `GET /complaints/{id}/analysis` returns advisory boxes with explicit disclaimers. The detector does not change report status, staffing or vehicles.
- **Access:** goes through complaint RLS. That works with the D39 city-wide supervisor access. Workers and drivers are refused. Citizens get counts only.
- **Hosted setup (before D43):** `compose.hosted.yaml` set `DETECTION_ENABLED=true`, with an inference-only checkpoint mounted read-only and an allowlist of hosted demo emails (`DETECTION_ALLOWED_EMAILS`). It is now off.
- **Tests:** existing Stage 5 tests cover disabled, fake-enabled, failure and permission cases.

**What restoring it would take**

- One frontend component on the supervisor report page, about 100 lines: a collapsed card titled "Photo check (advisory)". It draws the boxes over the photo when status is `completed`, and says "No suggestion available" otherwise. It shows nothing at all when detection is off (`not_scheduled` or `unavailable`).
- No change to the worker, driver or citizen screens, and no new navigation.

**Risks and limits to state at the demo**

- **Memory:** about 1.1 GiB RSS during inference (D37), against `mem_limit: 1100m` and 1.8 GiB RAM on the `t4g.small`. Inference has never been run on the instance, so it could hit the memory limit and restart the API under load. Test it once off-demo before relying on it.
- **Speed:** about 0.4–0.6 s per photo on CPU, one at a time.
- **Training data:** the model was trained on TACO photos, not Bengaluru street photos. Scores are ranking scores, not probabilities. An empty result does not mean there is no waste.
- **Licensing (D25 and D37):** private academic inference only. Weights are never served (Caddy and nginx both block model files). There is no public weight distribution, and the allowlist must stay.

**Recommendation:** keep detection off for the demonstration and present it as a documented, tested research component. If wanted afterwards, add the supervisor card behind the existing `DETECTION_ENABLED` flag, and measure memory on the instance with the flag on first.
