from __future__ import annotations

from app.stage3.graph import hand_checked_graph, travel_matrix
from app.stage3.model import Problem, Task, Vehicle, Worker

GRAPH = hand_checked_graph()
MATRIX = travel_matrix(GRAPH)


def base_problem(**changes) -> Problem:
    workers = [
        Worker("S1", "pourakarmika"),
        Worker("S2", "pourakarmika"),
        Worker("D1", "auto_tipper_driver"),
        Worker("H1", "auto_tipper_helper"),
        Worker("D2", "compactor_driver"),
        Worker("H2", "compactor_helper"),
    ]
    vehicles = [
        Vehicle("AT1", "auto_tipper", 2, streams=("dry",)),
        Vehicle("C1", "compactor", 4, streams=("dry",), start_node="transfer", end_node="facility", driver_role="compactor_driver"),
    ]
    tasks = [
        Task("A", "sweep", True, "A", 60, team_size=1),
        Task("B", "collection", True, "B", 30, demand_kg=1, stream="dry", vehicle_category="auto_tipper"),
        Task("U", "cleanup", False, "U", 40, team_size=2),
    ]
    problem = Problem(
        depot_node="depot",
        transfer_node="transfer",
        facility_node="facility",
        matrix=dict(MATRIX),
        workers=workers,
        vehicles=vehicles,
        tasks=tasks,
        graph_kind=GRAPH.kind,
        unload_min=10,
        facility_open=(0, 240),
        facility_streams=("dry",),
        secondary_mandatory=True,
    )
    for name, value in changes.items():
        setattr(problem, name, value)
    return problem


def example_1() -> Problem:
    return base_problem()


def example_2() -> Problem:
    problem = base_problem()
    problem.tasks = [
        Task("A", "sweep", True, "A", 60, team_size=1, window_end=70),
        Task("U", "cleanup", True, "U", 40, team_size=2, window_end=50),
        Task("B", "collection", True, "B", 30, demand_kg=1, stream="dry", vehicle_category="auto_tipper"),
    ]
    return problem


def example_3() -> Problem:
    problem = base_problem()
    problem.vehicles = [
        Vehicle("AT1", "auto_tipper", 2, streams=("dry",), available=False),
        Vehicle("C1", "compactor", 4, streams=("dry",), available=True, start_node="transfer", driver_role="compactor_driver"),
    ]
    return problem


def example_4() -> Problem:
    problem = base_problem()
    problem.workers = [worker for worker in problem.workers if worker.id != "S2"]
    return problem


def example_5() -> Problem:
    problem = base_problem()
    problem.workers = [
        Worker("S1", "pourakarmika", release_min=200),
        Worker("S2", "pourakarmika", release_min=200),
        Worker("S3", "pourakarmika"),
        Worker("D1", "auto_tipper_driver"),
        Worker("H1", "auto_tipper_helper"),
        Worker("D2", "compactor_driver"),
        Worker("H2", "compactor_helper"),
    ]
    problem.tasks = [
        Task("A", "sweep", True, "A", 60, team_size=1),
        Task("B", "collection", True, "B", 30, demand_kg=1, stream="dry", vehicle_category="auto_tipper"),
        Task("U", "cleanup", False, "U", 40, team_size=2, vehicle_category="auto_tipper"),
    ]
    problem.matrix[("depot", "U")] = problem.matrix[("depot", "U")].__class__(10_000, 20)
    return problem


def example_6() -> Problem:
    problem = base_problem()
    problem.vehicles = [vehicle for vehicle in problem.vehicles if vehicle.id != "C1"]
    return problem
