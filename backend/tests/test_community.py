"""Citizen feedback and reopen, nearby reports, the public map and assignment suggestions (D40)."""

import random
from uuid import uuid4

from tests.test_authorization import PASSWORD
from tests.test_workflow import auth, client, jpeg, team  # noqa: F401  (team is a fixture)


def report_with(lat: float, lng: float, **extra: str) -> dict:
    response = client.post(
        "/complaints",
        headers=auth("citizen@swachhasetu.local"),
        data={"latitude": str(lat), "longitude": str(lng), "location_source": "map", "idempotency_key": str(uuid4()), **extra},
        files={"photograph": ("a.jpg", jpeg(), "image/jpeg")},
    )
    assert response.status_code == 200, response.text
    return response.json()


def fresh_spot() -> tuple[float, float]:
    return 12.90 + random.random() * 0.1, 77.50 + random.random() * 0.2


def finish(job_id: str, sup: dict, team: dict) -> None:  # noqa: F811
    wrk, drv = auth(team["worker_email"]), auth(team["driver_email"])
    assert client.post(f"/jobs/{job_id}/start", headers=wrk).status_code == 200
    job = client.get(f"/jobs/{job_id}", headers=sup).json()
    if job["pickup_status"] == "pending":
        assert client.post(f"/jobs/{job_id}/collected", headers=drv).status_code == 200
    done = client.post(f"/jobs/{job_id}/complete", headers=wrk, files={"photograph": ("after.jpg", jpeg((40, 160, 80)), "image/jpeg")})
    assert done.status_code == 200, done.text
    assert client.post(f"/jobs/{job_id}/approve", headers=sup).status_code == 200


def test_report_keeps_waste_type_and_size() -> None:
    lat, lng = fresh_spot()
    created = report_with(lat, lng, waste_stream="construction_demolition", quantity_category="large")
    assert created["waste_stream"] == "construction_demolition"
    assert created["quantity_category"] == "large"
    bad = client.post(
        "/complaints",
        headers=auth("citizen@swachhasetu.local"),
        data={"latitude": str(lat), "longitude": str(lng), "location_source": "map", "idempotency_key": str(uuid4()), "waste_stream": "nuclear"},
        files={"photograph": ("a.jpg", jpeg(), "image/jpeg")},
    )
    assert bad.status_code == 422


def test_suggestion_prefers_a_vehicle_for_debris(team: dict) -> None:  # noqa: F811
    sup = auth("supervisor@swachhasetu.local")
    lat, lng = fresh_spot()
    debris = report_with(lat, lng, waste_stream="construction_demolition", quantity_category="large")
    suggestion = client.get(f"/complaints/{debris['id']}/suggestion", headers=sup)
    assert suggestion.status_code == 200, suggestion.text
    body = suggestion.json()
    assert body["needs_vehicle"] is True
    assert body["worker"] is not None
    # The crew's auto tipper does not carry debris, so it is not suggested (no contradictory "suggest but warn").
    assert body["vehicle"] is None or body["vehicle"]["vehicle_type"] != "auto_tipper"
    if body["vehicle"] is None:
        assert any(note.startswith("No vehicle passes the checks") for note in body["notes"])

    # A checked-in tractor that carries debris is suggested, with no helper needed.
    admin = auth("administrator@swachhasetu.local")
    email = f"test.tractor.{uuid4().hex[:8]}@swachhasetu.local"
    driver = client.post("/people", headers=admin, json={"display_name": f"Test Tractor {uuid4().hex[:4]}", "email": email, "password": PASSWORD, "role": "driver"}).json()
    tractor = client.post("/vehicles", headers=admin, json={"registration": f"TEST-R{uuid4().hex[:4]}", "vehicle_type": "tractor", "driver_id": driver["id"]}).json()
    client.patch(f"/vehicles/{tractor['id']}", headers=admin, json={"waste_streams": ["construction_demolition", "dry"]})
    client.post("/muster/in", headers=auth(email), json={"ppe_confirmed": True, "vehicle_ready": True})
    try:
        body = client.get(f"/complaints/{debris['id']}/suggestion", headers=sup).json()
        assert body["vehicle"] and body["vehicle"]["vehicle_type"] == "tractor" and body["window"]
        assert not any("No vehicle" in note for note in body["notes"])
    finally:
        client.patch(f"/vehicles/{tractor['id']}", headers=admin, json={"status": "retired"})
        client.patch(f"/people/{driver['id']}", headers=admin, json={"active": False})

    small = report_with(lat + 0.002, lng, waste_stream="dry", quantity_category="small")
    assert client.get(f"/complaints/{small['id']}/suggestion", headers=sup).json()["needs_vehicle"] is False
    # Citizens cannot ask for suggestions.
    assert client.get(f"/complaints/{small['id']}/suggestion", headers=auth("citizen@swachhasetu.local")).status_code == 403


def test_nearby_counts_open_reports() -> None:
    lat, lng = fresh_spot()
    report_with(lat, lng)
    near = client.get("/public/nearby", params={"lat": lat + 0.0002, "lng": lng}, headers=auth("citizen@swachhasetu.local"))
    assert near.status_code == 200
    assert near.json()["open"] >= 1
    assert client.get("/public/nearby", params={"lat": lat, "lng": lng}).status_code == 401


def test_public_map_is_coarse_and_anonymous() -> None:
    response = client.get("/public/map")
    assert response.status_code == 200
    body = response.json()
    assert set(body["totals"]) == {"cleaned", "in_progress", "waiting", "confirmed_clean"}
    for cell in body["cells"][:50]:
        assert set(cell) == {"lat", "lng", "cleaned", "in_progress", "waiting"}
        # Cell centres sit on a 0.005 degree grid, never on an exact report point.
        assert abs(round((cell["lat"] / 0.005) - 0.5) - ((cell["lat"] / 0.005) - 0.5)) < 1e-6


def test_still_dirty_reopens_the_cleanup(team: dict) -> None:  # noqa: F811
    sup, cit = auth("supervisor@swachhasetu.local"), auth("citizen@swachhasetu.local")
    lat, lng = fresh_spot()
    created = report_with(lat, lng, waste_stream="dry", quantity_category="small")
    assert client.get(f"/complaints/{created['id']}/feedback", headers=cit).json()["can_answer"] is False

    job = client.post(f"/complaints/{created['id']}/accept", headers=sup, json={"worker_id": team["worker"]}).json()
    finish(job["id"], sup, team)
    state = client.get(f"/complaints/{created['id']}/feedback", headers=cit).json()
    assert state["can_answer"] and state["can_reopen"]

    # Someone else cannot answer for the reporter.
    assert client.post(f"/complaints/{created['id']}/feedback", headers=sup, json={"verdict": "clean"}).status_code == 404

    reopened = client.post(f"/complaints/{created['id']}/feedback", headers=cit, json={"verdict": "still_dirty", "comment": "Bags are back"})
    assert reopened.status_code == 200, reopened.text
    assert client.get(f"/complaints/{created['id']}", headers=cit).json()["status"] == "cleanup_task_created"
    again = client.get(f"/jobs/{job['id']}", headers=sup).json()
    assert again["status"] == "needs_reassignment"
    assert "still not clean" in again["review_note"]

    # Supervisor sends the worker back; after approval the citizen can answer again.
    assert client.patch(f"/jobs/{job['id']}", headers=sup, json={"worker_id": team["worker"]}).json()["status"] == "assigned"
    finish(job["id"], sup, team)
    assert client.get(f"/complaints/{created['id']}", headers=cit).json()["status"] == "resolved"
    confirm = client.post(f"/complaints/{created['id']}/feedback", headers=cit, json={"verdict": "clean"})
    assert confirm.status_code == 200
    assert confirm.json()["answer"] == "clean"
    assert client.post(f"/complaints/{created['id']}/feedback", headers=cit, json={"verdict": "clean"}).status_code == 409
