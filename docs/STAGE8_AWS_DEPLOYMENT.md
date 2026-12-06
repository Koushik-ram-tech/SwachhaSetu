# Stage 8.3 — AWS Configuration 3 deployment (actual)

Date: **4 December 2026**. Academic prototype SwachhaSetu (ಸ್ವಚ್ಛ ಸೇತು). Not a BBMP / BSWML / Greater Bengaluru Authority system.

This record is the live Configuration 3 run on the operator-created EC2 instance and hosted Supabase Free project. Public HTTPS on **https://3-26-237-95.sslip.io/** is enabled. The site does not require an SSH tunnel.

## Infrastructure (operator-created; not provisioned by this run)

| Item | Actual |
| --- | --- |
| Instance name | SwachhaSetu |
| Region | ap-southeast-2 |
| Type | t4g.small, ARM64 |
| OS | Ubuntu Server 24.04 LTS (kernel reported `7.0.0-1018-aws`) |
| Public IPv4 | 3.26.237.95 |
| RAM / swap | 1.8 GiB physical, 2.0 GiB swap |
| Disk | 20 GiB gp3; after load **6.6 GiB used, 12 GiB avail** |
| CPU credits | Standard (not Unlimited) |
| AWS plan | Free plan with initial credits; no Paid upgrade |
| Hosted Supabase | Project ref `kulvalxkgzctdbvaptkl`, Sydney, Free, session pooler `aws-1-ap-southeast-2.pooler.supabase.com:5432` |

No extra EC2, NAT, load balancer, GPU, Kubernetes, paid domain, or Supabase Pro.

## What was applied

1. Fourteen hosted migrations (previously approved). History matches `20261201120000` … `20261203042000`. Not repeated on this step.
2. Minimal synthetic seed and five confirmed demo Auth users (`hosted-*@swachhasetu.example`). Passwords live only in `~/.config/swachhasetu/demo-accounts.env` (mode 600). Not `LocalDev-148`.
3. ARM64 images built on the Mac from the Stage 5–8 working tree (not git HEAD Stage 4):
   - `swachhasetu-api-inference:arm64` — linux/arm64, **1.81 GiB**
   - `swachhasetu-web:arm64` — linux/arm64, **77.2 MiB**
4. SCP of gzip archive `/tmp/swachhasetu-xfer/images-arm64.tar.gz` (**383 MiB**). SHA-256 on Mac and EC2: `9d8485971245e694913556e550661ef9f219f8059d9f3b1b49544e033361e85a`. `docker load` on the instance. **No rebuild on EC2.**
5. Inference-only checkpoint at `/opt/swachhasetu/weights/inference_only.pt`, SHA-256 `e866b79b97750d1e149ac844c8c14f75c693446d55098a741f11fee7b55d0731`. Source `best.pt` was not copied. Frozen TACO test was not opened.
6. Loopback-only Compose: `compose.hosted.yaml` + `compose.hosted.private.yaml`. Caddy HTTP on **127.0.0.1:8080→80**. Host has **no** public 80/443/8000 listeners. Caddy `auto_https off`.

The overnight `docker save | gzip | ssh docker load` pipe was aborted after it stalled. This run used SCP of the archive instead.

## Runtime

- API: Uvicorn `--workers 1 --limit-concurrency 8`, `mem_limit` 1100m, `COMPLAINT_DAILY_LIMIT=20`, `restart: unless-stopped`, json-file logs 10m×3.
- Detection: `DETECTION_ENABLED=true` inside the private stack only, allowlist **hosted-citizen / hosted-supervisor / hosted-administrator** `@swachhasetu.example`. Allowlist does not grant roles. Public HTTPS is not enabled, so this is not public detector access.
- D37 remains a documented licensing assessment, not independent legal clearance. **Model inference was not executed** on the instance in this session (RSS shows the checkpoint is mounted but not loaded).
- Frontend runtime `config.js` contains the publishable key and `apiBaseUrl: window.location.origin` (same-origin through Caddy). It does not contain `sb_secret_`, `DATABASE_URL`, or `LocalDev-148`. Weight URL `/weights/inference_only.pt` returns **404**.

## Measurements (loopback, 4 Dec 2026)

| Check | Result |
| --- | --- |
| `GET /health` on instance | 200, ~3–30 ms |
| `GET /health` via SSH tunnel | 200, ~0.52–0.81 s (path includes Mac→Sydney) |
| `GET /` | 200, 1483 bytes HTML |
| `GET /me` without token | 401 |
| After `docker restart` API | health 200, policy `unless-stopped` |
| API RSS | **102–151 MiB** / 1.074 GiB cgroup (no detector load) |
| Web RSS | **3.4 MiB** |
| Caddy RSS | **11 MiB** |
| Host | 1.8 GiB, ~1.2 GiB available, swap **68 KiB**, no OOM in `dmesg` |
| Public `:8000` | TCP timeout from this Mac |

### Five demo roles (SSH tunnel → `/me`, ES256)

| Role | `/me` | Supervisor probe |
| --- | --- | --- |
| citizen | 200, ~2.0 s | 403 |
| supervisor | 200, ~1.5 s | 200 |
| worker | 200, ~0.67 s | 403 |
| driver | 200, ~0.66 s | 403 |
| administrator | 200, ~0.59 s | 200 |

Auth grant ~0.3–0.9 s. Passwords were not written to logs or the frontend bundle.

## Trusted HTTPS (applied 4 Dec 2026)

Let’s Encrypt issued for **`3-26-237-95.sslip.io`** (CN and SAN match; issuer Let's Encrypt YE2; notBefore 4 Dec 2026, notAfter 4 Mar 2027). HTTP 308 redirects to HTTPS. HSTS is set. Compose overlay `compose.hosted.public.yaml` publishes **80/443** only. Host has **no** listener on **8000**.

Independence from the operator Mac: `docker.service` enabled; systemd unit `swachhasetu.service` starts the public compose stack after Docker; all three containers use `restart: unless-stopped`. Certificate material is in volume `swachhasetu_caddy_data`. Recovery steps: `docs/STAGE8_RUNTIME_RECOVERY.md`.

Demo passwords: `~/.config/swachhasetu/demo-accounts.env`. Hosted API secrets: `/opt/swachhasetu/backend/.env.hosted` and `~/.config/swachhasetu/hosted.env` (mode 600).

## Estimated AWS list cost

Unchanged from Stage 8.3 preparation: roughly **USD 13–15 / month** list for t4g.small + one public IPv4 + 20 GiB gp3 in ap-southeast-2, intended to be covered by Free-plan credits. Confirm the live Billing console. Do not enable T4g Unlimited surplus.

## Remaining limitations

- Detector weights stay private-mounted; public `*.pt` URLs 404. Detection is allowlisted to hosted demo citizen/supervisor/administrator emails. D37 is not legal clearance.
- New citizen registration still requires hosted email confirmation. SMTP was not purchased.
- SSH inbound is IP-restricted and can break when the operator NAT address changes. That does **not** take the public HTTPS site down.
- If AWS changes the public IPv4, sslip.io must be renamed; see recovery doc.
- Free Supabase Nano may pause after inactivity.
- Historical Ward 148 figures remain 2017 extracts, not a live roster.
- Worker **Cleanup evidence** and several other nav items remain **planned** placeholders in this UI. Supervisor recovery lives on the route planner page, not the worker evidence route.

No git commit or push was made for this deployment.
