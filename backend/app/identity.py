from typing import Any

import httpx
from fastapi import HTTPException

from app.settings import Settings


def rest_get(path: str, token: str, settings: Settings) -> list[dict[str, Any]]:
    try:
        response = httpx.get(
            f"{settings.supabase_url.rstrip('/')}/rest/v1/{path}",
            headers={
                "Authorization": f"Bearer {token}",
                "apikey": settings.supabase_anon_key,
                "Accept": "application/json",
            },
            timeout=10,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="The identity service did not answer") from exc

    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="Authentication required")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="The identity service did not answer")

    payload = response.json()
    if not isinstance(payload, list):
        raise HTTPException(status_code=502, detail="The identity service did not answer")
    return payload


def names_from(value: object) -> list[str]:
    if isinstance(value, dict):
        name = value.get("name")
        return [name] if isinstance(name, str) else []
    if isinstance(value, list):
        found: list[str] = []
        for item in value:
            found.extend(names_from(item))
        return found
    return []
