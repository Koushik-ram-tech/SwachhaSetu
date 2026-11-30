# Project specification

## Identity

- Name: SwachhaSetu.
- Kannada: ಸ್ವಚ್ಛ ಸೇತು.
- Tagline: Connecting citizens. Creating cleaner cities.
- Academic title: SwachhaSetu: Citizen-Assisted Dynamic Workforce and Fleet Optimization for Municipal Solid Waste Management — A Bengaluru Case Study.
- Type: software-only MCA research prototype for Bengaluru.
- Non-affiliation: not an official government, BBMP, BSWML, or Greater Bengaluru Authority application.

## Users

Citizen, sanitation worker, driver, ward supervisor, and administrator. Privileged roles are assigned by an administrator seed.

## Essential behaviour

The 17-step demonstration in `ARCHITECTURE.md` is the authoritative end-to-end acceptance workflow. In summary, the system imports the flagged Ejipura extract, simulates a day, plans sweeping and collection, accepts a photo complaint, runs an advisory litter detector, requires supervisor verification and a team confirmation, plans workers and vehicles together, routes the auto-tipper, schedules the compactor haul, validates, requires approval, recovers from one disruption, records evidence, updates the citizen, and exports the baseline comparison.

## Research question

Can verified citizen cleanup requests be accommodated in a resource-constrained collection day by coordinating sanitation teams and heterogeneous vehicles, while mandatory routine work, worker limits, and an independent feasibility check still hold?

The narrower statement and the falsifiers are in `RESEARCH_GAP.md`.

## Scope boundaries

One historical ward. English interface, with strings kept out of layout code so Kannada can be added later. No live municipal integration. No paid vision API. No LLM scheduler. Aerial detection, severity models, demand forecasts, predictive hotspots, and full two-echelon optimization are extended.

## Design documents

`DATASET_AUDIT.md`, `DATA_PROVENANCE.md`, `OPTIMIZATION_MODEL.md`, `AI_STRATEGY.md`, `DATA_MODEL.md`, `SECURITY_AND_PRIVACY.md`, `EXPERIMENTAL_METHODOLOGY.md`, `TEST_STRATEGY.md`, and `IMPLEMENTATION_ROADMAP.md` are the implementation constraints. Stage 1 does not reopen them except to record a contradiction found in a source.
