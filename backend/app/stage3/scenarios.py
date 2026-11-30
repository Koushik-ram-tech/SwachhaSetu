from __future__ import annotations

from app.stage3.graph import research_grid, travel_matrix
from app.stage3.model import Problem, Task, Vehicle, Worker

# Research assumptions. These are not official Bengaluru collection standards.
# 100 kg per collection task is a synthetic quantity, not a conversion from household counts.
PILOT_ASSUMPTION = "stage3-pilot-1"
PILOT_DEMAND_KG = 100
PILOT_SERVICE_MIN = 15


def pilot_problem() -> Problem:
    return _scaled(tippers=4, sweepers=6, compactors=1)


def shortage_problem() -> Problem:
    """Same mandatory tasks as the pilot, with too few vehicles and no compactor."""

    return _scaled(tippers=1, sweepers=2, compactors=0)


def _scaled(*, tippers: int, sweepers: int, compactors: int) -> Problem:
    graph = research_grid()
    matrix = travel_matrix(graph)
    workers = [Worker(f"PK{index + 1}", "pourakarmika", shift_end=480) for index in range(sweepers)]
    for index in range(tippers):
        workers.append(Worker(f"ATD{index + 1}", "auto_tipper_driver", shift_end=480, qualifications=("auto_tipper_driver",)))
        workers.append(Worker(f"ATH{index + 1}", "auto_tipper_helper", shift_end=480, qualifications=("auto_tipper_helper",)))
    for index in range(compactors):
        workers.append(Worker(f"CD{index + 1}", "compactor_driver", shift_end=480, qualifications=("compactor_driver",)))
        workers.append(Worker(f"CH{index + 1}", "compactor_helper", shift_end=480, qualifications=("compactor_helper",)))
    workers.append(Worker("SV1", "supervisor", shift_end=480))
    vehicles = [
        Vehicle(f"AT{index + 1}", "auto_tipper", 1000, start_node="g00", end_node="g30")
        for index in range(tippers)
    ]
    for index in range(compactors):
        vehicles.append(
            Vehicle(
                f"C{index + 1}",
                "compactor",
                10000,
                start_node="g30",
                end_node="g33",
                driver_role="compactor_driver",
            )
        )
    service_nodes = [node for node in graph.nodes if node not in {"g00", "g30", "g33"}]
    tasks: list[Task] = []
    for index in range(20):
        stream = "wet" if index < 10 else "dry"
        tasks.append(
            Task(
                f"block-{index + 1:02d}",
                "collection",
                True,
                service_nodes[index % len(service_nodes)],
                PILOT_SERVICE_MIN,
                demand_kg=PILOT_DEMAND_KG,
                stream=stream,
                vehicle_category="auto_tipper",
                window_end=480,
            )
        )
    for index in range(min(4, sweepers)):
        tasks.append(Task(f"sweep-{index + 1}", "sweep", True, service_nodes[index], 30, window_end=480))
    tasks.append(Task("cleanup-1", "cleanup", False, service_nodes[0], 30, team_size=2, window_end=480))
    return Problem(
        depot_node="g00",
        transfer_node="g30",
        facility_node="g33",
        matrix=matrix,
        workers=workers,
        vehicles=vehicles,
        tasks=tasks,
        graph_kind=graph.kind,
        facility_open=(0, 480),
    )
