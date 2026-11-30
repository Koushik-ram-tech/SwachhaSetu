# Research gap

## Direction

Verification-aware, disruption-aware coordination of sanitation workforce and heterogeneous waste collection vehicles under dynamic citizen-generated cleanup demand.

This is a candidate evaluation contribution for one historical Bengaluru ward. It is not a claim that the component methods are new, and it is not a claim that Bengaluru lacks official systems.

## What the inspected literature already does

- Hashemi-Amiri, Ji, and Tian (2023) integrate facility location, shift scheduling, and heterogeneous routing. Demand is container fill, not a verified citizen cleanup.
- Priyadarshi and co-authors (2023) re-route vehicles as simulated bin fill changes. The inspected model has no sanitation team and no breakdown repair.
- Zhao and co-authors (2024) reschedule a homogeneous fleet after a new site request or a breakdown. The inspected model does not qualify a separate cleanup team.
- Negreiros Gomes, Palhano, and Reis schedule human sweeping teams and collection vehicles and report field use in Brazilian cities. The inspected paper does not gate new work on citizen-photo verification.
- Parsons and co-authors optimize mechanical sweeping routes in simulation. The inspected method does not insert a citizen task that needs both pedestrians and a collection vehicle.
- Hess, Dragomir, Doerner, and Vigo survey waste-collection routing. Their taxonomy was not fully coded here, so this gap does not claim that every variant in that survey is absent.
- Shwetmala, Chanakya, and Ramachandra quantify unauthorized dumps in and around Bengaluru. That study is evidence about dumped material. It is not an optimizer.
- TACO and AerialWaste supply vision data. Neither supplies a Bengaluru operations plan. AerialWaste images are not georeferenced.

## What this prototype will test

On a historically calibrated Ejipura day, with simulated attendance and capacities labelled as simulated:

1. Can mandatory sweeping and primary collection stay covered when a supervisor-verified cleanup arrives?
2. Does planning sanitation teams and vehicles together leave fewer mandatory tasks unserved than vehicle routing with the workforce held fixed?
3. After a vehicle breakdown or a worker absence, does a repair that freezes completed work and preserves unaffected assignments differ from a full re-solve?
4. Does an independent validator reject a plan that merely lists omitted mandatory tasks as unserved?
5. As an ablation, not as a hidden advantage, how many extra tasks disappear when duplicate candidates are withheld until a supervisor merges them?

The vision model answers whether recognizable waste objects are present in a citizen photograph. It is part of the operational prototype. It is not the research claim about coordination, and it does not set staffing.

## What would falsify a favourable claim

- The full re-solve covers the same mandatory tasks with less disruption, and the proposed repair has no offsetting gain on unchanged assignments.
- Team coordination does not reduce unserved mandatory tasks relative to fixed crews.
- The validator and the solver disagree on the hand-checked instances.
- Those outcomes will be reported. They will not be replaced with a stronger adjective.

## Boundaries of the claim

The study area is the 2017 Ejipura microplan extract, with the reconciliation problems in `DATASET_AUDIT.md`. It is not a 2026 corporation ward and not a citywide result. No result is a measured saving for BSWML.
