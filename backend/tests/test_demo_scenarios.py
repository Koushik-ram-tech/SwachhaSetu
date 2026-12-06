"""Demonstration scenarios across all five roles (D42).

Pickup before approval, clarification, closing a report, worker refusal, send-back,
supervisor-marked repairs and duty changes, and administrator management.
"""

import random
from uuid import uuid4

import psycopg
import pytest

from app.settings import get_settings
from tests.test_authorization import PASSWORD, sign_in
from tests.test_workflow import auth, client, jpeg, report, team  # noqa: F401  (team is a fixture)


def spot() -> tuple[float, float]:
    return 12.90 + random.random() * 0.1, 77.50 + random.random() * 0.2


def finish_photo(job_id: str, team: dict) -> dict:  # noqa: F811
    response = client.post(
        f"/jobs/{job_id}/complete",
        headers=auth(team["worker_email"]),
        files={"photograph": ("after.jpg", jpeg((60, 170, 90)), "image/jpeg")},
    )
    assert response.status_code == 200, response.text
    return response.json()


def accept(complaint_id: str, team: dict, vehicle: bool = False) -> dict:  # noqa: F811
    body = {"worker_id": team["worker"]}
    if vehicle:
        body |= {"driver_id": team["driver"], "vehicle_id": team["vehicle"]}
    response = client.post(f"/complaints/{complaint_id}/accept", headers=auth("supervisor@swachhasetu.local"), json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_approval_waits_for_the_pickup(team: dict) -> None:  # noqa: F811
    """Coordinated cleanup: load together, collection before the clean-site photo, verified unloading before approval."""
    sup, cit = auth("supervisor@swachhasetu.local"), auth("citizen@swachhasetu.local")
    wrk, drv = auth(team["worker_email"]), auth(team["driver_email"])
    complaint = report(*spot())
    job = accept(complaint["id"], team, vehicle=True)
    assert job["window"] and job["helper"]["id"] == team["helper"] and job["needs_transport"]
    assert job["id"] in [row["id"] for row in client.get("/jobs", headers=auth(team["helper_email"])).json()], "the helper sees the cleanup"

    # The driver cannot load before the worker is at the spot; the photo cannot come before collection.
    assert client.post(f"/jobs/{job['id']}/collected", headers=drv).status_code == 409
    assert client.post(f"/jobs/{job['id']}/ready", headers=drv).json()["driver_ready"] is True
    assert client.post(f"/jobs/{job['id']}/start", headers=wrk).json()["status"] == "in_progress"
    early_photo = client.post(f"/jobs/{job['id']}/complete", headers=wrk, files={"photograph": ("a.jpg", jpeg(), "image/jpeg")})
    assert early_photo.status_code == 409 and "waiting for the vehicle" in early_photo.json()["detail"]
    assert client.post(f"/jobs/{job['id']}/collected", headers=drv).json()["pickup_status"] == "collected"
    assert finish_photo(job["id"], team)["status"] == "awaiting_review"
    assert client.get(f"/complaints/{complaint['id']}", headers=cit).json()["status"] == "cleanup_task_created"

    # The database refuses a completed status without the full chain from any other path.
    with psycopg.connect(get_settings().database_url) as connection:
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute("update public.cleanup_jobs set status = 'completed', pickup_status = 'pending' where id = %s", (job["id"],))

    # A hand-written unloading place waits for the supervisor's verification.
    assert client.post(f"/jobs/{job['id']}/approve", headers=sup).status_code == 409
    assert client.post(f"/jobs/{job['id']}/unload", headers=drv, json={"note": "Ward transfer point", "stream": "mixed"}).json()["verification"] == "pending"
    unverified = client.post(f"/jobs/{job['id']}/approve", headers=sup)
    assert unverified.status_code == 409 and "Verify" in unverified.json()["detail"]
    assert client.post(f"/jobs/{job['id']}/unload/verify", headers=drv, json={"accept": True}).status_code == 403
    assert client.post(f"/jobs/{job['id']}/unload/verify", headers=sup, json={"accept": True}).json()["verification"] == "verified"
    seen = client.get(f"/jobs/{job['id']}", headers=sup).json()
    assert seen["unloading"]["verification"] == "verified" and seen["unloading"]["driver"] and seen["unloading"]["at"]
    assert client.post(f"/jobs/{job['id']}/approve", headers=sup).json()["status"] == "completed"
    assert client.get(f"/complaints/{complaint['id']}", headers=cit).json()["status"] == "resolved"


def test_clarification_then_accept(team: dict) -> None:  # noqa: F811
    sup, cit = auth("supervisor@swachhasetu.local"), auth("citizen@swachhasetu.local")
    complaint = report(*spot())
    asked = client.post(f"/complaints/{complaint['id']}/request-clarification", headers=sup, json={"message": "Is it on the footpath?"})
    assert asked.status_code == 200, asked.text
    seen = client.get(f"/complaints/{complaint['id']}", headers=cit).json()
    assert seen["status"] == "needs_clarification" and seen["clarification_request"] == "Is it on the footpath?"
    replied = client.post(f"/complaints/{complaint['id']}/clarify", headers=cit, json={"message": "Yes, next to the bus stop"})
    assert replied.status_code == 200, replied.text
    assert client.get(f"/complaints/{complaint['id']}", headers=sup).json()["citizen_clarification"] == "Yes, next to the bus stop"
    assert accept(complaint["id"], team)["status"] == "assigned"


def test_closing_a_report_shows_the_reason(team: dict) -> None:  # noqa: F811
    sup, cit = auth("supervisor@swachhasetu.local"), auth("citizen@swachhasetu.local")
    complaint = report(*spot())
    closed = client.post(f"/complaints/{complaint['id']}/reject", headers=sup, json={"reason": "This is on private property."})
    assert closed.status_code == 200, closed.text
    seen = client.get(f"/complaints/{complaint['id']}", headers=cit).json()
    assert seen["status"] == "rejected" and seen["rejection_reason"] == "This is on private property."
    again = client.post(f"/complaints/{complaint['id']}/accept", headers=sup, json={"worker_id": team["worker"]})
    assert again.status_code == 409


def test_worker_refusal_then_reassignment(team: dict) -> None:  # noqa: F811
    sup, wrk = auth("supervisor@swachhasetu.local"), auth(team["worker_email"])
    complaint = report(*spot())
    job = accept(complaint["id"], team)
    refused = client.post(f"/jobs/{job['id']}/cannot-complete", headers=wrk, json={"note": "Gate is locked"})
    assert refused.json()["status"] == "needs_reassignment"
    assert client.get("/jobs", params={"status": "needs_reassignment"}, headers=sup).status_code == 200
    seen = client.get(f"/jobs/{job['id']}", headers=sup).json()
    assert seen["worker_note"] == "Gate is locked"
    moved = client.patch(f"/jobs/{job['id']}", headers=sup, json={"worker_id": team["worker"], "instructions": "Gate opens at 9"}).json()
    assert moved["status"] == "assigned" and moved["instructions"] == "Gate opens at 9"
    finish_photo(job["id"], team)
    assert client.post(f"/jobs/{job['id']}/approve", headers=sup).json()["status"] == "completed"


def test_send_back_then_approve(team: dict) -> None:  # noqa: F811
    sup, wrk = auth("supervisor@swachhasetu.local"), auth(team["worker_email"])
    complaint = report(*spot())
    job = accept(complaint["id"], team)
    finish_photo(job["id"], team)
    back = client.post(f"/jobs/{job['id']}/send-back", headers=sup, json={"note": "Bags left behind the wall"}).json()
    assert back["status"] == "in_progress"
    assert client.get(f"/jobs/{job['id']}", headers=wrk).json()["review_note"] == "Bags left behind the wall"
    finish_photo(job["id"], team)
    assert client.post(f"/jobs/{job['id']}/approve", headers=sup).json()["status"] == "completed"


def test_supervisor_marking_vehicle_under_repair_returns_pickups(team: dict) -> None:  # noqa: F811
    sup = auth("supervisor@swachhasetu.local")
    job = accept(report(*spot())["id"], team, vehicle=True)
    try:
        repaired = client.patch(f"/vehicles/{team['vehicle']}", headers=sup, json={"status": "under_repair"})
        assert repaired.status_code == 200, repaired.text
        assert client.get(f"/jobs/{job['id']}", headers=sup).json()["status"] == "needs_reassignment"
        # A vehicle under repair cannot be chosen for new work.
        blocked = client.post(
            f"/complaints/{report(*spot())['id']}/accept",
            headers=sup,
            json={"worker_id": team["worker"], "driver_id": team["driver"], "vehicle_id": team["vehicle"]},
        )
        assert blocked.status_code == 422
    finally:
        client.patch(f"/vehicles/{team['vehicle']}", headers=sup, json={"status": "available"})


def test_marking_worker_off_duty_returns_open_jobs(team: dict) -> None:  # noqa: F811
    sup = auth("supervisor@swachhasetu.local")
    job = accept(report(*spot())["id"], team)
    try:
        assert client.patch(f"/staff/{team['worker']}/duty", headers=sup, json={"on_duty": False}).status_code == 200
        assert client.get(f"/jobs/{job['id']}", headers=sup).json()["status"] == "needs_reassignment"
    finally:
        client.patch(f"/staff/{team['worker']}/duty", headers=sup, json={"on_duty": True})


def test_administrator_manages_people_and_vehicles(team: dict) -> None:  # noqa: F811
    admin, sup = auth("administrator@swachhasetu.local"), auth("supervisor@swachhasetu.local")
    email = f"demo.worker.{uuid4().hex[:8]}@swachhasetu.local"

    # Only the administrator can create staff.
    assert client.post("/people", headers=sup, json={"display_name": "X", "email": email, "password": PASSWORD, "role": "worker"}).status_code == 403
    created = client.post("/people", headers=admin, json={"display_name": "Demo Worker", "email": email, "password": PASSWORD, "role": "worker", "phone": "9000000000"})
    assert created.status_code == 201, created.text
    person = created.json()
    assert person["id"] in [row["id"] for row in client.get("/staff", headers=sup).json()]

    # The new person can sign in and gets a cleanup.
    new_token = {"Authorization": f"Bearer {sign_in(email)}"}
    assert "worker" in client.get("/me", headers=new_token).json()["roles"]
    job = client.post(f"/complaints/{report(*spot())['id']}/accept", headers=sup, json={"worker_id": person["id"]}).json()

    # Promote to driver and give them a vehicle.
    as_driver = client.patch(f"/people/{person['id']}", headers=admin, json={"role": "driver"})
    assert as_driver.status_code == 200 and as_driver.json()["role"] == "driver"
    vehicle = client.post("/vehicles", headers=admin, json={"registration": f"TEST-D{uuid4().hex[:4]}", "vehicle_type": "tractor", "driver_id": person["id"]})
    assert vehicle.status_code == 201, vehicle.text
    assert vehicle.json()["driver_id"] == person["id"]

    # Deactivation locks them out and hands their open work back to the supervisor.
    off = client.patch(f"/people/{person['id']}", headers=admin, json={"active": False})
    assert off.status_code == 200 and off.json()["active"] is False
    assert client.get("/me", headers=new_token).status_code in (401, 403)
    assert client.get(f"/jobs/{job['id']}", headers=sup).json()["status"] == "needs_reassignment"
    assert person["id"] not in [row["id"] for row in client.get("/staff", headers=sup).json()]

    retired = client.patch(f"/vehicles/{vehicle.json()['id']}", headers=admin, json={"status": "retired", "clear_driver": True})
    assert retired.status_code == 200 and retired.json()["status"] == "retired"
    # An administrator cannot lock themselves out.
    me = client.get("/me", headers=admin).json()
    assert client.patch(f"/people/{me['id']}", headers=admin, json={"active": False}).status_code == 422
