import io
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from app.main import app
from app.settings import get_settings
from tests.test_authorization import EJIPURA, rest, sign_in

client = TestClient(app)
PASSWORD = "LocalDev-148"
INSIDE = (12.945, 77.627)
OUTSIDE = (13.05, 77.50)


def _live() -> bool:
    settings = get_settings()
    try:
        response = httpx.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/health", timeout=2)
    except httpx.HTTPError:
        return False
    return response.status_code < 500 and bool(settings.supabase_service_role_key)


pytestmark = pytest.mark.skipif(not _live(), reason="Local Supabase or storage key is not available")


def jpeg(size: int = 64) -> bytes:
    image = Image.new("RGB", (size, size), (160, 70, 40))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


def submit(email: str, lat: float | None = None, lng: float | None = None, key: str | None = None, photo: bytes | None = None):
    data = {
        "latitude": str(lat if lat is not None else INSIDE[0]),
        "longitude": str(lng if lng is not None else INSIDE[1]),
        "location_source": "map",
        "idempotency_key": key or str(uuid4()),
        "description": "Simulated bagged waste beside a lane. Not a municipal filing.",
    }
    files = {"photograph": ("waste.jpg", photo if photo is not None else jpeg(), "image/jpeg")}
    return client.post("/complaints", headers=auth(email), data=data, files=files)


def test_citizen_creates_and_lists_own_complaint() -> None:
    key = str(uuid4())
    created = submit("citizen@swachhasetu.local", key=key)
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["status"] == "submitted"
    assert body["in_research_extent"] is True
    assert "supervisor_notes" not in body
    assert body["reference"].startswith("SS-")
    again = submit("citizen@swachhasetu.local", key=key)
    assert again.status_code == 200
    assert again.json()["id"] == body["id"]
    listed = client.get("/complaints", headers=auth("citizen@swachhasetu.local"))
    assert listed.status_code == 200
    assert any(row["id"] == body["id"] for row in listed.json())
    photo = client.get(f"/complaints/{body['id']}/photograph", headers=auth("citizen@swachhasetu.local"))
    assert photo.status_code == 200
    assert photo.headers["content-type"].startswith("image/")


def test_rejects_invalid_and_oversized_images() -> None:
    bad = submit("citizen@swachhasetu.local", photo=b"not-an-image")
    assert bad.status_code == 422
    huge = submit("citizen@swachhasetu.local", photo=b"0" * (5 * 1024 * 1024 + 10))
    assert huge.status_code == 413


def test_isolation_and_cross_ward_denial() -> None:
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200, created.text
    complaint_id = created.json()["id"]
    other = client.get(f"/complaints/{complaint_id}", headers=auth("citizen.b@swachhasetu.local"))
    assert other.status_code in {403, 404}
    worker = client.get("/complaints", headers=auth("worker@swachhasetu.local"))
    assert worker.status_code == 403
    driver = client.get(f"/complaints/{complaint_id}", headers=auth("driver@swachhasetu.local"))
    assert driver.status_code in {403, 404}
    anon = client.get("/complaints")
    assert anon.status_code == 401
    photo = client.get(f"/complaints/{complaint_id}/photograph", headers=auth("supervisor.b@swachhasetu.local"))
    assert photo.status_code in {403, 404}
    foreign = client.get(f"/complaints/{complaint_id}", headers=auth("supervisor.b@swachhasetu.local"))
    assert foreign.status_code in {403, 404}


def test_supervisor_verifies_creates_task_and_blocks_duplicates() -> None:
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200, created.text
    complaint_id = created.json()["id"]
    supervisor = auth("supervisor@swachhasetu.local")
    review = client.post(f"/complaints/{complaint_id}/review", headers=supervisor)
    assert review.status_code == 200
    assert review.json()["status"] == "under_review"
    illegal = client.post(f"/complaints/{complaint_id}/cleanup-task", headers=supervisor, json={"scenario_id": str(uuid4())})
    assert illegal.status_code == 409
    verify = client.post(
        f"/complaints/{complaint_id}/verify",
        headers=supervisor,
        json={
            "assigned_ward_id": EJIPURA,
            "waste_stream": "dry",
            "quantity_category": "small",
            "urgency": "normal",
            "severity": "minor",
            "duration_minutes": 25,
            "team_size": 2,
            "vehicle_category": "auto_tipper",
            "requires_synchronized_arrival": True,
            "hazard_review_confirmed": False,
            "citizen_visible_note": "Confirmed as a dry-waste pile for later planning.",
        },
    )
    assert verify.status_code == 200, verify.text
    assert verify.json()["status"] == "verified"
    citizen = client.get(f"/complaints/{complaint_id}", headers=auth("citizen@swachhasetu.local"))
    assert citizen.json()["status"] == "verified"
    assert "supervisor_notes" not in citizen.json()
    scenarios = client.get("/scenarios", headers=supervisor)
    assert scenarios.status_code == 200
    rows = scenarios.json()
    scenario_id = rows[0]["id"] if rows else None
    if not scenario_id:
        made = client.post(
            "/scenarios",
            headers=supervisor,
            json={"ward_id": EJIPURA, "code": f"c4-{uuid4().hex[:8]}", "scenario_date": "2026-12-08", "random_seed": 148},
        )
        assert made.status_code in {200, 201}, made.text
        scenario_id = made.json()["id"]
        client.post(f"/scenarios/{scenario_id}/generate", headers=supervisor)
    first = client.post(f"/complaints/{complaint_id}/cleanup-task", headers=supervisor, json={"scenario_id": scenario_id})
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "cleanup_task_created"
    second = client.post(f"/complaints/{complaint_id}/cleanup-task", headers=supervisor, json={"scenario_id": scenario_id})
    assert second.status_code == 200
    assert second.json().get("duplicate_task_prevented") is True
    assert second.json()["cleanup_task_id"] == first.json()["cleanup_task_id"]


def test_hazardous_waste_requires_review_and_invalid_transition() -> None:
    created = submit("citizen@swachhasetu.local")
    complaint_id = created.json()["id"]
    supervisor = auth("supervisor@swachhasetu.local")
    blocked = client.post(
        f"/complaints/{complaint_id}/verify",
        headers=supervisor,
        json={
            "assigned_ward_id": EJIPURA,
            "waste_stream": "special_care",
            "quantity_category": "unknown",
            "urgency": "high",
            "severity": "severe",
            "duration_minutes": 40,
            "team_size": 2,
            "hazard_review_confirmed": False,
        },
    )
    assert blocked.status_code == 422
    rejected = client.post(f"/complaints/{complaint_id}/reject", headers=supervisor, json={"reason": "Not a waste pile."})
    assert rejected.status_code == 200
    again = client.post(f"/complaints/{complaint_id}/review", headers=supervisor)
    assert again.status_code == 409
    citizen_reject = client.post(
        f"/complaints/{complaint_id}/reject",
        headers=auth("citizen@swachhasetu.local"),
        json={"reason": "self"},
    )
    assert citizen_reject.status_code == 403


def test_direct_rest_and_storage_are_denied() -> None:
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200, created.text
    complaint_id = created.json()["id"]
    other = rest(sign_in("citizen.b@swachhasetu.local"), f"complaints?id=eq.{complaint_id}")
    assert other.status_code == 200
    assert other.json() == []
    forged = rest(
        sign_in("citizen.b@swachhasetu.local"),
        "complaints",
        "POST",
        {
            "id": str(uuid4()),
            "reference": f"SS-FORGED-{uuid4().hex[:6]}",
            "reporter_id": "11111111-1111-4111-8111-111111111111",
            "idempotency_key": str(uuid4()),
            "latitude": INSIDE[0],
            "longitude": INSIDE[1],
            "location_source": "map",
            "in_research_extent": True,
            "status": "verified",
        },
    )
    assert forged.status_code in {400, 401, 403, 409}
    settings = get_settings()
    anon = httpx.get(
        f"{settings.supabase_url.rstrip('/')}/storage/v1/object/public/complaint-photographs/missing.jpg",
        timeout=10,
    )
    assert anon.status_code >= 400


def test_outside_extent_is_labelled_not_auto_assigned() -> None:
    created = submit("citizen@swachhasetu.local", lat=OUTSIDE[0], lng=OUTSIDE[1])
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["in_research_extent"] is False
    assert body["location_verification"] == "outside_study_area"
    assert body["assigned_ward_id"] is None


def test_audit_and_history_cannot_be_forged() -> None:
    created = submit("citizen@swachhasetu.local")
    complaint_id = created.json()["id"]
    token = sign_in("citizen@swachhasetu.local")
    audit = rest(
        token,
        "audit_logs",
        "POST",
        {
            "actor_id": "11111111-1111-4111-8111-111111111111",
            "action": "plan_approved",
            "entity": "operational_plans",
            "snapshot": {"forged": True},
        },
    )
    assert audit.status_code in {401, 403, 404, 409}
    history = rest(
        token,
        "complaint_status_history",
        "POST",
        {
            "complaint_id": complaint_id,
            "actor_id": "11111111-1111-4111-8111-111111111111",
            "from_status": "submitted",
            "to_status": "verified",
            "citizen_visible_note": "Forged verification.",
        },
    )
    assert history.status_code in {401, 403, 404, 409}
    patched = rest(
        token,
        f"complaints?id=eq.{complaint_id}",
        "PATCH",
        {"status": "verified", "supervisor_notes": "self-approved", "verified_by": "11111111-1111-4111-8111-111111111111"},
    )
    assert patched.status_code in {400, 401, 403, 409}
    detail = client.get(f"/complaints/{complaint_id}", headers=auth("citizen@swachhasetu.local"))
    assert detail.status_code == 200
    assert detail.json()["status"] == "submitted"
    settings = get_settings()
    upload = httpx.post(
        f"{settings.supabase_url.rstrip('/')}/storage/v1/object/complaint-photographs/forged.jpg",
        headers={"Authorization": f"Bearer {token}", "apikey": settings.supabase_anon_key, "Content-Type": "image/jpeg"},
        content=jpeg(),
        timeout=10,
    )
    assert upload.status_code >= 400


def test_daily_limit_is_enforced(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "complaint_daily_limit", 1)
    first = submit("citizen.b@swachhasetu.local")
    assert first.status_code in {200, 429}
    second = submit("citizen.b@swachhasetu.local")
    assert second.status_code == 429
    assert "limit" in second.json()["detail"].lower()


def test_concurrent_cleanup_task_creates_one_row() -> None:
    created = submit("citizen@swachhasetu.local")
    complaint_id = created.json()["id"]
    supervisor = auth("supervisor@swachhasetu.local")
    verify = client.post(
        f"/complaints/{complaint_id}/verify",
        headers=supervisor,
        json={
            "assigned_ward_id": EJIPURA,
            "waste_stream": "dry",
            "quantity_category": "small",
            "urgency": "normal",
            "severity": "minor",
            "duration_minutes": 25,
            "team_size": 2,
            "vehicle_category": "auto_tipper",
            "requires_synchronized_arrival": True,
            "hazard_review_confirmed": False,
        },
    )
    assert verify.status_code == 200, verify.text
    scenarios = client.get("/scenarios", headers=supervisor).json()
    scenario_id = scenarios[0]["id"]
    def create() -> int:
        response = client.post(
            f"/complaints/{complaint_id}/cleanup-task",
            headers=supervisor,
            json={"scenario_id": scenario_id},
        )
        return response.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(lambda _: create(), range(2)))
    assert codes.count(200) == 2 or (200 in codes and 409 in codes)
    body = client.get(f"/complaints/{complaint_id}", headers=supervisor).json()
    assert body["status"] == "cleanup_task_created"
    assert body["cleanup_task_id"]
    listed = client.get("/complaints", headers=supervisor).json()
    matches = [row for row in listed if row["id"] == complaint_id]
    assert len(matches) == 1
