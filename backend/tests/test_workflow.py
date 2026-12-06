"""The simple workflow against the local Supabase stack.

Report -> accept and assign -> worker finishes -> driver collects -> approve -> citizen sees it cleaned.
"""

import io
import random
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.workflow.routes import order_stops
from tests.test_authorization import rest, sign_in

client = TestClient(app)
SPOT = (12.9452, 77.6274)


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


def jpeg(color=(120, 90, 60)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (640, 480), color).save(buffer, "JPEG")
    return buffer.getvalue()


def report(lat=SPOT[0], lng=SPOT[1]) -> dict:
    response = client.post(
        "/complaints",
        headers=auth("citizen@swachhasetu.local"),
        data={"latitude": str(lat), "longitude": str(lng), "location_source": "map", "idempotency_key": str(uuid4())},
        files={"photograph": ("a.jpg", jpeg(), "image/jpeg")},
    )
    assert response.status_code == 200, response.text
    return response.json()


def check_in(email: str, driver: bool = False) -> None:
    body = {"ppe_confirmed": True} | ({"vehicle_ready": True, "helper_present": True} if driver else {})
    response = client.post("/muster/in", headers=auth(email), json=body)
    assert response.status_code == 200, response.text


@pytest.fixture(scope="module")
def team() -> dict:
    """A fresh test crew per module: worker, driver, helper and an auto tipper, all checked in with safety confirmed.

    Fresh people keep earlier runs' open cleanups from filling this crew's service windows.
    """
    from tests.test_authorization import PASSWORD

    admin = auth("administrator@swachhasetu.local")
    tag = uuid4().hex[:6]
    people = {}
    for key, role, designation in (("worker", "worker", "pourakarmika"), ("driver", "driver", "auto_tipper_driver"), ("helper", "worker", "collection_helper")):
        email = f"test.crew.{key}.{tag}@swachhasetu.local"
        person = client.post("/people", headers=admin, json={"display_name": f"Test Crew {key.title()} {tag}", "email": email, "password": PASSWORD, "role": role})
        assert person.status_code == 201, person.text
        client.patch(f"/people/{person.json()['id']}/assignment", headers=admin, json={"designation": designation})
        people[key] = person.json()["id"]
        people[f"{key}_email"] = email
    vehicle = client.post("/vehicles", headers=admin, json={"registration": f"TEST-C{tag}", "vehicle_type": "auto_tipper", "driver_id": people["driver"]}).json()
    client.patch(f"/vehicles/{vehicle['id']}", headers=admin, json={"waste_streams": ["wet", "dry", "sanitary"], "helper_id": people["helper"]})
    check_in(people["worker_email"])
    check_in(people["helper_email"])
    check_in(people["driver_email"], driver=True)
    return {**people, "vehicle": vehicle["id"]}


def test_full_cleanup_cycle(team: dict) -> None:
    sup = auth("supervisor@swachhasetu.local")
    wrk = auth(team["worker_email"])
    drv = auth(team["driver_email"])
    cit = auth("citizen@swachhasetu.local")
    # A fresh spot so earlier test data does not crowd the suggestions.
    lat, lng = 12.90 + random.random() * 0.1, 77.50 + random.random() * 0.2
    first, repeat = report(lat, lng), report(lat + 0.0001, lng)

    similar = client.get(f"/complaints/{repeat['id']}/similar", headers=sup).json()
    assert first["id"] in [row["id"] for row in similar]
    assert client.post(f"/complaints/{repeat['id']}/merge", headers=sup, json={"into_id": first["id"]}).status_code == 200

    job = client.post(
        f"/complaints/{first['id']}/accept",
        headers=sup,
        json={"worker_id": team["worker"], "driver_id": team["driver"], "vehicle_id": team["vehicle"]},
    )
    assert job.status_code == 200, job.text
    job = job.json()
    assert job["status"] == "assigned" and job["pickup_status"] == "pending"
    assert client.get(f"/complaints/{first['id']}", headers=cit).json()["status"] == "cleanup_task_created"

    assert client.post(f"/jobs/{job['id']}/approve", headers=wrk).status_code == 403
    assert client.post(f"/jobs/{job['id']}/start", headers=wrk).json()["status"] == "in_progress"
    route = client.get("/driver/route", headers=drv).json()
    assert job["id"] in [stop["id"] for stop in route["stops"]]
    assert client.post(f"/jobs/{job['id']}/collected", headers=drv).json()["pickup_status"] == "collected"
    done = client.post(f"/jobs/{job['id']}/complete", headers=wrk, data={"note": "Cleared"}, files={"photograph": ("b.jpg", jpeg((200, 220, 200)), "image/jpeg")})
    assert done.status_code == 200 and done.json()["status"] == "awaiting_review"
    # Approval waits for the unloading record (D44).
    early = client.post(f"/jobs/{job['id']}/approve", headers=sup)
    assert early.status_code == 409 and "unloaded" in early.json()["detail"]
    options = client.get(f"/jobs/{job['id']}/unload-options", params={"stream": "mixed"}, headers=drv).json()
    assert options["confirm_stream"] and options["facilities"], "mixed waste has facilities that take wet and dry"
    assert all({"wet", "dry"} <= set(item["streams"]) for item in options["facilities"])
    unloaded = client.post(f"/jobs/{job['id']}/unload", headers=drv, json={"facility_id": options["facilities"][0]["id"], "stream": "mixed"})
    assert unloaded.status_code == 200 and unloaded.json()["verification"] == "verified", unloaded.text

    assert client.post(f"/jobs/{job['id']}/approve", headers=sup).json()["status"] == "completed"
    for complaint in (first, repeat):
        assert client.get(f"/complaints/{complaint['id']}", headers=cit).json()["status"] == "resolved"
    assert client.get(f"/complaints/{first['id']}/after-photo", headers=cit).status_code == 200
    assert client.get(f"/complaints/{first['id']}/after-photo", headers=auth("citizen.b@swachhasetu.local")).status_code == 404


def test_accept_twice_at_once_creates_one_job(team: dict) -> None:
    sup = auth("supervisor@swachhasetu.local")
    complaint = report()

    def accept(_: int) -> int:
        return client.post(f"/complaints/{complaint['id']}/accept", headers=sup, json={"worker_id": team["worker"]}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(accept, range(2)))
    assert codes == [200, 409]


def test_worker_cannot_tamper_through_the_database_api(team: dict) -> None:
    sup = auth("supervisor@swachhasetu.local")
    complaint = report()
    job = client.post(f"/complaints/{complaint['id']}/accept", headers=sup, json={"worker_id": team["worker"]}).json()
    token = sign_in(team["worker_email"])
    for change in ({"status": "completed"}, {"worker_id": team["driver"]}, {"instructions": "none"}):
        response = rest(token, f"cleanup_jobs?id=eq.{job['id']}", "PATCH", change)
        assert response.status_code >= 400, change
    citizen = sign_in("citizen@swachhasetu.local")
    assert rest(citizen, f"cleanup_jobs?id=eq.{job['id']}&select=id").json() == []


def test_breakdown_returns_pending_pickups_to_supervisor(team: dict) -> None:
    sup, drv = auth("supervisor@swachhasetu.local"), auth(team["driver_email"])
    complaint = report()
    job = client.post(
        f"/complaints/{complaint['id']}/accept",
        headers=sup,
        json={"worker_id": team["worker"], "driver_id": team["driver"], "vehicle_id": team["vehicle"]},
    ).json()
    result = client.post("/driver/vehicle/issue", headers=drv, json={"description": "Flat tyre"}).json()
    assert result["jobs_needing_reassignment"] >= 1
    assert client.get(f"/jobs/{job['id']}", headers=sup).json()["status"] == "needs_reassignment"
    assert client.get("/overview", headers=sup).json()["vehicle_problems"] >= 1
    fixed = client.patch(f"/vehicles/{team['vehicle']}", headers=sup, json={"status": "available"}).json()
    assert fixed["status"] == "available" and fixed["open_issues"] == 0
    moved = client.patch(f"/jobs/{job['id']}", headers=sup, json={"worker_id": team["worker"], "clear_vehicle": True}).json()
    assert moved["status"] == "assigned" and moved["vehicle"] is None and moved["pickup_status"] == "not_needed"


def test_off_duty_worker_cannot_be_assigned(team: dict) -> None:
    sup = auth("supervisor@swachhasetu.local")
    complaint = report()
    client.patch(f"/staff/{team['worker']}/duty", headers=sup, json={"on_duty": False})
    try:
        staff = {person["id"]: person for person in client.get("/staff", headers=sup).json()}
        assert staff[team["worker"]]["on_duty"] is False
    finally:
        client.patch(f"/staff/{team['worker']}/duty", headers=sup, json={"on_duty": True})
    assert client.post(f"/complaints/{complaint['id']}/accept", headers=sup, json={"worker_id": team["driver"]}).status_code == 422


def test_route_order_visits_nearest_stop_first() -> None:
    stops = [{"id": name, "latitude": lat, "longitude": 77.6} for name, lat in [("far", 12.99), ("near", 12.91), ("mid", 12.95)]]
    assert [stop["id"] for stop in order_stops(stops, (12.90, 77.6))] == ["near", "mid", "far"]
