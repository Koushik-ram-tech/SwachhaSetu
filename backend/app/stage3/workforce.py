from __future__ import annotations

from ortools.sat.python import cp_model

from app.stage3.model import Assignment, Problem, Task, Travel, Worker


HELPER_ROLE = {"auto_tipper": "auto_tipper_helper", "compactor": "compactor_helper"}


def assign_crews(problem: Problem, time_limit_s: float) -> tuple[str, list[tuple[str, str, str]], str | None]:
    """CP-SAT crew formation. A person is on at most one vehicle."""

    vehicles = [vehicle for vehicle in problem.vehicles if vehicle.available]
    workers = [worker for worker in problem.workers if worker.available and worker.role != "supervisor"]
    if not vehicles:
        return "feasible", [], None
    model = cp_model.CpModel()
    used: dict[str, cp_model.IntVar] = {}
    choice: dict[tuple[str, str, str], cp_model.IntVar] = {}
    for vehicle in vehicles:
        used[vehicle.id] = model.new_bool_var(f"use-{vehicle.id}")
        drivers = [worker for worker in workers if worker.role == vehicle.driver_role]
        helpers = [worker for worker in workers if worker.role == HELPER_ROLE.get(vehicle.category, "")]
        driver_vars = []
        for worker in drivers:
            var = model.new_bool_var(f"d-{vehicle.id}-{worker.id}")
            choice[(vehicle.id, worker.id, "driver")] = var
            driver_vars.append(var)
        helper_vars = []
        for worker in helpers:
            var = model.new_bool_var(f"h-{vehicle.id}-{worker.id}")
            choice[(vehicle.id, worker.id, "helper")] = var
            helper_vars.append(var)
        model.add(sum(driver_vars) == 1).only_enforce_if(used[vehicle.id])
        model.add(sum(driver_vars) == 0).only_enforce_if(used[vehicle.id].negated())
        model.add(sum(helper_vars) == vehicle.helper_count).only_enforce_if(used[vehicle.id])
        model.add(sum(helper_vars) == 0).only_enforce_if(used[vehicle.id].negated())
    for worker in workers:
        seated = [var for ( _vehicle, worker_id, _role), var in choice.items() if worker_id == worker.id]
        if seated:
            model.add(sum(seated) <= 1)
    for category in {vehicle.category for vehicle in vehicles}:
        needed = any(task.mandatory and task.vehicle_category == category for task in problem.tasks)
        if category == "auto_tipper" and any(task.mandatory and task.kind == "collection" for task in problem.tasks):
            needed = True
        if category == "compactor" and problem.secondary_mandatory and any(task.mandatory and task.kind == "collection" for task in problem.tasks):
            needed = True
        picked = [used[vehicle.id] for vehicle in vehicles if vehicle.category == category]
        if needed and picked:
            model.add(sum(picked) >= 1)
    model.maximize(sum(used.values()))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    status = solver.solve(model)
    if status == cp_model.INFEASIBLE:
        return "infeasible", [], "no_feasible_crew"
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return "time_limit" if status == cp_model.UNKNOWN else "execution_failure", [], "crew_solver_stopped"
    crews: list[tuple[str, str, str]] = []
    for (vehicle_id, worker_id, role), var in choice.items():
        if solver.value(var) == 1:
            crews.append((vehicle_id, worker_id, role))
    return "optimal" if status == cp_model.OPTIMAL else "feasible", crews, None


def assign_field_workers(
    problem: Problem,
    crews: list[tuple[str, str, str]],
    time_limit_s: float,
    booked: list[Assignment] | None = None,
) -> tuple[str, list[Assignment], list[tuple[str, str]]]:
    """CP-SAT assignment of sanitation workers. Supervisors and vehicle crews are excluded."""

    busy = {worker_id for _vehicle, worker_id, _role in crews}
    workers = [
        worker
        for worker in problem.workers
        if worker.available and worker.role == "pourakarmika" and worker.id not in busy
    ]
    tasks = [task for task in problem.tasks if task.kind in {"sweep", "cleanup"} and not task.vehicle_category]
    if not tasks:
        return "feasible", [], []
    model = cp_model.CpModel()
    present: dict[tuple[str, str], cp_model.IntVar] = {}
    starts: dict[tuple[str, str], cp_model.IntVar] = {}
    ends: dict[tuple[str, str], cp_model.IntVar] = {}
    intervals: dict[str, list[cp_model.IntervalVar]] = {worker.id: [] for worker in workers}
    do_task: dict[str, cp_model.IntVar] = {}
    for task in tasks:
        do_task[task.id] = model.new_bool_var(f"do-{task.id}")
        shared = model.new_int_var(task.window_start, task.window_end, f"shared-{task.id}")
        candidates = [worker for worker in workers if _worker_can_reach(problem, worker, task)]
        for worker in candidates:
            var = model.new_bool_var(f"p-{worker.id}-{task.id}")
            present[(worker.id, task.id)] = var
            start = model.new_int_var(task.window_start, task.window_end, f"s-{worker.id}-{task.id}")
            end = model.new_int_var(task.window_start, task.window_end, f"e-{worker.id}-{task.id}")
            starts[(worker.id, task.id)] = start
            ends[(worker.id, task.id)] = end
            travel = _travel_minutes(problem, problem.depot_node, task.node_id)
            earliest = max(task.window_start, worker.shift_start, worker.release_min + travel)
            model.add(start >= earliest).only_enforce_if(var)
            model.add(start == shared).only_enforce_if(var)
            model.add(end == start + task.service_min).only_enforce_if(var)
            model.add(end + worker.rest_min <= min(task.window_end, worker.shift_end)).only_enforce_if(var)
            intervals[worker.id].append(model.new_optional_interval_var(start, task.service_min, end, var, f"i-{worker.id}-{task.id}"))
        chosen = [present[(worker.id, task.id)] for worker in candidates if (worker.id, task.id) in present]
        if task.mandatory:
            model.add(do_task[task.id] == 1)
        model.add(sum(chosen) == task.team_size).only_enforce_if(do_task[task.id])
        model.add(sum(chosen) == 0).only_enforce_if(do_task[task.id].negated())
    nodes = {task.id: task.node_id for task in problem.tasks}
    for row in booked or []:
        if row.worker_id not in intervals or row.end_min <= row.start_min:
            continue
        intervals[row.worker_id].append(
            model.new_fixed_size_interval_var(row.start_min, row.end_min - row.start_min, f"booked-{row.worker_id}-{row.task_id}")
        )
        node = nodes.get(row.task_id)
        if node is None:
            continue
        for task in tasks:
            if (row.worker_id, task.id) not in present:
                continue
            before = model.new_bool_var(f"book-{row.worker_id}-{task.id}")
            chosen = present[(row.worker_id, task.id)]
            model.add(starts[(row.worker_id, task.id)] >= row.end_min + _travel_minutes(problem, node, task.node_id)).only_enforce_if([chosen, before])
            model.add(ends[(row.worker_id, task.id)] + _travel_minutes(problem, task.node_id, node) <= row.start_min).only_enforce_if([chosen, before.negated()])
    for worker in workers:
        if intervals[worker.id]:
            model.add_no_overlap(intervals[worker.id])
        _order_pairs(model, problem, worker, tasks, present, starts, ends)
    optional_penalty = []
    for task in tasks:
        if not task.mandatory:
            optional_penalty.append(do_task[task.id])
    horizon = max((worker.shift_end for worker in workers), default=0)
    makespan = model.new_int_var(0, max(horizon, 1), "makespan")
    for (_worker, _task), end in ends.items():
        model.add(makespan >= end)
    model.minimize((len(tasks) - sum(do_task.values())) * 1000 + makespan)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    status = solver.solve(model)
    if status == cp_model.INFEASIBLE:
        return "infeasible", [], []
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return "time_limit" if status == cp_model.UNKNOWN else "execution_failure", [], []
    assignments: list[Assignment] = []
    unserved: list[tuple[str, str]] = []
    for task in tasks:
        if solver.value(do_task[task.id]) == 0:
            reason = "insufficient_workers" if task.team_size > len(workers) else "no_synchronized_window"
            unserved.append((task.id, reason))
            continue
        for worker in workers:
            var = present.get((worker.id, task.id))
            if var is not None and solver.value(var) == 1:
                assignments.append(
                    Assignment(
                        worker.id,
                        task.id,
                        int(solver.value(starts[(worker.id, task.id)])),
                        int(solver.value(ends[(worker.id, task.id)])),
                        "field",
                    )
                )
    name = "optimal" if status == cp_model.OPTIMAL else "feasible"
    return name, assignments, unserved


def _worker_can_reach(problem: Problem, worker: Worker, task: Task) -> bool:
    if worker.release_min >= worker.shift_end:
        return False
    return isinstance(problem.matrix.get((problem.depot_node, task.node_id)), Travel)


def _travel_minutes(problem: Problem, origin: str, destination: str) -> int:
    hop = problem.matrix.get((origin, destination))
    return hop.minutes if isinstance(hop, Travel) else 0


def _order_pairs(model, problem: Problem, worker: Worker, tasks: list[Task], present, starts, ends) -> None:
    reachable = [task for task in tasks if (worker.id, task.id) in present]
    for left_index, left in enumerate(reachable):
        for right in reachable[left_index + 1 :]:
            order = model.new_bool_var(f"ord-{worker.id}-{left.id}-{right.id}")
            both = [present[(worker.id, left.id)], present[(worker.id, right.id)]]
            left_to_right = _travel_minutes(problem, left.node_id, right.node_id)
            right_to_left = _travel_minutes(problem, right.node_id, left.node_id)
            model.add(starts[(worker.id, right.id)] >= ends[(worker.id, left.id)] + left_to_right).only_enforce_if([*both, order])
            model.add(starts[(worker.id, left.id)] >= ends[(worker.id, right.id)] + right_to_left).only_enforce_if([*both, order.negated()])
