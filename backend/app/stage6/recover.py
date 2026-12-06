from __future__ import annotations

from dataclasses import dataclass, replace

from app.stage3.metrics import metrics_for
from app.stage3.model import Assignment, Plan, Problem, SecondaryMove, SolveResult, Stop, Unserved
from app.stage3.solve import solve
from app.stage3.validate import validate


@dataclass(frozen=True)
class DisruptionSpec:
    kind: str
    resource_code: str
    effective_min: int
    completed_task_keys: tuple[str, ...]
    in_progress_task_keys: tuple[str, ...]
    completed_secondary: bool
    load_declared_at_transfer: bool
    remaining_load_kg: int | None = None
    unavailable_codes: tuple[str, ...] = ()


def recover(problem: Problem, parent: Plan, disruption: DisruptionSpec, *, time_limit_s: float = 8.0) -> SolveResult:
    frozen, remaining_ids, pending_loads, error = _progress(problem, parent, disruption)
    if error:
        empty = Plan(assignments=frozen.assignments, stops=frozen.stops, secondary=frozen.secondary, unserved=[Unserved(error[0], error[1])])
        outcome, violations = validate(_remaining_problem(problem, remaining_ids, disruption, frozen, pending_loads), empty)
        if error[1] in {"in_progress_requires_supervisor_resolution", "stranded_vehicle_load"}:
            outcome = "infeasible_problem"
        return SolveResult("infeasible", outcome, empty, violations, metrics_for(problem, empty, 0, len(violations)), 0, [error[1]], "recovery_resolve")

    remaining = _remaining_problem(problem, remaining_ids, disruption, frozen, pending_loads)
    repair = _repair(remaining, parent, frozen, disruption, remaining_ids, time_limit_s)
    if repair and repair.validator_outcome in {"feasible", "feasible_with_optional_unserved"}:
        return repair
    resolved = solve(remaining, time_limit_s=time_limit_s, method="recovery_resolve")
    merged = _merge(frozen, resolved.plan)
    outcome, violations = validate(remaining, merged)
    notes = list(resolved.notes) + [
        "Completed work was frozen from the supervisor declaration. No GPS positions were invented.",
        "Full remainder re-solve (Baseline D) after repair was not independently feasible.",
    ]
    metrics = metrics_for(remaining, merged, resolved.runtime_ms, len(violations))
    metrics["assignments_changed"] = _changed(parent, merged, disruption.effective_min)
    return SolveResult(resolved.solver_status, outcome, merged, violations, metrics, resolved.runtime_ms, notes, "recovery_resolve")


def _progress(problem: Problem, parent: Plan, disruption: DisruptionSpec) -> tuple[Plan, set[str], list[tuple], tuple[str, str] | None]:
    completed = set(disruption.completed_task_keys)
    unresolved = [key for key in disruption.in_progress_task_keys if key not in completed]
    if not unresolved:
        for row in parent.assignments:
            if row.kind != "field" or row.worker_id != disruption.resource_code:
                continue
            if row.start_min <= disruption.effective_min < row.end_min and row.task_id not in completed:
                unresolved.append(row.task_id)
        for stop in parent.stops:
            if stop.vehicle_id != disruption.resource_code or not stop.task_id:
                continue
            if stop.arrive_min <= disruption.effective_min < stop.depart_min and stop.task_id not in completed:
                unresolved.append(stop.task_id)
    if unresolved:
        return Plan(), set(), [], (unresolved[0], "in_progress_requires_supervisor_resolution")

    frozen_assignments = [
        replace(row, frozen=True)
        for row in parent.assignments
        if row.kind == "field" and row.task_id in completed and row.end_min <= disruption.effective_min
    ]
    frozen_stops = []
    for stop in parent.stops:
        if stop.depart_min > disruption.effective_min:
            continue
        if stop.task_id and stop.task_id not in completed and stop.kind in {"collection", "cleanup", "sweep"}:
            continue
        frozen_stops.append(replace(stop, frozen=True))
    frozen_secondary = []
    if disruption.completed_secondary:
        frozen_secondary = [replace(move, frozen=True) for move in parent.secondary if move.end_min <= disruption.effective_min]

    remaining_ids = {task.id for task in problem.tasks if task.id not in completed}
    pending: list[tuple] = []
    if not disruption.completed_secondary:
        pending.extend(_pending_from_frozen(problem, frozen_stops))

    broken_vehicle = disruption.resource_code if disruption.kind == "vehicle_breakdown" else None
    if broken_vehicle:
        last = _last_stop(frozen_stops, broken_vehicle)
        load = disruption.remaining_load_kg
        if load is None and last is not None:
            load = last.load_after_kg
        if load and load > 0:
            if not disruption.load_declared_at_transfer:
                return Plan(assignments=frozen_assignments, stops=frozen_stops, secondary=frozen_secondary), remaining_ids, [], (broken_vehicle, "stranded_vehicle_load")
            stream = (last.stream if last and last.stream else "dry")
            pending.append((f"{broken_vehicle}-{stream}-stranded", broken_vehicle, stream, int(load), disruption.effective_min))

    frozen = Plan(assignments=frozen_assignments, stops=frozen_stops, secondary=frozen_secondary, crews=list(parent.crews))
    return frozen, remaining_ids, pending, None


def _pending_from_frozen(problem: Problem, frozen_stops: list[Stop]) -> list[tuple]:
    tasks = {task.id: task for task in problem.tasks}
    grouped: dict[str, list[Stop]] = {}
    for stop in frozen_stops:
        grouped.setdefault(stop.vehicle_id, []).append(stop)
    loads: list[tuple] = []
    for vehicle_id, rows in grouped.items():
        ordered = sorted(rows, key=lambda item: item.sequence)
        collected: dict[str, int] = {}
        available = 0
        unloaded = False
        for stop in ordered:
            if stop.kind in {"collection", "cleanup"} and stop.task_id:
                task = tasks.get(stop.task_id)
                if task and task.demand_kg:
                    collected[task.stream or ""] = collected.get(task.stream or "", 0) + task.demand_kg
                    unloaded = False
            if stop.kind == "unload":
                available = stop.depart_min
                unloaded = True
        if unloaded:
            for stream, quantity in collected.items():
                if quantity > 0:
                    loads.append((f"{vehicle_id}-{stream}", vehicle_id, stream, quantity, available))
    return loads


def _remaining_problem(
    problem: Problem,
    remaining_ids: set[str],
    disruption: DisruptionSpec,
    frozen: Plan,
    pending_loads: list[tuple],
) -> Problem:
    workers = []
    for worker in problem.workers:
        available = worker.available
        if worker.id == disruption.resource_code or worker.id in disruption.unavailable_codes:
            available = False
        release = max(worker.release_min, disruption.effective_min)
        last = max((row.end_min for row in frozen.assignments if row.worker_id == worker.id), default=release)
        workers.append(replace(worker, available=available, release_min=max(release, last)))
    vehicles = []
    for vehicle in problem.vehicles:
        available = vehicle.available
        if vehicle.id == disruption.resource_code or vehicle.id in disruption.unavailable_codes:
            available = False
        last = _last_stop(frozen.stops, vehicle.id)
        start = last.node_id if last else vehicle.start_node
        load = last.load_after_kg if last else vehicle.initial_load_kg
        if last and last.kind == "unload":
            load = 0
            start = last.node_id
        vehicles.append(replace(vehicle, available=available, start_node=start, initial_load_kg=load))
    tasks = [task for task in problem.tasks if task.id in remaining_ids]
    secondary_mandatory = problem.secondary_mandatory and (any(task.kind == "collection" and task.demand_kg for task in tasks) or bool(pending_loads))
    return Problem(
        depot_node=problem.depot_node,
        transfer_node=problem.transfer_node,
        facility_node=problem.facility_node,
        matrix=problem.matrix,
        workers=workers,
        vehicles=vehicles,
        tasks=tasks,
        graph_kind=problem.graph_kind,
        unload_min=problem.unload_min,
        facility_open=problem.facility_open,
        facility_streams=problem.facility_streams,
        secondary_mandatory=secondary_mandatory,
        speed_m_per_min=problem.speed_m_per_min,
        load_min=problem.load_min,
        require_compactor_return=problem.require_compactor_return,
        completed_task_ids=frozenset(disruption.completed_task_keys),
        pending_loads=pending_loads,
    )


def _repair(
    remaining: Problem,
    parent: Plan,
    frozen: Plan,
    disruption: DisruptionSpec,
    remaining_ids: set[str],
    time_limit_s: float,
) -> SolveResult | None:
    disrupted = {disruption.resource_code}
    kept_assignments = [
        replace(row)
        for row in parent.assignments
        if row.start_min >= disruption.effective_min
        and row.worker_id not in disrupted
        and (row.kind != "field" or row.task_id in remaining_ids)
    ]
    kept_stops = [
        replace(stop)
        for stop in parent.stops
        if stop.arrive_min >= disruption.effective_min
        and stop.vehicle_id not in disrupted
        and (stop.task_id is None or stop.task_id in remaining_ids)
    ]
    kept_tasks = {stop.task_id for stop in kept_stops if stop.task_id} | {row.task_id for row in kept_assignments if row.kind == "field"}
    orphaned = [task for task in remaining.tasks if task.id not in kept_tasks]
    if not kept_tasks and orphaned == remaining.tasks:
        return None
    busy_vehicles = {stop.vehicle_id for stop in kept_stops}
    busy_workers = {row.worker_id for row in kept_assignments}
    leftover = Problem(
        depot_node=remaining.depot_node,
        transfer_node=remaining.transfer_node,
        facility_node=remaining.facility_node,
        matrix=remaining.matrix,
        workers=[replace(worker, available=worker.available and worker.id not in busy_workers) for worker in remaining.workers],
        vehicles=[replace(vehicle, available=vehicle.available and vehicle.id not in busy_vehicles) for vehicle in remaining.vehicles],
        tasks=orphaned,
        graph_kind=remaining.graph_kind,
        unload_min=remaining.unload_min,
        facility_open=remaining.facility_open,
        facility_streams=remaining.facility_streams,
        secondary_mandatory=remaining.secondary_mandatory and not disruption.completed_secondary and not any(stop.kind == "unload" for stop in kept_stops),
        speed_m_per_min=remaining.speed_m_per_min,
        load_min=remaining.load_min,
        require_compactor_return=remaining.require_compactor_return,
        completed_task_ids=remaining.completed_task_ids,
        pending_loads=remaining.pending_loads if not kept_stops else [],
    )
    solved = solve(leftover, time_limit_s=time_limit_s, method="recovery_repair")
    merged = _merge(
        frozen,
        Plan(
            assignments=kept_assignments + solved.plan.assignments,
            stops=kept_stops + solved.plan.stops,
            secondary=list(solved.plan.secondary),
            unserved=list(solved.plan.unserved),
            crews=solved.plan.crews or parent.crews,
        ),
    )
    served = {item.task_id for item in merged.assignments} | {stop.task_id for stop in merged.stops if stop.task_id}
    extra = [
        Unserved(task.id, "optional_unserved")
        for task in remaining.tasks
        if not task.mandatory and task.id not in served and task.id not in {item.task_id for item in solved.plan.unserved}
    ]
    merged.unserved = list(solved.plan.unserved) + extra
    outcome, violations = validate(remaining, merged)
    if outcome not in {"feasible", "feasible_with_optional_unserved"}:
        return None
    metrics = metrics_for(remaining, merged, solved.runtime_ms, 0)
    metrics["assignments_changed"] = _changed(parent, merged, disruption.effective_min)
    notes = [
        "Repair kept pending assignments that did not use the disrupted resource.",
        "Completed work stayed frozen. Positions are plan geometry, not GPS.",
    ]
    return SolveResult(solved.solver_status, outcome, merged, violations, metrics, solved.runtime_ms, notes, "recovery_repair")


def _merge(frozen: Plan, live: Plan) -> Plan:
    stops = list(frozen.stops)
    for stop in live.stops:
        stops.append(replace(stop, sequence=len([item for item in stops if item.vehicle_id == stop.vehicle_id]) + 1, frozen=False))
    return Plan(
        assignments=list(frozen.assignments) + [replace(row, frozen=False) for row in live.assignments],
        stops=stops,
        secondary=list(frozen.secondary) + [replace(move, frozen=False) for move in live.secondary],
        unserved=list(live.unserved),
        crews=live.crews or frozen.crews,
    )


def _last_stop(stops: list[Stop], vehicle_id: str) -> Stop | None:
    owned = [stop for stop in stops if stop.vehicle_id == vehicle_id]
    if not owned:
        return None
    return max(owned, key=lambda item: (item.depart_min, item.sequence))


def _changed(parent: Plan, revised: Plan, effective_min: int) -> int:
    original = {(row.worker_id, row.task_id, row.start_min, row.end_min) for row in parent.assignments if row.start_min >= effective_min}
    now = {(row.worker_id, row.task_id, row.start_min, row.end_min) for row in revised.assignments if not row.frozen}
    return len(original - now)


def plan_from_rows(assignments, stops, secondary, crews=None) -> Plan:
    return Plan(
        assignments=[
            Assignment(row["worker_id"], row["task_id"], row["start_min"], row["end_min"], row["kind"], bool(row.get("frozen")))
            for row in assignments
        ],
        stops=[
            Stop(
                row["vehicle_id"],
                row["sequence"],
                row["node_id"],
                row["task_id"],
                row["kind"],
                row["arrive_min"],
                row["depart_min"],
                row["load_after_kg"],
                row["stream"],
                bool(row.get("frozen")),
            )
            for row in stops
        ],
        secondary=[
            SecondaryMove(
                row["vehicle_id"],
                row["source_vehicle_id"],
                row["stream"],
                row["quantity_kg"],
                row["available_min"],
                row["start_min"],
                row["end_min"],
                row["origin_node"],
                row["destination_node"],
                row.get("reposition_from"),
                int(row.get("reposition_minutes") or 0),
                int(row.get("reposition_distance_m") or 0),
                bool(row.get("frozen")),
            )
            for row in secondary
        ],
        crews=list(crews or []),
    )
