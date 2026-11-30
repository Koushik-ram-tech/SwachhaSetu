from fastapi.testclient import TestClient

from app.main import app
from app.stage2.db import connection_as
from tests.test_authorization import sign_in

client = TestClient(app)
SUPERVISOR = "22222222-2222-4222-8222-222222222222"


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


def test_roles_cannot_run_optimization() -> None:
    assert client.post("/optimization/benchmarks/hand-checked", headers=auth("citizen@swachhasetu.local")).status_code == 403
    assert client.post("/optimization/benchmarks/hand-checked", headers=auth("worker@swachhasetu.local")).status_code == 403
    assert client.post("/optimization/benchmarks/hand-checked", headers=auth("driver@swachhasetu.local")).status_code == 403
    assert client.post("/optimization/benchmarks/hand-checked", headers=auth("supervisor.b@swachhasetu.local")).status_code == 403


def test_hand_checked_plan_can_be_approved_and_invalid_or_stale_plans_cannot() -> None:
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/benchmarks/hand-checked", headers=headers)
    assert created.status_code == 200, created.text
    body = created.json()
    proposed = next(run for run in body["runs"] if run["method"] == "proposed")
    assert proposed["validator_outcome"] in {"feasible", "feasible_with_optional_unserved"}
    assert proposed["network"]["kind"] == "synthetic_hand_checked"
    assert any(stop["node_id"] == "B" for stop in proposed["stops"])
    approved = client.post(f"/optimization/plans/{proposed['plan_id']}/approve", headers=headers)
    assert approved.status_code == 200, approved.text
    detail = client.get(f"/optimization/plans/{proposed['plan_id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["status"] == "approved"
    assert client.get(f"/optimization/plans/{proposed['plan_id']}", headers=auth("citizen@swachhasetu.local")).status_code == 403

    refused = client.post("/optimization/benchmarks/infeasible", headers=headers)
    assert refused.status_code == 200, refused.text
    bad = next(run for run in refused.json()["runs"] if run["method"] == "proposed")
    assert bad["validator_outcome"] == "infeasible_problem"
    blocked = client.post(f"/optimization/plans/{bad['plan_id']}/approve", headers=headers)
    assert blocked.status_code == 422

    with connection_as(SUPERVISOR) as connection:
        connection.execute(
            "update public.scenario_input_snapshots set input_hash = 'changed' where scenario_id = %s",
            (body["scenario_id"],),
        )
    stale = client.post(f"/optimization/plans/{proposed['plan_id']}/approve", headers=headers)
    assert stale.status_code == 409
    weights = client.get("/tasks?scenario_id=" + body["scenario_id"], headers=headers)
    if weights.status_code == 200:
        assert all(row["estimated_quantity"] is None for row in weights.json())
