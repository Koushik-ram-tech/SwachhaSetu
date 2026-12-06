#!/usr/bin/env python3
"""Probe hosted Supabase without printing secrets. Reads ~/.config/swachhasetu/hosted.env."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import unquote

import httpx

ENV_PATH = Path.home() / ".config/swachhasetu/hosted.env"


def load_env(path: Path) -> dict[str, str]:
    vals: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        vals[key] = value
    return vals


def parse_db_url(raw: str) -> tuple[str, str, str, int, str]:
    scheme, rest = raw.split("://", 1)
    userinfo, hostpart = rest.rsplit("@", 1)
    user, password = userinfo.split(":", 1) if ":" in userinfo else (userinfo, "")
    user, password = unquote(user), unquote(password.strip("[]"))
    dbname = "postgres"
    if "/" in hostpart:
        hostport, path = hostpart.split("/", 1)
        dbname = path.split("?")[0] or "postgres"
    else:
        hostport = hostpart
    host, port = hostport, 5432
    if ":" in hostport:
        host, port_s = hostport.rsplit(":", 1)
        port = int(port_s)
    return scheme, user, password, host, port, dbname  # type: ignore[misc]


def http(url: str, headers: dict[str, str], method: str = "GET") -> tuple[int, object]:
    try:
        response = httpx.request(method, url, headers=headers, timeout=25.0)
    except Exception as exc:  # noqa: BLE001
        return -1, {"error_type": type(exc).__name__, "detail": str(exc)[:80]}
    try:
        payload = response.json()
    except Exception:
        return response.status_code, {"non_json": True, "len": len(response.content)}
    return response.status_code, payload


def jwks_summary(payload: object) -> dict[str, object]:
    if not isinstance(payload, dict):
        return {"ok": False}
    keys = payload.get("keys")
    if not isinstance(keys, list):
        return {"ok": False, "keys": 0}
    algs = []
    kty = []
    kids = []
    for key in keys:
        if not isinstance(key, dict):
            continue
        algs.append(str(key.get("alg")))
        kty.append(str(key.get("kty")))
        kids.append(bool(key.get("kid")))
    return {
        "ok": True,
        "key_count": len(keys),
        "algs": sorted(set(algs)),
        "kty": sorted(set(kty)),
        "all_have_kid": all(kids) if kids else False,
    }


def main() -> None:
    vals = load_env(ENV_PATH)
    base = vals["SUPABASE_URL"].rstrip("/")
    issuer = f"{base}/auth/v1"
    anon = vals["SUPABASE_ANON_KEY"]
    secret = vals["SUPABASE_SERVICE_ROLE_KEY"]
    out: dict[str, object] = {"issuer": issuer}

    jwks_code, jwks_body = http(
        f"{issuer}/.well-known/jwks.json",
        {"apikey": anon, "Accept": "application/json"},
    )
    out["jwks_status"] = jwks_code
    out["jwks"] = jwks_summary(jwks_body) if jwks_code == 200 else jwks_body

    settings_code, settings_body = http(
        f"{issuer}/settings",
        {"apikey": anon, "Accept": "application/json"},
    )
    out["auth_settings_status"] = settings_code
    if isinstance(settings_body, dict):
        out["auth_settings"] = {
            "disable_signup": settings_body.get("disable_signup"),
            "mailer_autoconfirm": settings_body.get("mailer_autoconfirm"),
            "external_email": bool(settings_body.get("external", {}).get("email"))
            if isinstance(settings_body.get("external"), dict)
            else None,
        }
    else:
        out["auth_settings"] = settings_body

    health_code, health_body = http(
        f"{issuer}/health",
        {"apikey": anon, "Accept": "application/json"},
    )
    out["auth_health_status"] = health_code
    if isinstance(health_body, dict):
        out["auth_health_name"] = health_body.get("name")

    rest_anon = http(
        f"{base}/rest/v1/",
        {
            "apikey": anon,
            "Authorization": f"Bearer {anon}",
            "Accept": "application/json",
        },
    )
    out["rest_anon_as_bearer_status"] = rest_anon[0]
    rest_anon_apikey_only = http(
        f"{base}/rest/v1/",
        {"apikey": anon, "Accept": "application/json"},
    )
    out["rest_anon_apikey_only_status"] = rest_anon_apikey_only[0]

    rest_secret_apikey = http(
        f"{base}/rest/v1/",
        {"apikey": secret, "Accept": "application/json"},
    )
    out["rest_secret_apikey_only_status"] = rest_secret_apikey[0]
    rest_secret_bearer = http(
        f"{base}/rest/v1/",
        {
            "apikey": secret,
            "Authorization": f"Bearer {secret}",
            "Accept": "application/json"},
    )
    out["rest_secret_as_bearer_status"] = rest_secret_bearer[0]

    buckets_anon = http(
        f"{base}/storage/v1/bucket",
        {"apikey": anon, "Accept": "application/json"},
    )
    buckets_secret = http(
        f"{base}/storage/v1/bucket",
        {"apikey": secret, "Accept": "application/json"},
    )
    out["storage_list_anon_status"] = buckets_anon[0]
    out["storage_list_secret_apikey_status"] = buckets_secret[0]
    if isinstance(buckets_secret[1], list):
        out["storage_bucket_count"] = len(buckets_secret[1])
        out["storage_bucket_ids"] = [
            item.get("id") for item in buckets_secret[1] if isinstance(item, dict)
        ]
    elif isinstance(buckets_secret[1], dict):
        out["storage_secret_error"] = {
            "statusCode": buckets_secret[1].get("statusCode"),
            "error": buckets_secret[1].get("error"),
        }

    roles_anon = http(
        f"{base}/rest/v1/roles?select=name",
        {
            "apikey": anon,
            "Authorization": f"Bearer {anon}",
            "Accept": "application/json"},
    )
    out["roles_table_anon_status"] = roles_anon[0]
    if isinstance(roles_anon[1], dict):
        out["roles_table_anon_code"] = roles_anon[1].get("code")

    def token_grant(headers: dict[str, str]) -> dict[str, object]:
        response = httpx.post(
            f"{issuer}/token?grant_type=password",
            headers=headers,
            data={"email": "probe-invalid-not-a-user@invalid.test", "password": "not-the-password"},
            timeout=25.0,
        )
        body: object
        try:
            body = response.json()
        except Exception:
            body = {}
        text = response.text.lower()
        code = body.get("error_code") if isinstance(body, dict) else None
        err = body.get("error") if isinstance(body, dict) else None
        msg = str(body.get("msg") or body.get("message") or "") if isinstance(body, dict) else ""
        return {
            "status": response.status_code,
            "error_code": code,
            "error": err,
            "msg_kind": "api_key"
            if "api key" in text or "invalid api key" in text
            else ("invalid_grant" if err == "invalid_grant" or code == "invalid_grant" else "other"),
            "has_session_shape": isinstance(body, dict) and "access_token" in body,
        }

    out["auth_password_grant_publishable_apikey_only"] = token_grant(
        {"apikey": anon, "Content-Type": "application/x-www-form-urlencoded"}
    )
    out["auth_password_grant_publishable_with_bearer"] = token_grant(
        {
            "apikey": anon,
            "Authorization": f"Bearer {anon}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
    )
    settings_secret = http(
        f"{issuer}/settings",
        {"apikey": secret, "Accept": "application/json"},
    )
    out["auth_settings_secret_status"] = settings_secret[0]
    if isinstance(settings_secret[1], dict) and settings_secret[0] == 200:
        out["auth_settings"] = {
            "disable_signup": settings_secret[1].get("disable_signup"),
            "mailer_autoconfirm": settings_secret[1].get("mailer_autoconfirm"),
        }

    db_report: dict[str, object] = {}
    try:
        import psycopg
    except ImportError:
        db_report["psycopg"] = False
    else:
        db_report["psycopg"] = True
        raw = vals["DATABASE_URL"]
        _scheme, user, password, host, port, dbname = parse_db_url(raw)
        db_report["target_host"] = host
        db_report["target_port"] = port
        db_report["target_db"] = dbname
        db_report["target_user_is_pooler"] = user.startswith("postgres.")
        conninfo = (
            f"host={host} port={port} dbname={dbname} user={user} "
            f"password={password} sslmode=require connect_timeout=15"
        )
        try:
            with psycopg.connect(conninfo) as conn:
                row = conn.execute(
                    """
                    select
                      current_database() as db,
                      current_user as db_user,
                      inet_server_addr()::text as server_addr,
                      current_setting('server_version') as server_version,
                      exists(select 1 from pg_extension where extname = 'postgis') as postgis,
                      exists(
                        select 1 from information_schema.schemata
                        where schema_name = 'supabase_migrations'
                      ) as has_migration_schema
                    """
                ).fetchone()
                tables = conn.execute(
                    """
                    select count(*) from information_schema.tables
                    where table_schema = 'public' and table_type = 'BASE TABLE'
                    """
                ).fetchone()
                history = []
                if row and row[5]:
                    history = [
                        r[0]
                        for r in conn.execute(
                            "select version from supabase_migrations.schema_migrations order by version"
                        ).fetchall()
                    ]
                db_report["connect_ok"] = True
                if row:
                    db_report.update(
                        {
                            "current_database": row[0],
                            "current_user_kind": "pooler"
                            if str(row[1]).startswith("postgres.")
                            else str(row[1])[:12],
                            "server_addr_present": bool(row[2]),
                            "server_version": row[3],
                            "postgis": row[4],
                            "has_migration_schema": row[5],
                        }
                    )
                db_report["public_table_count"] = tables[0] if tables else None
                db_report["applied_migration_count"] = len(history)
                db_report["applied_migration_versions"] = history
        except Exception as exc:  # noqa: BLE001
            db_report["connect_ok"] = False
            db_report["error_type"] = type(exc).__name__
            msg = str(exc)
            db_report["error_class"] = "auth" if "password" in msg.lower() or "authentication" in msg.lower() else "other"
            db_report["error_hint"] = (
                "password_rejected"
                if "password" in msg.lower() or "authentication failed" in msg.lower()
                else type(exc).__name__
            )
    out["database"] = db_report
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
