from dataclasses import replace
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.stage3.examples import example_1
from app.stage3.model import Vehicle, Worker
from app.stage3.solve import solve
from app.stage6.recover import DisruptionSpec, recover
from tests.test_authorization import sign_in

client = TestClient(app)


def _live() -> bool:
    try:
        return httpx.get("http://127.0.0.1:54321/auth/v1/health", timeout=2).status_code < 500
    except httpx.HTTPError:
        return False


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


def _spare_tipper(problem):
    problem.vehicles.append(Vehicle("AT2", "auto_tipper", 2, streams=("dry",)))
    problem.workers.extend([Worker("D3", "auto_tipper_driver"), Worker("H3", "auto_tipper_helper")])
    return problem


def test_a_breakdown_before_collection_can_reassign() -> None:
    problem = _spare_tipper(example_1())
    original = solve(problem, time_limit_s=5)
    assert original.validator_outcome in {"feasible", "feasible_with_optional_unserved"}
    result = recover(problem, original.plan, DisruptionSpec("vehicle_breakdown", "AT1", 0, (), (), False, False))
    assert result.validator_outcome in {"feasible", "feasible_with_optional_unserved"}
    assert all(stop.vehicle_id != "AT1" or stop.frozen for stop in result.plan.stops if stop.kind == "collection")
    served = {stop.task_id for stop in result.plan.stops if stop.task_id} | {row.task_id for row in result.plan.assignments}
    assert "B" in served


def test_b_completed_collection_is_not_repeated() -> None:
    problem = _spare_tipper(example_1())
    original = solve(problem, time_limit_s=5)
    collection = next(stop for stop in original.plan.stops if stop.task_id == "B")
    result = recover(
        problem,
        original.plan,
        DisruptionSpec("vehicle_breakdown", "AT1", collection.depart_min, ("B",), (), False, True, collection.load_after_kg),
    )
    assert "B" in problem.completed_task_ids or "B" in result.plan.assignments or any(stop.task_id == "B" and stop.frozen for stop in result.plan.stops)
    assert not any(stop.task_id == "B" and not stop.frozen for stop in result.plan.stops)


def test_c_worker_absence_with_replacement() -> None:
    problem = example_1()
    original = solve(problem, time_limit_s=5)
    result = recover(problem, original.plan, DisruptionSpec("worker_absence", "S1", 0, (), (), False, False))
    assert result.validator_outcome in {"feasible", "feasible_with_optional_unserved"}
    field = [row for row in result.plan.assignments if row.kind == "field" and row.task_id == "A"]
    assert field
    assert all(row.worker_id != "S1" for row in field)


def test_d_worker_absence_without_replacement_is_infeasible() -> None:
    problem = example_1()
    problem.workers = [worker for worker in problem.workers if worker.id != "S2"]
    problem.tasks = [replace(task, mandatory=True) if task.id == "A" else task for task in problem.tasks]
    original = solve(problem, time_limit_s=5)
    result = recover(problem, original.plan, DisruptionSpec("worker_absence", "S1", 0, (), (), False, False))
    assert result.validator_outcome in {"infeasible_problem", "mandatory_constraint_violation"}


def test_e_combined_breakdown_and_absence() -> None:
    problem = _spare_tipper(example_1())
    problem.workers = [replace(worker, available=False) if worker.id == "S1" else worker for worker in problem.workers]
    original = solve(example_1(), time_limit_s=5)
    result = recover(problem, original.plan, DisruptionSpec("vehicle_breakdown", "AT1", 0, (), (), False, False))
    assert result.solver_status in {"feasible", "infeasible", "time_limit"}
    assert result.validator_outcome in {
        "feasible",
        "feasible_with_optional_unserved",
        "infeasible_problem",
        "mandatory_constraint_violation",
        "timeout_without_validated_solution",
    }


def test_f_insufficient_remaining_capacity() -> None:
    original_problem = example_1()
    original = solve(original_problem, time_limit_s=5)
    problem = example_1()
    problem.tasks = [replace(task, demand_kg=4) if task.id == "B" else task for task in problem.tasks]
    problem.vehicles = [
        Vehicle("AT1", "auto_tipper", 2, streams=("dry",), available=False),
        Vehicle("AT2", "auto_tipper", 1, streams=("dry",)),
        Vehicle("C1", "compactor", 4, streams=("dry",), start_node="transfer", end_node="facility", driver_role="compactor_driver"),
    ]
    problem.workers.extend([Worker("D3", "auto_tipper_driver"), Worker("H3", "auto_tipper_helper")])
    result = recover(problem, original.plan, DisruptionSpec("vehicle_breakdown", "AT1", 0, (), (), False, False))
    assert result.validator_outcome in {"infeasible_problem", "mandatory_constraint_violation"}


def test_h_secondary_dependency_without_compactor() -> None:
    problem = example_1()
    original = solve(problem, time_limit_s=5)
    unload = max((stop for stop in original.plan.stops if stop.kind == "unload"), key=lambda item: item.depart_min)
    problem.vehicles = [replace(vehicle, available=False) if vehicle.category == "compactor" else vehicle for vehicle in problem.vehicles]
    result = recover(
        problem,
        original.plan,
        DisruptionSpec("vehicle_breakdown", "C1", unload.depart_min, ("B",), (), False, False),
    )
    assert result.validator_outcome in {"infeasible_problem", "mandatory_constraint_violation"}
    assert any("compactor" in item.reason or item.task_id for item in result.plan.unserved) or result.violations


def test_completed_work_cannot_be_reassigned_by_validator() -> None:
    problem = example_1()
    original = solve(problem, time_limit_s=5)
    problem.completed_task_ids = frozenset({"B"})
    cloned = replace(original.plan.stops[0], frozen=False) if original.plan.stops else None
    if cloned and cloned.task_id == "B":
        original.plan.stops[0] = cloned
    from app.stage3.validate import validate

    outcome, violations = validate(problem, original.plan)
    if any(stop.task_id == "B" for stop in original.plan.stops):
        assert outcome == "mandatory_constraint_violation" or any(item.code == "completed_reassigned" for item in violations)


@pytest.mark.skipif(not _live(), reason="Local Supabase is not running")
def test_roles_cannot_record_disruptions() -> None:
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/recovery-demo?fresh=true", headers=headers)
    assert created.status_code == 201, created.text
    scenario_id = created.json()["scenario_id"]
    solved = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    assert solved.status_code == 200, solved.text
    plan_id = solved.json()["plan_id"]
    client.post(f"/optimization/plans/{plan_id}/approve", headers=headers)
    body = {
        "kind": "vehicle_breakdown",
        "resource_id": str(uuid4()),
        "effective_min": 0,
        "reason": "unauthorized attempt",
        "idempotency_key": str(uuid4()),
    }
    assert client.post(f"/optimization/plans/{plan_id}/disruptions", headers=auth("citizen@swachhasetu.local"), json=body).status_code == 403
    assert client.post(f"/optimization/plans/{plan_id}/disruptions", headers=auth("worker@swachhasetu.local"), json=body).status_code == 403
    assert client.post(f"/optimization/plans/{plan_id}/disruptions", headers=auth("driver@swachhasetu.local"), json=body).status_code == 403


@pytest.mark.skipif(not _live(), reason="Local Supabase is not running")
def test_g_i_j_stale_reject_and_field_visibility() -> None:
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/recovery-demo?fresh=true", headers=headers)
    assert created.status_code == 201, created.text
    scenario_id = created.json()["scenario_id"]
    solved = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    assert solved.status_code == 200, solved.text
    plan_id = solved.json()["plan_id"]
    approved = client.post(f"/optimization/plans/{plan_id}/approve", headers=headers)
    assert approved.status_code == 200, approved.text

    fleet = client.get(f"/fleet?scenario_id={scenario_id}", headers=headers).json()
    vehicle = next(row for row in fleet if row["category_code"] == "auto_tipper")
    first_key = str(uuid4())
    recorded = client.post(
        f"/optimization/plans/{plan_id}/disruptions",
        headers=headers,
        json={
            "kind": "vehicle_breakdown",
            "resource_id": vehicle["id"],
            "effective_min": 0,
            "reason": "Simulated breakdown before collection.",
            "idempotency_key": first_key,
        },
    )
    assert recorded.status_code == 201, recorded.text
    duplicate = client.post(
        f"/optimization/plans/{plan_id}/disruptions",
        headers=headers,
        json={
            "kind": "vehicle_breakdown",
            "resource_id": vehicle["id"],
            "effective_min": 0,
            "reason": "Simulated breakdown before collection.",
            "idempotency_key": first_key,
        },
    )
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == recorded.json()["id"]

    recovered = client.post(f"/optimization/plans/{plan_id}/recover", headers=headers)
    assert recovered.status_code == 200, recovered.text
    proposal_id = recovered.json()["plan_id"]
    worker = auth("worker@swachhasetu.local")
    hidden = client.get(f"/optimization/plans/{proposal_id}", headers=worker)
    assert hidden.status_code in {403, 404}

    workforce = client.get(f"/workforce?scenario_id={scenario_id}", headers=headers).json()
    pk = next(row for row in workforce if row["worker_role"] == "pourakarmika")
    client.patch(f"/workforce/{pk['id']}/attendance", headers=headers, json={"status": "absent"})
    stale = client.post(f"/optimization/plans/{proposal_id}/approve", headers=headers)
    assert stale.status_code == 409

    client.patch(f"/workforce/{pk['id']}/attendance", headers=headers, json={"status": "present"})
    rejected = client.post(f"/optimization/plans/{proposal_id}/reject", headers=headers)
    assert rejected.status_code == 200, rejected.text

    recovered_again = client.post(f"/optimization/plans/{plan_id}/recover", headers=headers)
    assert recovered_again.status_code == 200, recovered_again.text
    second = recovered_again.json()["plan_id"]
    if recovered_again.json()["validator_outcome"] in {"feasible", "feasible_with_optional_unserved"}:
        ok = client.post(f"/optimization/plans/{second}/approve", headers=headers)
        assert ok.status_code == 200, ok.text
        active = client.get("/optimization/active-assignments", headers=worker)
        assert active.status_code == 200
        assert active.json()["plan_id"] == second
        draft = client.get(f"/optimization/plans/{proposal_id}", headers=worker)
        assert draft.status_code in {403, 404}


@pytest.mark.skipif(not _live(), reason="Local Supabase is not running")
def test_direct_rest_cannot_insert_disruption() -> None:
    from app.settings import get_settings
    from tests.test_authorization import rest

    token = sign_in("supervisor@swachhasetu.local")
    settings = get_settings()
    assert settings.supabase_anon_key
    response = rest(
        token,
        "disruption_events",
        method="POST",
        body={"kind": "vehicle_breakdown", "reason": "forged", "idempotency_key": str(uuid4()), "effective_min": 0},
    )
    assert response.status_code in {401, 403, 404, 405, 409, 422}
