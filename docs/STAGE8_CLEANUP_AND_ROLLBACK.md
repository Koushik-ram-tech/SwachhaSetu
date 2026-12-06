# Stage 8.1 — Cleanup and rollback (not executed)

These resources **do not exist**. Names are reserved for a future Stage 8.2 apply.

## Would-be resources

| Kind | Proposed name / tag | Continues after EC2 stop? |
| --- | --- | --- |
| VPC / subnet / SG | `swachhasetu-demo-*` | Yes until deleted |
| EC2 | `swachhasetu-demo` `t4g.small` (or medium) | Compute stops; volume/EIP remain |
| Vercel Hobby project | `*.vercel.app` | Until deleted |
| Render web service | `*.onrender.com` | Until deleted |
| EBS gp3 30 GiB | attached root | **Yes** |
| Elastic IP | `swachhasetu-demo-eip` | **Yes (idle IPv4 charge)** |
| ECR repo | `swachhasetu/api`, `swachhasetu/web` | **Yes** |
| CloudWatch log group | `/swachhasetu/demo` | **Yes** |
| AWS Budget | `swachhasetu-demo-budget` | Yes; alert ≠ hard stop |
| Hosted Supabase org/project | new private project | **Yes until cancelled** |
| Secrets Manager / SSM | `swachhasetu/*` | Yes until deleted |
| Route 53 / ALB / NAT | none | — |

Tags: `Project=SwachhaSetu`, `Stage=8.2-demo`, `Data=synthetic`, `Owner=<operator>`.

Estimated burn: `STAGE8_COST_ESTIMATE.md` (~$48/month all-in with Supabase Pro, aggregator EC2).

## Teardown sequence (future)

1. Disable public DNS / stop advertising the IP.
2. `docker compose down` on the instance (optional).
3. Deregister and **release** the Elastic IP.
4. Terminate EC2.
5. Delete the root volume if it was not deleted with the instance.
6. Delete snapshots and AMIs.
7. Delete ECR images and repositories.
8. Delete log groups.
9. Delete secrets.
10. Destroy Terraform state resources (VPC, SG).
11. Pause or delete the **Supabase Free** project (or cancel Pro if that plan was used); decide whether to retain a backup export (synthetic only). Delete any VM-local `inference_only.pt`.
12. Delete the AWS Budget.
13. Cost Explorer / Bills: confirm **$0 forecast** except already-invoiced hours.
14. Grep the account for tag `Project=SwachhaSetu`.

## Rollback of a bad deploy

Keep the previous image digest in ECR (if used) and redeploy compose `image:` pins. Database migrations are additive; do not “roll back” SQL by resetting the hosted project unless the project contains only synthetic seed and the operator accepts data loss.

## Budget alert limitation

AWS Budgets notify. They do **not** reliably terminate EC2 at a rupee threshold. Teardown is a human procedure.
