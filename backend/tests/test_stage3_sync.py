from app.stage3.examples import example_1
from app.stage3.metrics import metrics_for
from app.stage3.model import Assignment, Plan, Problem, SecondaryMove, Stop, Task, Travel, Vehicle, Worker
from app.stage3.secondary import schedule_secondary
from app.stage3.solve import solve
from app.stage3.workforce import assign_crews


def _cleanup(**changes) -> Problem:
    problem = example_1()
    task = Task("U", "cleanup", True, "U", 40, demand_kg=1, stream="dry", team_size=2, vehicle_category="auto_tipper")
    for key, value in changes.items():
        task = task.__class__(**{**task.__dict__, key: value})
    problem.tasks = [task]
    return problem


def test_synchronized_cleanup_is_generated_and_validated() -> None:
    result = solve(_cleanup(), time_limit_s=5)
    assert result.validator_outcome == "feasible", result.violations
    stop = next(stop for stop in result.plan.stops if stop.task_id == "U")
    workers = [row for row in result.plan.assignments if row.task_id == "U"]
    assert len(workers) == 2
    assert {row.worker_id for row in workers} == {"S1", "S2"}
    assert all(row.start_min == stop.arrive_min and row.end_min == stop.depart_min for row in workers)
    assert stop.arrive_min < stop.depart_min
    assert any(move.quantity_kg == 1 for move in result.plan.secondary)
    assert stop.load_after_kg == 1
    assert "D1" not in {row.worker_id for row in result.plan.assignments if row.kind == "field"}


def test_optional_cleanup_without_enough_workers_is_unserved() -> None:
    problem = example_1()
    problem.workers = [worker for worker in problem.workers if worker.id != "S2"]
    problem.tasks = [
        Task("B", "collection", True, "B", 30, demand_kg=1, stream="dry", vehicle_category="auto_tipper"),
        Task("U", "cleanup", False, "U", 40, team_size=2, vehicle_category="auto_tipper", demand_kg=1, stream="dry"),
    ]
    result = solve(problem, time_limit_s=5)
    assert result.validator_outcome == "feasible_with_optional_unserved"
    assert any(item.task_id == "U" and item.reason == "insufficient_workers" for item in result.plan.unserved)
    assert any(stop.task_id == "B" for stop in result.plan.stops)


def test_mandatory_cleanup_without_a_vehicle_is_not_successful() -> None:
    problem = _cleanup()
    problem.vehicles = [vehicle for vehicle in problem.vehicles if vehicle.id != "AT1"]
    result = solve(problem, time_limit_s=5)
    assert result.validator_outcome == "infeasible_problem"
    assert any(item.reason == "vehicle_unavailable" for item in result.plan.unserved)


def test_incompatible_worker_and_vehicle_times_do_not_synchronize() -> None:
    problem = _cleanup()
    problem.workers = [
        worker if worker.role != "pourakarmika" else worker.__class__(**{**worker.__dict__, "shift_end": 30})
        for worker in problem.workers
    ]
    result = solve(problem, time_limit_s=5)
    assert result.validator_outcome == "infeasible_problem"
    assert not any(stop.task_id == "U" and any(row.task_id == "U" for row in result.plan.assignments) for stop in result.plan.stops)


def test_collection_commitments_survive_a_synchronized_cleanup() -> None:
    problem = example_1()
    problem.tasks = [
        Task("B", "collection", True, "B", 30, demand_kg=1, stream="dry", vehicle_category="auto_tipper"),
        Task("U", "cleanup", True, "U", 20, demand_kg=1, stream="dry", team_size=2, vehicle_category="auto_tipper"),
    ]
    result = solve(problem, time_limit_s=5)
    assert result.validator_outcome == "feasible", result.violations
    assert any(stop.task_id == "B" for stop in result.plan.stops)
    assert any(stop.task_id == "U" for stop in result.plan.stops)


def test_compactor_sequences_two_trips_and_rejects_an_impossible_return() -> None:
    problem = example_1()
    problem.matrix[("facility", "transfer")] = Travel(12_500, 25)
    problem.matrix[("yard", "transfer")] = Travel(5_000, 10)
    problem.vehicles = [
        Vehicle("C1", "compactor", 4, streams=("dry",), start_node="yard", end_node="facility", driver_role="compactor_driver")
    ]
    stops = [
        Stop("AT1", 0, "depot", None, "start", 0, 0, 0, None),
        Stop("AT1", 1, "B", "B", "collection", 20, 50, 1, "dry"),
        Stop("AT1", 2, "transfer", None, "unload", 65, 75, 0, "dry"),
        Stop("AT2", 0, "depot", None, "start", 0, 0, 0, None),
        Stop("AT2", 1, "A", "A2", "collection", 10, 40, 1, "dry"),
        Stop("AT2", 2, "transfer", None, "unload", 70, 80, 0, "dry"),
    ]
    problem.tasks = [
        Task("B", "collection", True, "B", 30, demand_kg=1, stream="dry", vehicle_category="auto_tipper"),
        Task("A2", "collection", True, "A", 30, demand_kg=1, stream="dry", vehicle_category="auto_tipper"),
    ]
    _status, crews, _reason = assign_crews(problem, 2)
    status, moves, _missed = schedule_secondary(problem, stops, crews, 2)
    assert status == "feasible"
    assert len(moves) == 2
    ordered = sorted(moves, key=lambda move: move.start_min)
    assert ordered[0].reposition_from == "yard"
    assert ordered[1].reposition_from == "facility"
    assert ordered[1].start_min >= ordered[0].end_min + 25
    problem.matrix[("facility", "transfer")] = None
    blocked, _moves, missed = schedule_secondary(problem, stops, crews, 2)
    assert blocked == "infeasible"
    assert missed
    numbers = metrics_for(problem, Plan(stops=stops, secondary=ordered), 5, 0)
    assert numbers["metric_version"] == 2
    assert numbers["secondary_distance_with_reposition_m"] >= numbers["secondary_distance_m"]
    assert "pourakarmika_service_utilization" in numbers


def test_role_utilization_does_not_average_every_role_together() -> None:
    problem = example_1()
    plan = Plan(
        assignments=[
            Assignment("S1", "A", 10, 70, "field"),
            Assignment("D1", "AT1", 0, 75, "crew"),
        ]
    )
    numbers = metrics_for(problem, plan, 1, 0)
    assert numbers["worker_scheduled_utilization"] != numbers["pourakarmika_scheduled_duty_utilization"] or numbers["auto_tipper_driver_crew_duty_utilization"] != numbers["pourakarmika_service_utilization"]
    assert numbers["metric_version"] == 2
