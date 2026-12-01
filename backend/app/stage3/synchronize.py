from __future__ import annotations

from app.stage3.model import Assignment, Problem, Stop, Task, Travel, Vehicle, Worker
from app.stage3.routing import vehicle_shift_end


def synchronize(
    problem: Problem,
    crews: list[tuple[str, str, str]],
    field: list[Assignment],
    stops: list[Stop],
) -> tuple[str, list[Assignment], list[Stop], list[tuple[str, str]]]:
    """Insert a cleanup that needs a vehicle into a real route and cover that interval."""

    cleanups = [task for task in problem.tasks if task.kind == "cleanup" and task.vehicle_category]
    if not cleanups:
        return "feasible", field, stops, []
    unserved: list[tuple[str, str]] = []
    for task in cleanups:
        if _insert(problem, crews, field, stops, task):
            continue
        reason = _reason(problem, crews, field, task)
        unserved.append((task.id, reason))
        if task.mandatory:
            return "infeasible", field, stops, unserved
    return "feasible", field, stops, unserved


def _insert(problem: Problem, crews, field: list[Assignment], stops: list[Stop], task: Task) -> bool:
    crewed = {vehicle_id for vehicle_id, _worker, _role in crews}
    vehicles = [
        vehicle
        for vehicle in problem.vehicles
        if vehicle.available and vehicle.id in crewed and vehicle.category == task.vehicle_category and _stream_ok(vehicle, task)
    ]
    grouped: dict[str, list[Stop]] = {}
    for stop in stops:
        grouped.setdefault(stop.vehicle_id, []).append(stop)
    for vehicle in vehicles:
        route = sorted(grouped.get(vehicle.id, []), key=lambda stop: stop.sequence)
        if not route:
            built = _fresh_route(problem, vehicle, task)
            team = None if built is None else _team(problem, crews, field, task, built[1].arrive_min, built[1].depart_min)
            if built is not None and team is not None:
                stops.extend(built)
                field.extend(team)
                return True
            continue
        for index in range(1, len(route)):
            placed = _gap(problem, vehicle, route, index, task)
            if placed is None:
                continue
            arrive, depart, delay = placed
            team = _team(problem, crews, field, task, arrive, depart)
            if team is None:
                continue
            _apply_gap(stops, route, index, task, vehicle, arrive, depart, delay)
            field.extend(team)
            return True
    return False


def _fresh_route(problem: Problem, vehicle: Vehicle, task: Task) -> list[Stop] | None:
    inbound = problem.matrix.get((vehicle.start_node, task.node_id))
    outbound = problem.matrix.get((task.node_id, problem.transfer_node))
    if not isinstance(inbound, Travel) or not isinstance(outbound, Travel):
        return None
    arrive = max(task.window_start, inbound.minutes)
    depart = arrive + task.service_min
    if depart > task.window_end:
        return None
    unload_arrive = depart + outbound.minutes
    unload_depart = unload_arrive + problem.unload_min
    if unload_depart > vehicle_shift_end(problem, vehicle):
        return None
    demand = task.demand_kg or 0
    if vehicle.initial_load_kg + demand > vehicle.capacity_kg:
        return None
    return [
        Stop(vehicle.id, 0, vehicle.start_node, None, "start", 0, 0, vehicle.initial_load_kg, None),
        Stop(vehicle.id, 1, task.node_id, task.id, "cleanup", arrive, depart, vehicle.initial_load_kg + demand, task.stream),
        Stop(vehicle.id, 2, problem.transfer_node, None, "unload", unload_arrive, unload_depart, 0, task.stream),
    ]


def _gap(problem: Problem, vehicle: Vehicle, route: list[Stop], index: int, task: Task) -> tuple[int, int, int] | None:
    previous = route[index - 1]
    nxt = route[index]
    inbound = problem.matrix.get((previous.node_id, task.node_id))
    outbound = problem.matrix.get((task.node_id, nxt.node_id))
    if not isinstance(inbound, Travel) or not isinstance(outbound, Travel):
        return None
    arrive = max(task.window_start, previous.depart_min + inbound.minutes)
    depart = arrive + task.service_min
    if depart > task.window_end or arrive < previous.depart_min + inbound.minutes:
        return None
    delay = max(0, depart + outbound.minutes - nxt.arrive_min)
    if route[-1].depart_min + delay > vehicle_shift_end(problem, vehicle):
        return None
    for stop in route[index:]:
        if stop.task_id is None:
            continue
        follower = next(item for item in problem.tasks if item.id == stop.task_id)
        if stop.arrive_min + delay + follower.service_min > follower.window_end:
            return None
    if not _load_fits(problem, vehicle, route, index, task):
        return None
    return arrive, depart, delay


def _apply_gap(stops: list[Stop], route: list[Stop], index: int, task: Task, vehicle: Vehicle, arrive: int, depart: int, delay: int) -> None:
    for stop in route[index:]:
        stop.arrive_min += delay
        stop.depart_min += delay
        stop.sequence += 1
    added = Stop(vehicle.id, index, task.node_id, task.id, "cleanup", arrive, depart, 0, task.stream)
    route.insert(index, added)
    stops.append(added)
    for sequence, stop in enumerate(route):
        stop.sequence = sequence


def _load_fits(problem: Problem, vehicle: Vehicle, route: list[Stop], index: int, task: Task) -> bool:
    demand = task.demand_kg or 0
    load = vehicle.initial_load_kg
    tasks = {item.id: item for item in problem.tasks}
    for stop in route[:index]:
        if stop.kind in {"collection", "cleanup"} and stop.task_id:
            item = tasks[stop.task_id]
            load += item.demand_kg or 0
        if stop.kind == "unload":
            load = 0
    return load + demand <= vehicle.capacity_kg


def _team(problem: Problem, crews, field: list[Assignment], task: Task, arrive: int, depart: int) -> list[Assignment] | None:
    busy = {worker_id for _vehicle, worker_id, _role in crews}
    chosen: list[Worker] = []
    for worker in problem.workers:
        if not worker.available or worker.role != "pourakarmika" or worker.id in busy:
            continue
        if _overlaps(field, worker.id, arrive, depart):
            continue
        origin, ready = _ready(problem, field, worker, arrive)
        hop = problem.matrix.get((origin, task.node_id))
        if not isinstance(hop, Travel) or ready + hop.minutes > arrive:
            continue
        if depart + worker.rest_min > worker.shift_end or arrive < worker.shift_start:
            continue
        chosen.append(worker)
        if len(chosen) == task.team_size:
            return [Assignment(worker.id, task.id, arrive, depart, "field") for worker in chosen]
    return None


def _overlaps(field: list[Assignment], worker_id: str, arrive: int, depart: int) -> bool:
    return any(row.worker_id == worker_id and row.start_min < depart and arrive < row.end_min for row in field)


def _ready(problem: Problem, field: list[Assignment], worker: Worker, arrive: int) -> tuple[str, int]:
    earlier = [row for row in field if row.worker_id == worker.id and row.end_min <= arrive]
    if not earlier:
        return problem.depot_node, worker.release_min
    previous = max(earlier, key=lambda row: row.end_min)
    task = next(item for item in problem.tasks if item.id == previous.task_id)
    return task.node_id, previous.end_min


def _stream_ok(vehicle: Vehicle, task: Task) -> bool:
    return task.stream is None or task.stream in vehicle.streams


def _reason(problem: Problem, crews, field: list[Assignment], task: Task) -> str:
    crewed = {vehicle_id for vehicle_id, _worker, _role in crews}
    vehicles = [vehicle for vehicle in problem.vehicles if vehicle.available and vehicle.id in crewed and vehicle.category == task.vehicle_category and _stream_ok(vehicle, task)]
    workers = [worker for worker in problem.workers if worker.available and worker.role == "pourakarmika" and worker.id not in {worker_id for _v, worker_id, _r in crews}]
    if not vehicles:
        return "vehicle_unavailable"
    if len(workers) < task.team_size:
        return "insufficient_workers"
    return "no_synchronized_window"
