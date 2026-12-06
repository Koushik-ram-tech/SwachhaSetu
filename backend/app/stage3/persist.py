from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import uuid4

import psycopg

from app.stage3.baselines import baseline_a, baseline_b
from app.stage3.examples import example_1, example_2
from app.stage3.graph import EXTENT, hand_checked_graph, research_grid
from app.stage3.model import Problem, SolveResult
from app.stage3.scenarios import pilot_problem, shortage_problem
from app.stage3.solve import solve

EJIPURA = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"
OSM_NOTE = (
    "OpenStreetMap road retrieval did not return a graph on 2026-12-01. "
    "overpass-api.de timed out after 25 seconds with 0 bytes. "
    "overpass.kumi.systems returned HTTP 504. "
    "This record is a synthetic graph inside the Nominatim locality box. "
    "It is not an official ward boundary and not the Bengaluru road network."
)


def run_case(connection: psycopg.Connection, user_id: str, case: str) -> dict[str, Any]:
    if case == "pilot":
        graph = research_grid()
        graph_problem = pilot_problem()
        code = "pilot-research-1"
    elif case == "shortage":
        graph = research_grid()
        graph_problem = shortage_problem()
        code = "shortage-research-1"
    elif case == "infeasible":
        graph = hand_checked_graph()
        graph_problem = example_2()
        code = "hand-checked-infeasible"
    else:
        graph = hand_checked_graph()
        graph_problem = example_1()
        code = "hand-checked-1"
    scenario_id = _scenario(connection, user_id, code, graph_problem)
    network_id = _network(connection, graph, case)
    digest = live_hash(connection, scenario_id)
    connection.execute(
        """
        insert into public.scenario_input_snapshots (scenario_id, input_hash)
        values (%s, %s)
        on conflict (scenario_id) do update set input_hash = excluded.input_hash, updated_at = now()
        """,
        (scenario_id, digest),
    )
    stored: list[dict[str, Any]] = []
    runners = {
        "baseline_a": lambda problem: baseline_a(problem),
        "baseline_b": lambda problem: baseline_b(problem),
        "proposed": lambda problem: solve(problem, time_limit_s=5),
    }
    for method, runner in runners.items():
        result = runner(graph_problem)
        stored.append(_store(connection, user_id, scenario_id, network_id, digest, result, graph))
    return {"scenario_id": scenario_id, "scenario_code": code, "input_hash": digest, "runs": stored}


def _scenario(connection: psycopg.Connection, user_id: str, code: str, problem: Problem) -> str:
    found = connection.execute(
        "select id from public.scenarios where ward_id = %s and code = %s",
        (EJIPURA, code),
    ).fetchone()
    if found:
        return str(found["id"])
    scenario_id = str(uuid4())
    connection.execute(
        """
        insert into public.scenarios (
          id, ward_id, code, scenario_date, random_seed, assumptions, status, created_by, provenance
        ) values (%s, %s, %s, current_date, %s, %s::jsonb, 'generated', %s, 'synthetic_simulation')
        """,
        (
            scenario_id,
            EJIPURA,
            code,
            148,
            json.dumps({"label": code, "workers": len(problem.workers), "vehicles": len(problem.vehicles), "tasks": len(problem.tasks)}),
            user_id,
        ),
    )
    return scenario_id


def _network(connection: psycopg.Connection, graph, case: str) -> str:
    checksum = graph.checksum()
    found = connection.execute("select id from public.road_networks where checksum = %s", (checksum,)).fetchone()
    if found:
        return str(found["id"])
    network_id = str(uuid4())
    connection.execute(
        """
        insert into public.road_networks (
          id, source, kind, retrieved_on, extent, network_type, crs, node_count, edge_count,
          cache_version, checksum, attribution, notes
        ) values (
          %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s, %s
        )
        """,
        (
            network_id,
            "OpenStreetMap via BBBike" if graph.kind == "openstreetmap" else "synthetic",
            graph.kind,
            "2026-12-01",
            json.dumps(_extent_payload(graph)),
            "directed",
            "EPSG:4326",
            len(graph.nodes),
            len(graph.edges),
            "stage32-osm" if graph.kind == "openstreetmap" else "stage3-1",
            checksum,
            str(graph.meta.get("attribution") or "Synthetic research graph. Not an official ward boundary."),
            str(graph.meta.get("note") or OSM_NOTE),
        ),
    )
    return network_id


def store_operational(
    connection,
    user_id: str,
    scenario_id: str,
    result: SolveResult,
    graph,
    *,
    parent_plan_id: str | None = None,
    disruption_ids: list[str] | None = None,
    preserved_completed: list[str] | None = None,
) -> dict[str, Any]:
    network_id = _network(connection, graph, graph.kind)
    digest = live_hash(connection, scenario_id)
    connection.execute(
        """
        insert into public.scenario_input_snapshots (scenario_id, input_hash)
        values (%s, %s)
        on conflict (scenario_id) do update set input_hash = excluded.input_hash, updated_at = now()
        """,
        (scenario_id, digest),
    )
    return _store(
        connection,
        user_id,
        scenario_id,
        network_id,
        digest,
        result,
        graph,
        parent_plan_id=parent_plan_id,
        disruption_ids=disruption_ids or [],
        preserved_completed=preserved_completed or [],
    )


def _extent_payload(graph) -> dict[str, Any]:
    payload = {
        "south": EXTENT["south"],
        "west": EXTENT["west"],
        "north": EXTENT["north"],
        "east": EXTENT["east"],
        "label": "approximate research extent",
    }
    if graph.kind == "openstreetmap":
        payload["downloaded_bounds"] = graph.meta.get("downloaded_bounds")
        payload["research_extent_note"] = "The downloaded extract is larger. Neither box is an official ward boundary."
    return payload


def live_hash(connection, scenario_id: str) -> str:
    row = connection.execute(
        "select public.scenario_input_fingerprint(%s) as hash",
        (scenario_id,),
    ).fetchone()
    return str(row["hash"])


def _store(
    connection,
    user_id,
    scenario_id,
    network_id,
    digest,
    result: SolveResult,
    graph,
    parent_plan_id: str | None = None,
    disruption_ids: list[str] | None = None,
    preserved_completed: list[str] | None = None,
) -> dict[str, Any]:
    run_id = str(uuid4())
    plan_id = str(uuid4())
    ward = connection.execute("select ward_id from public.scenarios where id = %s", (scenario_id,)).fetchone()
    ward_id = str(ward["ward_id"]) if ward else EJIPURA
    payload = _public(result, graph, plan_id, run_id)
    connection.execute(
        """
        insert into public.optimization_runs (
          id, scenario_id, ward_id, method, solver_status, validator_outcome, input_hash,
          network_id, config, metrics, notes, created_by
        ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s)
        """,
        (
            run_id,
            scenario_id,
            ward_id,
            result.method,
            result.solver_status,
            result.validator_outcome,
            digest,
            network_id,
            json.dumps({"time_limit_s": 5, "workers": len({row.worker_id for row in result.plan.assignments})}),
            json.dumps(result.metrics),
            json.dumps(result.notes),
            user_id,
        ),
    )
    connection.execute(
        """
        insert into public.operational_plans (
          id, run_id, scenario_id, ward_id, status, input_hash, parent_plan_id, disruption_ids, preserved_completed
        )
        values (%s, %s, %s, %s, 'proposed', %s, %s, %s::uuid[], %s::jsonb)
        """,
        (
            plan_id,
            run_id,
            scenario_id,
            ward_id,
            digest,
            parent_plan_id,
            disruption_ids or [],
            json.dumps(preserved_completed or []),
        ),
    )
    for row in result.plan.assignments:
        connection.execute(
            """
            insert into public.plan_assignments (plan_id, worker_id, task_id, start_min, end_min, kind, frozen)
            values (%s, %s, %s, %s, %s, %s, %s)
            """,
            (plan_id, row.worker_id, row.task_id, row.start_min, row.end_min, row.kind, row.frozen),
        )
    nodes = graph.nodes
    for stop in result.plan.stops:
        latlon = nodes.get(stop.node_id)
        connection.execute(
            """
            insert into public.plan_stops (
              plan_id, vehicle_id, sequence, node_id, task_id, kind, arrive_min, depart_min,
              load_after_kg, stream, latitude, longitude, frozen
            ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                plan_id,
                stop.vehicle_id,
                stop.sequence,
                stop.node_id,
                stop.task_id,
                stop.kind,
                stop.arrive_min,
                stop.depart_min,
                stop.load_after_kg,
                stop.stream,
                latlon[0] if latlon else None,
                latlon[1] if latlon else None,
                stop.frozen,
            ),
        )
    for move in result.plan.secondary:
        connection.execute(
            """
            insert into public.plan_secondary (
              plan_id, vehicle_id, source_vehicle_id, stream, quantity_kg, available_min,
              start_min, end_min, origin_node, destination_node,
              reposition_from, reposition_minutes, reposition_distance_m, frozen
            ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                plan_id,
                move.vehicle_id,
                move.source_vehicle_id,
                move.stream,
                move.quantity_kg,
                move.available_min,
                move.start_min,
                move.end_min,
                move.origin_node,
                move.destination_node,
                move.reposition_from,
                move.reposition_minutes,
                move.reposition_distance_m,
                move.frozen,
            ),
        )
    for item in result.plan.unserved:
        connection.execute(
            "insert into public.plan_unserved (plan_id, task_id, reason) values (%s, %s, %s)",
            (plan_id, item.task_id, item.reason),
        )
    for item in result.violations:
        connection.execute(
            "insert into public.plan_violations (plan_id, code, detail) values (%s, %s, %s)",
            (plan_id, item.code, item.detail),
        )
    payload["plan_id"] = plan_id
    return payload


def _public(result: SolveResult, graph, plan_id: str, run_id: str) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "plan_id": plan_id,
        "method": result.method,
        "solver_status": result.solver_status,
        "validator_outcome": result.validator_outcome,
        "metrics": result.metrics,
        "notes": result.notes,
        "assignments": [row.__dict__ for row in result.plan.assignments],
        "stops": [row.__dict__ for row in result.plan.stops],
        "secondary": [row.__dict__ for row in result.plan.secondary],
        "unserved": [row.__dict__ for row in result.plan.unserved],
        "violations": [row.__dict__ for row in result.violations],
        "network": {
            "kind": graph.kind,
            "node_count": len(graph.nodes),
            "edge_count": len(graph.edges),
            "checksum": graph.checksum(),
            "extent": EXTENT,
            "attribution": str(graph.meta.get("attribution") or "Synthetic graph. Not an official ward boundary."),
            "downloaded_bounds": graph.meta.get("downloaded_bounds"),
        },
    }


def _hash(problem: Problem) -> str:
    payload = {
        "tasks": [(task.id, task.kind, task.mandatory, task.demand_kg, task.service_min) for task in problem.tasks],
        "workers": [(worker.id, worker.role, worker.available, worker.shift_end) for worker in problem.workers],
        "vehicles": [(vehicle.id, vehicle.category, vehicle.capacity_kg, vehicle.available) for vehicle in problem.vehicles],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
