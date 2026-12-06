"""D46: automatic daily duties, safety before work, attendance states, shared windows, test-record isolation."""

from datetime import date, datetime, time
from uuid import uuid4

import psycopg
import pytest
from psycopg.rows import dict_row

from app.main import _generate_today
from app.ops import eligibility as elig
from app.ops.routes import run_problem
from app.settings import get_settings
from tests.test_authorization import PASSWORD
from tests.test_workflow import auth, check_in, client, report, team  # noqa: F401  (team is a fixture)

ADMIN = "administrator@swachhasetu.local"
DEMO_SUPERVISOR = "lakshmi.narasimhaiah@demo.swachhasetu.local"


def _sql(query: str, *params):
    with psycopg.connect(get_settings().database_url, row_factory=dict_row) as connection:
        return connection.execute(query, params).fetchall()


def _person(role: str, designation: str) -> tuple[dict, str]:
    email = f"test.d46.{uuid4().hex[:8]}@swachhasetu.local"
    person = client.post("/people", headers=auth(ADMIN), json={"display_name": f"Test D46 {uuid4().hex[:4]}", "email": email, "password": PASSWORD, "role": role}).json()
    client.patch(f"/people/{person['id']}/assignment", headers=auth(ADMIN), json={"designation": designation})
    return person, email


def test_daily_runs_are_generated_once_without_a_supervisor(team: dict) -> None:  # noqa: F811
    admin = auth(ADMIN)
    title = f"Test D46 route {uuid4().hex[:4]}"
    duty = client.post("/routine-duties", headers=admin, json={
        "kind": "collection", "title": title, "driver_id": team["driver"], "vehicle_id": team["vehicle"],
        "start_time": "00:00", "end_time": "00:30",
    }).json()
    duty["title"] = title
    try:
        _generate_today()  # what the background loop runs every few minutes
        _generate_today()
        runs = _sql("select helper_id::text from public.duty_runs where duty_id = %s", duty["id"])
        assert len(runs) == 1, "idempotent: one run per duty per day"
        assert runs[0]["helper_id"] == team["helper"], "the vehicle's helper rides on the run"
        mine = client.get("/duties/today", headers=auth(team["helper_email"])).json()
        ride = next(item for item in mine if item["title"] == duty["title"])
        assert ride["my_part"] == "helper" and ride["can_start"] is False and ride["registration"]
        lead = next(item for item in client.get("/duties/today", headers=auth(team["driver_email"])).json() if item["title"] == duty["title"])
        assert lead["my_part"] == "lead" and lead["helper_name"] and lead["can_start"] is True
        # Completed work is kept when the schedule is generated again.
        assert client.post(f"/duties/{lead['id']}/start", headers=auth(team["driver_email"])).status_code == 200
        assert client.post(f"/duties/{lead['id']}/complete", headers=auth(team["driver_email"])).json()["status"] == "done"
        _generate_today()
        assert _sql("select status from public.duty_runs where duty_id = %s", duty["id"])[0]["status"] == "done"
    finally:
        client.patch(f"/routine-duties/{duty['id']}", headers=admin, json={"active": False})


def test_safety_answers_are_explicit_and_gate_work(team: dict) -> None:  # noqa: F811
    worker, email = _person("worker", "pourakarmika")
    headers = auth(email)
    title = f"Test D46 beat {uuid4().hex[:4]}"
    duty = client.post("/routine-duties", headers=auth(ADMIN), json={"kind": "sweeping", "title": title, "worker_id": worker["id"]}).json()
    duty["title"] = title
    try:
        assert client.post("/muster/in", headers=headers, json={}).status_code == 422, "no default PPE answer"
        state = client.post("/muster/in", headers=headers, json={"ppe_confirmed": False}).json()
        assert state["checked_in"] is True and state["can_start"] is False and state["blockers"]
        run = next(item for item in client.get("/duties/today", headers=headers).json() if item["title"] == duty["title"])
        refused = client.post(f"/duties/{run['id']}/start", headers=headers)
        assert refused.status_code == 409 and "safety gear" in refused.json()["detail"]
        fixed = client.patch("/muster/today", headers=headers, json={"ppe_confirmed": True}).json()
        assert fixed["can_start"] is True and fixed["checked_in_at"] == state["checked_in_at"]
        assert client.post(f"/duties/{run['id']}/start", headers=headers).json()["status"] == "in_progress"
        # A driver must answer the vehicle and helper questions.
        assert client.post("/muster/in", headers=auth(team["driver_email"]), json={"ppe_confirmed": True}).status_code == 422
    finally:
        client.patch(f"/routine-duties/{duty['id']}", headers=auth(ADMIN), json={"active": False})
        client.patch(f"/people/{worker['id']}", headers=auth(ADMIN), json={"active": False})


def test_attendance_is_not_absent_before_reporting_time(monkeypatch: pytest.MonkeyPatch) -> None:
    today = date.today()
    run = {"status": "scheduled", "kind": "sweeping", "assignee_id": "x", "assignee_name": "A", "checked_in": False, "ended": False,
           "registration": None, "vehicle_status": None, "vehicle_ready": None, "start_time": time(6, 0), "end_time": time(14, 0),
           "service_date": today, "note": None, "helper_id": None, "helper_checked_in": False, "vehicle_type": None}
    at = lambda hour, minute=0: datetime.combine(today, time(hour, minute), elig.ZONE)  # noqa: E731
    assert run_problem(run, at(5, 30)) is None, "not yet due"
    assert run_problem(run, at(6, 20))[0] == "late"
    assert run_problem(run, at(7, 5))[0] == "absence"
    # The demonstration clock is labelled and only works against a local database.
    monkeypatch.setattr(elig, "get_settings", lambda: get_settings().model_copy(update={"demo_clock": "09:30"}))
    info = elig.clock_info()
    assert info["demo"] and info["time"] == "09:30" and "Local testing only" in info["label"]
    monkeypatch.setattr(elig, "get_settings", lambda: get_settings().model_copy(update={"demo_clock": "09:30", "supabase_url": "https://example.supabase.co"}))
    assert elig.clock_info()["demo"] is False


def test_busy_crew_is_not_booked_and_windows_do_not_overlap(team: dict) -> None:  # noqa: F811
    admin, sup = auth(ADMIN), auth("supervisor@swachhasetu.local")
    worker, email = _person("worker", "pourakarmika")
    check_in(email)
    duty = client.post("/routine-duties", headers=admin, json={
        "kind": "sweeping", "title": f"Test D46 long beat {uuid4().hex[:4]}", "worker_id": worker["id"], "start_time": "06:00", "end_time": "18:00",
    }).json()
    try:
        complaint = client.post("/complaints", headers=auth("citizen@swachhasetu.local"), data={
            "latitude": "12.93", "longitude": "77.61", "location_source": "map", "idempotency_key": str(uuid4()), "quantity_category": "large",
        }, files={"photograph": ("a.jpg", __import__("tests.test_workflow", fromlist=["jpeg"]).jpeg(), "image/jpeg")}).json()
        body = {"worker_id": worker["id"], "driver_id": team["driver"], "vehicle_id": team["vehicle"]}
        if elig.now_local().time() < time(16, 30):
            busy = client.post(f"/complaints/{complaint['id']}/accept", headers=sup, json={**body, "window_start": "16:30"})
            assert busy.status_code == 422 and "busy with" in busy.json()["detail"]
        none = client.post(f"/complaints/{complaint['id']}/accept", headers=sup, json=body)
        assert none.status_code == 409 and "no common free time" in none.json()["detail"]
        # Large piles never go out without a vehicle.
        alone = client.post(f"/complaints/{complaint['id']}/accept", headers=sup, json={"worker_id": worker["id"]})
        assert alone.status_code == 422 and "vehicle" in alone.json()["detail"]
        assert client.get(f"/complaints/{complaint['id']}", headers=sup).json()["status"] != "cleanup_task_created", "kept pending"
    finally:
        client.patch(f"/routine-duties/{duty['id']}", headers=admin, json={"active": False})
        client.patch(f"/people/{worker['id']}", headers=admin, json={"active": False})


def test_demo_supervisor_never_sees_test_records() -> None:
    if not _sql("select 1 from public.profiles where id in (select id from auth.users where email = %s)", DEMO_SUPERVISOR):
        pytest.skip("Run `python -m app.ops.demo_setup` first.")
    sup = auth(DEMO_SUPERVISOR)
    day = client.get("/supervisor/day", headers=sup).json()
    test_titles = {row["title"] for row in _sql("select title from public.routine_duties where record_class = 'automated_test'")}
    assert not test_titles & {row["title"] for row in day["duties"]}
    assert all(not (row["name"] or "").startswith("Test") for row in day["crew"])
    assert all(not row["registration"].startswith("TEST") for row in day["vehicles"])
    test_people = {row["id"] for row in _sql("select id::text from public.profiles where record_class = 'automated_test'")}
    assert not test_people & {row["id"] for row in client.get("/staff", headers=sup).json()}
    assert all(row["record_class"] != "academic_test" for row in client.get("/complaints", headers=sup).json() if "record_class" in row)
    # The dashboard and Setu AI count the same uncovered duties.
    agent = client.post("/agent/report", headers=sup, json={"kind": "duties"}).json()["data"]
    assert agent["counts"]["uncovered"] == sum(1 for item in day["uncovered"] if item["category"] != "late")
    assert agent["counts"]["total"] == len(day["duties"])


def test_existing_demonstration_complaint_is_preserved() -> None:
    rows = _sql(
        "select complaint.status, job.status as job_status from public.complaints as complaint "
        "left join public.cleanup_jobs as job on job.complaint_id = complaint.id where complaint.reference = 'SS-20261207-0001-67F7'"
    )
    if not rows:
        pytest.skip("The demonstration complaint is not in this database.")
    assert rows[0]["status"] == "resolved" and rows[0]["job_status"] == "completed"
