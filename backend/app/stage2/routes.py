from datetime import date
from typing import Any
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.stage2.assumptions import DEFAULT_ASSUMPTIONS
from app.stage2.db import DatabaseUnavailable, connection_as
from app.stage2.extract import WARD_ID
from app.stage2.generate import GenerationError, create_scenario, generate_scenario, reset_scenario, summary
from app.stage2.importer import import_extract

router = APIRouter()


class ScenarioCreate(BaseModel):
    ward_id: UUID
    code: str = Field(min_length=3, max_length=40)
    scenario_date: date
    random_seed: int
    assumptions: dict[str, Any] | None = None


class ConfirmReset(BaseModel):
    confirm: bool = False


class AttendanceUpdate(BaseModel):
    status: str


class VehicleUpdate(BaseModel):
    availability: str | None = None
    current_load: float | None = None
    capacity: float | None = None


def register(current_user: Any) -> None:
    @router.get("/historical/inventory")
    def inventory(user=Depends(current_user)) -> dict[str, Any]:
        _require_viewer(user)
        with _db(user.id) as connection:
            sources = connection.execute(
                """
                select source.id, source.title, source.url, source.publisher, source.license_status,
                       version.reference_period, version.verification_status, version.retrieval_result,
                       version.ward_id
                from public.data_sources as source
                join public.dataset_versions as version on version.source_id = source.id
                order by source.title
                """
            ).fetchall()
            runs = connection.execute(
                """
                select id, status, accepted_count, rejected_count, detail, created_at
                from (
                  select id, status, accepted_count, rejected_count, detail, created_at
                  from public.import_runs
                  order by created_at desc
                  limit 20
                ) as recent
                union
                select id, status, accepted_count, rejected_count, detail, created_at
                from public.import_runs
                where status = 'blocked'
                order by created_at desc
                """
            ).fetchall()
        return {"sources": _rows(sources), "imports": _rows(runs)}

    @router.get("/historical/statistics")
    def statistics(user=Depends(current_user), ward_id: UUID = Query(default=UUID(WARD_ID))) -> list[dict[str, Any]]:
        _require_viewer(user)
        with _db(user.id) as connection:
            rows = connection.execute(
                """
                select statistic_group, name, numeric_value, unit, verification_status, quality_status,
                       reconciliation_note, provenance
                from public.historical_statistics
                where ward_id = %s
                order by statistic_group, name
                """,
                (str(ward_id),),
            ).fetchall()
        return _rows(rows)

    @router.get("/historical/discrepancies")
    def discrepancies(user=Depends(current_user)) -> list[dict[str, Any]]:
        _require_viewer(user)
        with _db(user.id) as connection:
            rows = connection.execute(
                """
                select code, left_label, left_value, right_label, right_value, note, status
                from public.data_discrepancies
                order by code
                """
            ).fetchall()
        return _rows(rows)

    @router.get("/historical/blocks")
    def blocks(user=Depends(current_user), ward_id: UUID = Query(default=UUID(WARD_ID))) -> list[dict[str, Any]]:
        _require_viewer(user)
        with _db(user.id) as connection:
            rows = connection.execute(
                """
                select id, block_code, household_count, regular_households, small_apartment_households,
                       verification_status, geometry_type, geom is null as geometry_missing, quality_note, provenance
                from public.collection_blocks
                where ward_id = %s
                order by block_code
                """,
                (str(ward_id),),
            ).fetchall()
        return _rows(rows)

    @router.post("/imports/ejipura-2017")
    def import_ejipura(user=Depends(current_user)) -> dict[str, Any]:
        _require_admin(user)
        with _db(user.id) as connection:
            result = import_extract(connection)
        if result["status"] == "rejected":
            raise HTTPException(status_code=422, detail=result)
        return result

    @router.get("/scenarios")
    def list_scenarios(
        user=Depends(current_user),
        ward_id: UUID | None = None,
        for_picker: bool = Query(False),
        include_id: UUID | None = None,
    ) -> list[dict[str, Any]]:
        _require_viewer(user)
        clauses: list[str] = []
        params: list[Any] = []
        if ward_id is not None:
            clauses.append("ward_id = %s")
            params.append(str(ward_id))
        if for_picker:
            clauses.append("not starts_with(code, 'ops-recovery-')")
        where = f" where {' and '.join(clauses)}" if clauses else ""
        order = (
            """
            order by
              case
                when code = 'hand-checked-1' then 0
                when starts_with(code, 'ops-') then 1
                else 2
              end,
              scenario_date desc,
              code desc
            """
            if for_picker
            else " order by scenario_date, code"
        )
        limit = " limit 40" if for_picker else ""
        select_sql = """
                select id, ward_id, code, scenario_date, time_zone, random_seed, status, provenance
                from public.scenarios
        """
        with _db(user.id) as connection:
            rows = list(
                connection.execute(
                    f"{select_sql} {where} {order} {limit}",
                    params,
                ).fetchall()
            )
            if for_picker and include_id is not None:
                listed = {str(row["id"]) for row in rows}
                if str(include_id) not in listed:
                    extra_params: list[Any] = [str(include_id)]
                    extra_where = "where id = %s"
                    if ward_id is not None:
                        extra_where += " and ward_id = %s"
                        extra_params.append(str(ward_id))
                    extra = connection.execute(
                        f"{select_sql} {extra_where}",
                        extra_params,
                    ).fetchall()
                    rows = list(extra) + rows
        return _rows(rows)

    @router.post("/scenarios", status_code=201)
    def post_scenario(body: ScenarioCreate, user=Depends(current_user)) -> dict[str, Any]:
        _require_manager(user)
        if str(body.ward_id) not in user.ward_ids and "administrator" not in user.roles:
            raise HTTPException(status_code=403, detail="This ward is outside your assignment")
        with _db(user.id) as connection:
            try:
                created = create_scenario(
                    connection,
                    user_id=user.id,
                    ward_id=str(body.ward_id),
                    code=body.code,
                    scenario_date=body.scenario_date,
                    seed=body.random_seed,
                    assumptions=body.assumptions or DEFAULT_ASSUMPTIONS,
                )
                generate_scenario(connection, created["id"])
            except GenerationError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
            except psycopg.Error as exc:
                raise HTTPException(status_code=409, detail="The scenario could not be stored") from exc
        return created

    @router.post("/scenarios/{scenario_id}/generate")
    def post_generate(scenario_id: UUID, user=Depends(current_user), fault_after: str | None = None) -> dict[str, Any]:
        _require_manager(user)
        with _db(user.id) as connection:
            try:
                return generate_scenario(connection, str(scenario_id), fault_after=fault_after)
            except GenerationError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @router.post("/scenarios/{scenario_id}/reset")
    def post_reset(scenario_id: UUID, body: ConfirmReset, user=Depends(current_user)) -> dict[str, str]:
        _require_manager(user)
        if not body.confirm:
            raise HTTPException(status_code=422, detail="Confirm the reset to remove this scenario's simulated records")
        with _db(user.id) as connection:
            try:
                reset_scenario(connection, str(scenario_id))
            except GenerationError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        return {"status": "reset"}

    @router.get("/operations/summary")
    def operations_summary(scenario_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        _require_viewer(user)
        with _db(user.id) as connection:
            try:
                return summary(connection, str(scenario_id))
            except GenerationError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @router.get("/workforce")
    def workforce(scenario_id: UUID, user=Depends(current_user), role: str | None = None, availability: str | None = None) -> list[dict[str, Any]]:
        _require_viewer(user)
        filters = ["worker.scenario_id = %s"]
        params: list[Any] = [str(scenario_id)]
        if role:
            filters.append("worker.worker_role = %s")
            params.append(role)
        if availability:
            filters.append("worker.availability = %s")
            params.append(availability)
        with _db(user.id) as connection:
            rows = connection.execute(
                f"""
                select worker.id, worker.synthetic_code, worker.display_name, worker.worker_role,
                       worker.availability, worker.provenance, attendance.status as attendance,
                       shift.starts_at, shift.ends_at, shift.rest_minutes,
                       coalesce(array_agg(distinct qualification.qualification) filter (where qualification.qualification is not null), '{{}}') as qualifications
                from public.workers as worker
                left join public.worker_attendance as attendance on attendance.worker_id = worker.id
                left join public.worker_shifts as assigned on assigned.worker_id = worker.id
                left join public.shifts as shift on shift.id = assigned.shift_id
                left join public.worker_qualifications as qualification on qualification.worker_id = worker.id
                where {' and '.join(filters)}
                group by worker.id, attendance.status, shift.starts_at, shift.ends_at, shift.rest_minutes
                order by worker.synthetic_code
                """,
                params,
            ).fetchall()
        return _rows(rows)

    @router.patch("/workforce/{worker_id}/attendance")
    def patch_attendance(worker_id: UUID, body: AttendanceUpdate, user=Depends(current_user)) -> dict[str, str]:
        _require_manager(user)
        if body.status not in {"present", "absent"}:
            raise HTTPException(status_code=422, detail="Attendance must be present or absent")
        with _db(user.id) as connection:
            worker = connection.execute(
                "select id, scenario_id from public.workers where id = %s",
                (str(worker_id),),
            ).fetchone()
            if worker is None:
                raise HTTPException(status_code=403, detail="That worker is outside your assignment")
            if body.status == "absent":
                crewed = connection.execute(
                    "select 1 from public.vehicle_crews where worker_id = %s",
                    (str(worker_id),),
                ).fetchone()
                if crewed:
                    raise HTTPException(status_code=409, detail="Unassign this worker from the vehicle crew before marking them absent")
            updated = connection.execute(
                """
                update public.worker_attendance
                set status = %s
                where worker_id = %s
                returning status
                """,
                (body.status, str(worker_id)),
            ).fetchone()
            if updated is None:
                raise HTTPException(status_code=404, detail="This worker has no attendance row")
        return {"status": updated["status"]}

    @router.get("/fleet")
    def fleet(scenario_id: UUID, user=Depends(current_user)) -> list[dict[str, Any]]:
        _require_viewer(user)
        with _db(user.id) as connection:
            rows = connection.execute(
                """
                select vehicle.id, vehicle.synthetic_code, vehicle.category_code, vehicle.availability,
                       vehicle.capacity, vehicle.capacity_unit, vehicle.capacity_provenance, vehicle.current_load,
                       vehicle.waste_streams, vehicle.required_driver_role, vehicle.required_helper_count,
                       vehicle.maintenance_status, vehicle.provenance,
                       coalesce(json_agg(json_build_object('worker_id', crew.worker_id, 'crew_role', crew.crew_role))
                         filter (where crew.id is not null), '[]') as crew
                from public.vehicles as vehicle
                left join public.vehicle_crews as crew on crew.vehicle_id = vehicle.id
                where vehicle.scenario_id = %s
                group by vehicle.id
                order by vehicle.synthetic_code
                """,
                (str(scenario_id),),
            ).fetchall()
        return _rows(rows)

    @router.patch("/fleet/{vehicle_id}")
    def patch_vehicle(vehicle_id: UUID, body: VehicleUpdate, user=Depends(current_user)) -> dict[str, Any]:
        _require_manager(user)
        with _db(user.id) as connection:
            vehicle = connection.execute(
                "select id, capacity, availability, current_load from public.vehicles where id = %s",
                (str(vehicle_id),),
            ).fetchone()
            if vehicle is None:
                raise HTTPException(status_code=403, detail="That vehicle is outside your assignment")
            if body.availability is not None:
                if body.availability not in {"available", "unavailable", "maintenance"}:
                    raise HTTPException(status_code=422, detail="Availability is not recognised")
                if body.availability != "available":
                    crewed = connection.execute(
                        "select 1 from public.vehicle_crews where vehicle_id = %s",
                        (str(vehicle_id),),
                    ).fetchone()
                    if crewed:
                        raise HTTPException(status_code=409, detail="Remove the crew before marking this vehicle unavailable")
                connection.execute(
                    "update public.vehicles set availability = %s where id = %s",
                    (body.availability, str(vehicle_id)),
                )
            if body.capacity is not None:
                if body.capacity < 0 or body.capacity < float(vehicle["current_load"]):
                    raise HTTPException(status_code=422, detail="Capacity cannot be negative or below the current load")
                connection.execute(
                    "update public.vehicles set capacity = %s where id = %s",
                    (body.capacity, str(vehicle_id)),
                )
                vehicle = {**vehicle, "capacity": body.capacity}
            if body.current_load is not None:
                if body.current_load < 0 or body.current_load > float(vehicle["capacity"]):
                    raise HTTPException(status_code=422, detail="Load must sit between zero and capacity")
                connection.execute(
                    "update public.vehicles set current_load = %s where id = %s",
                    (body.current_load, str(vehicle_id)),
                )
            row = connection.execute(
                "select id, availability, current_load, capacity from public.vehicles where id = %s",
                (str(vehicle_id),),
            ).fetchone()
        return _rows([row])[0]

    @router.delete("/fleet/{vehicle_id}/crew/{worker_id}")
    def release_crew(vehicle_id: UUID, worker_id: UUID, user=Depends(current_user)) -> dict[str, str]:
        _require_manager(user)
        with _db(user.id) as connection:
            removed = connection.execute(
                """
                delete from public.vehicle_crews
                where vehicle_id = %s and worker_id = %s
                returning id
                """,
                (str(vehicle_id), str(worker_id)),
            ).fetchone()
            if removed is None:
                raise HTTPException(status_code=404, detail="That crew assignment is not on this vehicle")
        return {"status": "released"}

    @router.get("/tasks")
    def tasks(scenario_id: UUID, user=Depends(current_user), category: str | None = None) -> list[dict[str, Any]]:
        _require_viewer(user)
        clause = "task.scenario_id = %s"
        params: list[Any] = [str(scenario_id)]
        if category:
            clause += " and task.category = %s"
            params.append(category)
        with _db(user.id) as connection:
            rows = connection.execute(
                f"""
                select task.id, task.task_key, task.category, task.mandatory, task.earliest_at, task.latest_at,
                       task.duration_minutes, task.estimated_quantity, task.waste_stream, task.priority,
                       task.provenance, task.status, block.block_code,
                       geom_missing.geometry_missing
                from public.collection_tasks as task
                left join public.collection_blocks as block on block.id = task.block_id
                left join lateral (
                  select block.geom is null or block.id is null as geometry_missing
                ) as geom_missing on true
                where {clause}
                order by task.task_key
                """,
                params,
            ).fetchall()
        return _rows(rows)

    @router.get("/facilities")
    def facilities(scenario_id: UUID, user=Depends(current_user)) -> list[dict[str, Any]]:
        _require_viewer(user)
        with _db(user.id) as connection:
            rows = connection.execute(
                """
                select facility.id, facility.synthetic_code, facility.name, facility.category, facility.provenance,
                       facility.availability, facility.geometry_type, facility.geom is null as geometry_missing,
                       facility.operating_note,
                       coalesce(array_agg(accepted.waste_stream) filter (where accepted.waste_stream is not null), '{}') as accepted_streams
                from public.facilities as facility
                left join public.facility_acceptance as accepted on accepted.facility_id = facility.id
                where facility.scenario_id = %s
                group by facility.id
                order by facility.synthetic_code
                """,
                (str(scenario_id),),
            ).fetchall()
        return _rows(rows)

    @router.get("/operations/assumptions")
    def assumptions(user=Depends(current_user)) -> dict[str, Any]:
        if "citizen" in user.roles and "administrator" not in user.roles and "supervisor" not in user.roles:
            if not {"worker", "driver"} & set(user.roles):
                raise HTTPException(status_code=403, detail="This role cannot use that action")
        return DEFAULT_ASSUMPTIONS


def _require_viewer(user: Any) -> None:
    if not {"administrator", "supervisor", "worker", "driver"} & set(user.roles):
        raise HTTPException(status_code=403, detail="This role cannot use that action")


def _require_admin(user: Any) -> None:
    if "administrator" not in user.roles:
        raise HTTPException(status_code=403, detail="This role cannot use that action")


def _require_manager(user: Any) -> None:
    if "administrator" not in user.roles and "supervisor" not in user.roles:
        raise HTTPException(status_code=403, detail="This role cannot use that action")


def _db(user_id: str):
    try:
        return connection_as(user_id)
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail="The database is not configured") from exc


def _rows(rows: list[Any]) -> list[dict[str, Any]]:
    rendered: list[dict[str, Any]] = []
    for row in rows:
        item = {}
        for key, value in dict(row).items():
            if hasattr(value, "isoformat"):
                item[key] = value.isoformat()
            elif isinstance(value, UUID):
                item[key] = str(value)
            else:
                item[key] = value
        rendered.append(item)
    return rendered
