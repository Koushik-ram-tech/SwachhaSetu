#!/usr/bin/env python3
"""Write gitignored local env files from `supabase status` without printing secrets."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def status_env() -> dict[str, str]:
    result = subprocess.run(
        ["supabase", "status", "-o", "env"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    values: dict[str, str] = {}
    for line in result.stdout.splitlines():
        if "=" not in line or line.startswith("#"):
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"')
    return values


def main() -> int:
    values = status_env()
    required = ["API_URL", "ANON_KEY", "SERVICE_ROLE_KEY", "JWT_SECRET", "DB_URL"]
    missing = [key for key in required if not values.get(key)]
    if missing:
        print("supabase status did not include: " + ", ".join(missing), file=sys.stderr)
        return 1

    frontend = ROOT / "frontend" / ".env"
    backend = ROOT / "backend" / ".env"
    frontend.write_text(
        "\n".join(
            [
                f"VITE_SUPABASE_URL={values['API_URL']}",
                f"VITE_SUPABASE_ANON_KEY={values['ANON_KEY']}",
                "VITE_API_BASE_URL=http://127.0.0.1:8000",
                "",
            ]
        )
    )
    # Local Supabase only. Hosted Compose pins COMPLAINT_DAILY_LIMIT=20.
    backend.write_text(
        "\n".join(
            [
                f"SUPABASE_URL={values['API_URL']}",
                f"SUPABASE_ANON_KEY={values['ANON_KEY']}",
                f"SUPABASE_SERVICE_ROLE_KEY={values['SERVICE_ROLE_KEY']}",
                f"SUPABASE_JWT_SECRET={values['JWT_SECRET']}",
                "JWT_AUDIENCE=authenticated",
                "CORS_ORIGINS=http://127.0.0.1:5173,http://localhost:5173",
                f"DATABASE_URL={values['DB_URL']}",
                "COMPLAINT_DAILY_LIMIT=1000",
                "DETECTION_ENABLED=false",
                "DETECTION_DEVICE=cpu",
                "",
            ]
        )
    )
    print("Wrote frontend/.env and backend/.env")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
