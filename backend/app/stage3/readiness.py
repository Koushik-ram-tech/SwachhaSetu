from __future__ import annotations

from app.stage3.model import Problem, Travel


def readiness_errors(problem: Problem) -> list[dict[str, str]]:
    """Missing demand and missing travel stay missing. They are not treated as zero."""

    errors: list[dict[str, str]] = []
    for task in problem.tasks:
        if task.kind == "collection":
            if task.demand_kg is None:
                errors.append({"code": "missing_demand", "task_id": task.id, "detail": "Collection demand was not generated."})
            elif task.demand_kg < 0:
                errors.append({"code": "invalid_demand", "task_id": task.id, "detail": "Demand cannot be negative."})
        if not task.node_id:
            errors.append({"code": "missing_coordinates", "task_id": task.id, "detail": "The task has no research location."})
            continue
        hop = problem.matrix.get((problem.depot_node, task.node_id))
        if not isinstance(hop, Travel) and task.kind in {"collection", "sweep", "cleanup"}:
            errors.append({
                "code": "unreachable_location",
                "task_id": task.id,
                "detail": "No directed road path exists from the depot. Travel cost was not replaced with a penalty.",
            })
    for vehicle in problem.vehicles:
        if vehicle.capacity_kg < 0 or vehicle.initial_load_kg < 0:
            errors.append({"code": "invalid_capacity", "task_id": vehicle.id, "detail": "Capacity and load must be non-negative."})
        if vehicle.initial_load_kg > vehicle.capacity_kg:
            errors.append({"code": "initial_load_exceeds_capacity", "task_id": vehicle.id, "detail": "Initial load is above capacity."})
    return errors
