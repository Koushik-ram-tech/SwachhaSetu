# Stage 8.1 — Cost estimate (not billed)

Verification date: **3 December 2026** (8.1 Pro + t4g.medium). Academic revision **4 December 2026**: `STAGE8_ACADEMIC_HOSTING.md` targets **~$14/month** (`t4g.small` + IPv4 + 20 GiB gp3 + **Supabase Free**) with ResNet on-box, or **~$25/month** if Render 2 GB is used instead of EC2. Region for AWS: **ap-south-1** unless noted. Currency: USD, with INR using FBIL/RBI USDINR **92.9318** published **2 December 2026** (MSEI RBI reference-rate archive; [RBI archive](https://www.rbi.org.in/scripts/ReferenceRateArchive.aspx)). 3 December 2026 was not independently scraped from RBI HTML. **No AWS credits or Free Tier are assumed.** GST/VAT extra.

## Pricing sources

| Item | Source | Verified how | Confidence |
| --- | --- | --- | --- |
| EC2 On-Demand policy, 100 GB/month data-out free, T4g unlimited credits $0.04/vCPU-hour | [aws.amazon.com/ec2/pricing/on-demand](https://aws.amazon.com/ec2/pricing/on-demand/) | Fetched 3 Dec 2026 | Official policy |
| Public IPv4 $0.005/hour in-use or idle | [aws.amazon.com/vpc/pricing](https://aws.amazon.com/vpc/pricing/) | Fetched 3 Dec 2026 | Official |
| gp3 example $0.08/GB-month | [aws.amazon.com/ebs/pricing](https://aws.amazon.com/ebs/pricing/) | Fetched; example region not named as Mumbai | Official **us-class example** |
| gp3 **ap-south-1 $0.0912/GB-month**; t4g.small **$0.0112/hour**; t3.small **$0.0224/hour** | [aws-pricing.com/ap-south-1](https://aws-pricing.com/ap-south-1.html) aggregator | Fetched 3 Dec 2026 | **Unofficial** — confirm in AWS Price List / console before 8.2 |
| t4g.medium | Not shown as a first-party HTML cell in the fetched On-Demand page | Assumed 2× t4g.small aggregator = **$0.0224/hour** | **Unverified assumption** |
| ECR storage | Commonly $0.10/GB-month in US regions | Not region-confirmed for ap-south-1 | Unverified regional |
| CloudWatch Logs ingest | Regional; often ~$0.50/GB in US | Not confirmed for ap-south-1 | Unverified; budget a small amount |
| AWS Budgets | First two budgets free, then ~$0.02/budget/day historically | Not re-fetched | Treat first budget as **$0** |
| NAT / ALB / Route 53 | Excluded | Roadmap | $0 in this estimate |
| Supabase Pro from $25/month; $10 compute credits covering Micro; 8 GB disk, 250 GB egress, 100 GB file storage | [supabase.com/pricing](https://supabase.com/pricing) | Fetched 3 Dec 2026 | Official |
| FBIL/RBI USDINR 92.9318 (2 Dec 2026) | [MSEI RBI archive table](https://www.msei.in/markets/currency/historical-data/rbireferenceratearchives) | Third-party republication of RBI series | Use as planning FX only |

## Usage assumptions (Profile A, synthetic demo)

- One `t4g.medium`, Linux, On-Demand, 730 hours/month (or 168 hours for a 7-day window).
- One public IPv4 attached while running; Elastic IP remains billed if allocated while the instance is **stopped**.
- 30 GiB gp3 at aggregator Mumbai rate.
- Data transfer out < 100 GB/month → **$0** under the official 100 GB free allowance (China/GovCloud excepted; ap-south-1 is commercial).
- No NAT, no ALB, no Route 53 hosted zone.
- ECR optional 2 GiB.
- CloudWatch < 1 GiB logs/month — **not priced** (unverified region).
- One Supabase **Pro** org, one Micro project, usage inside included quotas. **Free plan is unsuitable**: 1-week pause and 500 MB database.
- Detection disabled; no GPU instance.
- Complaint cap 20/day; storage of synthetic JPEGs well under 100 GB.

## Monthly (30-day) planning numbers

| Line | USD | INR @ 92.9318 | Notes |
| --- | --- | --- | --- |
| t4g.medium compute (assumed $0.0224/h × 730) | 16.35 | 1,520 | **Unverified rate** |
| Public IPv4 ($0.005 × 730) | 3.65 | 339 | Official |
| gp3 30 GiB × $0.0912 | 2.74 | 254 | Aggregator Mumbai |
| ECR 2 GiB × $0.10 | 0.20 | 19 | US-typical; unverified in Mumbai |
| Data transfer | 0.00 | 0 | Under 100 GB free |
| NAT / ALB / Route 53 | 0.00 | 0 | Not proposed |
| AWS Budgets (first) | 0.00 | 0 | Assumed free |
| **AWS subtotal** | **~22.94** | **~2,132** | |
| Supabase Pro | 25.00 | 2,323 | Official; includes Micro credits |
| **Total** | **~47.94** | **~4,455** | Plus tax |

If the operator must use **amd64 `t3.medium`**, replace compute with aggregator t3.small × 2 ≈ $0.0448/h × 730 ≈ **$32.70** compute → total nearer **$64** / ₹5,950.

`t4g.small` ($0.0112/h × 730 = $8.18) saves ~$8/month if 2 GiB RAM is later proven enough.

## Seven-day demonstration

| Line | USD | INR | Notes |
| --- | --- | --- | --- |
| Compute 168 h × $0.0224 | 3.76 | 350 | Stop instance after |
| IPv4 168 h | 0.84 | 78 | Continues if EIP kept |
| gp3 (7/30 of 30 GiB) | 0.64 | 59 | Volume billed while it exists |
| Supabase Pro | 25.00 | 2,323 | Monthly subscription if the org exists |
| **Total if Supabase is created** | **~30.24** | **~2,810** | Dominated by Supabase month |
| **AWS-only if instance+volume deleted after 7 days and no hosted Supabase** | **~5.24** | **~487** | Local Supabase is not a cloud substitute for a public demo |

## Costs that continue after stopping compute

- EBS volume until deleted.
- Elastic IP / public IPv4 if still allocated (**idle $0.005/h**).
- ECR images until deleted.
- Snapshots until deleted.
- Supabase Pro until the org/plan is cancelled.
- CloudWatch log groups until deleted (usually small).

Stopping EC2 **does not** stop those lines.

## Not included

GPU, NAT (~$32+/month if added), ALB, Route 53 ($0.50/hosted zone/month typical, excluded), PIX/UPI, academic credits, India GST, T4g unlimited surplus CPU credits if the solver saturates vCPU for hours (`$0.04` per vCPU-hour, official).
