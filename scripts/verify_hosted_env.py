#!/usr/bin/env python3
"""Inspect hosted.env without printing secret values. Safe fields only on stdout."""
from __future__ import annotations

import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import unquote, urlparse

ENV_PATH = Path.home() / ".config/swachhasetu/hosted.env"
PLACEHOLDERS = {
    "YOUR-DATABASE-PASSWORD",
    "URLENCODED-PASSWORD",
    "replace-with-hosted-anon-key",
    "replace-with-hosted-service-role-key",
    "replace-with-hosted-jwt-secret",
}


def load_env(path: Path) -> dict[str, str]:
    vals: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        vals[key] = value
    return vals


def parse_db_url(raw: str) -> dict[str, object]:
    report: dict[str, object] = {
        "parse_ok": False,
        "bracketed_password_hint": "[" in raw.split("@")[0] if "@" in raw else False,
        "at_count": raw.count("@"),
        "placeholder_password": False,
    }
    if "://" not in raw:
        report["error"] = "missing_scheme"
        return report
    scheme, rest = raw.split("://", 1)
    report["scheme"] = scheme
    if "@" not in rest:
        report["error"] = "missing_userinfo_separator"
        return report
    userinfo, hostpart = rest.rsplit("@", 1)
    if ":" in userinfo:
        user, password = userinfo.split(":", 1)
    else:
        user, password = userinfo, ""
    user = unquote(user)
    password = unquote(password.strip("[]"))
    host = hostpart
    port = None
    dbname = ""
    if "/" in hostpart:
        hostport, path = hostpart.split("/", 1)
        dbname = path.split("?")[0]
        host = hostport
    else:
        hostport = hostpart
    if host.startswith("[") and "]" in host:
        report["error"] = "bracketed_host"
        return report
    if ":" in host:
        host, port_s = host.rsplit(":", 1)
        if port_s.isdigit():
            port = int(port_s)
    report.update(
        {
            "parse_ok": True,
            "user": user,
            "user_is_pooler": user.startswith("postgres.") and len(user) > 9,
            "password_present": bool(password),
            "placeholder_password": password in PLACEHOLDERS or password.upper() == "YOUR-DATABASE-PASSWORD",
            "host": host,
            "port": port,
            "dbname": dbname,
            "query_present": "?" in hostpart,
        }
    )
    return report


def prefix_kind(value: str) -> str:
    if value.startswith("sb_publishable_"):
        return "sb_publishable"
    if value.startswith("sb_secret_"):
        return "sb_secret"
    if value.startswith("eyJ"):
        return "legacy_jwt"
    return "other"


def http_json(url: str, headers: dict[str, str], method: str = "GET", body: bytes | None = None) -> tuple[int, object]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
            raw = resp.read()
            code = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        code = exc.code
    except Exception as exc:  # noqa: BLE001
        return -1, {"error_type": type(exc).__name__}
    try:
        payload = json.loads(raw.decode() or "null")
    except json.JSONDecodeError:
        payload = {"non_json": True, "bytes": len(raw)}
    return code, payload


def main() -> int:
    if not ENV_PATH.exists():
        print(json.dumps({"error": "missing_env_file"}))
        return 1
    mode = oct(ENV_PATH.stat().st_mode & 0o777)
    vals = load_env(ENV_PATH)
    url = vals.get("SUPABASE_URL", "").rstrip("/")
    parsed = urlparse(url)
    ref = (parsed.hostname or "").split(".")[0]
    db = parse_db_url(vals.get("DATABASE_URL", ""))
    pooler_ref = ""
    user = str(db.get("user") or "")
    if user.startswith("postgres."):
        pooler_ref = user.split(".", 1)[1]
    report = {
        "env_mode": mode,
        "env_group_world_bits_zero": (ENV_PATH.stat().st_mode & 0o077) == 0,
        "supabase_host": parsed.hostname,
        "supabase_scheme": parsed.scheme,
        "project_ref": ref,
        "ref_len": len(ref),
        "ref_charset_ok": bool(re.fullmatch(r"[a-z]{20}", ref or "")),
        "anon_kind": prefix_kind(vals.get("SUPABASE_ANON_KEY", "")),
        "anon_len": len(vals.get("SUPABASE_ANON_KEY", "")),
        "secret_kind": prefix_kind(vals.get("SUPABASE_SERVICE_ROLE_KEY", "")),
        "secret_len": len(vals.get("SUPABASE_SERVICE_ROLE_KEY", "")),
        "jwt_secret_present": bool(vals.get("SUPABASE_JWT_SECRET")),
        "jwt_audience": vals.get("JWT_AUDIENCE"),
        "daily_limit": vals.get("COMPLAINT_DAILY_LIMIT"),
        "detection_enabled": vals.get("DETECTION_ENABLED"),
        "db": {k: v for k, v in db.items() if k != "user"},
        "pooler_user_ref": pooler_ref,
        "pooler_ref_matches_url": pooler_ref == ref,
        "url_is_localhost": parsed.hostname in {"127.0.0.1", "localhost"},
        "db_is_localhost": str(db.get("host")) in {"127.0.0.1", "localhost"},
        "placeholder_url": "YOUR-PROJECT" in url,
        "allowed_email_count": len(
            [e for e in vals.get("DETECTION_ALLOWED_EMAILS", "").split(",") if e.strip()]
        ),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
