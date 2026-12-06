"""Build a solver problem from one Stage 2 scenario. Benchmarks stay separate."""

from __future__ import annotations

from datetime import date
from typing import Any

import psycopg

from app.stage2.assumptions import DEFAULT_ASSUMPTIONS, validate_assumptions
from app.stage2.generate import (
    _assign_crews,
    _insert_facilities,
    _insert_people,
    _insert_vehicles,
    _window,
    create_scenario,
)
from app.stage3.graph import research_grid, travel_between, travel_matrix
from app.stage3.model import Problem, Task, Vehicle, Worker
from app.stage3.osm_import import load_ejipura_graph, placement_nodes
from app.stage3.persist import EJIPURA

DEMO_CODE = "ops-sync-demo-2"
ROAD_CODE = "ops-road-demo"
RECOVERY_CODE = "ops-recovery-demo"
PREPARE_VERSION = "stage31-prepare-1"
ROAD_PREPARE_VERSION = "stage32-road-1"
ROUTED = {
    "household_collection": "collection",
    "street_sweeping": "sweep",
    "street_cleaning": "cleanup",
    "roadside_cleanup": "cleanup",
}
HELD = {"primary_unloading", "secondary_transport"}


def readiness(connection: psycopg.Connection, scenario_id: str) -> dict[str, Any]:
    scenario = _scenario(connection, scenario_id)
    if scenario is None:
        return {"ready": False, "errors": [{"code": "missing_scenario", "detail": scenario_id}]}
    errors, _problem, _graph, summary = _assemble(connection, scenario)
    return {"ready": not errors, "errors": errors, "summary": summary}


def prepare_scenario(connection: psycopg.Connection, scenario_id: str) -> dict[str, Any]:
    """Fill missing solver demand and grid locations. Original tasks stay in place."""

    scenario = _scenario(connection, scenario_id)
    if scenario is None:
        return {"ready": False, "errors": [{"code": "missing_scenario", "detail": scenario_id}]}
    if _uses_road(scenario):
        return _prepare_road(connection, scenario)
    graph = research_grid()
    checksum = graph.checksum()
    _location(
        connection,
        scenario_id,
        "g00",
        graph.nodes["g00"],
        "depot",
        checksum,
        "Synthetic depot node on the research grid.",
    )
    _location(
        connection,
        scenario_id,
        "g30",
        graph.nodes["g30"],
        "transfer",
        checksum,
        "Synthetic transfer node. Not a named Bengaluru plant.",
    )
    _location(
        connection,
        scenario_id,
        "g33",
        graph.nodes["g33"],
        "facility",
        checksum,
        "Synthetic processing node. Not a named Bengaluru plant.",
    )
    reserved = {"g00", "g30", "g33"}
    spare = [node for node in graph.nodes if node not in reserved]
    tasks = _tasks(connection, scenario_id)
    placed = 0
    demanded = 0
    for task in tasks:
        if task["category"] not in ROUTED:
            continue
        existing = connection.execute(
            "select node_id from public.operational_locations where scenario_id = %s and task_key = %s",
            (scenario_id, task["task_key"]),
        ).fetchone()
        if existing is None and spare:
            node = spare.pop(0)
            _location(
                connection,
                scenario_id,
                node,
                graph.nodes[node],
                "task",
                checksum,
                "Synthetic task node assigned during preparation. The original task row is unchanged.",
                task["task_key"],
            )
            placed += 1
        if task["waste_stream"] is None:
            continue
        if task["category"] not in {"household_collection", "street_cleaning", "roadside_cleanup"}:
            continue
        added = connection.execute(
            """
            insert into public.optimization_demands (
              scenario_id, task_key, quantity_kg, waste_stream, basis, assumption_version, provenance
            ) values (%s, %s, 100, %s, %s, %s, 'synthetic_simulation')
            on conflict (scenario_id, task_key) do nothing
            returning id
            """,
            (
                scenario_id,
                task["task_key"],
                task["waste_stream"],
                "100 kg is a simulation assumption. It is not calculated from household counts.",
                PREPARE_VERSION,
            ),
        ).fetchone()
        if added:
            demanded += 1
    errors, _problem, _graph, summary = _assemble(connection, scenario)
    return {
        "ready": not errors,
        "errors": errors,
        "summary": summary,
        "locations_added": placed,
        "demands_added": demanded,
        "assumption_version": PREPARE_VERSION,
    }


def build_problem(connection: psycopg.Connection, scenario_id: str) -> tuple[list[dict[str, str]], Problem | None, Any]:
    scenario = _scenario(connection, scenario_id)
    if scenario is None:
        return [{"code": "missing_scenario", "detail": scenario_id}], None, None
    errors, problem, graph, _summary = _assemble(connection, scenario)
    return errors, problem, graph


def ensure_road_demo(connection: psycopg.Connection, user_id: str) -> dict[str, str]:
    """Simulated workforce on the imported OpenStreetMap graph. Synthetic benchmarks stay untouched."""

    try:
        load_ejipura_graph()
    except FileNotFoundError as exc:
        raise ValueError("The local OpenStreetMap extract is not available") from exc
    found = connection.execute(
        "select id from public.scenarios where ward_id = %s and code = %s",
        (EJIPURA, ROAD_CODE),
    ).fetchone()
    if found:
        return {"scenario_id": str(found["id"]), "code": ROAD_CODE, "network": "openstreetmap"}
    assumptions = {
        **DEFAULT_ASSUMPTIONS,
        "version": "stage32-road-demo",
        "road_network": "openstreetmap",
        "workforce": {
            "pourakarmika": 3,
            "auto_tipper_driver": 1,
            "auto_tipper_helper": 1,
            "compactor_driver": 1,
            "compactor_helper": 1,
            "supervisor": 1,
            "note": "Simulated roster placed on the imported road network. Not a municipal roster.",
        },
        "vehicles": {
            "auto_tipper": {
                "count": 1,
                "capacity_kg": 1000,
                "streams": ["wet"],
                "note": "One simulated wet-waste auto-tipper.",
            },
            "compactor": {
                "count": 1,
                "capacity_kg": 10000,
                "streams": ["wet"],
                "note": "One simulated wet-waste compactor.",
            },
        },
        "blocks": "Three simulated tasks on accessible OpenStreetMap nodes. Not municipal pickup points.",
    }
    errors = validate_assumptions(assumptions)
    if errors:
        raise ValueError("; ".join(errors))
    created = create_scenario(
        connection,
        user_id=user_id,
        ward_id=EJIPURA,
        code=ROAD_CODE,
        scenario_date=date.today(),
        seed=148,
        assumptions=assumptions,
    )
    row = connection.execute("select * from public.scenarios where id = %s", (created["id"],)).fetchone()
    start, end = _window(row["scenario_date"], assumptions)
    scenario = {"id": str(row["id"]), "ward_id": str(row["ward_id"]), "scenario_date": row["scenario_date"]}
    _insert_people(connection, scenario, assumptions, start, end)
    _insert_facilities(connection, scenario, start, end)
    vehicles = _insert_vehicles(connection, scenario, assumptions, start, end)
    _assign_crews(connection, scenario["id"], vehicles)
    _demo_tasks(connection, scenario, start, end, ROAD_CODE)
    connection.execute("update public.scenarios set status = 'generated' where id = %s", (scenario["id"],))
    stored = connection.execute("select * from public.scenarios where id = %s", (scenario["id"],)).fetchone()
    _prepare_road(connection, stored)
    return {"scenario_id": scenario["id"], "code": ROAD_CODE, "network": "openstreetmap"}


def ensure_sync_demo(connection: psycopg.Connection, user_id: str, code: str = DEMO_CODE) -> dict[str, str]:
    found = connection.execute(
        "select id from public.scenarios where ward_id = %s and code = %s",
        (EJIPURA, code),
    ).fetchone()
    if found:
        return {"scenario_id": str(found["id"]), "code": code}
    assumptions = {
        **DEFAULT_ASSUMPTIONS,
        "version": "stage31-sync-demo",
        "workforce": {
            "pourakarmika": 3,
            "auto_tipper_driver": 1,
            "auto_tipper_helper": 1,
            "compactor_driver": 1,
            "compactor_helper": 1,
            "supervisor": 1,
            "note": "Small simulated roster for synchronized cleanup. Not a municipal roster.",
        },
        "vehicles": {
            "auto_tipper": {
                "count": 1,
                "capacity_kg": 1000,
                "streams": ["wet"],
                "note": "One simulated wet-waste auto-tipper.",
            },
            "compactor": {
                "count": 1,
                "capacity_kg": 10000,
                "streams": ["wet"],
                "note": "One simulated wet-waste compactor.",
            },
        },
        "blocks": "This demonstration keeps three tasks. It does not replace the 20-block scenario.",
    }
    errors = validate_assumptions(assumptions)
    if errors:
        raise ValueError("; ".join(errors))
    scenario_date = date.today()
    created = create_scenario(
        connection,
        user_id=user_id,
        ward_id=EJIPURA,
        code=code,
        scenario_date=scenario_date,
        seed=148,
        assumptions=assumptions,
    )
    row = connection.execute("select * from public.scenarios where id = %s", (created["id"],)).fetchone()
    start, end = _window(row["scenario_date"], assumptions)
    scenario = {"id": str(row["id"]), "ward_id": str(row["ward_id"]), "scenario_date": row["scenario_date"]}
    _insert_people(connection, scenario, assumptions, start, end)
    _insert_facilities(connection, scenario, start, end)
    vehicles = _insert_vehicles(connection, scenario, assumptions, start, end)
    _assign_crews(connection, scenario["id"], vehicles)
    _demo_tasks(connection, scenario, start, end, code)
    connection.execute("update public.scenarios set status = 'generated' where id = %s", (scenario["id"],))
    return {"scenario_id": scenario["id"], "code": code}


def ensure_recovery_demo(connection: psycopg.Connection, user_id: str, code: str = RECOVERY_CODE) -> dict[str, str]:
    found = connection.execute(
        "select id from public.scenarios where ward_id = %s and code = %s",
        (EJIPURA, code),
    ).fetchone()
    if found:
        return {"scenario_id": str(found["id"]), "code": code}
    assumptions = {
        **DEFAULT_ASSUMPTIONS,
        "version": "stage6-recovery-demo",
        "workforce": {
            "pourakarmika": 4,
            "auto_tipper_driver": 2,
            "auto_tipper_helper": 2,
            "compactor_driver": 1,
            "compactor_helper": 1,
            "supervisor": 1,
            "note": "Simulated roster for disruption recovery. Not a municipal roster.",
        },
        "vehicles": {
            "auto_tipper": {
                "count": 2,
                "capacity_kg": 1000,
                "streams": ["wet"],
                "note": "Two simulated wet-waste auto-tippers.",
            },
            "compactor": {
                "count": 1,
                "capacity_kg": 10000,
                "streams": ["wet"],
                "note": "One simulated wet-waste compactor.",
            },
        },
        "blocks": "Recovery demonstration tasks. Synthetic simulation only.",
    }
    errors = validate_assumptions(assumptions)
    if errors:
        raise ValueError("; ".join(errors))
    created = create_scenario(
        connection,
        user_id=user_id,
        ward_id=EJIPURA,
        code=code,
        scenario_date=date.today(),
        seed=148,
        assumptions=assumptions,
    )
    row = connection.execute("select * from public.scenarios where id = %s", (created["id"],)).fetchone()
    start, end = _window(row["scenario_date"], assumptions)
    scenario = {"id": str(row["id"]), "ward_id": str(row["ward_id"]), "scenario_date": row["scenario_date"]}
    _insert_people(connection, scenario, assumptions, start, end)
    _insert_facilities(connection, scenario, start, end)
    vehicles = _insert_vehicles(connection, scenario, assumptions, start, end)
    _assign_crews(connection, scenario["id"], vehicles)
    _demo_tasks(connection, scenario, start, end, code)
    connection.execute("update public.scenarios set status = 'generated' where id = %s", (scenario["id"],))
    stored = connection.execute("select * from public.scenarios where id = %s", (scenario["id"],)).fetchone()
    prepare_scenario(connection, str(stored["id"]))
    return {"scenario_id": str(stored["id"]), "code": code}


def _demo_tasks(connection: psycopg.Connection, scenario: dict[str, Any], start, end, fingerprint: str) -> None:
    rows = [
        ("collect-wet", "household_collection", True, "wet", 15, [("vehicle", "auto_tipper", 1)]),
        ("sweep-1", "street_sweeping", False, None, 20, [("role", "pourakarmika", 1)]),
        (
            "cleanup-sync",
            "roadside_cleanup",
            True,
            "wet",
            20,
            [("role", "pourakarmika", 2), ("vehicle", "auto_tipper", 1)],
        ),
    ]
    for key, category, mandatory, stream, duration, requirements in rows:
        task_id = connection.execute(
            """
            insert into public.collection_tasks (
              id, scenario_id, task_key, ward_id, category, mandatory, earliest_at, latest_at,
              duration_minutes, estimated_quantity, waste_stream, provenance, generation_fingerprint
            ) values (gen_random_uuid(), %s, %s, %s, %s, %s, %s, %s, %s, null, %s, 'synthetic_simulation', %s)
            returning id
            """,
            (scenario["id"], key, scenario["ward_id"], category, mandatory, start, end, duration, stream, fingerprint),
        ).fetchone()
        for kind, value, quantity in requirements:
            connection.execute(
                """
                insert into public.task_requirements (id, task_id, requirement_type, requirement_value, quantity)
                values (gen_random_uuid(), %s, %s, %s, %s)
                """,
                (task_id["id"], kind, value, quantity),
            )


def _prepare_road(connection: psycopg.Connection, scenario) -> dict[str, Any]:
    try:
        graph = load_ejipura_graph()
    except FileNotFoundError:
        return {"ready": False, "errors": [{"code": "missing_road_extract", "detail": "data/cache/stage3/ejipura.osm"}], "summary": {}}
    candidates = placement_nodes(graph)
    if len(candidates) < 6:
        return {
            "ready": False,
            "errors": [{"code": "disconnected_research_extent", "detail": str(len(candidates))}],
            "summary": {"network_kind": graph.kind},
        }
    checksum = graph.checksum()
    roles = {
        "depot": candidates[0],
        "transfer": candidates[len(candidates) // 2],
        "facility": candidates[-1],
    }
    notes = {
        "depot": "Simulated depot snapped to an accessible OpenStreetMap node. Not a municipal depot.",
        "transfer": "Simulated transfer point snapped to an accessible OpenStreetMap node. Not a named plant.",
        "facility": "Simulated processing point snapped to an accessible OpenStreetMap node. Not a named plant.",
    }
    for role, node in roles.items():
        _location(connection, str(scenario["id"]), node, graph.nodes[node], role, checksum, notes[role])
    used = set(roles.values())
    spare = [node for node in candidates if node not in used]
    tasks = _tasks(connection, str(scenario["id"]))
    placed = 0
    demanded = 0
    cursor = 0
    for task in tasks:
        if task["category"] not in ROUTED:
            continue
        existing = connection.execute(
            "select node_id from public.operational_locations where scenario_id = %s and task_key = %s",
            (scenario["id"], task["task_key"]),
        ).fetchone()
        if existing is None and spare:
            node = spare[min(cursor, len(spare) - 1)]
            cursor += max(1, len(spare) // 4)
            _location(
                connection,
                str(scenario["id"]),
                node,
                graph.nodes[node],
                "task",
                checksum,
                "Simulated task snapped to an accessible road node. Not a municipal pickup point.",
                task["task_key"],
            )
            placed += 1
        if task["waste_stream"] is None or task["category"] not in {"household_collection", "street_cleaning", "roadside_cleanup"}:
            continue
        added = connection.execute(
            """
            insert into public.optimization_demands (
              scenario_id, task_key, quantity_kg, waste_stream, basis, assumption_version, provenance
            ) values (%s, %s, 100, %s, %s, %s, 'synthetic_simulation')
            on conflict (scenario_id, task_key) do nothing
            returning id
            """,
            (
                scenario["id"],
                task["task_key"],
                task["waste_stream"],
                "100 kg is a simulation assumption on the imported road network. It is not a weighed municipal demand.",
                ROAD_PREPARE_VERSION,
            ),
        ).fetchone()
        if added:
            demanded += 1
    errors, _problem, _graph, summary = _assemble(connection, scenario)
    return {
        "ready": not errors,
        "errors": errors,
        "summary": summary,
        "locations_added": placed,
        "demands_added": demanded,
        "assumption_version": ROAD_PREPARE_VERSION,
        "network_kind": graph.kind,
        "node_count": len(graph.nodes),
        "edge_count": len(graph.edges),
    }


def _matrix_for(graph, anchors: dict[str, str], tasks: list[Task]):
    if graph.kind != "openstreetmap":
        return travel_matrix(graph)
    terminals = [anchors[role] for role in ("depot", "transfer", "facility") if role in anchors]
    terminals.extend(task.node_id for task in tasks)
    return travel_between(graph, list(dict.fromkeys(terminals)))


def _uses_road(scenario) -> bool:
    assumptions = scenario["assumptions"] if scenario is not None else {}
    return isinstance(assumptions, dict) and assumptions.get("road_network") == "openstreetmap"


def _assemble(connection, scenario) -> tuple[list[dict[str, str]], Problem | None, Any, dict[str, Any]]:
    if _uses_road(scenario):
        try:
            graph = load_ejipura_graph()
        except FileNotFoundError:
            return [{"code": "missing_road_extract", "detail": "data/cache/stage3/ejipura.osm"}], None, None, {"network_kind": "missing"}
    else:
        graph = research_grid()
    tasks = _tasks(connection, str(scenario["id"]))
    demands = {
        row["task_key"]: row
        for row in connection.execute(
            "select task_key, quantity_kg, waste_stream from public.optimization_demands where scenario_id = %s",
            (scenario["id"],),
        ).fetchall()
    }
    locations = {
        row["task_key"]: row["node_id"]
        for row in connection.execute(
            "select task_key, node_id from public.operational_locations where scenario_id = %s and task_key is not null",
            (scenario["id"],),
        ).fetchall()
    }
    anchors = {
        row["location_role"]: row["node_id"]
        for row in connection.execute(
            """
            select location_role, node_id from public.operational_locations
            where scenario_id = %s and location_role in ('depot', 'transfer', 'facility')
            """,
            (scenario["id"],),
        ).fetchall()
    }
    errors: list[dict[str, str]] = []
    for role in ("depot", "transfer", "facility"):
        if role not in anchors:
            errors.append({"code": "missing_location", "detail": role})
    routed: list[Task] = []
    held = [task["task_key"] for task in tasks if task["category"] in HELD]
    for task in tasks:
        kind = ROUTED.get(task["category"])
        if kind is None:
            continue
        requirements = connection.execute(
            "select requirement_type, requirement_value, quantity from public.task_requirements where task_id = %s",
            (task["id"],),
        ).fetchall()
        team = next((row["quantity"] for row in requirements if row["requirement_type"] == "role" and row["requirement_value"] == "pourakarmika"), None)
        vehicle = next((row["requirement_value"] for row in requirements if row["requirement_type"] == "vehicle"), None)
        before = len(errors)
        if kind == "cleanup" and team is None:
            errors.append({"code": "missing_team_size", "detail": task["task_key"]})
        if kind == "collection" and vehicle is None:
            errors.append({"code": "missing_vehicle_requirement", "detail": task["task_key"]})
        if kind in {"collection", "cleanup"} and vehicle and task["waste_stream"] is None:
            errors.append({"code": "missing_stream", "detail": task["task_key"]})
        demand = demands.get(task["task_key"])
        needs_demand = kind == "collection" or (kind == "cleanup" and vehicle)
        if needs_demand and demand is None:
            errors.append({"code": "missing_demand", "detail": task["task_key"]})
        elif demand is not None and demand["quantity_kg"] is None:
            errors.append({"code": "null_quantity", "detail": task["task_key"]})
        node = locations.get(task["task_key"])
        if node is None:
            errors.append({"code": "missing_location", "detail": task["task_key"]})
        if len(errors) > before or node is None or (needs_demand and (demand is None or demand["quantity_kg"] is None)):
            continue
        origin = _origin(connection, str(scenario["id"]))
        routed.append(
            Task(
                task["task_key"],
                kind,
                bool(task["mandatory"]),
                node,
                int(task["duration_minutes"]),
                int(demand["quantity_kg"]) if demand else None,
                task["waste_stream"],
                int(team or 1),
                vehicle,
                _minutes(task["earliest_at"], origin),
                _minutes(task["latest_at"], origin),
            )
        )
    workers, worker_errors = _workers(connection, scenario)
    vehicles, vehicle_errors = _vehicles(connection, scenario, anchors)
    errors.extend(worker_errors)
    errors.extend(vehicle_errors)
    facilities = connection.execute(
        "select category, availability from public.facilities where scenario_id = %s",
        (scenario["id"],),
    ).fetchall()
    for facility in facilities:
        if facility["availability"] != "available":
            errors.append({"code": "facility_unavailable", "detail": facility["category"]})
    summary = {
        "stored_tasks": len(tasks),
        "routed_tasks": len(routed),
        "held_back": held,
        "workers": [{"id": worker.id, "role": worker.role, "available": worker.available} for worker in workers],
        "vehicles": [{"id": vehicle.id, "category": vehicle.category, "available": vehicle.available, "capacity_kg": vehicle.capacity_kg} for vehicle in vehicles],
        "network_kind": graph.kind,
    }
    if errors or "depot" not in anchors:
        return errors, None, graph, summary
    processing = connection.execute(
        """
        select facility.id from public.facilities as facility
        where facility.scenario_id = %s and facility.category = 'processing'
        """,
        (scenario["id"],),
    ).fetchone()
    streams = ("wet", "dry")
    if processing:
        accepted = connection.execute(
            "select waste_stream from public.facility_acceptance where facility_id = %s order by waste_stream",
            (processing["id"],),
        ).fetchall()
        if accepted:
            streams = tuple(row["waste_stream"] for row in accepted)
    horizon = max((worker.shift_end for worker in workers), default=240)
    problem = Problem(
        depot_node=anchors["depot"],
        transfer_node=anchors["transfer"],
        facility_node=anchors["facility"],
        matrix=_matrix_for(graph, anchors, routed),
        workers=workers,
        vehicles=vehicles,
        tasks=routed,
        graph_kind=graph.kind,
        facility_open=(0, horizon),
        facility_streams=streams,
        secondary_mandatory=any(task.kind in {"collection", "cleanup"} and task.demand_kg for task in routed),
    )
    return errors, problem, graph, summary


def _workers(connection, scenario) -> tuple[list[Worker], list[dict[str, str]]]:
    rows = connection.execute(
        """
        select worker.synthetic_code, worker.worker_role, worker.availability, attendance.status as attendance,
               shift.starts_at, shift.ends_at, shift.rest_minutes,
               coalesce(array_agg(qualification.qualification) filter (where qualification.qualification is not null), '{}') as qualifications
        from public.workers as worker
        left join public.worker_attendance as attendance on attendance.worker_id = worker.id
        left join public.worker_shifts as link on link.worker_id = worker.id
        left join public.shifts as shift on shift.id = link.shift_id
        left join public.worker_qualifications as qualification on qualification.worker_id = worker.id
        where worker.scenario_id = %s
        group by worker.id, attendance.status, shift.starts_at, shift.ends_at, shift.rest_minutes
        order by worker.synthetic_code
        """,
        (scenario["id"],),
    ).fetchall()
    origin = _origin(connection, str(scenario["id"]))
    built: list[Worker] = []
    errors: list[dict[str, str]] = []
    for row in rows:
        if row["starts_at"] is None or row["ends_at"] is None or row["rest_minutes"] is None:
            errors.append({"code": "missing_shift", "detail": row["synthetic_code"]})
            continue
        present = row["attendance"] == "present" and row["availability"] == "available"
        built.append(
            Worker(
                row["synthetic_code"],
                row["worker_role"],
                present,
                _minutes(row["starts_at"], origin),
                _minutes(row["ends_at"], origin),
                int(row["rest_minutes"]),
                _minutes(row["starts_at"], origin),
                tuple(row["qualifications"]),
            )
        )
    return built, errors


def _vehicles(connection, scenario, anchors) -> tuple[list[Vehicle], list[dict[str, str]]]:
    rows = connection.execute(
        """
        select synthetic_code, category_code, availability, capacity, current_load, waste_streams,
               required_driver_role, required_helper_count
        from public.vehicles
        where scenario_id = %s
        order by synthetic_code
        """,
        (scenario["id"],),
    ).fetchall()
    built: list[Vehicle] = []
    errors: list[dict[str, str]] = []
    for row in rows:
        if row["capacity"] is None:
            errors.append({"code": "null_capacity", "detail": row["synthetic_code"]})
            continue
        if row["current_load"] is None:
            errors.append({"code": "null_load", "detail": row["synthetic_code"]})
            continue
        if not row["waste_streams"]:
            errors.append({"code": "missing_streams", "detail": row["synthetic_code"]})
            continue
        start = anchors.get("transfer" if row["category_code"] == "compactor" else "depot", "depot")
        end = anchors.get("facility" if row["category_code"] == "compactor" else "transfer", "transfer")
        built.append(
            Vehicle(
                row["synthetic_code"],
                row["category_code"],
                int(row["capacity"]),
                int(row["current_load"]),
                tuple(row["waste_streams"]),
                row["availability"] == "available",
                start,
                end,
                int(row["required_helper_count"]),
                row["required_driver_role"],
            )
        )
    return built, errors


def _scenario(connection, scenario_id: str):
    return connection.execute("select * from public.scenarios where id = %s", (scenario_id,)).fetchone()


def _tasks(connection, scenario_id: str):
    return connection.execute(
        """
        select id, task_key, category, mandatory, earliest_at, latest_at, duration_minutes,
               estimated_quantity, waste_stream
        from public.collection_tasks
        where scenario_id = %s
        order by task_key
        """,
        (scenario_id,),
    ).fetchall()


def _origin(connection, scenario_id: str):
    row = connection.execute(
        "select min(starts_at) as origin from public.shifts where scenario_id = %s",
        (scenario_id,),
    ).fetchone()
    return None if row is None else row["origin"]


def _minutes(moment, origin) -> int:
    if moment is None or origin is None:
        return 0
    return max(0, int((moment - origin).total_seconds() // 60))


def _location(connection, scenario_id, node, point, role, checksum, note, task_key=None) -> None:
    connection.execute(
        """
        insert into public.operational_locations (
          scenario_id, node_id, latitude, longitude, location_role, network_checksum, note, provenance, task_key
        ) values (%s, %s, %s, %s, %s, %s, %s, 'synthetic_simulation', %s)
        on conflict (scenario_id, node_id) do nothing
        """,
        (scenario_id, node, point[0], point[1], role, checksum, note, task_key),
    )
