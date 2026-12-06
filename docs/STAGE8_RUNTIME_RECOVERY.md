# Stage 8 — Runtime recovery (Configuration 3, public HTTPS)

Academic prototype SwachhaSetu (ಸ್ವಚ್ಛ ಸೇತು). Not a BBMP / BSWML / Greater Bengaluru Authority system. No extra AWS resources. Do not reboot the instance unless the operator approves it.

Public site: **https://3-26-237-95.sslip.io/**

The site does not depend on a laptop SSH tunnel. API port **8000** stays on the compose network only.

## What starts without the Mac

| Piece | Behaviour |
| --- | --- |
| Docker Engine | `systemctl enable docker` (already enabled) |
| Compose stack | `swachhasetu.service` oneshot: `compose.hosted.yaml` + `compose.hosted.public.yaml` `up -d --no-build --pull never` after Docker |
| Containers | `restart: unless-stopped` on api, web, caddy |
| Certificates | Caddy + Let's Encrypt HTTP-01; store in Docker volume `swachhasetu_caddy_data` |
| Database / photos | Hosted Supabase Postgres + private `complaint-photographs` bucket (not on the EC2 disk) |
| Model weights | Bind-mount `/opt/swachhasetu/weights/inference_only.pt` (gitignored; not public) |

Frontend `config.js` sets `apiBaseUrl: window.location.origin`. There is no localhost:8000/8080 dependency on the public site.

## EC2 restarts (do not reboot unless approved)

After a reboot that the operator requested:

1. Wait until `https://3-26-237-95.sslip.io/health` returns `{"status":"ok","service":"swachhasetu-api"}`.
2. If it does not, SSH and run:
   ```bash
   sudo systemctl status docker swachhasetu
   cd /opt/swachhasetu
   sudo docker compose --env-file .env -f compose.hosted.yaml -f compose.hosted.public.yaml ps
   sudo systemctl start swachhasetu
   ```
3. Do not recreate AWS resources. Do not `docker compose down -v` (that deletes the Caddy certificate volume).

## Public IPv4 changes

sslip.io is `3-26-237-95.sslip.io` today because the instance IPv4 is **3.26.237.95**. If AWS assigns a new public IPv4:

1. Confirm the new A record: `host <a>-<b>-<c>-<d>.sslip.io` must equal the new IPv4.
2. On the instance, set `PUBLIC_HOST` in `/opt/swachhasetu/.env` and `CORS_ORIGINS=https://<new-host>` in `/opt/swachhasetu/backend/.env.hosted`.
3. Edit `compose.hosted.public.yaml` `PUBLIC_HOST` to match.
4. Recreate **caddy** and **api** only (`up -d --force-recreate caddy api`). Wait for a new Let's Encrypt certificate.
5. Open the **new** HTTPS URL. The old sslip.io name will not follow the instance.

Do not buy a domain or Elastic IP unless the operator later authorizes spend.

## SSH “No route to host” / broken pipe

SSH is **not** required for the public website. It is only for operations.

The security group is IP-restricted. A new laptop NAT address needs the existing inbound SSH rule updated (do not create a new security group). Then:

```bash
ssh -i ~/.ssh/swachhasetu-key.pem ubuntu@3.26.237.95
```

Do not publish port 8000.

## Supabase Free pause

If Auth or Storage fails after idle days, unpause the hosted project in the Supabase dashboard (project ref `kulvalxkgzctdbvaptkl`). Do not create a second project. Do not reset the database. Rows and photographs remain in that project once it is awake.

If `/imports/ejipura-2017` was never run after a fresh hosted schema, **Create simulated operations scenario** fails with a missing `dataset_versions` foreign key. As administrator, open **Dataset management** and press **Import Ejipura 2017 extract**, then as supervisor press **Create simulated operations scenario**, **Prepare inputs**, **Generate plan**.

## Unhealthy container

```bash
cd /opt/swachhasetu
sudo docker compose --env-file .env -f compose.hosted.yaml -f compose.hosted.public.yaml ps
sudo docker logs swachhasetu-api-1 --tail 80
sudo docker compose --env-file .env -f compose.hosted.yaml -f compose.hosted.public.yaml restart api
```

`unless-stopped` restarts unexpected exits. RAM stays capped (`mem_limit` 1100m, one Uvicorn worker). Do not raise instance size on Free-plan credits without approval.

## Certificate renewal

Caddy renews Let's Encrypt certificates in the `caddy_data` volume. Host 80 and 443 must stay reachable. Confirm:

```bash
echo | openssl s_client -servername 3-26-237-95.sslip.io -connect 3-26-237-95.sslip.io:443 2>/dev/null \
  | openssl x509 -noout -issuer -dates -ext subjectAltName
```

Issuer should remain Let's Encrypt. HTTP must 308 to HTTPS.

## What not to do

- Do not expose `/weights/*.pt`.
- Do not print `sb_secret_`, `DATABASE_URL`, or demo passwords.
- Do not treat D37 as legal clearance for redistributing TACO photographs or weights.
- Detection stays allowlisted to the hosted demo citizen/supervisor/administrator emails.
- Do not commit `.env` files, photographs, or checkpoints.
