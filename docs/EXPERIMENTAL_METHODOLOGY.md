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
