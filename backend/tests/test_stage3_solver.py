import networkx as nx

from app.stage3.baselines import baseline_a, baseline_b
from app.stage3.examples import example_1, example_2, example_3, example_4, example_5, example_6
from app.stage3.graph import hand_checked_graph, travel_matrix
from app.stage3.model import Plan, Stop, Assignment, Unserved
from app.stage3.readiness import readiness_errors
from app.stage3.routing import interpret_routing_status
from app.stage3.scenarios import pilot_problem, shortage_problem
from app.stage3.solve import solve
from app.stage3.validate import validate


def test_directed_shortest_path_is_not_straight_line_or_a_penalty() -> None:
    graph = hand_checked_graph()
    matrix = travel_matrix(graph)
    depot_to_transfer = matrix[("depot", "transfer")]
    assert depot_to_transfer is not None
    assert depot_to_transfer.minutes == 35
    assert depot_to_transfer.distance_m == 35 * 500
    assert matrix[("transfer", "B")] is None
    assert matrix[("isolated", "A")] is None
    network = nx.DiGraph()
    for src, dst, _distance, minutes in graph.edges:
        network.add_edge(src, dst, minutes=minutes)
    assert list(nx.shortest_path(network, "depot", "transfer", weight="minutes")) == ["depot", "B", "transfer"]


def test_missing_demand_is_not_zero() -> None:
    problem = example_1()
    problem.tasks[1] = problem.tasks[1].__class__(
        "B", "collection", True, "B", 30, demand_kg=None, stream="dry", vehicle_category="auto_tipper"
    )
    errors = readiness_errors(problem)
    assert any(item["code"] == "missing_demand" for item in errors)
    result = solve(problem, time_limit_s=2)
    assert result.validator_outcome == "invalid_input"
    assert result.metrics["primary_distance_m"] == 0


def test_hand_checked_examples() -> None:
    first = solve(example_1(), time_limit_s=5)
    assert first.solver_status == "feasible"
    assert first.validator_outcome in {"feasible", "feasible_with_optional_unserved"}
    assert first.metrics["violation_count"] == 0
    assert "A" not in {item.task_id for item in first.plan.unserved}
    assert "B" not in {item.task_id for item in first.plan.unserved}
    second = solve(example_2(), time_limit_s=5)
    assert second.solver_status == "infeasible"
    assert second.validator_outcome == "infeasible_problem"
    third = solve(example_3(), time_limit_s=5)
    assert third.validator_outcome == "infeasible_problem"
    fourth = solve(example_4(), time_limit_s=5)
    assert fourth.validator_outcome == "feasible_with_optional_unserved"
    assert any(item.task_id == "U" and item.reason == "insufficient_workers" for item in fourth.plan.unserved)
    fifth = solve(example_5(), time_limit_s=5)
    assert fifth.validator_outcome == "feasible_with_optional_unserved"
    assert any(item.task_id == "U" for item in fifth.plan.unserved)
    sixth = solve(example_6(), time_limit_s=5)
    assert sixth.solver_status == "infeasible"
    assert sixth.validator_outcome == "infeasible_problem"


def test_validator_rejects_overlap_capacity_and_missed_sync() -> None:
    problem = example_1()
    problem.tasks[1] = problem.tasks[1].__class__(
        "B", "collection", True, "B", 30, demand_kg=3, stream="dry", vehicle_category="auto_tipper"
    )
    plan = Plan(
        assignments=[
            Assignment("S1", "A", 10, 70, "field"),
            Assignment("S1", "U", 10, 50, "field"),
            Assignment("S2", "U", 10, 50, "field"),
        ],
        stops=[
            Stop("AT1", 0, "depot", None, "start", 0, 0, 0, None),
            Stop("AT1", 1, "B", "B", "collection", 20, 50, 3, "dry"),
            Stop("AT1", 2, "transfer", None, "unload", 65, 75, 0, "dry"),
        ],
        crews=[("AT1", "D1", "driver"), ("AT1", "H1", "helper"), ("C1", "D2", "driver"), ("C1", "H2", "helper")],
    )
    outcome, violations = validate(problem, plan)
    assert outcome == "mandatory_constraint_violation"
    codes = {item.code for item in violations}
    assert "worker_overlap" in codes
    assert "capacity_exceeded" in codes
    assert "mass_balance" in codes


def test_execution_failure_is_not_infeasibility() -> None:
    result = solve(example_1(), fault="raise")
    assert result.solver_status == "execution_failure"
    assert result.validator_outcome == "execution_failure"


def test_vehicle_overload_is_infeasible_and_sync_mismatch_is_rejected() -> None:
    problem = example_1()
    problem.tasks[1] = problem.tasks[1].__class__(
        "B", "collection", True, "B", 30, demand_kg=3, stream="dry", vehicle_category="auto_tipper"
    )
    overloaded = solve(problem, time_limit_s=5)
    assert overloaded.validator_outcome == "infeasible_problem"
    synced = example_1()
    synced.tasks[2] = synced.tasks[2].__class__("U", "cleanup", True, "U", 40, team_size=2, vehicle_category="auto_tipper")
    plan = Plan(
        assignments=[
            Assignment("S1", "U", 10, 50, "field"),
            Assignment("S2", "U", 10, 50, "field"),
            Assignment("S1", "A", 10, 70, "field"),
        ],
        stops=[Stop("AT1", 0, "depot", None, "start", 0, 0, 0, None), Stop("AT1", 1, "B", "B", "collection", 80, 110, 1, "dry")],
        unserved=[],
    )
    outcome, violations = validate(synced, plan)
    assert outcome == "mandatory_constraint_violation"
    assert "sync_missed" in {item.code for item in violations}


def test_routing_status_map() -> None:
    from ortools.constraint_solver import routing_enums_pb2

    status = routing_enums_pb2.RoutingSearchStatus
    assert interpret_routing_status(status.ROUTING_INFEASIBLE, False) == "infeasible"
    assert interpret_routing_status(status.ROUTING_FAIL_TIMEOUT, False) == "time_limit"
    assert interpret_routing_status(status.ROUTING_FAIL, False) == "no_solution_found"
    assert interpret_routing_status(status.ROUTING_INVALID, False) == "invalid_model"
    assert interpret_routing_status(status.ROUTING_NOT_SOLVED, False) == "not_solved"
    assert interpret_routing_status(status.ROUTING_OPTIMAL, True) == "optimal"
    assert interpret_routing_status(status.ROUTING_SUCCESS, True) == "feasible"
    assert interpret_routing_status(status.ROUTING_PARTIAL_SUCCESS_LOCAL_OPTIMUM_NOT_REACHED, True) == "partial_success"


def test_baselines_use_the_same_instance_and_validator() -> None:
    problem = example_1()
    fixed = baseline_a(problem)
    routed = baseline_b(problem)
    proposed = solve(problem, time_limit_s=5)
    assert fixed.method == "baseline_a"
    assert routed.method == "baseline_b"
    assert fixed.validator_outcome == routed.validator_outcome == proposed.validator_outcome == "feasible"
    assert fixed.metrics["primary_distance_m"] == routed.metrics["primary_distance_m"] == proposed.metrics["primary_distance_m"] == 17500
    assert fixed.metrics["secondary_distance_m"] == routed.metrics["secondary_distance_m"] == proposed.metrics["secondary_distance_m"] == 12500
    assert proposed.metrics["metric_version"] == 2


def test_pilot_serves_mandatory_tasks_and_shortage_does_not_succeed() -> None:
    pilot = solve(pilot_problem(), time_limit_s=8)
    assert pilot.validator_outcome in {"feasible", "feasible_with_optional_unserved"}
    served = {row.task_id for row in pilot.plan.assignments} | {stop.task_id for stop in pilot.plan.stops}
    assert {f"block-{index:02d}" for index in range(1, 21)} <= served
    shortage = solve(shortage_problem(), time_limit_s=8)
    assert shortage.validator_outcome in {"infeasible_problem", "mandatory_constraint_violation"}
    assert shortage.validator_outcome != "feasible"
