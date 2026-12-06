from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.settings import Settings
from app.stage2.db import connection_privileged
from app.stage7.candidates import generate_candidates
from tests.test_authorization import rest, sign_in
from tests.test_stage4_complaints import auth, jpeg, submit
from tests.test_stage7_duplicates import NEAR, NEAR_B, _live, candidates_for, scenario_id, verify

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[2]


pytestmark = pytest.mark.skipif(not _live(), reason="Local Supabase is not available")


def test_normal_deployment_complaint_limit_is_twenty() -> None:
    assert Settings.model_fields["complaint_daily_limit"].default == 20
    example = (ROOT / "backend" / ".env.example").read_text()
    assert "COMPLAINT_DAILY_LIMIT=20" in example
    start = (ROOT / "scripts" / "start-api.sh").read_text()
    assert "COMPLAINT_DAILY_LIMIT=1000" not in start
    dockerfile = (ROOT / "backend" / "Dockerfile").read_text()
    assert "COMPLAINT_DAILY_LIMIT=1000" not in dockerfile
    compose = (ROOT / "compose.yaml").read_text()
    assert "COMPLAINT_DAILY_LIMIT=1000" not in compose
    e2e = (ROOT / "scripts" / "run-api-e2e.sh").read_text()
    assert "test-only" in e2e or "Playwright" in e2e
    assert "COMPLAINT_DAILY_LIMIT" in e2e


def test_three_complaints_share_one_incident() -> None:
    photo = jpeg(81)
    a = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    b = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    c = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    a_id, b_id, c_id = a.json()["id"], b.json()["id"], c.json()["id"]
    generate_candidates(a_id)
    generate_candidates(c_id)
    supervisor = auth("supervisor@swachhasetu.local")
    ab = next(item for item in candidates_for(a_id) if item["other_complaint_id"] == b_id)
    ac = next(item for item in candidates_for(a_id) if item["other_complaint_id"] == c_id)
    first = client.post(
        f"/complaints/{a_id}/duplicates/{ab['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": a_id},
    )
    second = client.post(
        f"/complaints/{a_id}/duplicates/{ac['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": a_id},
    )
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    rows = [client.get(f"/complaints/{cid}", headers=supervisor).json() for cid in (a_id, b_id, c_id)]
    incidents = {row["incident_id"] for row in rows}
    assert len(incidents) == 1
    assert None not in incidents
    assert rows[1]["status"] == "linked"
    assert rows[2]["status"] == "linked"


def test_concurrent_overlapping_confirms_do_not_create_two_tasks() -> None:
    photo = jpeg(79)
    a = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    b = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    c = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    a_id, b_id, c_id = a.json()["id"], b.json()["id"], c.json()["id"]
    verify(a_id)
    supervisor = auth("supervisor@swachhasetu.local")
    created = client.post(
        f"/complaints/{a_id}/cleanup-task",
        headers=supervisor,
        json={"scenario_id": scenario_id()},
    )
    assert created.status_code == 200, created.text
    generate_candidates(a_id)
    ab = next(item for item in candidates_for(a_id) if item["other_complaint_id"] == b_id)
    ac = next(item for item in candidates_for(a_id) if item["other_complaint_id"] == c_id)

    def confirm(pair_id: str) -> int:
        return client.post(
            f"/complaints/{a_id}/duplicates/{pair_id}/confirm",
            headers=supervisor,
            json={"primary_complaint_id": a_id},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(confirm, [ab["id"], ac["id"]]))
    assert 200 in codes
    rows = [client.get(f"/complaints/{cid}", headers=supervisor).json() for cid in (a_id, b_id, c_id)]
    task_ids = {row["cleanup_task_id"] for row in rows if row["cleanup_task_id"]}
    assert len(task_ids) == 1
    with connection_privileged() as connection:
        count = connection.execute(
            "select count(*) as n from public.collection_tasks where source_complaint_id in (%s, %s, %s)",
            (a_id, b_id, c_id),
        ).fetchone()["n"]
    assert int(count) == 1


def test_linked_complaint_cannot_create_a_second_cleanup_task() -> None:
    photo = jpeg(77)
    primary = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    member = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    primary_id, member_id = primary.json()["id"], member.json()["id"]
    verify(primary_id)
    supervisor = auth("supervisor@swachhasetu.local")
    ident = scenario_id()
    created = client.post(f"/complaints/{primary_id}/cleanup-task", headers=supervisor, json={"scenario_id": ident})
    assert created.status_code == 200
    pair = next(item for item in candidates_for(primary_id) if item["other_complaint_id"] == member_id)
    confirmed = client.post(
        f"/complaints/{primary_id}/duplicates/{pair['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": primary_id},
    )
    assert confirmed.status_code == 200, confirmed.text
    again = client.post(f"/complaints/{member_id}/cleanup-task", headers=supervisor, json={"scenario_id": ident})
    assert again.status_code == 200, again.text
    assert again.json().get("duplicate_task_prevented") is True
    assert again.json()["cleanup_task_id"] == created.json()["cleanup_task_id"]


def test_accepting_evidence_resolves_linked_reports() -> None:
    photo = jpeg(74)
    primary = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    member = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    primary_id, member_id = primary.json()["id"], member.json()["id"]
    verify(primary_id)
    supervisor = auth("supervisor@swachhasetu.local")
    created = client.post(
        f"/complaints/{primary_id}/cleanup-task",
        headers=supervisor,
        json={"scenario_id": scenario_id()},
    )
    pair = next(item for item in candidates_for(primary_id) if item["other_complaint_id"] == member_id)
    client.post(
        f"/complaints/{primary_id}/duplicates/{pair['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": primary_id},
    )
    uploaded = client.post(
        f"/cleanup-tasks/{created.json()['cleanup_task_id']}/evidence",
        headers=supervisor,
        files={"photograph": ("done.jpg", jpeg(48), "image/jpeg")},
    )
    assert uploaded.status_code == 200, uploaded.text
    citizen_accept = client.post(
        f"/cleanup-evidence/{uploaded.json()['id']}/accept",
        headers=auth("citizen@swachhasetu.local"),
    )
    assert citizen_accept.status_code == 403
    worker_accept = client.post(
        f"/cleanup-evidence/{uploaded.json()['id']}/accept",
        headers=auth("worker@swachhasetu.local"),
    )
    assert worker_accept.status_code == 403
    accepted = client.post(f"/cleanup-evidence/{uploaded.json()['id']}/accept", headers=supervisor)
    assert accepted.status_code == 200, accepted.text
    primary_row = client.get(f"/complaints/{primary_id}", headers=auth("citizen@swachhasetu.local")).json()
    member_row = client.get(f"/complaints/{member_id}", headers=auth("citizen.b@swachhasetu.local")).json()
    assert primary_row["status"] == "resolved"
    assert member_row["status"] == "resolved"
    assert "not a municipal certification" in member_row["status_label"]


def test_duplicate_confirm_does_not_change_plan_assignments() -> None:
    photo = jpeg(73)
    primary = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    member = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    primary_id = primary.json()["id"]
    verify(primary_id)
    supervisor = auth("supervisor@swachhasetu.local")
    ident = scenario_id()
    created = client.post(f"/complaints/{primary_id}/cleanup-task", headers=supervisor, json={"scenario_id": ident})
    assert created.status_code == 200
    with connection_privileged() as connection:
        before = connection.execute(
            """
            select count(*) as n from public.plan_assignments as assignment
            join public.operational_plans as plan on plan.id = assignment.plan_id
            where plan.scenario_id = %s and plan.status = 'approved'
            """,
            (ident,),
        ).fetchone()["n"]
    pair = next(item for item in candidates_for(primary_id) if item["other_complaint_id"] == member.json()["id"])
    confirmed = client.post(
        f"/complaints/{primary_id}/duplicates/{pair['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": primary_id},
    )
    assert confirmed.status_code == 200, confirmed.text
    with connection_privileged() as connection:
        after = connection.execute(
            """
            select count(*) as n from public.plan_assignments as assignment
            join public.operational_plans as plan on plan.id = assignment.plan_id
            where plan.scenario_id = %s and plan.status = 'approved'
            """,
            (ident,),
        ).fetchone()["n"]
    assert int(before) == int(after)


def test_unauthorized_users_cannot_read_linked_photographs_or_accept_rpc() -> None:
    photo = jpeg(71)
    first = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    second = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    first_id, second_id = first.json()["id"], second.json()["id"]
    pair = next(item for item in candidates_for(first_id) if item["other_complaint_id"] == second_id)
    supervisor = auth("supervisor@swachhasetu.local")
    client.post(
        f"/complaints/{first_id}/duplicates/{pair['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": first_id},
    )
    other_photo = client.get(f"/complaints/{second_id}/photograph", headers=auth("citizen@swachhasetu.local"))
    assert other_photo.status_code in {403, 404}
    token = sign_in("citizen@swachhasetu.local")
    rpc = rest(token, f"rpc/accept_cleanup_evidence", "POST", {"target": str(uuid4())})
    assert rpc.status_code in {400, 401, 403, 404}
