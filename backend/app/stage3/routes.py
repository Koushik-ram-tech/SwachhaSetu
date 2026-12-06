from typing import Any
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from app.stage2.db import DatabaseUnavailable, connection_as
from app.stage3.adapt import build_problem, ensure_road_demo, ensure_sync_demo, prepare_scenario, readiness
from app.stage3.graph import leg_coordinates
from app.stage3.osm_import import load_ejipura_graph
from app.stage3.persist import run_case, store_operational
from app.stage3.solve import solve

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

    @router.post("/optimization/road-demo", status_code=201)
    def road_demo(user=Depends(current_user)) -> dict[str, str]:
        _require_manager(user)
        with _db(user.id) as connection:
            try:
                return ensure_road_demo(connection, user.id)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            except psycopg.Error as exc:
                _raise_db(exc)

    @router.post("/optimization/operational-demo", status_code=201)
    def operational_demo(user=Depends(current_user), fresh: bool = False) -> dict[str, str]:
        _require_manager(user)
        code = "ops-sync-demo-2" if not fresh else f"ops-sync-{uuid4().hex[:8]}"
        with _db(user.id) as connection:
            try:
                return ensure_sync_demo(connection, user.id, code)
            except psycopg.Error as exc:
                _raise_db(exc)

    @router.get("/optimization/scenarios/{scenario_id}/readiness")
    def scenario_readiness(scenario_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        _require_manager(user)
        with _db(user.id) as connection:
            return readiness(connection, str(scenario_id))

    @router.post("/optimization/scenarios/{scenario_id}/prepare")
    def scenario_prepare(scenario_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        _require_manager(user)
        with _db(user.id) as connection:
            try:
                return prepare_scenario(connection, str(scenario_id))
            except psycopg.Error as exc:
                _raise_db(exc)

    @router.post("/optimization/scenarios/{scenario_id}/solve")
    def scenario_solve(scenario_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        _require_manager(user)
        with _db(user.id) as connection:
            errors, problem, graph = build_problem(connection, str(scenario_id))
            if errors or problem is None or graph is None:
                raise HTTPException(status_code=422, detail={"ready": False, "errors": errors})
            try:
                result = solve(problem, time_limit_s=8)
                stored = store_operational(connection, user.id, str(scenario_id), result, graph)
            except psycopg.Error as exc:
                _raise_db(exc)
            stored["input_summary"] = {
                "workers": [{"id": worker.id, "available": worker.available, "role": worker.role} for worker in problem.workers],
                "vehicles": [{"id": vehicle.id, "available": vehicle.available, "capacity_kg": vehicle.capacity_kg} for vehicle in problem.vehicles],
                "tasks": [task.id for task in problem.tasks],
            }
            return stored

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
                       plan.parent_plan_id, plan.disruption_ids, plan.preserved_completed,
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
            field = {"worker", "driver"} & set(user.roles) and not {"supervisor", "administrator"} & set(user.roles)
            if field and plan["status"] != "approved":
                raise HTTPException(status_code=403, detail="Draft recovery plans are not visible")
            assignments = connection.execute(
                "select worker_id, task_id, start_min, end_min, kind, frozen from public.plan_assignments where plan_id = %s order by start_min",
                (str(plan_id),),
            ).fetchall()
            stops = connection.execute(
                """
                select vehicle_id, sequence, node_id, task_id, kind, arrive_min, depart_min,
                       load_after_kg, stream, latitude, longitude, frozen
                from public.plan_stops where plan_id = %s order by vehicle_id, sequence
                """,
                (str(plan_id),),
            ).fetchall()
            secondary = connection.execute(
                """
                select vehicle_id, source_vehicle_id, stream, quantity_kg, available_min, start_min, end_min,
                       origin_node, destination_node, reposition_from, reposition_minutes, reposition_distance_m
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
            current = connection.execute(
                "select public.scenario_input_fingerprint(%s) as hash",
                (plan["scenario_id"],),
            ).fetchone()
        body = _jsonable(plan)
        body["current_input_hash"] = current["hash"] if current else None
        body["stale"] = body.get("input_hash") != body["current_input_hash"]
        body["assignments"] = [_jsonable(row) for row in assignments]
        body["stops"] = [_jsonable(row) for row in stops]
        body["secondary"] = [_jsonable(row) for row in secondary]
        body["unserved"] = [_jsonable(row) for row in unserved]
        body["violations"] = [_jsonable(row) for row in violations]
        body["route_legs"] = _route_legs(body.get("network_kind"), stops, secondary)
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


def _route_legs(kind: str | None, stops, secondary) -> list[dict[str, Any]]:
    if kind != "openstreetmap":
        return []
    try:
        graph = load_ejipura_graph()
    except FileNotFoundError:
        return []
    legs: list[dict[str, Any]] = []
    grouped: dict[str, list] = {}
    for stop in stops:
        grouped.setdefault(stop["vehicle_id"], []).append(stop)
    for vehicle, group in grouped.items():
        ordered = sorted(group, key=lambda item: item["sequence"])
        for left, right in zip(ordered, ordered[1:]):
            coords = leg_coordinates(graph, left["node_id"], right["node_id"])
            if coords and len(coords) >= 2:
                legs.append({"vehicle_id": vehicle, "label": f"{left['kind']} to {right['kind']}", "coordinates": coords})
    for move in secondary:
        if move["reposition_from"] and move["reposition_from"] != move["origin_node"]:
            coords = leg_coordinates(graph, move["reposition_from"], move["origin_node"])
            if coords and len(coords) >= 2:
                legs.append({"vehicle_id": move["vehicle_id"], "label": "reposition", "coordinates": coords})
        coords = leg_coordinates(graph, move["origin_node"], move["destination_node"])
        if coords and len(coords) >= 2:
            legs.append({"vehicle_id": move["vehicle_id"], "label": "loaded haul", "coordinates": coords})
    return legs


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
    if "plan_not_active" in text:
        raise HTTPException(status_code=422, detail="Disruptions can only be recorded against an approved or disrupted plan") from exc
    if "missing_resource" in text:
        raise HTTPException(status_code=404, detail="That simulated resource is not in this scenario") from exc
    if "invalid_disruption" in text or "invalid_idempotency" in text:
        raise HTTPException(status_code=422, detail="The disruption could not be recorded") from exc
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
