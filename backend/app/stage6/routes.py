from typing import Any
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.stage2.db import DatabaseUnavailable, connection_as
from app.stage3.adapt import build_problem, ensure_recovery_demo
from app.stage3.persist import store_operational
from app.stage3.routes import _jsonable, _raise_db, _require_manager
from app.stage6.recover import DisruptionSpec, plan_from_rows, recover

router = APIRouter()


class DisruptionBody(BaseModel):
    kind: str
    resource_id: UUID
    effective_min: int = Field(ge=0, le=24 * 60)
    reason: str = Field(min_length=3, max_length=240)
    idempotency_key: str = Field(min_length=8, max_length=80)
    expected_return_min: int | None = Field(default=None, ge=0)
    completed_task_keys: list[str] = Field(default_factory=list)
    in_progress_task_keys: list[str] = Field(default_factory=list)
    completed_secondary: bool = False
    load_declared_at_transfer: bool = False
    remaining_load_kg: int | None = Field(default=None, ge=0)


def register(current_user: Any) -> None:
    @router.post("/optimization/recovery-demo", status_code=201)
    def recovery_demo(user=Depends(current_user), fresh: bool = False) -> dict[str, str]:
        _require_manager(user)
        code = "ops-recovery-demo" if not fresh else f"ops-recovery-{uuid4().hex[:8]}"
        with _db(user.id) as connection:
            try:
                return ensure_recovery_demo(connection, user.id, code)
            except psycopg.Error as exc:
                _raise_db(exc)

    @router.get("/optimization/scenarios/{scenario_id}/disruptions")
    def list_disruptions(scenario_id: UUID, user=Depends(current_user)) -> list[dict[str, Any]]:
        _require_manager(user)
        with _db(user.id) as connection:
            rows = connection.execute(
                """
                select id, plan_id, kind, resource_kind, resource_id, resource_code, effective_min,
                       expected_return_min, reason, completed_task_keys, in_progress_task_keys,
                       completed_secondary, load_declared_at_transfer, remaining_load_kg, status, created_at
                from public.disruption_events
                where scenario_id = %s
                order by created_at desc
                """,
                (str(scenario_id),),
            ).fetchall()
        return [_jsonable(row) for row in rows]

    @router.post("/optimization/plans/{plan_id}/disruptions", status_code=201)
    def create_disruption(plan_id: UUID, body: DisruptionBody, user=Depends(current_user)) -> dict[str, Any]:
        _require_manager(user)
        if body.kind not in {"vehicle_breakdown", "worker_absence"}:
            raise HTTPException(status_code=422, detail="Unsupported disruption kind")
        with _db(user.id) as connection:
            try:
                row = connection.execute(
                    """
                    select public.record_operational_disruption(
                      %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    ) as id
                    """,
                    (
                        str(plan_id),
                        body.kind,
                        str(body.resource_id),
                        body.effective_min,
                        body.reason,
                        body.idempotency_key,
                        body.expected_return_min,
                        body.completed_task_keys,
                        body.in_progress_task_keys,
                        body.completed_secondary,
                        body.load_declared_at_transfer,
                        body.remaining_load_kg,
                    ),
                ).fetchone()
            except psycopg.Error as exc:
                _raise_db(exc)
                raise
        return {"id": str(row["id"]), "status": "recorded"}

    @router.post("/optimization/plans/{plan_id}/recover")
    def recover_plan(plan_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        _require_manager(user)
        with _db(user.id) as connection:
            plan = _plan_row(connection, str(plan_id))
            if plan["status"] != "disrupted":
                raise HTTPException(status_code=422, detail="Recovery requires a disrupted approved plan")
            events = connection.execute(
                """
                select * from public.disruption_events
                where plan_id = %s
                order by created_at
                """,
                (str(plan_id),),
            ).fetchall()
            if not events:
                raise HTTPException(status_code=422, detail="No disruption is recorded for this plan")
            errors, problem, graph = build_problem(connection, str(plan["scenario_id"]))
            if errors or problem is None or graph is None:
                raise HTTPException(status_code=422, detail={"ready": False, "errors": errors})
            parent = plan_from_rows(
                connection.execute(
                    "select worker_id, task_id, start_min, end_min, kind, frozen from public.plan_assignments where plan_id = %s",
                    (str(plan_id),),
                ).fetchall(),
                connection.execute(
                    """
                    select vehicle_id, sequence, node_id, task_id, kind, arrive_min, depart_min,
                           load_after_kg, stream, frozen
                    from public.plan_stops where plan_id = %s
                    """,
                    (str(plan_id),),
                ).fetchall(),
                connection.execute(
                    """
                    select vehicle_id, source_vehicle_id, stream, quantity_kg, available_min, start_min, end_min,
                           origin_node, destination_node, reposition_from, reposition_minutes,
                           reposition_distance_m, frozen
                    from public.plan_secondary where plan_id = %s
                    """,
                    (str(plan_id),),
                ).fetchall(),
            )
            combined = _combine(events)
            result = recover(problem, parent, combined)
            stored = store_operational(
                connection,
                user.id,
                str(plan["scenario_id"]),
                result,
                graph,
                parent_plan_id=str(plan_id),
                disruption_ids=[str(event["id"]) for event in events],
                preserved_completed=list(combined.completed_task_keys),
            )
            next_status = (
                "unrecoverable"
                if result.validator_outcome in {"infeasible_problem", "mandatory_constraint_violation"}
                else "recovery_proposed"
            )
            connection.execute(
                "select public.set_disruption_event_status(%s::uuid[], %s)",
                ([str(event["id"]) for event in events], next_status),
            )
        stored["parent_plan_id"] = str(plan_id)
        stored["comparison"] = _comparison(parent, result.plan)
        return stored

    @router.post("/optimization/plans/{plan_id}/reject")
    def reject(plan_id: UUID, user=Depends(current_user)) -> dict[str, str]:
        _require_manager(user)
        with _db(user.id) as connection:
            try:
                connection.execute("select public.reject_operational_plan(%s)", (str(plan_id),))
            except psycopg.Error as exc:
                _raise_db(exc)
        return {"status": "rejected"}

    @router.get("/optimization/active-assignments")
    def active_assignments(user=Depends(current_user)) -> dict[str, Any]:
        if not {"worker", "driver", "supervisor", "administrator"} & set(user.roles):
            raise HTTPException(status_code=403, detail="This role cannot use that action")
        with _db(user.id) as connection:
            plan = connection.execute(
                """
                select plan.id as plan_id, plan.scenario_id, plan.status, plan.ward_id
                from public.operational_plans as plan
                where plan.status = 'approved'
                order by plan.approved_at desc nulls last
                limit 1
                """
            ).fetchone()
            if not plan:
                return {"plan_id": None, "status": "none", "assignments": [], "stops": [], "secondary": []}
            if {"worker", "driver"} & set(user.roles) and not {"supervisor", "administrator"} & set(user.roles):
                if plan["status"] != "approved":
                    raise HTTPException(status_code=403, detail="Draft recovery plans are not visible")
            assignments = connection.execute(
                "select worker_id, task_id, start_min, end_min, kind, frozen from public.plan_assignments where plan_id = %s order by start_min",
                (str(plan["plan_id"]),),
            ).fetchall()
            stops = connection.execute(
                """
                select vehicle_id, sequence, node_id, task_id, kind, arrive_min, depart_min, load_after_kg, stream, frozen
                from public.plan_stops where plan_id = %s order by vehicle_id, sequence
                """,
                (str(plan["plan_id"]),),
            ).fetchall()
            secondary = connection.execute(
                """
                select vehicle_id, source_vehicle_id, stream, quantity_kg, start_min, end_min, frozen
                from public.plan_secondary where plan_id = %s order by start_min
                """,
                (str(plan["plan_id"]),),
            ).fetchall()
        return {
            "plan_id": str(plan["plan_id"]),
            "status": plan["status"],
            "simulated": True,
            "notice": "These are simulated ward-wide assignments from the approved research plan. They are not municipal dispatch and are not bound to this signed-in account.",
            "assignments": [_jsonable(row) for row in assignments],
            "stops": [_jsonable(row) for row in stops],
            "secondary": [_jsonable(row) for row in secondary],
        }


def _combine(events) -> DisruptionSpec:
    latest = events[-1]
    completed: list[str] = []
    in_progress: list[str] = []
    for event in events:
        for key in event["completed_task_keys"] or []:
            if key not in completed:
                completed.append(key)
        for key in event["in_progress_task_keys"] or []:
            if key not in in_progress:
                in_progress.append(key)
    vehicle_event = next((event for event in events if event["kind"] == "vehicle_breakdown"), None)
    focus = vehicle_event or latest
    return DisruptionSpec(
        focus["kind"],
        focus["resource_code"],
        int(max(int(event["effective_min"]) for event in events)),
        tuple(completed),
        tuple(in_progress),
        all(bool(event["completed_secondary"]) for event in events),
        any(bool(event["load_declared_at_transfer"]) for event in events),
        focus["remaining_load_kg"],
        tuple(str(event["resource_code"]) for event in events),
    )


def _comparison(parent, revised) -> dict[str, Any]:
    parent_tasks = {stop.task_id for stop in parent.stops if stop.task_id} | {row.task_id for row in parent.assignments if row.kind == "field"}
    revised_tasks = {stop.task_id for stop in revised.stops if stop.task_id} | {row.task_id for row in revised.assignments if row.kind == "field"}
    preserved = [stop.task_id for stop in revised.stops if stop.frozen and stop.task_id]
    preserved += [row.task_id for row in revised.assignments if row.frozen and row.kind == "field"]
    return {
        "preserved_completed": sorted(set(preserved)),
        "reassigned": sorted(parent_tasks & revised_tasks - set(preserved)),
        "unserved": [{"task_id": item.task_id, "reason": item.reason} for item in revised.unserved],
    }


def _plan_row(connection, plan_id: str):
    plan = connection.execute(
        "select id, scenario_id, ward_id, status, input_hash from public.operational_plans where id = %s",
        (plan_id,),
    ).fetchone()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    return plan


def _db(user_id: str):
    try:
        return connection_as(user_id)
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail="The database is not configured") from exc


