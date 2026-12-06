from __future__ import annotations

from app.stage3.model import Plan, Problem, Travel, Violation


def validate(problem: Problem, plan: Plan) -> tuple[str, list[Violation]]:
    """Independent check. Solver status is not an input."""

    violations: list[Violation] = []
    tasks = {task.id: task for task in problem.tasks}
    workers = {worker.id: worker for worker in problem.workers}
    vehicles = {vehicle.id: vehicle for vehicle in problem.vehicles}
    served = {item.task_id for item in plan.assignments} | {stop.task_id for stop in plan.stops if stop.task_id}
    unserved = {item.task_id: item.reason for item in plan.unserved}
    completed = set(problem.completed_task_ids)
    for stop in plan.stops:
        if stop.task_id and stop.task_id in completed and not stop.frozen:
            violations.append(Violation("completed_reassigned", stop.task_id))
    for assignment in plan.assignments:
        if assignment.task_id in completed and assignment.kind == "field" and not assignment.frozen:
            violations.append(Violation("completed_reassigned", assignment.task_id))
    for task in problem.tasks:
        if task.id in completed:
            continue
        if task.mandatory and task.id not in served:
            violations.append(Violation("mandatory_unserved", task.id))
        if task.id in unserved and task.mandatory:
            violations.append(Violation("mandatory_unserved", task.id))
        if task.demand_kg is None and task.kind == "collection" and task.id in served:
            violations.append(Violation("missing_demand", task.id))
    _workers(problem, plan, workers, tasks, violations)
    _vehicles(problem, plan, vehicles, tasks, violations)
    _mass(problem, plan, violations)
    for task in problem.tasks:
        if task.id in completed:
            continue
        if not task.mandatory and task.id not in served and task.id not in unserved:
            violations.append(Violation("optional_not_reported", task.id))
    if violations:
        return "mandatory_constraint_violation", violations
    if any(not task.mandatory and task.id not in served and task.id not in completed for task in problem.tasks):
        return "feasible_with_optional_unserved", []
    return "feasible", []


def _workers(problem: Problem, plan: Plan, workers, tasks, violations: list[Violation]) -> None:
    by_worker: dict[str, list] = {}
    for assignment in plan.assignments:
        by_worker.setdefault(assignment.worker_id, []).append(assignment)
        worker = workers.get(assignment.worker_id)
        task = tasks.get(assignment.task_id)
        if assignment.frozen:
            continue
        if worker is None or not worker.available:
            violations.append(Violation("worker_unavailable", assignment.worker_id))
            continue
        if worker.role == "supervisor":
            violations.append(Violation("supervisor_assigned", worker.id))
        if task and task.kind in {"sweep", "cleanup"} and worker.role != "pourakarmika":
            violations.append(Violation("worker_unqualified", f"{worker.id}:{task.id}"))
        if assignment.start_min < worker.shift_start or assignment.end_min + worker.rest_min > worker.shift_end:
            violations.append(Violation("outside_shift", worker.id))
        if task and assignment.end_min - assignment.start_min != task.service_min:
            violations.append(Violation("service_duration", task.id))
        if task and assignment.kind == "field":
            hop = problem.matrix.get((problem.depot_node, task.node_id))
            if not isinstance(hop, Travel):
                violations.append(Violation("unreachable_used", task.id))
            elif assignment.start_min < worker.release_min + hop.minutes:
                violations.append(Violation("travel_mismatch", f"{worker.id}:{task.id}"))
    for worker_id, rows in by_worker.items():
        ordered = sorted(rows, key=lambda row: row.start_min)
        for left, right in zip(ordered, ordered[1:]):
            if right.start_min < left.end_min:
                violations.append(Violation("worker_overlap", worker_id))
            left_task = tasks.get(left.task_id)
            right_task = tasks.get(right.task_id)
            if left.kind == "field" and right.kind == "field" and left_task and right_task:
                hop = problem.matrix.get((left_task.node_id, right_task.node_id))
                if not isinstance(hop, Travel) or right.start_min < left.end_min + hop.minutes:
                    violations.append(Violation("travel_mismatch", f"{worker_id}:{right.task_id}"))
    for task in tasks.values():
        if task.kind not in {"sweep", "cleanup"}:
            continue
        assigned = [row for row in plan.assignments if row.task_id == task.id and row.kind == "field"]
        if not assigned:
            continue
        if len(assigned) != task.team_size:
            violations.append(Violation("team_size", task.id))
        if any(row.start_min != assigned[0].start_min for row in assigned):
            violations.append(Violation("team_size", task.id))
        if task.vehicle_category:
            vehicle_window = _vehicle_window(plan, task.id)
            if vehicle_window is None:
                violations.append(Violation("sync_missed", task.id))
            else:
                start, end = vehicle_window
                if assigned[0].start_min > start or assigned[0].end_min < end:
                    violations.append(Violation("sync_missed", task.id))


def _vehicles(problem: Problem, plan: Plan, vehicles, tasks, violations: list[Violation]) -> None:
    grouped: dict[str, list] = {}
    for stop in plan.stops:
        grouped.setdefault(stop.vehicle_id, []).append(stop)
    crew_of: dict[str, list[tuple[str, str]]] = {}
    for vehicle_id, worker_id, role in plan.crews:
        crew_of.setdefault(vehicle_id, []).append((worker_id, role))
    for vehicle_id, stops in grouped.items():
        vehicle = vehicles.get(vehicle_id)
        live = [stop for stop in stops if not stop.frozen]
        if not live:
            continue
        if vehicle is None or not vehicle.available:
            violations.append(Violation("vehicle_unavailable", vehicle_id))
            continue
        ordered = sorted(stops, key=lambda stop: (stop.arrive_min, stop.sequence))
        load = vehicle.initial_load_kg
        previous = None
        for stop in ordered:
            if previous is not None:
                hop = problem.matrix.get((previous.node_id, stop.node_id))
                if not isinstance(hop, Travel):
                    violations.append(Violation("unreachable_used", f"{vehicle_id}:{stop.node_id}"))
                elif stop.arrive_min < previous.depart_min + hop.minutes:
                    violations.append(Violation("travel_mismatch", f"{vehicle_id}:{stop.sequence}"))
            if stop.kind in {"collection", "cleanup"} and stop.task_id:
                task = tasks.get(stop.task_id)
                if task is None:
                    continue
                if task.stream not in vehicle.streams:
                    violations.append(Violation("waste_incompatible", task.id))
                demand = task.demand_kg or 0
                if task.demand_kg is None:
                    violations.append(Violation("missing_demand", task.id))
                load += demand
                if load > vehicle.capacity_kg:
                    violations.append(Violation("capacity_exceeded", vehicle_id))
            if stop.kind == "unload":
                if stop.node_id != problem.transfer_node:
                    violations.append(Violation("unload_not_at_transfer", vehicle_id))
                load = 0
            previous = stop
        if any(stop.kind in {"collection", "cleanup"} for stop in ordered) and (not ordered or ordered[-1].kind != "unload"):
            violations.append(Violation("unload_not_at_transfer", vehicle_id))
        crew = crew_of.get(vehicle_id, [])
        drivers = [worker for worker, role in crew if role == "driver"]
        helpers = [worker for worker, role in crew if role == "helper"]
        if any(stop.kind in {"collection", "cleanup"} for stop in ordered):
            if len(drivers) != 1:
                violations.append(Violation("missing_driver", vehicle_id))
            if len(helpers) != vehicle.helper_count:
                violations.append(Violation("missing_helper", vehicle_id))
            for worker_id, _role in crew:
                worker = problem.workers and next((item for item in problem.workers if item.id == worker_id), None)
                if worker and ordered[-1].depart_min + worker.rest_min > worker.shift_end:
                    violations.append(Violation("outside_shift", worker_id))
    by_compactor: dict[str, list] = {}
    for move in plan.secondary:
        if move.quantity_kg <= 0:
            continue
        vehicle = vehicles.get(move.vehicle_id)
        if vehicle is None or not vehicle.available or vehicle.category != "compactor":
            violations.append(Violation("no_compatible_compactor", move.vehicle_id))
            continue
        if move.stream not in vehicle.streams or move.stream not in problem.facility_streams:
            violations.append(Violation("waste_incompatible", move.stream))
        if move.quantity_kg > vehicle.capacity_kg:
            violations.append(Violation("capacity_exceeded", move.vehicle_id))
        if move.start_min < move.available_min:
            violations.append(Violation("secondary_before_available", move.source_vehicle_id))
        hop = problem.matrix.get((move.origin_node, move.destination_node))
        if not isinstance(hop, Travel) or move.end_min - move.start_min != hop.minutes + problem.load_min + problem.unload_min:
            violations.append(Violation("travel_mismatch", move.vehicle_id))
        reposition = problem.matrix.get((move.reposition_from or "", move.origin_node))
        if move.reposition_from is None or not isinstance(reposition, Travel) or reposition.minutes != move.reposition_minutes:
            violations.append(Violation("reposition_missing", move.vehicle_id))
        elif move.reposition_from != vehicle.start_node and move.reposition_from != problem.facility_node:
            violations.append(Violation("reposition_missing", move.vehicle_id))
        if move.end_min > problem.facility_open[1] or move.start_min < problem.facility_open[0]:
            violations.append(Violation("facility_closed", move.destination_node))
        duty = [row for row in plan.assignments if row.kind == "crew" and row.task_id == move.vehicle_id]
        cover_start = move.start_min - move.reposition_minutes
        if not duty or any(row.start_min > cover_start or row.end_min < move.end_min for row in duty):
            violations.append(Violation("crew_duty", move.vehicle_id))
        by_compactor.setdefault(move.vehicle_id, []).append(move)
    for vehicle_id, moves in by_compactor.items():
        ordered = sorted(moves, key=lambda move: move.start_min)
        for earlier, later in zip(ordered, ordered[1:]):
            hop = problem.matrix.get((earlier.destination_node, later.origin_node))
            if not isinstance(hop, Travel) or later.start_min < earlier.end_min + hop.minutes:
                violations.append(Violation("reposition_missing", vehicle_id))
            if later.reposition_from != earlier.destination_node:
                violations.append(Violation("reposition_missing", vehicle_id))


def _vehicle_window(plan: Plan, task_id: str) -> tuple[int, int] | None:
    for stop in plan.stops:
        if stop.task_id == task_id:
            return stop.arrive_min, stop.depart_min
    return None


def _mass(problem: Problem, plan: Plan, violations: list[Violation]) -> None:
    tasks = {task.id: task for task in problem.tasks}
    collected: dict[str, int] = {}
    for stop in plan.stops:
        if stop.kind in {"collection", "cleanup"} and stop.task_id:
            task = tasks.get(stop.task_id)
            if task and task.demand_kg:
                collected[task.stream or ""] = collected.get(task.stream or "", 0) + task.demand_kg
    for load in problem.pending_loads:
        collected[load[2]] = collected.get(load[2], 0) + int(load[3])
    hauled: dict[str, int] = {}
    for move in plan.secondary:
        hauled[move.stream] = hauled.get(move.stream, 0) + move.quantity_kg
    for stream, quantity in collected.items():
        moved = hauled.get(stream, 0)
        if moved > quantity:
            violations.append(Violation("mass_balance", stream))
        if problem.secondary_mandatory and moved != quantity:
            violations.append(Violation("mass_balance", stream))
