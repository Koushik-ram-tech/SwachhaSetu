from __future__ import annotations

from itertools import permutations

from app.stage3.model import Assignment, Problem, SecondaryMove, Stop, Travel, Vehicle


def schedule_secondary(
    problem: Problem,
    stops: list[Stop],
    crews: list[tuple[str, str, str]],
    time_limit_s: float,
) -> tuple[str, list[SecondaryMove], list[tuple[str, str]]]:
    """Sequence compactor trips from the vehicle's real location. Small cases are enumerated."""

    del time_limit_s
    loads = _loads(problem, stops) + list(problem.pending_loads)
    if not loads:
        return "feasible", [], []
    crewed = {vehicle_id for vehicle_id, _worker, _role in crews}
    compactors = [
        vehicle
        for vehicle in problem.vehicles
        if vehicle.available and vehicle.category == "compactor" and vehicle.id in crewed and _can_haul(problem, vehicle)
    ]
    if not compactors:
        missed = [(load[0], "no_compatible_compactor") for load in loads]
        return ("infeasible" if problem.secondary_mandatory else "feasible"), [], missed
    if len(loads) > 4 or len(compactors) > 2:
        return _greedy(problem, compactors, loads)
    best: list[SecondaryMove] | None = None
    for assignment in _assignments(len(loads), len(compactors)):
        placed: list[SecondaryMove] = []
        possible = True
        for vehicle_index, vehicle in enumerate(compactors):
            chosen = [loads[index] for index, owner in enumerate(assignment) if owner == vehicle_index]
            sequence = _first_feasible_order(problem, vehicle, chosen)
            if sequence is None:
                possible = False
                break
            placed.extend(sequence)
        if possible and (best is None or _distance(placed) < _distance(best)):
            best = placed
    if best is None:
        missed = [(load[0], "no_compatible_compactor") for load in loads]
        return ("infeasible" if problem.secondary_mandatory else "feasible"), [], missed
    served = {move.source_vehicle_id + "-" + move.stream for move in best}
    missed = [(load[0], "deferred_shift") for load in loads if load[0] not in served and not problem.secondary_mandatory]
    return "feasible", best, missed


def compactor_duty(problem: Problem, moves: list[SecondaryMove], crews: list[tuple[str, str, str]]) -> list[Assignment]:
    rows: list[Assignment] = []
    for vehicle_id, worker_id, _role in crews:
        vehicle_moves = [move for move in moves if move.vehicle_id == vehicle_id and move.quantity_kg > 0]
        if not vehicle_moves:
            continue
        start = min(move.start_min - move.reposition_minutes for move in vehicle_moves)
        end = max(move.end_min for move in vehicle_moves)
        if problem.require_compactor_return:
            vehicle = next(item for item in problem.vehicles if item.id == vehicle_id)
            hop = problem.matrix.get((problem.facility_node, vehicle.end_node))
            if isinstance(hop, Travel):
                end += hop.minutes
        rows.append(Assignment(worker_id, vehicle_id, max(0, start), end, "crew"))
    return rows


def _assignments(load_count: int, vehicle_count: int):
    if load_count == 0:
        yield tuple()
        return
    for owner in range(vehicle_count):
        if load_count == 1:
            yield (owner,)
            continue
        for rest in _assignments(load_count - 1, vehicle_count):
            yield (owner, *rest)


def _first_feasible_order(problem: Problem, vehicle: Vehicle, loads: list[tuple]) -> list[SecondaryMove] | None:
    if not loads:
        return []
    compatible = [load for load in loads if load[2] in vehicle.streams and load[2] in problem.facility_streams and load[3] <= vehicle.capacity_kg]
    if len(compatible) != len(loads):
        return None
    for order in permutations(compatible):
        placed = _place(problem, vehicle, order)
        if placed is not None:
            return placed
    return None


def _place(problem: Problem, vehicle: Vehicle, order: tuple) -> list[SecondaryMove] | None:
    from app.stage3.routing import vehicle_shift_end

    location = vehicle.start_node
    clock = 0
    horizon = min(problem.facility_open[1], vehicle_shift_end(problem, vehicle))
    moves: list[SecondaryMove] = []
    loaded = problem.matrix.get((problem.transfer_node, problem.facility_node))
    if not isinstance(loaded, Travel):
        return None
    for load_id, source_id, stream, quantity, available in order:
        hop = problem.matrix.get((location, problem.transfer_node))
        if not isinstance(hop, Travel):
            return None
        start = max(available, clock + hop.minutes, problem.facility_open[0])
        end = start + problem.load_min + loaded.minutes + problem.unload_min
        if end > horizon or end > problem.facility_open[1]:
            return None
        moves.append(
            SecondaryMove(
                vehicle.id,
                source_id,
                stream,
                quantity,
                available,
                start,
                end,
                problem.transfer_node,
                problem.facility_node,
                location,
                hop.minutes,
                hop.distance_m,
            )
        )
        location = problem.facility_node
        clock = end
    if problem.require_compactor_return:
        back = problem.matrix.get((problem.facility_node, vehicle.end_node))
        if not isinstance(back, Travel) or clock + back.minutes > horizon:
            return None
    return moves


def _greedy(problem: Problem, compactors: list[Vehicle], loads: list[tuple]):
    remaining = list(loads)
    moves: list[SecondaryMove] = []
    for vehicle in compactors:
        sequence = _first_feasible_order(problem, vehicle, remaining)
        if not sequence:
            continue
        moves.extend(sequence)
        taken = {move.source_vehicle_id + "-" + move.stream for move in sequence}
        remaining = [load for load in remaining if load[0] not in taken]
    if remaining and problem.secondary_mandatory:
        return "no_solution_found", moves, [(load[0], "no_compatible_compactor") for load in remaining]
    return "feasible", moves, [(load[0], "deferred_shift") for load in remaining]


def _distance(moves: list[SecondaryMove]) -> int:
    return sum(move.reposition_distance_m for move in moves)


def _can_haul(problem: Problem, vehicle: Vehicle) -> bool:
    return isinstance(problem.matrix.get((vehicle.start_node, problem.transfer_node)), Travel) and isinstance(
        problem.matrix.get((problem.transfer_node, problem.facility_node)), Travel
    )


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
            if stop.kind in {"collection", "cleanup"} and stop.task_id:
                task = tasks.get(stop.task_id)
                if task and task.demand_kg:
                    collected[task.stream or ""] = collected.get(task.stream or "", 0) + task.demand_kg
            if stop.kind == "unload":
                available = stop.depart_min
        for stream, quantity in collected.items():
            if quantity > 0:
                loads.append((f"{vehicle_id}-{stream}", vehicle_id, stream, quantity, available))
    return loads
