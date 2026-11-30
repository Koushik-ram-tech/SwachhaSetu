from typing import Any
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from app.stage2.db import DatabaseUnavailable, connection_as
from app.stage3.persist import run_case

router = APIRouter()
CASES = {"hand-checked", "infeasible", "pilot", "shortage"}


def register(current_user: Any) -> None:
    @router.post("/optimization/benchmarks/{case}")
    def benchmark(case: str, user=Depends(current_user)) -> dict[str, Any]:
        _require_manager(user)
        if case not in CASES:
            raise HTTPException(status_code=404, detail="Unknown benchmark")
        with _db(user.id) as connection:
            try:
                return run_case(connection, user.id, case)
            except psycopg.Error as exc:
                _raise_db(exc)

    @router.get("/optimization/scenarios/{scenario_id}/runs")
    def runs(scenario_id: UUID, user=Depends(current_user)) -> list[dict[str, Any]]:
        _require_viewer(user)
        with _db(user.id) as connection:
            rows = connection.execute(
                """
                select run.id as run_id, plan.id as plan_id, run.method, run.solver_status,
                       run.validator_outcome, run.metrics, run.notes, plan.status, run.created_at
                from public.optimization_runs as run
                join public.operational_plans as plan on plan.run_id = run.id
                where run.scenario_id = %s
                order by run.created_at desc
                limit 12
                """,
                (str(scenario_id),),
            ).fetchall()
        return [_jsonable(row) for row in rows]

    @router.get("/optimization/plans/{plan_id}")
    def plan_detail(plan_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        _require_viewer(user)
        with _db(user.id) as connection:
            plan = connection.execute(
                """
                select plan.id as plan_id, plan.status, plan.input_hash, plan.scenario_id,
                       run.method, run.solver_status, run.validator_outcome, run.metrics, run.notes,
                       network.kind as network_kind, network.node_count, network.edge_count,
                       network.checksum, network.extent, network.attribution, network.notes as network_notes
                from public.operational_plans as plan
                join public.optimization_runs as run on run.id = plan.run_id
                left join public.road_networks as network on network.id = run.network_id
                where plan.id = %s
                """,
                (str(plan_id),),
            ).fetchone()
            if not plan:
                raise HTTPException(status_code=404, detail="Plan not found")
            assignments = connection.execute(
                "select worker_id, task_id, start_min, end_min, kind from public.plan_assignments where plan_id = %s order by start_min",
                (str(plan_id),),
            ).fetchall()
            stops = connection.execute(
                """
                select vehicle_id, sequence, node_id, task_id, kind, arrive_min, depart_min,
                       load_after_kg, stream, latitude, longitude
                from public.plan_stops where plan_id = %s order by vehicle_id, sequence
                """,
                (str(plan_id),),
            ).fetchall()
            secondary = connection.execute(
                """
                select vehicle_id, source_vehicle_id, stream, quantity_kg, available_min, start_min, end_min,
                       origin_node, destination_node
                from public.plan_secondary where plan_id = %s order by start_min
                """,
                (str(plan_id),),
            ).fetchall()
            unserved = connection.execute(
                "select task_id, reason from public.plan_unserved where plan_id = %s",
                (str(plan_id),),
            ).fetchall()
            violations = connection.execute(
                "select code, detail from public.plan_violations where plan_id = %s",
                (str(plan_id),),
            ).fetchall()
        body = _jsonable(plan)
        body["assignments"] = [_jsonable(row) for row in assignments]
        body["stops"] = [_jsonable(row) for row in stops]
        body["secondary"] = [_jsonable(row) for row in secondary]
        body["unserved"] = [_jsonable(row) for row in unserved]
        body["violations"] = [_jsonable(row) for row in violations]
        return body

    @router.post("/optimization/plans/{plan_id}/approve")
    def approve(plan_id: UUID, user=Depends(current_user)) -> dict[str, str]:
        _require_manager(user)
        with _db(user.id) as connection:
            try:
                connection.execute("select public.approve_operational_plan(%s)", (str(plan_id),))
            except psycopg.Error as exc:
                _raise_db(exc)
        return {"status": "approved"}


def _require_viewer(user: Any) -> None:
    if not {"administrator", "supervisor", "worker", "driver"} & set(user.roles):
        raise HTTPException(status_code=403, detail="This role cannot use that action")


def _require_manager(user: Any) -> None:
    if "administrator" not in user.roles and "supervisor" not in user.roles:
        raise HTTPException(status_code=403, detail="This role cannot use that action")


def _db(user_id: str):
    try:
        return connection_as(user_id)
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail="The database is not configured") from exc


def _raise_db(exc: psycopg.Error) -> None:
    text = str(exc)
    if "stale_plan" in text:
        raise HTTPException(status_code=409, detail="This plan is stale because scenario inputs changed") from exc
    if "invalid_plan" in text:
        raise HTTPException(status_code=422, detail="Only a validated feasible plan can be approved") from exc
    if "forbidden" in text or "row-level security" in text:
        raise HTTPException(status_code=403, detail="This role cannot use that action") from exc
    if "missing_plan" in text:
        raise HTTPException(status_code=404, detail="Plan not found") from exc
    raise exc


def _jsonable(row: Any) -> dict[str, Any]:
    item = {}
    for key, value in dict(row).items():
        if hasattr(value, "isoformat"):
            item[key] = value.isoformat()
        elif isinstance(value, UUID):
            item[key] = str(value)
        else:
            item[key] = value
    return item
