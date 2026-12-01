from __future__ import annotations

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app.stage3.model import Plan, Problem, Stop, Task, Travel, Vehicle


def interpret_routing_status(status: int, solved: bool) -> str:
    """Map the installed RoutingSearchStatus names. Numbers are not the contract."""

    named = routing_enums_pb2.RoutingSearchStatus
    if status == named.ROUTING_OPTIMAL and solved:
        return "optimal"
    if status == named.ROUTING_SUCCESS and solved:
        return "feasible"
    if status == named.ROUTING_PARTIAL_SUCCESS_LOCAL_OPTIMUM_NOT_REACHED and solved:
        return "partial_success"
    if status == named.ROUTING_INFEASIBLE:
        return "infeasible"
    if status == named.ROUTING_FAIL_TIMEOUT:
        return "time_limit"
    if status == named.ROUTING_FAIL:
        return "no_solution_found"
    if status == named.ROUTING_INVALID:
        return "invalid_model"
    if status == named.ROUTING_NOT_SOLVED:
        return "not_solved"
    return "execution_failure"


def route_stream(
    problem: Problem,
    tasks: list[Task],
    vehicles: list[Vehicle],
    time_limit_s: float,
) -> tuple[str, list[Stop], list[tuple[str, str]]]:
    """Capacity-constrained routing. Unreachable arcs are removed, not priced as a large finite cost."""

    if not tasks:
        return "feasible", [], []
    if not vehicles:
        return "infeasible", [], [(task.id, "vehicle_unavailable") for task in tasks if task.mandatory]
    nodes = ["depot", *[task.id for task in tasks], "transfer"]
    index_of = {node: position for position, node in enumerate(nodes)}
    task_by_id = {task.id: task for task in tasks}
    manager = pywrapcp.RoutingIndexManager(
        len(nodes),
        len(vehicles),
        [index_of["depot"]] * len(vehicles),
        [index_of["transfer"]] * len(vehicles),
    )
    routing = pywrapcp.RoutingModel(manager)

    def minutes(from_index: int, to_index: int) -> int:
        origin = _node(manager, nodes, from_index)
        destination = _node(manager, nodes, to_index)
        hop = _hop(problem, origin, destination, task_by_id)
        if hop is None:
            return 0
        service = task_by_id[origin].service_min if origin in task_by_id else 0
        return hop.minutes + service

    def metres(from_index: int, to_index: int) -> int:
        hop = _hop(problem, _node(manager, nodes, from_index), _node(manager, nodes, to_index), task_by_id)
        return 0 if hop is None else hop.distance_m

    def demand(from_index: int) -> int:
        node = _node(manager, nodes, from_index)
        task = task_by_id.get(node)
        return 0 if task is None or task.demand_kg is None else task.demand_kg

    time_cb = routing.RegisterTransitCallback(minutes)
    distance_cb = routing.RegisterTransitCallback(metres)
    demand_cb = routing.RegisterUnaryTransitCallback(demand)
    routing.SetArcCostEvaluatorOfAllVehicles(distance_cb)
    routing.AddDimension(time_cb, problem.tasks[0].window_end if problem.tasks else 240, 10_000, False, "Time")
    capacities = [vehicle.capacity_kg for vehicle in vehicles]
    routing.AddDimensionWithVehicleCapacity(demand_cb, 0, capacities, False, "Capacity")
    time_dim = routing.GetDimensionOrDie("Time")
    cap_dim = routing.GetDimensionOrDie("Capacity")
    for vehicle_index, vehicle in enumerate(vehicles):
        if hasattr(routing, "ConsiderEmptyRouteCostsForVehicle"):
            routing.ConsiderEmptyRouteCostsForVehicle(False, vehicle_index)
        time_dim.CumulVar(routing.Start(vehicle_index)).SetRange(0, 0)
        cap_dim.CumulVar(routing.Start(vehicle_index)).SetRange(vehicle.initial_load_kg, vehicle.initial_load_kg)
        time_dim.CumulVar(routing.End(vehicle_index)).SetMax(vehicle_shift_end(problem, vehicle) - problem.unload_min)
    for task in tasks:
        index = manager.NodeToIndex(index_of[task.id])
        time_dim.CumulVar(index).SetRange(task.window_start, max(task.window_start, task.window_end - task.service_min))
        if not task.mandatory:
            routing.AddDisjunction([index], 1_000_000)
    _forbid_unreachable(routing, manager, nodes, problem, task_by_id)
    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromMilliseconds(max(1, int(time_limit_s * 1000)))
    solution = routing.SolveWithParameters(params)
    status = interpret_routing_status(routing.status(), solution is not None)
    if solution is None:
        missing = [(task.id, "vehicle_unavailable") for task in tasks if task.mandatory]
        return status, [], missing
    stops: list[Stop] = []
    unserved = []
    visited: set[str] = set()
    for vehicle_index, vehicle in enumerate(vehicles):
        sequence = 0
        index = routing.Start(vehicle_index)
        while True:
            node = _node(manager, nodes, index)
            arrival = 0 if routing.IsStart(index) else solution.Value(time_dim.CumulVar(index))
            task = task_by_id.get(node)
            if routing.IsStart(index):
                kind = "start"
                service = 0
                stream = None
                task_id = None
            elif routing.IsEnd(index):
                kind = "unload"
                service = problem.unload_min
                stream = tasks[0].stream
                task_id = None
            else:
                kind = "collection"
                service = task.service_min if task else 0
                stream = task.stream if task else None
                task_id = task.id if task else None
                visited.add(task_id or "")
            depart = arrival + service
            stops.append(Stop(vehicle.id, sequence, _place(node, problem, task_by_id), task_id, kind, int(arrival), int(depart), 0, stream))
            if routing.IsEnd(index):
                break
            index = solution.Value(routing.NextVar(index))
            sequence += 1
    for task in tasks:
        if task.id not in visited:
            unserved.append((task.id, "optional_omitted" if not task.mandatory else "unserved_mandatory"))
    if any(reason == "unserved_mandatory" for _task, reason in unserved):
        return "infeasible", stops, unserved
    return status, stops, unserved


def vehicle_shift_end(problem: Problem, vehicle: Vehicle) -> int:
    crew_ends = [worker.shift_end for worker in problem.workers if worker.role == vehicle.driver_role and worker.available]
    return min(crew_ends) if crew_ends else 240


def _node(manager, nodes: list[str], index: int) -> str:
    return nodes[manager.IndexToNode(index)]


def _place(node: str, problem: Problem, task_by_id: dict[str, Task]) -> str:
    if node == "depot":
        return problem.depot_node
    if node == "transfer":
        return problem.transfer_node
    task = task_by_id.get(node)
    return task.node_id if task else node


def _hop(problem: Problem, origin: str, destination: str, task_by_id: dict[str, Task]) -> Travel | None:
    return problem.matrix.get((_place(origin, problem, task_by_id), _place(destination, problem, task_by_id)))


def _forbid_unreachable(routing, manager, nodes: list[str], problem: Problem, task_by_id: dict[str, Task]) -> None:
    for from_index in range(routing.Size()):
        origin = _node(manager, nodes, from_index)
        for to_index in range(routing.Size()):
            if from_index == to_index:
                continue
            destination = _node(manager, nodes, to_index)
            if _hop(problem, origin, destination, task_by_id) is None:
                routing.NextVar(from_index).RemoveValue(to_index)


def empty_plan() -> Plan:
    return Plan()
