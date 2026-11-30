from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

import psycopg

from app.stage2.assumptions import DEFAULT_ASSUMPTIONS, validate_assumptions
from app.stage2.extract import VERSION_ID

ZONE = ZoneInfo("Asia/Kolkata")
ROLE_QUALIFICATION = {
    "pourakarmika": "manual_collection",
    "auto_tipper_driver": "auto_tipper_driving",
    "auto_tipper_helper": "manual_collection",
    "compactor_driver": "compactor_driving",
    "compactor_helper": "manual_collection",
    "supervisor": "ward_supervision",
}
ROLE_CODE = {
    "pourakarmika": "PK",
    "auto_tipper_driver": "ATD",
    "auto_tipper_helper": "ATH",
    "compactor_driver": "CD",
    "compactor_helper": "CH",
    "pushcart_handler": "PH",
    "supervisor": "SV",
}
VEHICLE_CODE = {"auto_tipper": "AT", "compactor": "CP", "pushcart": "PC"}
ROLE_LABEL = {
    "pourakarmika": "Simulated pourakarmika",
    "auto_tipper_driver": "Simulated auto-tipper driver",
    "auto_tipper_helper": "Simulated auto-tipper helper",
    "compactor_driver": "Simulated compactor driver",
    "compactor_helper": "Simulated compactor helper",
    "supervisor": "Simulated supervisor",
}


class GenerationError(Exception):
    def __init__(self, message: str, status_code: int = 422) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def fingerprint_for(assumptions: dict[str, Any], seed: int, scenario_date: date) -> str:
    payload = json.dumps(
        {"assumptions": assumptions, "seed": seed, "date": scenario_date.isoformat(), "version": VERSION_ID},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def create_scenario(
    connection: psycopg.Connection,
    *,
    user_id: str,
    ward_id: str,
    code: str,
    scenario_date: date,
    seed: int,
    assumptions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    chosen = assumptions or DEFAULT_ASSUMPTIONS
    errors = validate_assumptions(chosen)
    if errors:
        raise GenerationError("; ".join(errors))
    scenario_id = str(uuid.uuid4())
    connection.execute(
        """
        insert into public.scenarios (
          id, ward_id, code, scenario_date, time_zone, random_seed, dataset_version_id,
          assumptions, status, created_by, provenance
        ) values (%s, %s, %s, %s, 'Asia/Kolkata', %s, %s, %s::jsonb, 'draft', %s, 'synthetic_simulation')
        """,
        (scenario_id, ward_id, code, scenario_date, seed, VERSION_ID, json.dumps(chosen), user_id),
    )
    return {"id": scenario_id, "code": code, "status": "draft"}


def generate_scenario(
    connection: psycopg.Connection,
    scenario_id: str,
    *,
    fault_after: str | None = None,
) -> dict[str, Any]:
    scenario = connection.execute(
        "select * from public.scenarios where id = %s",
        (scenario_id,),
    ).fetchone()
    if scenario is None:
        raise GenerationError("That scenario is not available", 403)
    assumptions = scenario["assumptions"]
    errors = validate_assumptions(assumptions)
    if errors:
        raise GenerationError("; ".join(errors))
    fingerprint = fingerprint_for(assumptions, scenario["random_seed"], scenario["scenario_date"])
    existing = connection.execute(
        "select count(*) as count from public.collection_tasks where scenario_id = %s",
        (scenario_id,),
    ).fetchone()
    if scenario["generation_fingerprint"] == fingerprint and existing and existing["count"] > 0:
        return summary(connection, scenario_id) | {"idempotent": True}
    if scenario["generation_fingerprint"] and scenario["generation_fingerprint"] != fingerprint:
        raise GenerationError("Reset this scenario before generating it with different assumptions")

    window_start, window_end = _window(scenario["scenario_date"], assumptions)
    _insert_people(connection, scenario, assumptions, window_start, window_end)
    if fault_after == "workers":
        raise RuntimeError("forced generation failure")
    facilities = _insert_facilities(connection, scenario, window_start, window_end)
    vehicles = _insert_vehicles(connection, scenario, assumptions, window_start, window_end)
    _assign_crews(connection, scenario_id, vehicles)
    _insert_tasks(connection, scenario, assumptions, facilities, fingerprint, window_start, window_end)
    connection.execute(
        """
        update public.scenarios
        set generation_fingerprint = %s, status = 'generated'
        where id = %s
        """,
        (fingerprint, scenario_id),
    )
    return summary(connection, scenario_id) | {"idempotent": False}


def reset_scenario(connection: psycopg.Connection, scenario_id: str) -> None:
    scenario = connection.execute("select id from public.scenarios where id = %s", (scenario_id,)).fetchone()
    if scenario is None:
        raise GenerationError("That scenario is not available", 403)
    connection.execute("delete from public.secondary_loads where scenario_id = %s", (scenario_id,))
    connection.execute("delete from public.collection_tasks where scenario_id = %s", (scenario_id,))
    connection.execute("delete from public.facilities where scenario_id = %s", (scenario_id,))
    connection.execute("delete from public.vehicles where scenario_id = %s", (scenario_id,))
    connection.execute("delete from public.cleanup_teams where scenario_id = %s", (scenario_id,))
    connection.execute("delete from public.shifts where scenario_id = %s", (scenario_id,))
    connection.execute("delete from public.workers where scenario_id = %s", (scenario_id,))
    connection.execute(
        """
        update public.scenarios
        set generation_fingerprint = null, status = 'draft'
        where id = %s
        """,
        (scenario_id,),
    )


def summary(connection: psycopg.Connection, scenario_id: str) -> dict[str, Any]:
    scenario = connection.execute("select * from public.scenarios where id = %s", (scenario_id,)).fetchone()
    if scenario is None:
        raise GenerationError("That scenario is not available", 403)
    workers = connection.execute(
        """
        select worker.worker_role, worker.availability, attendance.status as attendance
        from public.workers as worker
        left join public.worker_attendance as attendance
          on attendance.worker_id = worker.id and attendance.work_date = %s
        where worker.scenario_id = %s
        """,
        (scenario["scenario_date"], scenario_id),
    ).fetchall()
    by_role: dict[str, int] = {}
    absent = 0
    for row in workers:
        if row["availability"] == "available" and row["attendance"] != "absent":
            by_role[row["worker_role"]] = by_role.get(row["worker_role"], 0) + 1
        if row["attendance"] == "absent":
            absent += 1
    fleet = connection.execute(
        """
        select category_code, availability from public.vehicles where scenario_id = %s
        """,
        (scenario_id,),
    ).fetchall()
    tasks = connection.execute(
        "select mandatory from public.collection_tasks where scenario_id = %s",
        (scenario_id,),
    ).fetchall()
    pending = connection.execute(
        "select count(*) as count from public.secondary_loads where scenario_id = %s and status = 'pending'",
        (scenario_id,),
    ).fetchone()
    return {
        "scenario_id": str(scenario["id"]),
        "code": scenario["code"],
        "scenario_date": scenario["scenario_date"].isoformat(),
        "time_zone": scenario["time_zone"],
        "label": "simulated",
        "simulated_workers": len(workers),
        "available_by_role": by_role,
        "absent_workers": absent,
        "available_auto_tippers": sum(1 for row in fleet if row["category_code"] == "auto_tipper" and row["availability"] == "available"),
        "available_compactors": sum(1 for row in fleet if row["category_code"] == "compactor" and row["availability"] == "available"),
        "vehicles_unavailable": sum(1 for row in fleet if row["availability"] != "available"),
        "routine_tasks": len(tasks),
        "mandatory_tasks": sum(1 for row in tasks if row["mandatory"]),
        "optional_tasks": sum(1 for row in tasks if not row["mandatory"]),
        "pending_secondary_loads": int(pending["count"] if pending else 0),
    }


def _window(scenario_date: date, assumptions: dict[str, Any]) -> tuple[datetime, datetime]:
    window = assumptions.get("service_window", {})
    start_text = window.get("start", "06:00") if isinstance(window, dict) else "06:00"
    end_text = window.get("end", "14:00") if isinstance(window, dict) else "14:00"
    start_h, start_m = (int(part) for part in str(start_text).split(":"))
    end_h, end_m = (int(part) for part in str(end_text).split(":"))
    return (
        datetime.combine(scenario_date, time(start_h, start_m), ZONE),
        datetime.combine(scenario_date, time(end_h, end_m), ZONE),
    )


def _insert_people(connection: psycopg.Connection, scenario: dict[str, Any], assumptions: dict[str, Any], start: datetime, end: datetime) -> None:
    workforce = assumptions["workforce"]
    shift_id = str(uuid.uuid4())
    rest = int(assumptions.get("rest_minutes", 30))
    connection.execute(
        """
        insert into public.shifts (id, scenario_id, name, starts_at, ends_at, rest_minutes)
        values (%s, %s, 'Day shift', %s, %s, %s)
        """,
        (shift_id, scenario["id"], start, end, rest),
    )
    pourakarmikas: list[str] = []
    for role, label in ROLE_LABEL.items():
        count = int(workforce.get(role, 0)) if role in workforce else 0
        for index in range(1, count + 1):
            worker_id = str(uuid.uuid4())
            code = f"SIM-{ROLE_CODE[role]}-{index:02d}"
            connection.execute(
                """
                insert into public.workers (
                  id, scenario_id, synthetic_code, display_name, worker_role, ward_id,
                  availability, equipment_note, routine_note, provenance
                ) values (%s, %s, %s, %s, %s, %s, 'available', %s, %s, 'synthetic_simulation')
                """,
                (
                    worker_id,
                    scenario["id"],
                    code,
                    f"{label} {index}",
                    role,
                    scenario["ward_id"],
                    "No personal equipment record from 2017 is attached.",
                    "Synthetic duty for this scenario only.",
                ),
            )
            connection.execute(
                "insert into public.worker_qualifications (worker_id, qualification) values (%s, %s)",
                (worker_id, ROLE_QUALIFICATION[role]),
            )
            connection.execute(
                "insert into public.worker_shifts (worker_id, shift_id) values (%s, %s)",
                (worker_id, shift_id),
            )
            connection.execute(
                """
                insert into public.worker_attendance (id, worker_id, work_date, status)
                values (%s, %s, %s, 'present')
                """,
                (str(uuid.uuid4()), worker_id, scenario["scenario_date"]),
            )
            if role == "pourakarmika":
                pourakarmikas.append(worker_id)
    team_size = int(assumptions.get("team_size", {}).get("cleanup", 2))
    if len(pourakarmikas) >= team_size:
        team_id = str(uuid.uuid4())
        connection.execute(
            """
            insert into public.cleanup_teams (id, scenario_id, name, required_size, size_basis, provenance)
            values (%s, %s, 'Simulated sweeping team', %s, %s, 'synthetic_simulation')
            """,
            (
                team_id,
                scenario["id"],
                team_size,
                assumptions.get("team_size", {}).get("basis", "Scenario assumption"),
            ),
        )
        for worker_id in pourakarmikas[:team_size]:
            connection.execute(
                "insert into public.cleanup_team_members (team_id, worker_id) values (%s, %s)",
                (team_id, worker_id),
            )


def _insert_facilities(connection: psycopg.Connection, scenario: dict[str, Any], start: datetime, end: datetime) -> dict[str, str]:
    specs = [
        ("SIM-TR-01", "Simulated transfer point", "transfer_point", ["wet", "dry"]),
        ("SIM-PR-01", "Simulated processing point", "processing", ["wet", "dry"]),
    ]
    ids: dict[str, str] = {}
    for code, name, category, streams in specs:
        facility_id = str(uuid.uuid4())
        ids[category] = facility_id
        connection.execute(
            """
            insert into public.facilities (
              id, scenario_id, synthetic_code, name, category, provenance, availability,
              capacity, capacity_unit, operating_note, geometry_type, geom
            ) values (%s, %s, %s, %s, %s, 'synthetic_simulation', 'available', null, null, %s, 'none', null)
            """,
            (
                facility_id,
                scenario["id"],
                code,
                name,
                category,
                f"Open {start.time()} to {end.time()} Asia/Kolkata. Not a named Bengaluru plant. No coordinates.",
            ),
        )
        for stream in streams:
            connection.execute(
                "insert into public.facility_acceptance (facility_id, waste_stream) values (%s, %s)",
                (facility_id, stream),
            )
    return ids


def _insert_vehicles(connection: psycopg.Connection, scenario: dict[str, Any], assumptions: dict[str, Any], start: datetime, end: datetime) -> dict[str, list[str]]:
    created: dict[str, list[str]] = {"auto_tipper": [], "compactor": []}
    driver_role = {"auto_tipper": "auto_tipper_driver", "compactor": "compactor_driver"}
    for category, spec in assumptions["vehicles"].items():
        if category not in created:
            continue
        for index in range(1, int(spec["count"]) + 1):
            vehicle_id = str(uuid.uuid4())
            created[category].append(vehicle_id)
            connection.execute(
                """
                insert into public.vehicles (
                  id, scenario_id, synthetic_code, category_code, ward_id, availability,
                  capacity, capacity_unit, capacity_provenance, current_load, waste_streams,
                  required_driver_role, required_helper_count, window_start, window_end,
                  maintenance_status, provenance
                ) values (
                  %s, %s, %s, %s, %s, 'available', %s, 'kg', %s, 0, %s, %s, 1, %s, %s, 'none', 'synthetic_simulation'
                )
                """,
                (
                    vehicle_id,
                    scenario["id"],
                    f"SIM-{VEHICLE_CODE[category]}-{index:02d}",
                    category,
                    scenario["ward_id"],
                    spec["capacity_kg"],
                    spec.get("note", "Simulation assumption"),
                    spec.get("streams", ["wet", "dry"]),
                    driver_role[category],
                    start,
                    end,
                ),
            )
    return created


def _assign_crews(connection: psycopg.Connection, scenario_id: str, vehicles: dict[str, list[str]]) -> None:
    for category, role, helper_role in (
        ("auto_tipper", "auto_tipper_driver", "auto_tipper_helper"),
        ("compactor", "compactor_driver", "compactor_helper"),
    ):
        drivers = _workers(connection, scenario_id, role)
        helpers = _workers(connection, scenario_id, helper_role)
        for index, vehicle_id in enumerate(vehicles[category]):
            if index < len(drivers):
                connection.execute(
                    "insert into public.vehicle_crews (id, vehicle_id, worker_id, crew_role) values (%s, %s, %s, 'driver')",
                    (str(uuid.uuid4()), vehicle_id, drivers[index]),
                )
            if index < len(helpers):
                connection.execute(
                    "insert into public.vehicle_crews (id, vehicle_id, worker_id, crew_role) values (%s, %s, %s, 'helper')",
                    (str(uuid.uuid4()), vehicle_id, helpers[index]),
                )


def _workers(connection: psycopg.Connection, scenario_id: str, role: str) -> list[str]:
    rows = connection.execute(
        """
        select id from public.workers
        where scenario_id = %s and worker_role = %s
        order by synthetic_code
        """,
        (scenario_id, role),
    ).fetchall()
    return [str(row["id"]) for row in rows]


def _insert_tasks(
    connection: psycopg.Connection,
    scenario: dict[str, Any],
    assumptions: dict[str, Any],
    facilities: dict[str, str],
    fingerprint: str,
    start: datetime,
    end: datetime,
) -> None:
    durations = assumptions["service_duration_minutes"]
    blocks = connection.execute(
        """
        select id, block_code from public.collection_blocks
        where dataset_version_id = %s and ward_id = %s
        order by block_code
        """,
        (VERSION_ID, scenario["ward_id"]),
    ).fetchall()
    for block in blocks:
        for stream in ("wet", "dry"):
            task_id = _task(
                connection, scenario, fingerprint, start, end,
                key=f"block-{block['block_code']}-{stream}",
                category="household_collection",
                block_id=str(block["id"]),
                mandatory=True,
                duration=int(durations["household_collection"]),
                stream=stream,
                priority=1,
            )
            _require(connection, task_id, "role", "auto_tipper_driver", 1)
            _require(connection, task_id, "role", "auto_tipper_helper", 1)
            _require(connection, task_id, "vehicle", "auto_tipper", 1)
        sweep_id = _task(
            connection, scenario, fingerprint, start, end,
            key=f"block-{block['block_code']}-sweep",
            category="street_sweeping",
            block_id=str(block["id"]),
            mandatory=True,
            duration=int(durations["street_sweeping"]),
            stream=None,
            priority=1,
        )
        _require(connection, sweep_id, "role", "pourakarmika", int(assumptions.get("team_size", {}).get("cleanup", 2)))
        _require(connection, sweep_id, "equipment", "broom", 1)
    _task(
        connection, scenario, fingerprint, start, end,
        key="ward-street-cleaning",
        category="street_cleaning",
        block_id=None,
        mandatory=False,
        duration=int(durations["street_cleaning"]),
        stream=None,
        priority=3,
    )
    _task(
        connection, scenario, fingerprint, start, end,
        key="ward-roadside-cleanup",
        category="roadside_cleanup",
        block_id=None,
        mandatory=False,
        duration=int(durations["roadside_cleanup"]),
        stream=None,
        priority=3,
    )
    for stream in ("wet", "dry"):
        unload_id = _task(
            connection, scenario, fingerprint, start, end,
            key=f"primary-unload-{stream}",
            category="primary_unloading",
            block_id=None,
            mandatory=True,
            duration=int(durations["primary_unloading"]),
            stream=stream,
            priority=2,
        )
        _require(connection, unload_id, "vehicle", "auto_tipper", 1)
        secondary_id = _task(
            connection, scenario, fingerprint, start, end,
            key=f"secondary-{stream}",
            category="secondary_transport",
            block_id=None,
            mandatory=True,
            duration=int(durations["secondary_transport"]),
            stream=stream,
            priority=2,
        )
        _require(connection, secondary_id, "vehicle", "compactor", 1)
        _require(connection, secondary_id, "role", "compactor_driver", 1)
        connection.execute(
            """
            insert into public.secondary_loads (
              id, scenario_id, origin_task_id, facility_id, waste_stream, status, estimated_quantity, secondary_task_id
            ) values (%s, %s, %s, %s, %s, 'pending', null, %s)
            """,
            (str(uuid.uuid4()), scenario["id"], unload_id, facilities["transfer_point"], stream, secondary_id),
        )


def _task(
    connection: psycopg.Connection,
    scenario: dict[str, Any],
    fingerprint: str,
    start: datetime,
    end: datetime,
    *,
    key: str,
    category: str,
    block_id: str | None,
    mandatory: bool,
    duration: int,
    stream: str | None,
    priority: int,
) -> str:
    task_id = str(uuid.uuid4())
    connection.execute(
        """
        insert into public.collection_tasks (
          id, scenario_id, task_key, ward_id, category, block_id, mandatory, earliest_at, latest_at,
          duration_minutes, estimated_quantity, quantity_unit, waste_stream, priority, provenance,
          status, generation_fingerprint
        ) values (
          %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, null, null, %s, %s, 'synthetic_simulation', 'planned', %s
        )
        """,
        (
            task_id, scenario["id"], key, scenario["ward_id"], category, block_id, mandatory,
            start, end, duration, stream, priority, fingerprint,
        ),
    )
    return task_id


def _require(connection: psycopg.Connection, task_id: str, kind: str, value: str, quantity: int) -> None:
    connection.execute(
        """
        insert into public.task_requirements (id, task_id, requirement_type, requirement_value, quantity)
        values (%s, %s, %s, %s, %s)
        """,
        (str(uuid.uuid4()), task_id, kind, value, quantity),
    )
