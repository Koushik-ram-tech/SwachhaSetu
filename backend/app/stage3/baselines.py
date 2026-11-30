from __future__ import annotations

from app.stage3.metrics import metrics_for
from app.stage3.model import Assignment, Plan, Problem, SolveResult, Stop, Unserved, Vehicle
from app.stage3.routing import route_stream
from app.stage3.secondary import schedule_secondary
from app.stage3.model import SecondaryMove
from app.stage3.solve import _crew_assignments, _finish, _fleet_for_streams, _recompute_loads, _without_empty
from app.stage3.validate import validate
from app.stage3.workforce import HELPER_ROLE, assign_crews


def baseline_a(problem: Problem) -> SolveResult:
    """Deterministic fixed order. Labelled synthetic when no historical route exists."""

    started_plan = _fixed_plan(problem)
    return _checked(problem, started_plan, "baseline_a")


def baseline_b(problem: Problem) -> SolveResult:
    """Keep the fixed field assignment and optimize vehicle routes only."""

    fixed = _fixed_plan(problem)
    crew_status, crews, _reason = assign_crews(problem, 2.0)
    if crew_status == "infeasible":
        return _checked(problem, fixed, "baseline_b", "infeasible", "infeasible_problem")
    stops = []
    unserved = list(fixed.unserved)
    for stream, tippers in _fleet_for_streams(problem, crews).items():
        tasks = [task for task in problem.tasks if task.kind == "collection" and task.stream == stream]
        status, stream_stops, missed = route_stream(problem, tasks, tippers, 3.0)
        if status == "infeasible":
            return _checked(problem, Plan(assignments=fixed.assignments, unserved=fixed.unserved), "baseline_b", "infeasible", "infeasible_problem")
        stops.extend(_without_empty(stream_stops))
        unserved.extend(Unserved(task_id, reason) for task_id, reason in missed)
    _recompute_loads(problem, stops)
    secondary_status, moves, missed_loads = schedule_secondary(problem, stops, crews, 2.0)
    plan = Plan(
        assignments=[row for row in fixed.assignments if row.kind == "field"] + _crew_assignments(stops, crews),
        stops=stops,
        secondary=moves,
        unserved=unserved + [Unserved(task_id, reason) for task_id, reason in missed_loads],
        crews=crews,
    )
    if secondary_status == "infeasible":
        return _checked(problem, plan, "baseline_b", "infeasible", "infeasible_problem")
    return _checked(problem, plan, "baseline_b")


def _fixed_plan(problem: Problem) -> Plan:
    """Earliest feasible assignment in identifier order. Mandatory tasks are not deleted."""

    workers = [worker for worker in problem.workers if worker.available and worker.role == "pourakarmika"]
    free_at = {worker.id: worker.release_min for worker in workers}
    assignments = []
    unserved = []
    for task in sorted((task for task in problem.tasks if task.kind in {"sweep", "cleanup"}), key=lambda item: item.id):
        chosen = []
        for worker in workers:
            hop = problem.matrix.get((problem.depot_node, task.node_id))
            if hop is None:
                continue
            start = max(task.window_start, worker.shift_start, free_at[worker.id] + hop.minutes)
            end = start + task.service_min
            if end + worker.rest_min <= min(task.window_end, worker.shift_end) and worker.id not in {item.id for item in chosen}:
                chosen.append(worker)
            if len(chosen) == task.team_size:
                break
        if len(chosen) < task.team_size:
            unserved.append(Unserved(task.id, "insufficient_workers"))
            continue
        start = max(max(worker.release_min for worker in chosen), task.window_start)
        # Recompute a common start.
        hop = problem.matrix[(problem.depot_node, task.node_id)]
        start = max(task.window_start, max(free_at[worker.id] + hop.minutes for worker in chosen))
        end = start + task.service_min
        for worker in chosen:
            assignments.append(Assignment(worker.id, task.id, start, end, "field"))
            free_at[worker.id] = end
    vehicles = [vehicle for vehicle in problem.vehicles if vehicle.available and vehicle.category == "auto_tipper"]
    stops = []
    loads: dict[str, int] = {}
    cursor = {vehicle.id: 0 for vehicle in vehicles}
    sequence = {vehicle.id: 0 for vehicle in vehicles}
    vehicle_index = 0
    for task in sorted((task for task in problem.tasks if task.kind == "collection"), key=lambda item: item.id):
        placed = False
        for _offset in range(len(vehicles)):
            vehicle = vehicles[(vehicle_index + _offset) % len(vehicles)] if vehicles else None
            if vehicle is None or task.stream not in vehicle.streams or task.demand_kg is None:
                continue
            if loads.get(vehicle.id, vehicle.initial_load_kg) + task.demand_kg > vehicle.capacity_kg:
                continue
            _append_collection(problem, stops, cursor, sequence, loads, vehicle, task)
            placed = True
            vehicle_index = (vehicle_index + _offset) % len(vehicles)
            break
        if not placed:
            unserved.append(Unserved(task.id, "vehicle_unavailable" if task.mandatory else "optional_omitted"))
    for vehicle in vehicles:
        if any(stop.vehicle_id == vehicle.id and stop.kind == "collection" for stop in stops):
            _append_unload(problem, stops, cursor, sequence, vehicle)
    crews, moves = _fixed_support(problem, stops)
    assignments.extend(_crew_assignments(stops, crews))
    return Plan(assignments=assignments, stops=stops, secondary=moves, unserved=unserved, crews=crews)


def _append_collection(problem, stops, cursor, sequence, loads, vehicle: Vehicle, task) -> None:
    hop = problem.matrix[(vehicle.start_node if sequence[vehicle.id] == 0 else stops[-1].node_id, task.node_id)]
    # Use the previous stop of this vehicle.
    previous = [stop for stop in stops if stop.vehicle_id == vehicle.id]
    origin = previous[-1].node_id if previous else vehicle.start_node
    depart = previous[-1].depart_min if previous else 0
    hop = problem.matrix[(origin, task.node_id)]
    arrive = depart + hop.minutes
    loads[vehicle.id] = loads.get(vehicle.id, vehicle.initial_load_kg) + (task.demand_kg or 0)
    stops.append(Stop(vehicle.id, sequence[vehicle.id], task.node_id, task.id, "collection", arrive, arrive + task.service_min, loads[vehicle.id], task.stream))
    if sequence[vehicle.id] == 0:
        stops.insert(len(stops) - 1, Stop(vehicle.id, 0, vehicle.start_node, None, "start", 0, 0, vehicle.initial_load_kg, None))
        stops[-1].sequence = 1
        sequence[vehicle.id] = 2
    else:
        sequence[vehicle.id] += 1
    cursor[vehicle.id] = arrive + task.service_min


def _append_unload(problem, stops, cursor, sequence, vehicle: Vehicle) -> None:
    previous = [stop for stop in stops if stop.vehicle_id == vehicle.id][-1]
    hop = problem.matrix[(previous.node_id, problem.transfer_node)]
    arrive = previous.depart_min + hop.minutes
    stops.append(Stop(vehicle.id, sequence[vehicle.id], problem.transfer_node, None, "unload", arrive, arrive + problem.unload_min, 0, previous.stream))


def _fixed_support(problem: Problem, stops: list[Stop]) -> tuple[list[tuple[str, str, str]], list[SecondaryMove]]:
    """First available qualified crew and one compactor trip per unloaded stream."""

    used = {stop.vehicle_id for stop in stops if stop.kind == "collection"}
    crews: list[tuple[str, str, str]] = []
    taken: set[str] = set()
    for vehicle in problem.vehicles:
        if not vehicle.available:
            continue
        if vehicle.category == "auto_tipper" and vehicle.id not in used:
            continue
        if vehicle.category == "compactor" and not any(stop.kind == "unload" for stop in stops):
            continue
        driver = next((worker for worker in problem.workers if worker.available and worker.role == vehicle.driver_role and worker.id not in taken), None)
        if driver is None:
            continue
        taken.add(driver.id)
        crews.append((vehicle.id, driver.id, "driver"))
        helpers = [worker for worker in problem.workers if worker.available and worker.role == HELPER_ROLE.get(vehicle.category, "") and worker.id not in taken]
        for helper in helpers[: vehicle.helper_count]:
            taken.add(helper.id)
            crews.append((vehicle.id, helper.id, "helper"))
    moves: list[SecondaryMove] = []
    compactor = next((vehicle for vehicle in problem.vehicles if vehicle.available and vehicle.category == "compactor"), None)
    hop = problem.matrix.get((problem.transfer_node, problem.facility_node))
    if compactor is not None and hop is not None:
        for stop in stops:
            if stop.kind != "unload" or not stop.stream:
                continue
            source_load = 0
            for earlier in stops:
                if earlier.vehicle_id == stop.vehicle_id and earlier.kind == "collection" and earlier.stream == stop.stream:
                    source_load = earlier.load_after_kg
            if source_load <= 0 or source_load > compactor.capacity_kg or stop.stream not in compactor.streams:
                continue
            start = stop.depart_min
            moves.append(
                SecondaryMove(compactor.id, stop.vehicle_id, stop.stream, source_load, start, start, start + hop.minutes + problem.unload_min, problem.transfer_node, problem.facility_node)
            )
    return crews, moves


def _checked(problem, plan: Plan, method: str, solver_status: str = "feasible", forced: str | None = None) -> SolveResult:
    if forced:
        started = __import__("time").perf_counter()
        return _finish(problem, solver_status, forced, plan, [], started, method, [method])
    outcome, violations = validate(problem, plan)
    started = __import__("time").perf_counter()
    return _finish(problem, solver_status, outcome, plan, violations, started, method, [f"{method} synthetic fixed order" if method == "baseline_a" else method])
