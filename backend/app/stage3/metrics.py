from __future__ import annotations

from app.stage3.model import Plan, Problem, Travel


def metrics_for(problem: Problem, plan: Plan, runtime_ms: int, violation_count: int) -> dict[str, float | int | None]:
    tasks = {task.id: task for task in problem.tasks}
    served = {item.task_id for item in plan.assignments if item.kind == "field"} | {stop.task_id for stop in plan.stops if stop.task_id}
    mandatory = [task for task in problem.tasks if task.mandatory]
    optional = [task for task in problem.tasks if not task.mandatory]
    unserved_ids = {item.task_id for item in plan.unserved}
    unserved_kg = 0
    for task in problem.tasks:
        if task.id in unserved_ids and task.demand_kg is not None:
            unserved_kg += task.demand_kg
    primary_m, primary_min = _route_totals(problem, plan)
    secondary_m = 0
    secondary_min = 0
    reposition_m = 0
    reposition_min = 0
    remaining = 0
    collected: dict[str, int] = {}
    hauled: dict[str, int] = {}
    for stop in plan.stops:
        if stop.kind in {"collection", "cleanup"} and stop.task_id:
            task = tasks.get(stop.task_id)
            if task and task.demand_kg:
                collected[task.stream or ""] = collected.get(task.stream or "", 0) + task.demand_kg
    for move in plan.secondary:
        if move.quantity_kg > 0:
            hauled[move.stream] = hauled.get(move.stream, 0) + move.quantity_kg
        hop = problem.matrix.get((move.origin_node, move.destination_node))
        if isinstance(hop, Travel) and move.quantity_kg > 0:
            secondary_m += hop.distance_m
            secondary_min += hop.minutes
        reposition_m += move.reposition_distance_m
        reposition_min += move.reposition_minutes
    for stream, quantity in collected.items():
        remaining += quantity - hauled.get(stream, 0)
    utilizations = []
    vehicles = {vehicle.id: vehicle for vehicle in problem.vehicles}
    for vehicle_id, vehicle in vehicles.items():
        peak = max((stop.load_after_kg for stop in plan.stops if stop.vehicle_id == vehicle_id), default=0)
        if vehicle.capacity_kg and any(stop.vehicle_id == vehicle_id and stop.kind in {"collection", "cleanup"} for stop in plan.stops):
            utilizations.append(peak / vehicle.capacity_kg)
    work = _worker_minutes(plan)
    available = [max(0, worker.shift_end - worker.shift_start - worker.rest_min) for worker in problem.workers if worker.available and worker.role != "supervisor"]
    scheduled = sum(work.values())
    available_total = sum(available) or 1
    imbalance = (max(work.values()) - min(work.values())) if work else 0
    secondary_expected = len({(stop.vehicle_id, stop.stream) for stop in plan.stops if stop.kind == "unload" and stop.stream})
    waste_moves = [move for move in plan.secondary if move.quantity_kg > 0]
    role_metrics = _role_metrics(problem, plan)
    return {
        "mandatory_completion": _rate(sum(1 for task in mandatory if task.id in served), len(mandatory)),
        "optional_completion": _rate(sum(1 for task in optional if task.id in served), len(optional)),
        "unserved_tasks": len(unserved_ids),
        "unserved_kg": unserved_kg,
        "primary_distance_m": primary_m,
        "metric_version": 2,
        "secondary_distance_m": secondary_m,
        "reposition_distance_m": reposition_m,
        "secondary_distance_with_reposition_m": secondary_m + reposition_m,
        "primary_travel_min": primary_min,
        "secondary_travel_min": secondary_min,
        "reposition_travel_min": reposition_min,
        "vehicle_load_utilization": (sum(utilizations) / len(utilizations)) if utilizations else 0,
        "worker_scheduled_utilization": scheduled / available_total,
        "workload_imbalance_min": imbalance,
        "secondary_completion": _rate(len(waste_moves), secondary_expected),
        **role_metrics,
        "transfer_remaining_kg": remaining,
        "runtime_ms": runtime_ms,
        "violation_count": violation_count,
    }


def _rate(done: int, total: int) -> float:
    if total == 0:
        return 1.0
    return done / total


def _route_totals(problem: Problem, plan: Plan) -> tuple[int, int]:
    grouped: dict[str, list] = {}
    for stop in plan.stops:
        grouped.setdefault(stop.vehicle_id, []).append(stop)
    distance = 0
    minutes = 0
    for vehicle_stops in grouped.values():
        ordered = sorted(vehicle_stops, key=lambda stop: stop.sequence)
        for left, right in zip(ordered, ordered[1:]):
            hop = problem.matrix.get((left.node_id, right.node_id))
            if isinstance(hop, Travel):
                distance += hop.distance_m
                minutes += hop.minutes
    return distance, minutes


def _role_metrics(problem: Problem, plan: Plan) -> dict[str, float | int]:
    """Version 2 role metrics. worker_scheduled_utilization remains the older field-service ratio."""

    tasks = {task.id: task for task in problem.tasks}
    totals: dict[str, dict[str, list[int]]] = {}
    for worker in problem.workers:
        if not worker.available or worker.role == "supervisor":
            continue
        available = max(1, worker.shift_end - worker.shift_start - worker.rest_min)
        field = sorted((row for row in plan.assignments if row.worker_id == worker.id and row.kind == "field"), key=lambda row: row.start_min)
        service = sum(row.end_min - row.start_min for row in field)
        travel = 0
        if field:
            first = tasks.get(field[0].task_id)
            hop = problem.matrix.get((problem.depot_node, first.node_id)) if first else None
            if isinstance(hop, Travel):
                travel += hop.minutes
        for left, right in zip(field, field[1:]):
            left_task = tasks.get(left.task_id)
            right_task = tasks.get(right.task_id)
            if left_task and right_task:
                hop = problem.matrix.get((left_task.node_id, right_task.node_id))
                if isinstance(hop, Travel):
                    travel += hop.minutes
        crew = sum(row.end_min - row.start_min for row in plan.assignments if row.worker_id == worker.id and row.kind == "crew")
        duty = crew if worker.role != "pourakarmika" else service + travel
        bucket = totals.setdefault(worker.role, {"service": [], "travel": [], "crew": [], "duty": [], "available": []})
        bucket["service"].append(service)
        bucket["travel"].append(travel)
        bucket["crew"].append(crew)
        bucket["duty"].append(duty)
        bucket["available"].append(available)
    rendered: dict[str, float | int] = {}
    for role, bucket in totals.items():
        available = sum(bucket["available"]) or 1
        rendered[f"{role}_service_utilization"] = sum(bucket["service"]) / available
        rendered[f"{role}_travel_utilization"] = sum(bucket["travel"]) / available
        rendered[f"{role}_crew_duty_utilization"] = sum(bucket["crew"]) / available
        rendered[f"{role}_scheduled_duty_utilization"] = sum(bucket["duty"]) / available
        rendered[f"{role}_imbalance_min"] = (max(bucket["duty"]) - min(bucket["duty"])) if bucket["duty"] else 0
    return rendered


def _worker_minutes(plan: Plan) -> dict[str, int]:
    totals: dict[str, int] = {}
    for assignment in plan.assignments:
        if assignment.kind != "field":
            continue
        totals[assignment.worker_id] = totals.get(assignment.worker_id, 0) + (assignment.end_min - assignment.start_min)
    return totals
