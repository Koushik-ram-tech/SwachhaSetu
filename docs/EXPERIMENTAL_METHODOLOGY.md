# Experimental methodology

No experiment has been run. This file defines the comparison so Stage 8 does not invent the rules after seeing the numbers.

## Shared inputs

Every method in a comparison receives the same scenario file and seed, the same tasks, workers, vehicles, capacities, time windows, streams, routine commitments, and disruption clock. Timed runs share the stated budget. Complaint verification is identical unless the scenario's experimental variable is verification itself.

Duplicate filtering is an ablation: all methods with the filter off, then all methods with the filter on. It is not enabled only for the proposed planner.

## Methods

- Baseline A. Fixed block and sweeper assignment from the extracted microplan where the sheet states one. Gaps are labelled. Missing blocks 21 and 22 are not invented.
- Baseline B. Vehicle routes are optimized. Sanitation assignment and vehicle crews stay fixed.
- Baseline C. Teams, primary routes, and secondary hauls are coordinated for the morning demand. Complaints that arrive later are not inserted.
- Baseline D. At the disruption time, completed work is frozen and the remainder is re-solved without a preference for stable assignments. This is the strong dynamic baseline.
- Proposed. The same freeze, with a preference for leaving unaffected assignments in place, followed by the independent validator.

The project does not claim a win over Zhao and co-authors' QLHPSO. Baseline D is the implemented conventional dynamic method.

## Scenarios

Ordinary day. Added cleanups. Duplicate reports. High-priority cleanup. Reduced auto-tipper capacity. Compactor unavailable. Sweeper absent. Driver absent. Helper absent. Vehicle breakdown. Facility closed. Workers free while the required vehicle is not. Vehicles free while the required workers are not. Team and vehicle windows that do not overlap. Higher demand. Combined disruptions. A mandatory set that cannot fit.

Each scenario names which tasks are mandatory. Seeds are stored. Means and spread are reported, including runs in which the proposed method is worse.

## Metrics

Define the formulas in the experiment configuration before the first official run. The set is:

- share of mandatory sweeps completed
- share of mandatory primary collections completed
- share of mandatory secondary hauls completed
- share of high-priority cleanups completed
- count of unserved mandatory tasks
- count of unserved optional tasks
- complaint wait from verification to scheduled start
- road-network distance and travel time
- worker time used and vehicle time used
- workload imbalance across workers in the same role
- number of assignments changed after a disruption
- transfer wait
- solver runtime
- count of each validator outcome

A run whose outcome is `infeasible_problem`, `mandatory_constraint_violation`, `timeout_without_validated_solution`, or `execution_failure` is counted as that outcome. It is not recoded as a success because unserved tasks were printed.

Fuel and rupee figures are estimates only when the factor has a citation, and the report calls them estimates. Capacity use is reported. Maximizing it is not an objective.

Vision metrics are a separate table: precision, recall, F1, mAP when boxes are used, CPU latency, and the local-photo domain gap. TACO test scores are not described as Bengaluru accuracy.

Duplicate precision, false-merge rate, and multi-angle recall are reported only if a hand-labelled pair set exists.

## Integrity

Hold out the vision test split before training. Do not tune on it. Report unfavourable runs. Do not describe a synthetic scenario as a municipal field trial.

## Stage 3 recorded comparison

The hand-checked instance was solved three times on 1 December 2026. Baseline A, Baseline B, and the proposed sequential method each returned validator outcome `feasible`, primary distance 17,500 m, and secondary distance 12,500 m. The proposed run took about 8 ms. The distances tie because every method served the same stops. This is not a finding that the proposed method is shorter.

The pilot instance, 20 collection tasks of 100 kg on the synthetic grid, returned `feasible` in about 16 seconds. Primary distance was 18,930 m and secondary distance was 4,332 m. Mean load utilization of the vehicles that collected was 1.0, which means those vehicles reached the 1,000 kg capacity. Worker scheduled utilization was about 0.023 because the metric counts field service minutes over the 480-minute shifts and does not count crew duty. The shortage instance, one auto-tipper and no compactor, returned `infeasible_problem` with the note `wet routing infeasible`. It is not a successful plan.

No fuel or rupee saving is reported. Baseline D and disruption repair were not run.

## Metric version 2

Version 1 `worker_scheduled_utilization` is kept so older runs can still be read. Its numerator is field service minutes. Its denominator is shift length minus rest for workers who are not supervisors. It excludes crew duty and travel, so it is not overall workforce utilization.

Version 2, stored as `metric_version: 2`, reports each role separately:

- Available minutes are `shift_end - shift_start - rest_min`. Mandatory rest is not available time.
- Service utilization is field service minutes divided by available minutes.
- Travel utilization is matrix time from the depot to the first field task, plus matrix time between consecutive field tasks, divided by available minutes.
- Crew-duty utilization is the non-overlapping crew interval divided by available minutes. For a driver or helper this interval already contains travel, so that travel is not added again.
- Scheduled-duty utilization uses service plus field travel for a pourakarmika, and crew duty for a driver or helper.
- Imbalance is the maximum scheduled duty minus the minimum scheduled duty inside one role.
- Supervisors are not averaged with sweepers, drivers, or helpers.

`secondary_distance_m` is still the loaded transfer-to-facility distance. `reposition_distance_m` is the empty approach. The two are added only in `secondary_distance_with_reposition_m`.

## Stage 3.1 comparison, 1 December 2026

The hand-checked instance was solved again. Baseline A, Baseline B, and the proposed method each returned `feasible`, primary distance 17,500 m, and loaded secondary distance 12,500 m. The compactor in that instance starts at the transfer, so reposition distance is 0 m. The tie remains. It is not evidence that the proposed method is shorter.

On the same hand-checked graph, a mandatory cleanup that needs two pourakarmikas and the auto-tipper was added. Baseline A and Baseline B returned `mandatory_constraint_violation` with `sync_missed` for task U. Their primary distance stayed 17,500 m because they did not visit U. The proposed method returned `feasible`, visited U from minute 10 to 30 with S1 and S2, and then collected B. Primary distance was 27,500 m and loaded secondary distance was 12,500 m for 2 kg. The shorter baseline is not an improvement: it misses a mandatory task.

The 20-task pilot, identical inputs, time budget 20 seconds for the proposed routing calls:

| Method | Outcome | Primary m | Loaded secondary m | Reposition m | Unserved | Runtime |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline A | feasible | 33,459 | 4,332 | 2,166 | 0 | under 1 ms |
| Baseline B | feasible | 18,930 | 4,332 | 2,166 | 0 | under 1 ms |
| Proposed | feasible | 18,930 | 4,332 | 2,166 | 0 | 40,014 ms |

Baseline B and the proposed method match on this pilot. Baseline A travels farther and serves the same tasks. That is a difference on this instance, not a general claim.

The shortage instance, one auto-tipper and no compactor, was not changed to create a win. Baseline A returned `mandatory_constraint_violation` with 10 unserved collection tasks and 21 violations. Baseline B and the proposed method returned `infeasible_problem`. The proposed search used its 8-second budget. None of these is a successful plan.

## Stage 3.2 road-network comparison

The synthetic results above are unchanged. A separate scenario, `ops-road-demo`, uses the imported OpenStreetMap drive graph and the same simulated three-task roster. Travel time is estimated. Locations are snapped to accessible nodes. They are not municipal pickup points.

| Method | Outcome | Primary m | Primary min | Loaded secondary m | Reposition m | Unserved mandatory | Violations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline A | `mandatory_constraint_violation` | 2,364 | 5 | 1,785 | 0 | cleanup-sync | `sync_missed` |
| Baseline B | `mandatory_constraint_violation` | 2,364 | 5 | 1,785 | 0 | cleanup-sync | `sync_missed` |
| Proposed | `feasible` | 2,602 | 6 | 1,785 | 0 | none | none |

The compactor in this scenario starts at the transfer node, so the empty approach is 0 m. The loaded haul still follows the road path. The shorter baseline is not an improvement because it does not serve the mandatory cleanup. A checked pair of accessible nodes had road distance 2,493 m against a straight-line distance of 1,707 m, and the return road distance was 2,484 m.
