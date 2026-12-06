"""Bengaluru operations (D44): wards, ward-scoped supervisors, routine day, absences,
unloading, and live vehicle location. Runs against the local stack after
`python -m app.ops.import_boundaries`. Coordinates sent here are test-only.
"""

from uuid import uuid4

import psycopg
import pytest

from app.settings import get_settings
from tests.test_authorization import PASSWORD
from tests.test_workflow import auth, check_in, client, jpeg, report, team  # noqa: F401  (team is a fixture)

EJIPURA = (12.9452, 77.6274)  # South corporation, ward 26 Ejipura in the OSM snapshot
OUTSIDE = (12.81, 77.41)  # inside the service box, outside every GBA ward


@pytest.fixture(scope="module", autouse=True)
def wards_loaded() -> None:
    with psycopg.connect(get_settings().database_url) as connection:
        count = connection.execute("select count(*) from public.gba_wards").fetchone()[0]
    if count != 369:
        pytest.skip("Run `python -m app.ops.import_boundaries` first.")


def _ward_id(name: str) -> str:
    rows = client.get("/wards", params={"q": name}, headers=auth("administrator@swachhasetu.local")).json()
    return next(row["id"] for row in rows if row["name"] == name)


def _back_on_duty(*people: str) -> None:
    sup = auth("supervisor@swachhasetu.local")
    for person in people:
        client.patch(f"/staff/{person}/duty", headers=sup, json={"on_duty": True})


def test_reports_are_placed_in_one_ward_or_left_for_review() -> None:
    inside = report(*EJIPURA)
    assert inside["location_match"] == "matched"
    assert inside["ward_label"] == "Ward 26 · Ejipura"
    assert inside["corporation_label"] == "Bengaluru South City Corporation"

    outside = report(*OUTSIDE)
    assert outside["location_match"] == "unmatched" and outside["ward_label"] is None

    place = client.get("/geo/place", params={"lat": EJIPURA[0], "lng": EJIPURA[1]}, headers=auth("citizen@swachhasetu.local")).json()
    assert place["ward_label"] == "Ward 26 · Ejipura"
    assert "not an official municipal complaint system" in place["guidance"]
    assert "OpenStreetMap" in place["attribution"]


def test_supervisor_sees_only_assigned_wards_and_the_review_queue() -> None:
    admin, sup_b = auth("administrator@swachhasetu.local"), auth("supervisor.b@swachhasetu.local")
    inside, outside = report(*EJIPURA), report(*OUTSIDE)
    sup_b_id = client.get("/me", headers=sup_b).json()["id"]

    # No wards and not a reviewer: sees neither report, cannot act on it.
    assert client.get(f"/complaints/{inside['id']}", headers=sup_b).status_code in (403, 404)
    assert client.get(f"/complaints/{outside['id']}", headers=sup_b).status_code in (403, 404)
    accepted = client.post(f"/complaints/{inside['id']}/accept", headers=sup_b, json={"worker_id": sup_b_id})
    assert accepted.status_code in (403, 404, 422)

    # The unmatched report is visible to the reviewing supervisor.
    assert client.get(f"/complaints/{outside['id']}", headers=auth("supervisor@swachhasetu.local")).status_code == 200

    # Give supervisor B the Ejipura ward only.
    ejipura = _ward_id("Ejipura")
    try:
        assigned = client.patch(f"/people/{sup_b_id}/assignment", headers=admin, json={"ward_ids": [ejipura]})
        assert assigned.status_code == 200, assigned.text
        assert client.get(f"/complaints/{inside['id']}", headers=sup_b).status_code == 200
        assert client.get(f"/complaints/{outside['id']}", headers=sup_b).status_code in (403, 404)
        # Supervisors cannot hand out wards; only supervisors can hold them.
        assert client.patch(f"/people/{sup_b_id}/assignment", headers=sup_b, json={"ward_ids": []}).status_code == 403
        worker_id = client.get("/me", headers=auth("worker@swachhasetu.local")).json()["id"]
        assert client.patch(f"/people/{worker_id}/assignment", headers=admin, json={"ward_ids": [ejipura]}).status_code == 422
    finally:
        client.patch(f"/people/{sup_b_id}/assignment", headers=admin, json={"ward_ids": []})


def test_public_figures_exclude_test_records() -> None:
    before = client.get("/public/pulse").json()["reports"]
    created = report(*EJIPURA)
    with psycopg.connect(get_settings().database_url) as connection:
        record_class = connection.execute("select record_class from public.complaints where id = %s", (created["id"],)).fetchone()[0]
    assert record_class == "academic_test"
    assert client.get("/public/pulse").json()["reports"] == before


def test_reference_figures_are_labelled_with_source_and_date() -> None:
    body = client.get("/reference/figures", headers=auth("administrator@swachhasetu.local")).json()
    pk = next(row for row in body["figures"] if row["metric"] == "pourakarmikas" and row["scope"] == "city")
    assert pk["value"] == 15817 and pk["reference_date"] == "2025-09-01" and pk["status_label"] == "current"
    crews = next(row for row in body["figures"] if row["metric"] == "auto_tipper_drivers")
    assert crews["status_label"] == "historical"
    assert "not today's attendance" in body["notice"]


def test_routine_day_absence_and_reassignment(team: dict) -> None:  # noqa: F811
    admin, sup = auth("administrator@swachhasetu.local"), auth("supervisor@swachhasetu.local")
    wrk = auth(team["worker_email"])
    ejipura = _ward_id("Ejipura")

    # A new pourakarmika who will not turn up today.
    email = f"absent.{uuid4().hex[:8]}@swachhasetu.local"
    absent = client.post("/people", headers=admin, json={"display_name": "Absent Worker", "email": email, "password": PASSWORD, "role": "worker"}).json()
    client.patch(f"/people/{absent['id']}/assignment", headers=admin, json={"designation": "pourakarmika", "home_ward_id": ejipura})
    client.patch(f"/people/{team['worker']}/assignment", headers=admin, json={"designation": "pourakarmika", "home_ward_id": ejipura})

    point = client.post("/mustering-points", headers=admin, json={"name": f"Test muster {uuid4().hex[:4]}", "ward_id": ejipura}).json()
    duty = client.post(
        "/routine-duties",
        headers=admin,
        json={"kind": "sweeping", "title": f"Test sweep beat {uuid4().hex[:4]}", "ward_id": ejipura, "worker_id": absent["id"],
              "street_notes": "Test street", "start_time": "00:00", "end_time": "23:30", "mustering_point_id": point["id"]},
    )
    assert duty.status_code == 201, duty.text
    # A sweeping duty must have a worker.
    assert client.post("/routine-duties", headers=admin, json={"kind": "sweeping", "title": "No one", "ward_id": ejipura}).status_code == 422
    try:
        # The present worker checks in with PPE confirmed.
        mustered = client.post("/muster/in", headers=wrk, json={"ppe_confirmed": True})
        assert mustered.status_code == 200 and mustered.json()["checked_in"] is True
        assert any("39(29)" in line for line in mustered.json()["safety"])

        day = client.get("/supervisor/day", headers=sup).json()
        title = client.get("/routine-duties", headers=admin).json()
        title = next(row["title"] for row in title if row["id"] == duty.json()["id"])
        gap = next(item for item in day["uncovered"] if item["title"] == title)
        assert "has not checked in" in gap["reason"]
        assert gap["suggestion"] is not None and gap["suggestion"]["id"] != absent["id"]

        # Supervisor B (no wards) cannot touch this duty.
        assert client.post(f"/duty-runs/{gap['run_id']}/reassign", headers=auth("supervisor.b@swachhasetu.local"), json={"assignee_id": team["worker"]}).status_code == 404
        moved = client.post(f"/duty-runs/{gap['run_id']}/reassign", headers=sup, json={"assignee_id": team["worker"]})
        assert moved.status_code == 200, moved.text

        mine = client.get("/duties/today", headers=wrk).json()
        run = next(item for item in mine if item["id"] == gap["run_id"])
        assert run["mustering_point"] == point_name(point)
        assert client.post(f"/duties/{run['id']}/start", headers=wrk).json()["status"] == "in_progress"
        assert client.post(f"/duties/{run['id']}/complete", headers=wrk).json()["status"] == "done"
        day = client.get("/supervisor/day", headers=sup).json()
        assert gap["run_id"] not in [item["run_id"] for item in day["uncovered"]]
        assert next(item for item in day["duties"] if item["run_id"] == gap["run_id"])["covering"] is True

        # Off duty: starting new routine work is refused.
        client.post("/muster/out", headers=wrk)
        other = client.post(
            "/routine-duties", headers=admin,
            json={"kind": "sweeping", "title": f"Test second beat {uuid4().hex[:4]}", "ward_id": ejipura, "worker_id": team["worker"]},
        ).json()
        second = next(item for item in client.get("/duties/today", headers=wrk).json() if "second beat" in item["title"])
        assert client.post(f"/duties/{second['id']}/start", headers=wrk).status_code == 409
        client.patch(f"/routine-duties/{other['id']}", headers=admin, json={"active": False})
    finally:
        client.patch(f"/routine-duties/{duty.json()['id']}", headers=admin, json={"active": False})
        client.patch(f"/people/{absent['id']}", headers=admin, json={"active": False})
        _back_on_duty(team["worker"])


def point_name(point: dict) -> str:
    rows = client.get("/mustering-points", headers=auth("administrator@swachhasetu.local")).json()
    return next(row["name"] for row in rows if row["id"] == point["id"])


def test_unloading_must_suit_the_waste(team: dict) -> None:  # noqa: F811
    admin, sup, drv = auth("administrator@swachhasetu.local"), auth("supervisor@swachhasetu.local"), auth(team["driver_email"])
    check_in(team["worker_email"])
    wet_only = client.post("/facilities", headers=admin, json={"name": f"Test wet plant {uuid4().hex[:4]}", "facility_type": "plant", "streams": ["wet"]}).json()
    complaint = client.post(
        "/complaints",
        headers=auth("citizen@swachhasetu.local"),
        data={"latitude": str(EJIPURA[0]), "longitude": str(EJIPURA[1]), "location_source": "map", "idempotency_key": str(uuid4()),
              "waste_stream": "dry", "quantity_category": "large"},
        files={"photograph": ("a.jpg", jpeg(), "image/jpeg")},
    ).json()
    job = client.post(f"/complaints/{complaint['id']}/accept", headers=sup,
                      json={"worker_id": team["worker"], "driver_id": team["driver"], "vehicle_id": team["vehicle"]}).json()
    assert job["needs_transport"] and job["window"], job
    assert client.post(f"/jobs/{job['id']}/unload", headers=drv, json={"note": "Too early"}).status_code == 409
    assert client.post(f"/jobs/{job['id']}/start", headers=auth(team["worker_email"])).status_code == 200
    assert client.post(f"/jobs/{job['id']}/collected", headers=drv).json()["pickup_status"] == "collected"
    assert client.post(f"/jobs/{job['id']}/unload", headers=drv, json={"facility_id": wet_only["id"]}).status_code == 422
    # Only the job's driver records the unloading.
    assert client.post(f"/jobs/{job['id']}/unload", headers=auth(team["worker_email"]), json={"note": "Ward transfer point"}).status_code == 404
    manual = client.post(f"/jobs/{job['id']}/unload", headers=drv, json={"note": "Ward transfer point"})
    assert manual.status_code == 200 and manual.json()["verification"] == "pending"
    day = client.get("/supervisor/day", headers=sup).json()
    assert job["id"] in [row["job_id"] for row in day["unloads_to_verify"]]


def test_live_location_needs_duty_and_stays_private(team: dict) -> None:  # noqa: F811
    drv, sup = auth(team["driver_email"]), auth("supervisor@swachhasetu.local")
    fix = {"latitude": EJIPURA[0], "longitude": EJIPURA[1], "accuracy_m": 12}  # test-only coordinates
    client.post("/muster/out", headers=drv)
    _back_on_duty(team["driver"])
    try:
        # Not checked in: no sharing.
        assert client.post("/driver/tracking", headers=drv, json={"enabled": True}).status_code == 409
        assert client.post("/muster/in", headers=drv, json={"ppe_confirmed": True, "vehicle_ready": True, "helper_present": True}).status_code == 200
        # Checked in but sharing not switched on: refused.
        client.post("/driver/tracking", headers=drv, json={"enabled": False})
        assert client.post("/driver/location", headers=drv, json=fix).status_code == 409

        assert client.post("/driver/tracking", headers=drv, json={"enabled": True}).json()["sharing"] is True
        assert client.post("/driver/location", headers=drv, json=fix).json()["stored"] is True
        assert client.post("/driver/location", headers=drv, json=fix).json()["stored"] is False  # throttled
        assert client.post("/driver/location", headers=drv, json={**fix, "accuracy_m": 9000}).status_code == 422

        seen = next(row for row in client.get("/fleet/locations", headers=sup).json() if row["vehicle_id"] == team["vehicle"])
        assert seen["state"] == "live" and seen["latitude"] == pytest.approx(EJIPURA[0])
        # Citizens never see positions. Supervisor B has no wards and no jobs on this vehicle.
        assert client.get("/fleet/locations", headers=auth("citizen@swachhasetu.local")).status_code == 403
        assert team["vehicle"] not in [row["vehicle_id"] for row in client.get("/fleet/locations", headers=auth("supervisor.b@swachhasetu.local")).json()]
        # Only drivers send positions.
        assert client.post("/driver/location", headers=auth(team["worker_email"]), json=fix).status_code == 403

        # Stopping erases the position.
        client.post("/driver/tracking", headers=drv, json={"enabled": False})
        stopped = next(row for row in client.get("/fleet/locations", headers=sup).json() if row["vehicle_id"] == team["vehicle"])
        assert stopped["state"] == "tracking_disabled" and stopped["latitude"] is None

        # Ending duty stops sharing and blocks new positions.
        client.post("/driver/tracking", headers=drv, json={"enabled": True})
        client.post("/muster/out", headers=drv)
        assert client.get("/driver/tracking", headers=drv).json()["sharing"] is False
        assert client.post("/driver/location", headers=drv, json=fix).status_code == 409
    finally:
        _back_on_duty(team["driver"])


def test_breakdown_stops_sharing_and_returns_pickups(team: dict) -> None:  # noqa: F811
    drv, sup = auth(team["driver_email"]), auth("supervisor@swachhasetu.local")
    _back_on_duty(team["driver"])
    check_in(team["worker_email"])
    client.post("/muster/in", headers=drv, json={"ppe_confirmed": True, "vehicle_ready": True, "helper_present": True})
    client.post("/driver/tracking", headers=drv, json={"enabled": True})
    job = client.post(f"/complaints/{report(*EJIPURA)['id']}/accept", headers=sup,
                      json={"worker_id": team["worker"], "driver_id": team["driver"], "vehicle_id": team["vehicle"]}).json()
    try:
        assert client.post("/driver/vehicle/issue", headers=drv, json={"description": "Clutch failed"}).status_code == 201
        assert client.get(f"/jobs/{job['id']}", headers=sup).json()["status"] == "needs_reassignment"
        assert client.get("/driver/tracking", headers=drv).json()["sharing"] is False
        day = client.get("/supervisor/day", headers=sup).json()
        assert next(row for row in day["vehicles"] if row["id"] == team["vehicle"])["readiness"] == "under_repair"
    finally:
        client.patch(f"/vehicles/{team['vehicle']}", headers=sup, json={"status": "available"})
        client.post("/muster/out", headers=drv)
        _back_on_duty(team["driver"])
