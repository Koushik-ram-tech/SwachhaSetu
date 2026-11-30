from __future__ import annotations

from ortools.sat.python import cp_model

from app.stage3.model import Problem, SecondaryMove, Stop, Travel


def schedule_secondary(
    problem: Problem,
    stops: list[Stop],
    crews: list[tuple[str, str, str]],
    time_limit_s: float,
) -> tuple[str, list[SecondaryMove], list[tuple[str, str]]]:
    loads = _loads(problem, stops)
    if not loads:
        return "feasible", [], []
    crewed = {vehicle_id for vehicle_id, _worker, _role in crews}
    compactors = [
        vehicle
        for vehicle in problem.vehicles
        if vehicle.available and vehicle.category == "compactor" and vehicle.id in crewed
    ]
    if not compactors:
        reason = "no_compatible_compactor"
        return ("infeasible" if problem.secondary_mandatory else "feasible"), [], [(load_id, reason) for load_id, *_rest in loads]
    model = cp_model.CpModel()
    choice: dict[tuple[int, str], cp_model.IntVar] = {}
    starts: dict[tuple[int, str], cp_model.IntVar] = {}
    ends: dict[tuple[int, str], cp_model.IntVar] = {}
    intervals: dict[str, list] = {vehicle.id: [] for vehicle in compactors}
    horizon = problem.facility_open[1]
    for index, (load_id, source_id, stream, quantity, available) in enumerate(loads):
        options = []
        for vehicle in compactors:
            if stream not in vehicle.streams or stream not in problem.facility_streams or quantity > vehicle.capacity_kg:
                continue
            hop = problem.matrix.get((problem.transfer_node, problem.facility_node))
            if not isinstance(hop, Travel):
                continue
            var = model.new_bool_var(f"sec-{index}-{vehicle.id}")
            start = model.new_int_var(available, horizon, f"ss-{index}-{vehicle.id}")
            end = model.new_int_var(available, horizon, f"se-{index}-{vehicle.id}")
            choice[(index, vehicle.id)] = var
            starts[(index, vehicle.id)] = start
            ends[(index, vehicle.id)] = end
            duration = hop.minutes + problem.unload_min
            model.add(end == start + duration).only_enforce_if(var)
            model.add(end <= problem.facility_open[1]).only_enforce_if(var)
            intervals[vehicle.id].append(model.new_optional_interval_var(start, duration, end, var, f"si-{index}-{vehicle.id}"))
            options.append(var)
        if problem.secondary_mandatory:
            model.add(sum(options) == 1)
        else:
            model.add(sum(options) <= 1)
    for vehicle in compactors:
        if intervals[vehicle.id]:
            model.add_no_overlap(intervals[vehicle.id])
        selected = [(index, var) for (index, vehicle_id), var in choice.items() if vehicle_id == vehicle.id]
        quantities = []
        for index, var in selected:
            quantities.append(loads[index][3] * var) if False else None
            # capacity of one trip: each load already checked against capacity; sequential trips don't stack.
        del quantities
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    status = solver.solve(model)
    if status == cp_model.INFEASIBLE:
        return "infeasible", [], [(load_id, "no_compatible_compactor") for load_id, *_rest in loads]
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return "time_limit" if status == cp_model.UNKNOWN else "execution_failure", [], []
    moves: list[SecondaryMove] = []
    served: set[int] = set()
    hop = problem.matrix.get((problem.transfer_node, problem.facility_node))
    travel = hop.minutes if isinstance(hop, Travel) else 0
    for (index, vehicle_id), var in choice.items():
        if solver.value(var) != 1:
            continue
        load_id, source_id, stream, quantity, available = loads[index]
        start = int(solver.value(starts[(index, vehicle_id)]))
        moves.append(
            SecondaryMove(
                vehicle_id,
                source_id,
                stream,
                quantity,
                available,
                start,
                start + travel + problem.unload_min,
                problem.transfer_node,
                problem.facility_node,
            )
        )
        served.add(index)
    missed = [(loads[index][0], "optional_omitted") for index in range(len(loads)) if index not in served]
    if missed and problem.secondary_mandatory:
        return "infeasible", moves, missed
    name = "optimal" if status == cp_model.OPTIMAL else "feasible"
    return name, moves, missed


def _loads(problem: Problem, stops: list[Stop]) -> list[tuple[str, str, str, int, int]]:
    grouped: dict[str, list[Stop]] = {}
    for stop in stops:
        grouped.setdefault(stop.vehicle_id, []).append(stop)
    loads = []
    tasks = {task.id: task for task in problem.tasks}
    for vehicle_id, vehicle_stops in grouped.items():
        ordered = sorted(vehicle_stops, key=lambda stop: stop.sequence)
        collected: dict[str, int] = {}
        available = 0
        for stop in ordered:
            if stop.kind == "collection" and stop.task_id:
                task = tasks[stop.task_id]
                if task.demand_kg:
                    collected[task.stream or ""] = collected.get(task.stream or "", 0) + task.demand_kg
            if stop.kind == "unload":
                available = stop.depart_min
        for stream, quantity in collected.items():
            if quantity > 0:
                loads.append((f"{vehicle_id}-{stream}", vehicle_id, stream, quantity, available))
    return loads
