# Stage 8.1 — AWS architecture (not provisioned)

Date: 3 December 2026. Recommendation only. No `terraform apply`, no EC2, no hosted Supabase.

## Options compared

| Option | Fit | Rejected because |
| --- | --- | --- |
| **Single EC2 + Docker Compose + hosted Supabase** | Matches the roadmap: one VM, web + API containers, Supabase remains auth/DB/storage | — recommended |
| Amplify/S3+CloudFront frontend + ECS/Fargate API | Extra IAM, networking, and monthly minimums for a class demo | Unnecessary complexity |
| Elastic Beanstalk | Hides compose; harder rollback story | Not required |
| EKS / Kubernetes | Roadmap forbids unnecessary managed orchestration | Out of scope |
| NAT gateway + private subnets + ALB | Extra ~$32+/month NAT plus ALB | Roadmap excludes NAT/ALB unless justified; a single public EC2 with security groups is enough for a synthetic demo |

## Recommended architecture

Region: **ap-south-1 (Mumbai)** — nearest to the Ejipura study context; still not an official municipal host.

- VPC default or a small dedicated VPC, **one public subnet**, no NAT gateway.
- One EC2: academic revision (D37) prefers **t4g.small** (2 vCPU, 2 GiB) from measured RSS (1.11 GiB detection + 0.12 GiB OR-Tools). Use **t4g.medium** (4 GiB) if Linux RSS is higher. Alternative **t3.small/medium** if the operator standardizes on amd64. **Do not** copy an Apple Silicon-built image and expect it to boot on amd64 without a rebuild.
- 30 GiB **gp3** root volume (OS + images + logs). Checkpoints stay off this disk for Profile A.
- One **in-use public IPv4** (Elastic IP if the address must survive stop/start).
- Security group: inbound 22/tcp from the operator IP only; 80 and 443 from 0.0.0.0/0; outbound 443 for Supabase and package refresh.
- Caddy (or Nginx with a later certificate) on the host or as a compose service terminates TLS. The frontend container currently listens on 80 only (`frontend/nginx.conf`).
- Compose services: `web` (static Nginx), `api` (uvicorn 8000, not published publicly — reverse-proxied). `DETECTION_ENABLED=false`.
- Hosted Supabase: private project, RLS on, Studio not on the public internet, service-role key only on the EC2 environment (SSM Parameter Store or instance role + Secrets Manager). **Not** in the image.
- IAM instance role: `ecr:GetAuthorizationToken` + pull if ECR is used; CloudWatch Logs put; **no** `s3:*` or `ec2:*` beyond describe. Operator uses a separate IAM user for Terraform.

Disk/CPU: local solver tests run on 8-task-class instances; 2 vCPU is acceptable for a demo. 2 GiB (`t4g.small`) is likely tight once Python, OR-Tools, and Nginx share RAM — hence medium.

Logging: journald + CloudWatch agent optional; do not log JWTs, photograph bytes, or citizen emails.

Backup: EC2 root snapshots are optional and **continue billing** after stop. Supabase Pro daily backups (7 days) cover the database if that plan is used. Prototype data is synthetic; snapshots are not a municipal archive.

DNS: **not required**. Roadmap excludes Route 53 unless justified. A public IPv4 plus HTTPS with a later hostname (or a free DNS at the operator’s registrar) is enough. No ALB.

## ARM64 vs AMD64

- This development Mac is **arm64**. `ortools==9.15.6755` publishes cp311 wheels for macOS arm64, manylinux aarch64, and manylinux x86_64.
- `python:3.11-slim` and `node:24-bookworm-slim` are multi-arch on Docker Hub.
- A measured failure: `postgis/postgis:17-3.5` had **no arm64 manifest** on this Docker daemon. Cloud Postgres is hosted Supabase (not that image). Application images must still be **built for the instance architecture** (`docker buildx --platform linux/arm64` or `linux/amd64`).
- PyTorch is **not** in the default API image. Profile B stays local.

## Alternatives

- **t3.small / t4g.small (2 GiB)** only if memory is measured under load and swap is accepted. Not the default recommendation.
- **Lightsail** $5–12 bundles can be cheaper but diverge from the written EC2+EBS+ECR estimate and IAM model. Not selected.

## Resources Stage 8.2 would create (names are proposals)

See `STAGE8_CLEANUP_AND_ROLLBACK.md`. Nothing below exists today.
