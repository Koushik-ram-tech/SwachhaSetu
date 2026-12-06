# Stage 8.3 — Configuration 3 deployment preparation

Date: **4 December 2026**. Academic prototype SwachhaSetu (ಸ್ವಚ್ಛ ಸೇತು). **Provisioning checkpoint: nothing launched. No AWS instance, no hosted Supabase project, no paid plan, no commit, no push.**

Selected: EC2 **t4g.small** `ap-south-1`, ARM64, 20 GiB encrypted gp3, Compose, one Uvicorn worker, Supabase Free, privately mounted ResNet-50 CPU inference, trusted HTTPS without a purchased domain. Monthly AWS Budget alert **$20**. Account: AWS **Free plan**, displayed end **10 May 2027**, **$100** credits. Operator forbids a Paid-plan upgrade.

## Verification results

### 1. t4g.small Free-plan eligibility

Official EC2 Free Tier table ([docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html), fetched 4 Dec 2026) lists **free-tier-eligible instance types**:

`t3.micro`, `t3.small`, **`t4g.micro`**, **`t4g.small`**, `t8i.micro`, `t8i.small`, `t9g.micro`, `t9g.small`, **`c7i-flex.large`**, **`m7i-flex.large`**.

Eligible EBS types include **gp3**.

**`t4g.medium` is not on that list.** Do not treat it as Free-plan eligible. If 2 GiB is not enough, **stop** and request approval to use **`c7i-flex.large`** or **`m7i-flex.large`** (x86_64, Free-eligible). Those need **linux/amd64** images, not the ARM64 image prepared here.

This machine does not have the AWS CLI. **Availability in `ap-south-1` must be confirmed in the EC2 console** (Launch instance → t4g.small → Mumbai) before apply. Command to run on an authorized machine:

```bash
aws ec2 describe-instance-types --region ap-south-1 \
  --instance-types t4g.small c7i-flex.large m7i-flex.large \
  --query 'InstanceTypes[].{Type:InstanceType,Arch:ProcessorInfo.SupportedArchitectures,Mem:MemoryInfo.SizeInMiB,Free:FreeTierEligible}'
```

### 2. Regional list prices (cash, before credits)

Official HTML On-Demand table is region-scripted; Mumbai **Linux t4g.small $0.0112/hour** is from the AWS Price List (third-party republication 3–4 Dec 2026: instances.usage.ai / Skudex). **Re-read the price on the Launch page** before you click Launch.

Official public IPv4 ([aws.amazon.com/vpc/pricing](https://aws.amazon.com/vpc/pricing/), 4 Dec 2026): **$0.005/hour in-use or idle**.

gp3 Mumbai still uses the Stage 8.1 aggregator **$0.0912/GB-month**; confirm on the EBS pricing widget for `ap-south-1`.

| Line (730 h month) | List USD | Covered by Free credits? |
| --- | --- | --- |
| t4g.small Linux | 730 × 0.0112 = **8.18** | Yes if type stays Free-eligible |
| Public IPv4 × 1 | 730 × 0.005 = **3.65** | Credits apply; still counts toward $20 alert |
| 20 GiB gp3 @ 0.0912 | **1.82** | gp3 is Free-eligible type |
| Data-out < 100 GB | **0** | Official 100 GB/month free (not China/GovCloud) |
| AWS Budgets (first two) | **0** | |
| NAT / ALB / Route 53 / GPU | **0** | Not used |
| **List total** | **~13.65** | Under $20 alert |
| T4g Unlimited surplus CPU | **$0.04 / vCPU-hour** official | Can blow the $20 alert if inference+solver pegs both vCPUs |

India GST extra. **Do not enable T4g Unlimited surplus without watching CPU credits.** After launch, set credit specification to **standard** if the Budget approaches $20.

### 3. Credit coverage vs Free-plan clock

Official Free plan ([docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html)): ends at **six months or when credits hit zero**, whichever is first. **The account then closes unless you upgrade to Paid.** You forbade that upgrade, so usage **must** stay inside the $100 credits until **10 May 2027**.

$100 / ~$14 list ≈ **7 months** of this stack if CPU-credit surplus stays near zero. The plan end date is earlier (~5 months from 4 Dec 2026). Credits are enough on paper. The $20 Budget is an **email alarm only**; it does not stop instances.

### 4. HTTPS without a purchased domain

Let’s Encrypt **refuses** `*.compute.amazonaws.com` (ACME `rejectedIdentifier` / policy blacklist).

Working strategy (no registrar purchase):

1. Launch with one in-use public IPv4.
2. Set `PUBLIC_HOST` to **`<a>-<b>-<c>-<d>.sslip.io`** (or `nip.io` if sslip.io is rate-limited). Those names resolve to that IPv4. Let’s Encrypt **does** issue per-host HTTP-01 certs for them ([nip.io](https://nip.io/) TLS notes; sslip.io check Oct 2026).
3. Caddy (`deploy/Caddyfile`) obtains and renews the cert. Open **80 and 443**. Redirect HTTP → HTTPS. No plaintext Auth.
4. Fallback: a **free DuckDNS** hostname if shared-domain rate limits hit.
5. Optional later: Let’s Encrypt **IP-address certificates** (short-lived, GA 2026) if Caddy’s CA profile supports them on the instance.

Do **not** use a Caddy internal/self-signed cert for public users.

### 5. Hosted Supabase (not created)

Free project is allowed ($0). **Do not create it until you authorize provisioning.**

IPv4-only EC2: official Connect table ([supabase.com/docs/guides/database/connecting-to-postgres](https://supabase.com/docs/guides/database/connecting-to-postgres)):

- Direct `db.<ref>.supabase.co:5432` is **IPv6** (or paid IPv4 add-on on **Pro**, which is forbidden).
- Use **shared pooler, session mode** (IPv4 on every plan), Dashboard → Connect → Session pooler, port **5432**, username `postgres.<ref>`. Put that in `DATABASE_URL`.
- Auth/Storage HTTPS APIs are IPv4-reachable; the frontend uses them, not Postgres.
- Migrations: after `supabase link`, `supabase db push` **or** SQL editor applying files in `supabase/migrations/` in version order. Do **not** `db dump` the local 192-scenario database.
- Pause after ~7 days of low activity remains a Free-plan behaviour.

### 6. Model identity (this machine, 4 Dec 2026)

| Artifact | Bytes | SHA-256 |
| --- | --- | --- |
| Training `best.pt` (unchanged) | 330,056,225 | `89b5bc450462b90d0b26fe975c184c8f22eeeceacf14c3ae9eaae4c4f91b4f83` |
| Inference-only export | 165,726,828 | `e866b79b97750d1e149ac844c8c14f75c693446d55098a741f11fee7b55d0731` |

`shasum -a 256` on both files **matched** those recorded values. Runtime still reports the **source** hash. Frozen TACO test was not opened.

### 7. Weights are not downloadable

- Dockerfiles do not `COPY` `*.pt`.
- Compose bind-mounts the file at `/weights/inference_only.pt` **read-only**, not under the Nginx docroot.
- Port **8000 is not published**.
- Caddy returns **404** for `*.pt` / `/weights*`.
- Nginx `deny` for `*.pt`.
- No FastAPI static mount.

### 8. Authorized inference

`DETECTION_ALLOWED_EMAILS` (comma-separated). Empty = local tests unchanged. Hosted value = dashboard demo accounts only. Unauthorized submissions get `unavailable` / `detection_not_authorized`, not boxes. Disable **public sign-up** in hosted Auth. Planner/recovery remain supervisor/admin.

### 9. Transfer review

Do **not** copy: `data/raw/`, `data/cache/` except `inference_only.pt`, `ml/.venv`, `backend/.env`, `LocalDev-148`, TACO JPEGs, training `best.pt` (optional keep off-box). Tracked UI screenshots in `docs/stage1-screenshots` etc. are UI chrome, not TACO photos; still omit them from the instance. `.env*` is gitignored except examples.

## Combined memory

Mac-process peaks (8.2): OR-Tools **117.6 MiB**, ResNet CPU **1110.7 MiB**.

Linux ARM64 image `swachhasetu-api-inference:local`, **2 GiB cgroup**, same process, OR-Tools then ResNet: peak RSS **974.0 MiB**, no OOM (`docs/stage83_linux_memory.json`). Inference 2954 ms. Nginx/Caddy/OS are extra (typically tens of MiB + Amazon Linux). **t4g.small remains the selected type.** `compose.hosted.yaml` caps the API at **1800m**.

Re-run with:

```bash
chmod +x scripts/measure_linux_container_memory.sh
scripts/measure_linux_container_memory.sh
```

That build is **local only**. If the 2 GiB cgroup OOMs, **do not launch t4g.small**. Request **c7i-flex.large** or **m7i-flex.large** instead.

`compose.hosted.yaml` sets `mem_limit: 1800m` on the API and **cpus: 1.5** so the host kernel and Caddy keep headroom.

## Remaining blockers (must clear before Launch)

1. Confirm **t4g.small** is listed and **Free tier eligible** on the **ap-south-1** Launch screen.
2. Confirm on-demand **$0.0112/h** (or the live cell) and gp3 Mumbai rate.
3. Confirm credit **balance ≥ expected first-month list (~$14)** and plan end **10 May 2027**.
4. Linux ARM64 combined RSS **974 MiB** in a 2 GiB cgroup (done). Re-check `docker stats` after Caddy+Nginx are up on the instance.
5. You must **authorize** (a) creating a Supabase Free project, (b) launching EC2, (c) any git commit.
6. Supply **SSH source IPv4**, **ACME email**, and **demo account emails** for the allowlist.
7. Numerical equivalence script: `ml/.venv/bin/python scripts/verify_inference_equivalence.py` (synthetic JPEG). Record JSON before shipping weights.

## Console + command checklist (do not run until authorized)

### A. Local, already safe

1. `shasum -a 256 data/cache/stage5/runs/baseline_resnet50/inference_only.pt` → `e866b79b…`
2. `ml/.venv/bin/python scripts/verify_inference_equivalence.py`
3. `scripts/measure_linux_container_memory.sh`
4. Keep `supabase/seed.sql` **off** the host. Use `supabase/seed.hosted.sql` plus dashboard users.

### B. AWS console (after authorization)

1. Region **Asia Pacific (Mumbai) ap-south-1**.
2. Billing → Budgets → Create **cost budget** `$20` monthly, email you, **Actual** 50/80/100% and **Forecasted** 100%. First two budgets are free. This does **not** stop resources.
3. EC2 → Launch instance:
   - Name `swachhasetu-demo`
   - AMI **Amazon Linux 2023** ARM64, Free-tier eligible badge
   - Type **t4g.small** (confirm Free-tier eligible badge)
   - Key pair you control
   - VPC default, **auto-assign public IPv4**
   - Storage **20 GiB gp3, encrypted**
   - Security group:
     - SSH **22** source **your IP only**
     - HTTP **80** `0.0.0.0/0`
     - HTTPS **443** `0.0.0.0/0`
     - **No** 8000, **No** 5432
4. Launch. Copy public IPv4. Do **not** allocate a second Elastic IP (idle IPv4 still bills).
5. After SSH: `sudo dnf install -y docker; sudo systemctl enable --now docker; sudo usermod -aG docker ec2-user` then reconnect.

### C. Hosted Supabase Free (after authorization)

1. New org/project, **Free**. New DB password. **Not** `LocalDev-148`.
2. Auth → disable public sign-ups. Invite only allowlisted emails. Confirm emails.
3. Copy anon key, service-role key, JWT secret into instance `backend/.env.hosted` (from `.env.hosted.example`).
4. Connect → **Session pooler** connection string → `DATABASE_URL`.
5. `supabase link --project-ref <ref>` then `supabase db push` from this repo **or** paste migrations in order in the SQL editor.
6. Run `supabase/seed.hosted.sql` after substituting hosted user UUIDs.
7. Storage: private `complaint-photographs` bucket as in local migrations; no public policies.

### D. Instance compose

```bash
# on the Mac, after authorization
PUBLIC_IP=<instance-ipv4>
scp -i <key.pem> backend/.env.hosted ec2-user@$PUBLIC_IP:
scp -i <key.pem> data/cache/stage5/runs/baseline_resnet50/inference_only.pt ec2-user@$PUBLIC_IP:
# rsync the repo WITHOUT data/raw, data/cache, venvs, .env
rsync -az --exclude data --exclude '**/.venv' --exclude node_modules --exclude .env \
  -e "ssh -i <key.pem>" ./ ec2-user@$PUBLIC_IP:~/SwachhaSetu/
```

On the instance:

```bash
chmod 400 ~/inference_only.pt
mkdir -p ~/SwachhaSetu/data/cache/stage5/runs/baseline_resnet50
mv ~/inference_only.pt ~/SwachhaSetu/data/cache/stage5/runs/baseline_resnet50/inference_only.pt
mv ~/.env.hosted ~/SwachhaSetu/backend/.env.hosted
export PUBLIC_HOST=$(echo "$PUBLIC_IP" | tr . -).sslip.io
export ACME_EMAIL=<your-email>
export SUPABASE_URL=...
export SUPABASE_ANON_KEY=...
export API_BASE_URL=https://$PUBLIC_HOST
# CORS_ORIGINS in .env.hosted must equal https://$PUBLIC_HOST
cd ~/SwachhaSetu
docker compose -f compose.hosted.yaml up -d --build
curl -I "https://$PUBLIC_HOST/health"
```

Uvicorn command in the inference image: `--workers 1 --limit-concurrency 8`. Detector lock remains one inference at a time.

### E. Stop / cleanup (when the demo ends)

Follow `STAGE8_CLEANUP_AND_ROLLBACK.md`. Terminate instance **and** delete the volume. Do not leave an idle public IPv4. Pause/delete the Free Supabase project. Delete `inference_only.pt` from the VM first.

## Approval checkpoint

**Waiting on you** to authorize: (1) Supabase Free project, (2) EC2 t4g.small launch, (3) optional git commit. Local ARM64 image and 2 GiB cgroup measurement are already done. No cloud resource has been created in this stage.

Regression this pass: backend pytest **124** collected (one duplicate-pair unique-violation flake on `test_e_near_resolved_is_labelled` re-ran **passed**); ML **14**; Vitest **15**. Playwright **34** was not re-serialized in 8.3; Nginx only adds a `*.pt` deny. Prior 8.2 Playwright was 34/0/0 including mobile planner 2.2 s.
