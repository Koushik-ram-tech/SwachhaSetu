# Optimization model

The implementation target is a coordinated heuristic with an independent validator. It is not claimed to be a globally optimal joint model. A small CP-SAT model is solved on instances of at most about 12 tasks so the heuristic can be checked. "Optimal" is used only when that small model proves optimality.

Full two-echelon optimization is extended. Basic secondary scheduling is essential.

## Entities

- Workers, with a role: sweeper, cleanup worker, driver, helper, or supervisor. Supervisors approve plans. They are not given optimized field tasks.
- Cleanup teams: a set of workers assigned together to one task.
- Vehicles: auto-tipper, compactor, and, where the historical sheet has them, pushcart. Pushcart work is a walking task, not a compactor route.
- Tasks: mandatory sweep, mandatory primary collection, optional or mandatory verified cleanup, and secondary haul.
- Streams: wet, dry, sanitary, special care, construction debris, mixed as printed on a historical sheet, and uncertain.
- Places: depot, block or incident point, transfer point, facility.

Parameters are split. Historical constants cite the Ejipura extract and keep the reconciliation flag. Scenario draws cite a seed and include attendance, kilogram capacity, service minutes, and the team-size assumption. The assumption file is labelled as an assumption. It does not claim to be a BBMP staffing standard.

Default assumptions, until a supervisor overrides them:

- A sweep needs 1 sweeper and no collection vehicle.
- A primary block collection needs 1 qualified driver, 1 helper, and 1 auto-tipper.
- A verified roadside cleanup needs 2 cleanup-capable workers. It needs an auto-tipper only when the supervisor sets `vehicle_required`.
- Service minutes and kilogram capacity are scenario inputs. They are not printed in the 2017 sheet and must not be back-solved from household counts.

## Decision quantities

In words, the planner chooses:

- which worker covers which sweep or joins which cleanup team
- which driver and helpers form a vehicle crew
- which vehicle visits which primary task, in which order, and at what start time
- the unload point for that vehicle
- which compactor crew moves which pending load to which facility
- which optional tasks are explicitly unserved
- which previous assignments stay fixed after a disruption

A mandatory task has no "leave unserved and call the plan feasible" choice.

## Hard constraints

1. The worker is on duty and the task fits in the remaining shift, including travel and rest.
2. The worker's role matches the task.
3. Team size meets the supervisor value or, if the supervisor has not set one, the documented assumption.
4. A driver and the required helpers are on the vehicle. No worker or vehicle is in two places at once.
5. Equipment and the PPE acknowledgement recorded for waste handling are present on the assignment. The software cannot see whether equipment is worn.
6. Vehicle capacity is respected. A stream the vehicle or facility does not accept is refused. Construction debris and special care are not loaded on a normal auto-tipper.
7. Travel time comes from the directed road matrix. Straight-line distance is not travel time. If the matrix has no path, the task is inaccessible.
8. When a task needs both a team and a vehicle, their presence intervals overlap for the whole service duration.
9. A completed stop stays completed. A loaded vehicle does not silently transfer its load to another vehicle.
10. A citizen task enters the model only after supervisor verification.
11. An auto-tipper unload creates a secondary load. That load is a separate compactor assignment with its own crew, capacity, facility hours, and accepted streams.
12. Mandatory sweeps, mandatory collections, and mandatory secondary hauls cannot be omitted.

## Objectives, in order

1. Find a plan that satisfies the hard constraints.
2. Cover mandatory sweeps and mandatory primary collections.
3. Cover high-priority verified cleanups that the scenario marks mandatory.
4. Cover secondary loads so primary waste is not left without a haul.
5. Reduce unserved optional tasks.
6. Reduce complaint delay.
7. Reduce road distance and travel time.
8. Reduce changes to assignments that the disruption did not touch.
9. Reduce workload imbalance.

Distance is not reduced by deleting a mandatory task.

## Solver status and validator outcome

These are different fields.

Solver status:

- `optimal` — only from the small proved CP-SAT run
- `feasible` — a solution was returned and is not proved optimal
- `infeasible` — the solver proved that no solution satisfies the mandatory model
- `time_limit` — the solver stopped on the budget without a proved result
- `unknown` — the solver returned an indeterminate status
- `execution_failure` — the process raised an error, crashed, or returned no status
- `no_solution_found` — OR-Tools `ROUTING_FAIL`. The search stopped without a solution. This is not a proof of infeasibility and not an execution exception.
- `invalid_model` — OR-Tools `ROUTING_INVALID`.
- `not_solved` — OR-Tools `ROUTING_NOT_SOLVED`.
- `partial_success` — OR-Tools `ROUTING_PARTIAL_SUCCESS_LOCAL_OPTIMUM_NOT_REACHED` when a solution exists.

The raw routing enum is kept separate from the application outcome. `no_coordinated_solution` means one sequential step failed to find a plan inside its budget. It is not a proof that every coordinated plan is impossible, and it cannot be approved. A feasible incumbent found before a time limit still goes through the independent validator. Proven `infeasible_problem` is used when the model has an established contradiction, such as no compatible vehicle, or when `ROUTING_INFEASIBLE` is returned for a call that already included every compatible vehicle.

`execution_failure` is not mathematical infeasibility. The validator does not convert it into `infeasible_problem`.

Validator outcome, exactly one:

- `feasible` — every task is served and every hard constraint holds
- `feasible_with_optional_unserved` — hard constraints hold and every unserved task is optional
- `mandatory_constraint_violation` — a returned plan breaks a hard constraint or omits a mandatory task
- `infeasible_problem` — solver status is `infeasible`
- `timeout_without_validated_solution` — time limit or unknown status, and no validated plan
- `execution_failure` — solver status is `execution_failure`

Only `feasible` and `feasible_with_optional_unserved` can be approved. An infeasible mandatory schedule is a research result, not a success.

## Coordination procedure

```mermaid
flowchart TD
  inputData[Validated tasks and resources] --> teams[Assign sanitation teams]
  inputData --> crews[Form vehicle crews]
  teams --> syncNode[Check synchronized presence]
  crews --> syncNode
  syncNode --> primaryRoutes[Route auto-tippers]
  primaryRoutes --> secondary[Assign compactor hauls]
  secondary --> checkNode[Check shifts and transfer windows]
  checkNode --> conflicts{Conflict inside the iteration limit}
  conflicts -->|yes| teams
  conflicts -->|no| validator[Independent validator]
```

The compactor is not an extra stop on the auto-tipper route. Unloading creates a pending load with stream, estimated quantity, and the time it becomes available. A compactor assignment needs a free truck, a qualified driver, the required helpers, remaining capacity, a compatible stream, and an open facility. If none exists, the secondary task is unserved. If that haul is mandatory, the validator outcome is `infeasible_problem` or `mandatory_constraint_violation`, depending on whether the solver proved infeasibility or returned an illegal plan.

## Hand-checked examples

Times are minutes from 08:00. The shift ends at minute 240. Travel times are given inputs so the example can be checked without a road network. Capacity is in abstract load units.

Resources in every example unless noted: sweepers S1 and S2, driver D1, helper H1, auto-tipper AT1 with capacity 2, driver D2, helper H2, compactor C1 with capacity 4. Depot is the start. Transfer point T and facility F are open for the whole shift. Travel depot to sweep A is 10. Depot to block B is 20. B to T is 15. T to F is 25. Unload or facility service is 10.

Tasks:

- Sweep A, mandatory, 1 sweeper, no vehicle, service 60.
- Collection B, mandatory, 1 dry unit, service 30, needs D1, H1, and AT1.
- Cleanup U, 2 sweepers, service 40. Vehicle requirement depends on the example.
- Secondary haul H is created only if AT1 unloads at T. Default scenario marks H mandatory once the load exists.

### Example 1. Feasible, with an optional cleanup left undone

U is optional and does not need a vehicle.

- S1 travels at 0, arrives at A at 10, finishes at 70.
- AT1 crew travels at 0, arrives at B at 20, finishes service at 50, arrives at T at 65, finishes unload at 75. Load 1 is within capacity 2.
- C1 crew starts at 75, arrives at F at 100, finishes at 110.
- S2 is unused. U is optional and unserved.

Check: no overlap, mandatory A, B, and H are served, shift times are inside 240. Outcome: `feasible_with_optional_unserved`.

### Example 2. Mandatory cleanup takes both sweepers

U is mandatory, needs S1 and S2, and does not need a vehicle. Travel to U is 10 and service is 40, so both sweepers are busy from 10 to 50. Sweep A needs a sweeper and has none left. No other sweeper exists.

Outcome: `infeasible_problem` if the solver proves it. A plan that serves U and omits A is `mandatory_constraint_violation`. Neither can be approved. Writing "A unserved" on the plan does not change that.

### Example 3. Workers available, vehicle unavailable

AT1 is broken. U is optional but `vehicle_required` is true, and B is mandatory. S1 can still do A. B cannot be collected. Outcome: `infeasible_problem`. The reason string is `vehicle_unavailable` on B. U would also be unassigned, and that optional gap is not what makes the schedule infeasible.

### Example 4. Vehicle available, workers insufficient

Only S1 is on duty. U is optional, needs 2 sweepers, and needs no vehicle. S1 does A from 10 to 70. The AT1 crew does B and the C1 crew does H as in Example 1. U is unassigned with reason `insufficient_workers`. Outcome: `feasible_with_optional_unserved`.

### Example 5. Team and vehicle miss each other

U is optional, needs 2 sweepers and AT1, service 40. S1 and S2 are already committed to other mandatory sweeps until minute 200. Their travel to U is 20, so the earliest joint arrival is 220. Remaining shift is 20, which is less than service 40. AT1 could arrive at 30. The overlap of the vehicle's free interval and the team's feasible interval is shorter than 40. U is unassigned with reason `no_synchronized_window`. A and B remain feasible if they have their own resources. Outcome: `feasible_with_optional_unserved`.

### Example 6. Secondary haul cannot move

Primary collection succeeds as in Example 1, then C1 is unavailable. Load 1 sits at T. H is mandatory. Outcome: `infeasible_problem` unless another compatible compactor exists. The result lists H as unserved and names `no_compatible_compactor`. It is not a successful primary plan with a footnote.

### Example 7. Execution failure

The routing process raises an exception and returns no status. Solver status: `execution_failure`. Validator outcome: `execution_failure`. This is not recorded as mathematical infeasibility, and no plan is approved.

## Disruption

At the event time, freeze completed work and the load already on a vehicle. Re-plan the remainder. The proposed repair prefers to keep assignments that do not touch the failed worker, vehicle, or new task. Baseline D re-solves the remainder without that preference. Both use the same tasks, people, vehicles, capacities, windows, streams, and time budget. Completed stops are not repeated.

Stage 6 implements that pair as `recovery_repair` then `recovery_resolve`. Load on a broken vehicle is not transferred unless the supervisor declares it at the transfer point. In-progress work on the disrupted resource without a declaration makes recovery infeasible.

## Baseline map

- Baseline A: the block-to-auto assignment printed on the extracted sheet, plus a fixed sweeper assignment documented in the scenario. Missing blocks are not invented.
- Baseline B: optimize vehicle routes and keep the sanitation assignment fixed.
- Baseline C: coordinate teams, primary routes, and secondary hauls for the morning demand only.
- Baseline D: full re-solve from the disruption time. This baseline is intended to be strong.
- Proposed: coordinated repair with fewer changes to unaffected assignments, then the validator.

Duplicate filtering is on or off for every method in an ablation. It is not left on for the proposed method only. Verification status is the same for every routing method unless the scenario says verification is the experimental variable.

## What Stage 3 implemented

The Stage 3 code assigned crews, field workers, primary routes, and then secondary hauls. Baseline A could not use the printed block-to-auto assignment. Only two auto-tipper plates were retained, so Baseline A is a documented synthetic identifier order. Baseline D was not implemented.

## Stage 3.1 coordination

The implemented order is now: form crews, route each waste stream, insert each vehicle-required cleanup into a compatible route, assign the remaining sweeps around those booked intervals, then schedule compactor trips from the vehicle's current location. This is still sequential. It is not a claim of joint optimality.

A cleanup that needs sanitation workers and a vehicle is given one service interval. The assigned pourakarmikas and the vehicle cover that whole interval. The cleanup is a real stop, and its demand enters the load and the secondary mass balance. An optional cleanup that lacks workers is listed as unserved. A mandatory cleanup with no compatible vehicle, or with workers and a vehicle that cannot share the interval, makes the result `infeasible_problem`.

Consecutive compactor trips start from the previous ending location. Empty repositioning is stored on the waste move as `reposition_from`, minutes, and metres. The vehicle returns after the last trip only when the scenario sets `require_compactor_return`. A missing path does not teleport the vehicle. A load that cannot move inside the shift is deferred when the haul is optional, and it makes a mandatory haul `infeasible_problem`.

`worker_scheduled_utilization` remains the older field-service ratio. It is not overall workforce utilization. Metric version 2 adds role-specific service, travel, crew-duty, scheduled-duty, and imbalance figures. Driver and helper travel that already sits inside a crew interval is not added again. Supervisors are excluded from these ratios. `secondary_distance_m` remains the loaded haul. `secondary_distance_with_reposition_m` adds the empty legs.

A supervisor can prepare and solve a stored Stage 2 scenario. Preparation writes `optimization_demands` and grid locations. It does not write `collection_tasks.estimated_quantity` and it does not delete tasks. Primary unloading and secondary transport rows are held out of the routed set because the solver creates those movements itself; the original rows stay in the database. Benchmarks stay on their own endpoint.

Stage 3.2 keeps those synthetic graphs for regression tests. A scenario marked `road_network: openstreetmap` uses the local BBBike extract. The matrix is the directed road distance and estimated travel time among the selected nodes only. Straight-line distance is not used as the travel cost. Turn restrictions in the extract are counted and not enforced.
