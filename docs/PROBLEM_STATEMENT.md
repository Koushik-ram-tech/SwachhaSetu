# Problem statement

Municipal solid waste work in Bengaluru has to cover door-to-door collection, street sweeping, and extra dumped material with a limited set of workers and vehicles. Primary auto-tippers and secondary compactors are different resources. A cleanup that needs both a team and a vehicle fails if either one is missing or they cannot be on site together.

## What is documented

Shwetmala, Chanakya, and Ramachandra surveyed unauthorized dump sites in and around Bengaluru and reported 452 locations, quantification at 268, about 213,310 Mg, and a composition of 41.3 percent construction debris and 28.9 percent organic waste. Core-area dumps were described as small and short-lived. The paper is [DOI 10.5276/jswtm/2021.362](https://doi.org/10.5276/jswtm/2021.362), with the IISc copy at [this archive page](https://wgbis.ces.iisc.ac.in/energy/paper/PATTERN%2C%20CHARACTERIZATION%20AND%20QUANTIFICATION%20OF%20UNAUTHORIZED%20WASTE%20DUMP%20SITES/index.html). The underlying coordinates were not released.

The January 2017 Ejipura microplan shows a ward organized into collection blocks with auto-tippers, drivers, helpers, sweepers, supervisors, and compactors. The extracted numbers do not reconcile. See `DATASET_AUDIT.md`. They describe a 2017 plan, not the roster on 1 December 2026.

The Solid Waste Management Rules, 2026 require four source streams and door-to-door collection of those streams. See `REGULATORY_FRAMEWORK.md`. The 2017 Ejipura block sheets label compactors as "mix waste". The prototype keeps both facts. It does not pretend the 2017 sheet complies with the 2026 rule.

## What is not established for this ward

Missed-collection rates, absenteeism rates, duplicate-complaint rates, and unequal digital reporting were not found as public Ward 148 statistics. They are scenario assumptions when a simulation uses them, and the interface says so.

## What the prototype decides

Given a labelled simulated day and a supervisor-verified extra task, the planner proposes who sweeps, who forms a cleanup team, which vehicle and crew can serve the task, where the auto-tipper unloads, and which compactor can move that load. If the mandatory work cannot be done, the result says the problem is infeasible. A person approves every plan.
