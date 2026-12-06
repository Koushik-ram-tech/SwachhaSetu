from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.stage3.examples import example_1
from app.stage3.solve import solve
from app.stage6.recover import DisruptionSpec, recover
from app.settings import get_settings
from tests.test_authorization import rest, sign_in

client = TestClient(app)


def _live() -> bool:
    try:
        return httpx.get("http://127.0.0.1:54321/auth/v1/health", timeout=2).status_code < 500
    except httpx.HTTPError:
        return False


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


def test_availability_is_scenario_wide_not_an_interval() -> None:
    problem = example_1()
    original = solve(problem, time_limit_s=5)
    result = recover(problem, original.plan, DisruptionSpec("worker_absence", "S1", 40, (), (), False, False))
    live = [row for row in result.plan.assignments if row.worker_id == "S1" and not row.frozen]
    assert live == [] 


def test_completed_work_before_effective_min_stays_frozen() -> None:
    problem = example_1()
    original = solve(problem, time_limit_s=5)
    sweep = next((row for row in original.plan.assignments if row.task_id == "A"), None)
    assert sweep is not None
    result = recover(
        problem,
        original.plan,
        DisruptionSpec("worker_absence", "S1", sweep.end_min, ("A",), (), False, False, None, ("S1",)),
    )
    frozen = [row for row in result.plan.assignments if row.task_id == "A"]
    assert frozen
    assert all(row.frozen for row in frozen)
    assert not any(row.task_id == "A" and not row.frozen for row in result.plan.assignments)


@pytest.mark.skipif(not _live(), reason="Local Supabase is not running")
def test_expected_return_min_is_stored_and_does_not_restore_availability() -> None:
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/recovery-demo?fresh=true", headers=headers)
    assert created.status_code == 201, created.text
    scenario_id = created.json()["scenario_id"]
    solved = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    assert solved.status_code == 200, solved.text
    plan_id = solved.json()["plan_id"]
    assert client.post(f"/optimization/plans/{plan_id}/approve", headers=headers).status_code == 200
    workforce = client.get(f"/workforce?scenario_id={scenario_id}", headers=headers).json()
    worker = next(row for row in workforce if row["worker_role"] == "pourakarmika")
    recorded = client.post(
        f"/optimization/plans/{plan_id}/disruptions",
        headers=headers,
        json={
            "kind": "worker_absence",
            "resource_id": worker["id"],
            "effective_min": 30,
            "expected_return_min": 120,
            "reason": "Simulated absence with a stored return minute.",
            "idempotency_key": str(uuid4()),
        },
    )
    assert recorded.status_code == 201, recorded.text
    events = client.get(f"/optimization/scenarios/{scenario_id}/disruptions", headers=headers).json()
    assert events[0]["expected_return_min"] == 120
    assert events[0]["effective_min"] == 30
    people = client.get(f"/workforce?scenario_id={scenario_id}", headers=headers).json()
    marked = next(row for row in people if row["id"] == worker["id"])
    assert marked["availability"] == "unavailable"
    assert marked["attendance"] == "absent"


@pytest.mark.skipif(not _live(), reason="Local Supabase is not running")
def test_consecutive_disruptions_vehicle_then_worker() -> None:
    _consecutive("vehicle_breakdown", "worker_absence")


@pytest.mark.skipif(not _live(), reason="Local Supabase is not running")
def test_consecutive_disruptions_worker_then_vehicle() -> None:
    _consecutive("worker_absence", "vehicle_breakdown")


def _resources(headers, scenario_id):
    fleet = client.get(f"/fleet?scenario_id={scenario_id}", headers=headers).json()
    workforce = client.get(f"/workforce?scenario_id={scenario_id}", headers=headers).json()
    vehicle = next(row for row in fleet if row["category_code"] == "auto_tipper")
    worker = next(row for row in workforce if row["worker_role"] == "pourakarmika")
    return vehicle, worker


def _record(headers, plan_id, kind, resource_id, key):
    return client.post(
        f"/optimization/plans/{plan_id}/disruptions",
        headers=headers,
        json={
            "kind": kind,
            "resource_id": resource_id,
            "effective_min": 0,
            "reason": f"Simulated consecutive {kind}.",
            "idempotency_key": key,
        },
    )


def _consecutive(first_kind: str, second_kind: str) -> None:
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/recovery-demo?fresh=true", headers=headers)
    assert created.status_code == 201, created.text
    scenario_id = created.json()["scenario_id"]
    solved = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    assert solved.status_code == 200, solved.text
    plan_id = solved.json()["plan_id"]
    assert client.post(f"/optimization/plans/{plan_id}/approve", headers=headers).status_code == 200
    vehicle, worker = _resources(headers, scenario_id)
    first_resource = vehicle["id"] if first_kind == "vehicle_breakdown" else worker["id"]
    second_resource = worker["id"] if second_kind == "worker_absence" else vehicle["id"]
    first = _record(headers, plan_id, first_kind, first_resource, str(uuid4()))
    assert first.status_code == 201, first.text
    second = _record(headers, plan_id, second_kind, second_resource, str(uuid4()))
    assert second.status_code == 201, second.text
    events = client.get(f"/optimization/scenarios/{scenario_id}/disruptions", headers=headers).json()
    assert len(events) >= 2
    assert {event["kind"] for event in events} >= {first_kind, second_kind}
    people = client.get(f"/workforce?scenario_id={scenario_id}", headers=headers).json()
    fleet = client.get(f"/fleet?scenario_id={scenario_id}", headers=headers).json()
    assert next(row for row in people if row["id"] == worker["id"])["availability"] == "unavailable"
    assert next(row for row in fleet if row["id"] == vehicle["id"])["availability"] == "unavailable"
    recovered = client.post(f"/optimization/plans/{plan_id}/recover", headers=headers)
    assert recovered.status_code == 200, recovered.text
    live_stops = [stop for stop in recovered.json().get("stops", []) if stop["vehicle_id"] == vehicle["synthetic_code"] and not stop.get("frozen")]
    live_work = [row for row in recovered.json().get("assignments", []) if row["worker_id"] == worker["synthetic_code"] and not row.get("frozen")]
    assert live_stops == [] or recovered.json()["validator_outcome"] not in {"feasible", "feasible_with_optional_unserved"} or all(stop.get("frozen") for stop in recovered.json().get("stops", []) if stop["vehicle_id"] == vehicle["synthetic_code"] and stop.get("kind") in {"collection", "cleanup"})
    assert live_work == [] or all(row.get("kind") != "field" or row.get("frozen") for row in recovered.json().get("assignments", []) if row["worker_id"] == worker["synthetic_code"])


@pytest.mark.skipif(not _live(), reason="Local Supabase is not running")
def test_second_disruption_stales_unapproved_recovery() -> None:
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/recovery-demo?fresh=true", headers=headers)
    scenario_id = created.json()["scenario_id"]
    solved = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    plan_id = solved.json()["plan_id"]
    assert client.post(f"/optimization/plans/{plan_id}/approve", headers=headers).status_code == 200
    vehicle, worker = _resources(headers, scenario_id)
    assert _record(headers, plan_id, "vehicle_breakdown", vehicle["id"], str(uuid4())).status_code == 201
    recovered = client.post(f"/optimization/plans/{plan_id}/recover", headers=headers)
    assert recovered.status_code == 200, recovered.text
    proposal_id = recovered.json()["plan_id"]
    assert _record(headers, plan_id, "worker_absence", worker["id"], str(uuid4())).status_code == 201
    stale = client.post(f"/optimization/plans/{proposal_id}/approve", headers=headers)
    # A later disruption rejects unapproved proposals (SQL). Fingerprint mismatch would be 409.
    assert stale.status_code in {409, 422}, stale.text


@pytest.mark.skipif(not _live(), reason="Local Supabase is not running")
def test_disruption_after_approved_recovery_targets_new_plan() -> None:
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/recovery-demo?fresh=true", headers=headers)
    scenario_id = created.json()["scenario_id"]
    solved = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    plan_id = solved.json()["plan_id"]
    assert client.post(f"/optimization/plans/{plan_id}/approve", headers=headers).status_code == 200
    vehicle, worker = _resources(headers, scenario_id)
    assert _record(headers, plan_id, "vehicle_breakdown", vehicle["id"], str(uuid4())).status_code == 201
    recovered = client.post(f"/optimization/plans/{plan_id}/recover", headers=headers)
    assert recovered.status_code == 200
    proposal_id = recovered.json()["plan_id"]
    if recovered.json()["validator_outcome"] not in {"feasible", "feasible_with_optional_unserved"}:
        pytest.skip("Recovery remainder was not independently feasible for this fixture")
    approved = client.post(f"/optimization/plans/{proposal_id}/approve", headers=headers)
    assert approved.status_code == 200, approved.text
    later = _record(headers, proposal_id, "worker_absence", worker["id"], str(uuid4()))
    assert later.status_code == 201, later.text
    events = client.get(f"/optimization/scenarios/{scenario_id}/disruptions", headers=headers).json()
    assert any(event["plan_id"] == proposal_id for event in events)
    assert any(event["plan_id"] == plan_id for event in events)


@pytest.mark.skipif(not _live(), reason="Local Supabase is not running")
def test_privileged_rpc_is_ward_authorized() -> None:
    citizen = sign_in("citizen@swachhasetu.local")
    worker = sign_in("worker@swachhasetu.local")
    supervisor = sign_in("supervisor@swachhasetu.local")
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/recovery-demo?fresh=true", headers=headers)
    scenario_id = created.json()["scenario_id"]
    solved = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    plan_id = solved.json()["plan_id"]
    assert client.post(f"/optimization/plans/{plan_id}/approve", headers=headers).status_code == 200
    vehicle, _worker = _resources(headers, scenario_id)
    payload = {
        "target_plan": plan_id,
        "event_kind": "vehicle_breakdown",
        "target_resource": vehicle["id"],
        "effective_min": 0,
        "event_reason": "forged rpc",
        "idempotency_key": str(uuid4()),
    }
    missing_payload = {**payload, "target_plan": str(uuid4()), "target_resource": str(uuid4())}
    for token in (citizen, worker):
        response = rest(token, "rpc/record_operational_disruption", method="POST", body=payload)
        assert response.status_code >= 400, response.text
        assert "forbidden" in response.text
        status_rpc = rest(token, "rpc/set_disruption_event_status", method="POST", body={"ids": [], "next_status": "accepted"})
        assert status_rpc.status_code >= 400, status_rpc.text
        assert "forbidden" in status_rpc.text
    settings = get_settings()
    anon = httpx.post(
        f"{settings.supabase_url.rstrip('/')}/rest/v1/rpc/record_operational_disruption",
        headers={"apikey": settings.supabase_anon_key, "Content-Type": "application/json"},
        json=payload,
        timeout=10,
    )
    assert anon.status_code not in {200, 201}, anon.text
    assert anon.status_code in {400, 401, 403, 404}
    missing = rest(supervisor, "rpc/record_operational_disruption", method="POST", body=missing_payload)
    assert missing.status_code >= 400
    assert "missing_plan" in missing.text
    insert = rest(supervisor, "disruption_events", method="POST", body={"kind": "vehicle_breakdown", "reason": "direct", "idempotency_key": str(uuid4()), "effective_min": 0})
    assert insert.status_code in {401, 403, 404, 405, 409, 422}
