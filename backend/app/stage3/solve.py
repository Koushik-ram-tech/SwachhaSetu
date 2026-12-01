from __future__ import annotations

import time

from app.stage3.metrics import metrics_for
from app.stage3.model import Assignment, Plan, Problem, SolveResult, Stop, Unserved, Violation
from app.stage3.readiness import readiness_errors
from app.stage3.routing import route_stream
from app.stage3.secondary import compactor_duty, schedule_secondary
from app.stage3.synchronize import synchronize
from app.stage3.validate import validate
from app.stage3.workforce import assign_crews, assign_field_workers


def solve(problem: Problem, *, time_limit_s: float = 5.0, fault: str | None = None, method: str = "proposed") -> SolveResult:
    started = time.perf_counter()
    try:
        if fault == "raise":
            raise RuntimeError("solver process failed")
        errors = readiness_errors(problem)
        if errors:
            return _finish(problem, "unknown", "invalid_input", Plan(), [Violation(item["code"], item["detail"]) for item in errors], started, method, [item["detail"] for item in errors])
        crew_status, crews, _reason = assign_crews(problem, time_limit_s)
        if crew_status == "infeasible":
            return _finish(problem, "infeasible", "infeasible_problem", Plan(), [], started, method, ["no_feasible_crew"])
        if crew_status in {"time_limit", "execution_failure"}:
            outcome = "timeout_without_validated_solution" if crew_status == "time_limit" else "execution_failure"
            return _finish(problem, crew_status, outcome, Plan(), [], started, method, ["crew solver stopped"])
        stops: list[Stop] = []
        route_unserved: list[Unserved] = []
        route_status = "feasible"
        for stream, vehicles in _fleet_for_streams(problem, crews).items():
            stream_tasks = [task for task in problem.tasks if task.kind == "collection" and task.stream == stream]
            status, stream_stops, missed = route_stream(problem, stream_tasks, vehicles, time_limit_s)
            if status == "infeasible":
                return _finish(problem, "infeasible", "infeasible_problem", Plan(stops=stream_stops, unserved=[Unserved(task_id, reason) for task_id, reason in missed]), [], started, method, [f"{stream} routing infeasible"])
            if status in {"no_solution_found", "invalid_model", "not_solved"}:
                return _finish(problem, status, "no_coordinated_solution", Plan(stops=stream_stops), [], started, method, [f"{stream} routing status {status}. This is not a proof that every coordinated plan is impossible."])
            if status == "execution_failure":
                return _finish(problem, "execution_failure", "execution_failure", Plan(), [], started, method, [f"{stream} routing failed"])
            if status == "time_limit" and not stream_stops:
                return _finish(problem, "time_limit", "timeout_without_validated_solution", Plan(), [], started, method, [f"{stream} routing timed out"])
            route_status = status if status == "time_limit" else route_status
            stops.extend(_without_empty(stream_stops))
            route_unserved.extend(Unserved(task_id, reason) for task_id, reason in missed)
        sync_status, cleanup_assignments, stops, sync_unserved = synchronize(problem, crews, [], stops)
        if sync_status == "infeasible":
            return _finish(problem, "infeasible", "infeasible_problem", Plan(assignments=cleanup_assignments, stops=stops, unserved=[Unserved(task_id, reason) for task_id, reason in sync_unserved]), [], started, method, ["synchronized cleanup has no feasible overlap"])
        field_status, field_assignments, field_unserved = assign_field_workers(problem, crews, time_limit_s, cleanup_assignments)
        if field_status == "infeasible":
            return _finish(problem, "infeasible", "infeasible_problem", Plan(unserved=[Unserved(task_id, "insufficient_workers") for task_id, _reason in _mandatory_field(problem)]), [], started, method, ["field assignment infeasible"])
        if field_status in {"time_limit", "execution_failure"}:
            outcome = "timeout_without_validated_solution" if field_status == "time_limit" else "execution_failure"
            return _finish(problem, field_status, outcome, Plan(), [], started, method, ["field solver stopped"])
        assignments = cleanup_assignments + field_assignments
        _recompute_loads(problem, stops)
        secondary_status, moves, missed_loads = schedule_secondary(problem, stops, crews, time_limit_s)
        if secondary_status == "no_solution_found":
            return _finish(problem, "no_solution_found", "no_coordinated_solution", Plan(stops=stops, secondary=moves), [], started, method, ["secondary search did not prove infeasibility"])
        if secondary_status == "infeasible":
            return _finish(problem, "infeasible", "infeasible_problem", Plan(stops=stops, crews=crews, secondary=moves, unserved=[Unserved(task_id, reason) for task_id, reason in missed_loads]), [], started, method, ["secondary transport infeasible"])
        if secondary_status == "execution_failure":
            return _finish(problem, "execution_failure", "execution_failure", Plan(), [], started, method, ["secondary solver failed"])
        plan = Plan(
            assignments=assignments + _merge_assignments(_crew_assignments(stops, crews), compactor_duty(problem, moves, crews)),
            stops=stops,
            secondary=moves,
            unserved=[Unserved(task_id, reason) for task_id, reason in field_unserved] + route_unserved + [Unserved(task_id, reason) for task_id, reason in sync_unserved] + [Unserved(task_id, reason) for task_id, reason in missed_loads],
            crews=crews,
        )
        outcome, violations = validate(problem, plan)
        solver_status = "time_limit" if route_status == "time_limit" or field_status == "time_limit" else "feasible"
        if solver_status == "time_limit" and outcome not in {"feasible", "feasible_with_optional_unserved"}:
            outcome = "timeout_without_validated_solution"
        notes = [
            "Sequential crews, primary routing, synchronized cleanup, then remaining field tasks and secondary transport.",
            "The coordinated plan is not claimed to be jointly optimal.",
            f"field={field_status}",
        ]
        return _finish(problem, solver_status, outcome, plan, violations, started, method, notes)
    except Exception as exc:
        return _finish(problem, "execution_failure", "execution_failure", Plan(), [Violation("execution_failure", str(exc))], started, method, [str(exc)])


def _fleet_for_streams(problem: Problem, crews: list[tuple[str, str, str]]) -> dict[str, list]:
    crewed = {vehicle_id for vehicle_id, _worker, _role in crews}
    tippers = [vehicle for vehicle in problem.vehicles if vehicle.available and vehicle.category == "auto_tipper" and vehicle.id in crewed]
    streams = sorted({task.stream for task in problem.tasks if task.kind == "collection" and task.stream})
    if not streams:
        return {}
    if len(streams) == 1:
        return {streams[0]: tippers}
    if len(tippers) < len(streams):
        return {stream: ([tippers[index]] if index < len(tippers) else []) for index, stream in enumerate(streams)}
    chunk = len(tippers) // len(streams)
    mapping: dict[str, list] = {}
    for index, stream in enumerate(streams):
        start = index * chunk
        end = len(tippers) if index == len(streams) - 1 else start + chunk
        mapping[stream] = tippers[start:end]
    return mapping


def _without_empty(stops: list[Stop]) -> list[Stop]:
    grouped: dict[str, list[Stop]] = {}
    for stop in stops:
        grouped.setdefault(stop.vehicle_id, []).append(stop)
    kept: list[Stop] = []
    for vehicle_stops in grouped.values():
        if any(stop.kind == "collection" for stop in vehicle_stops):
            kept.extend(vehicle_stops)
    return kept


def _recompute_loads(problem: Problem, stops: list[Stop]) -> None:
    tasks = {task.id: task for task in problem.tasks}
    vehicles = {vehicle.id: vehicle for vehicle in problem.vehicles}
    grouped: dict[str, list[Stop]] = {}
    for stop in stops:
        grouped.setdefault(stop.vehicle_id, []).append(stop)
    for vehicle_id, vehicle_stops in grouped.items():
        load = vehicles[vehicle_id].initial_load_kg
        for stop in sorted(vehicle_stops, key=lambda item: item.sequence):
            if stop.kind in {"collection", "cleanup"} and stop.task_id:
                demand = tasks[stop.task_id].demand_kg or 0
                load += demand
            if stop.kind == "unload":
                load = 0
            stop.load_after_kg = load


def _crew_assignments(stops: list[Stop], crews: list[tuple[str, str, str]]) -> list[Assignment]:
    grouped: dict[str, list[Stop]] = {}
    for stop in stops:
        grouped.setdefault(stop.vehicle_id, []).append(stop)
    rows: list[Assignment] = []
    for vehicle_id, worker_id, _role in crews:
        vehicle_stops = grouped.get(vehicle_id)
        if not vehicle_stops:
            continue
        start = min(stop.arrive_min for stop in vehicle_stops)
        end = max(stop.depart_min for stop in vehicle_stops)
        rows.append(Assignment(worker_id, vehicle_id, start, end, "crew"))
    return rows


def _merge_assignments(*groups: list[Assignment]) -> list[Assignment]:
    merged: dict[tuple[str, str], Assignment] = {}
    for group in groups:
        for row in group:
            key = (row.worker_id, row.task_id)
            current = merged.get(key)
            if current is None:
                merged[key] = row
                continue
            merged[key] = Assignment(row.worker_id, row.task_id, min(current.start_min, row.start_min), max(current.end_min, row.end_min), row.kind)
    return list(merged.values())


def _mandatory_field(problem: Problem) -> list[tuple[str, str]]:
    return [(task.id, "insufficient_workers") for task in problem.tasks if task.mandatory and task.kind in {"sweep", "cleanup"}]


def _finish(problem, solver_status, outcome, plan, violations, started, method, notes) -> SolveResult:
    elapsed = int((time.perf_counter() - started) * 1000)
    return SolveResult(solver_status, outcome, plan, violations, metrics_for(problem, plan, elapsed, len(violations)), elapsed, notes, method)
