from __future__ import annotations

import httpx
from fastapi import HTTPException

from app.settings import Settings


class StorageUnavailable(RuntimeError):
    pass


def _headers(settings: Settings) -> dict[str, str]:
    key = settings.supabase_service_role_key
    if not key:
        raise StorageUnavailable("SUPABASE_SERVICE_ROLE_KEY is not configured")
    headers = {"apikey": key}
    # Legacy service_role keys are JWTs. New sb_secret_ keys are not; they belong on apikey only.
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"
    return headers


def upload_photograph(settings: Settings, path: str, body: bytes, content_type: str) -> None:
    try:
        response = httpx.post(
            f"{settings.supabase_url.rstrip('/')}/storage/v1/object/complaint-photographs/{path}",
            headers={**_headers(settings), "Content-Type": content_type, "x-upsert": "false"},
            content=body,
            timeout=30,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="The photograph could not be stored.") from exc
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="The photograph could not be stored.")


def download_photograph(settings: Settings, path: str) -> bytes:
    try:
        response = httpx.get(
            f"{settings.supabase_url.rstrip('/')}/storage/v1/object/complaint-photographs/{path}",
            headers=_headers(settings),
            timeout=30,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="The photograph could not be read.") from exc
    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="The photograph is not stored.")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="The photograph could not be read.")
    return response.content


def delete_photograph(settings: Settings, path: str) -> None:
    try:
        httpx.delete(
            f"{settings.supabase_url.rstrip('/')}/storage/v1/object/complaint-photographs/{path}",
            headers=_headers(settings),
            timeout=15,
        )
    except httpx.HTTPError:
        return
