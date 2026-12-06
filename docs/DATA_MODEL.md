# Data model

Stage 1 created the identity and audit tables. Stage 2 added the operational tables below. Stage 3 added the optimization tables in migration `20261202010000_stage3_optimization.sql`. Names further down that are not in those lists are still logical and are not created yet.

## Stage 1 tables

- `profiles`: user id references the auth user, display name, and no self-serve role column that the user can raise.
- `roles`: the five role names.
- `user_roles`: user, role, granted by, granted at. Unique on user and role.
- `wards`: historical ward number, name, boundary version label, `geometry_type` (`none` or, later, `official` or `approximate_study_area`), and optional geometry.
- `user_ward_assignments`: supervisor or worker to ward.
- `audit_logs`: actor, action, entity, timestamp, and a JSON snapshot of the change.

RLS is enabled on every table. Policies start from deny. The Stage 1 tests are the cross-user and cross-ward checks in `TEST_STRATEGY.md`.

## Stage 2 tables

Migration `20261201183000_stage2_operations.sql`. Historical rows and simulated rows are different tables.

- `waste_streams`, `vehicle_categories`, `compatibility_rules`
- `data_sources`, `dataset_versions`, `import_runs`
- `historical_statistics`, `data_discrepancies`, `collection_blocks`, `historical_vehicle_references`
- `scenarios`
- `workers`, `worker_qualifications`, `shifts`, `worker_shifts`, `worker_attendance`
- `cleanup_teams`, `cleanup_team_members`
- `vehicles`, `vehicle_crews`
- `facilities`, `facility_acceptance`
- `collection_tasks`, `task_requirements`, `secondary_loads`

`collection_blocks.geom` and `facilities.geom` are PostGIS geometry columns and are null for the Ejipura extract and the synthetic facilities. A GiST index exists for each. Simulated scenario rows use `provenance = synthetic_simulation`. The text extract uses `official_historical`. Task status in this stage stays `planned`, and `estimated_quantity` must stay null.

## Later operational tables

Identity remains as above. Add:

- `data_sources`, `dataset_versions`, `import_runs`
- `historical_workforce_statistics`, `historical_fleet_statistics`, `collection_blocks`
- `workers`, `worker_shifts`, `worker_attendance`
- `cleanup_teams`, `cleanup_team_members`, `task_requirements`
- `vehicles`, `vehicle_types`, `vehicle_crews`
- `facilities`, `facility_waste_categories`
- `complaints`, `complaint_images`, `complaint_status_history`
- `waste_incidents`, `incident_complaint_links`, `image_predictions`, `incident_reviews`
- `collection_tasks`, `routes`, `route_stops`, `secondary_hauls`
- `optimization_runs`, `proposed_plans`, `plan_approvals`
- `disruption_events` (Stage 6), `cleanup_evidence` (Stage 7)
- `experiment_scenarios`, `experiment_runs`, `experiment_metrics`

Every operational row has `provenance` and, where relevant, `boundary_version`. Historical vehicle registration numbers and simulated vehicle ids are different tables.

## State transitions

Complaint (Stage 4–7, stored): `submitted`, `under_review`, `needs_clarification`, `verified`, `rejected`, `cleanup_task_created`, `linked`, `resolved`. A citizen creates and reads their own complaint and may add a clarification only while the status is `needs_clarification`. Supervisors and administrators perform review, rejection, verification, cleanup-task creation, duplicate decisions, and completion-evidence acceptance.

Incident (Stage 7, stored): `open`, `closed`, `recurrence`. Confirmed duplicates keep original complaint rows and link them. A new report near a resolved incident is a candidate with `near_resolved`, not an automatic duplicate.

Task: `planned`, `approved`, `in_progress`, `completed`, `unserved`, `deferred`. A mandatory task cannot move to `unserved` on an approved plan.

Optimization run: `queued`, `running`, `feasible`, `infeasible`, `time_limit`, `execution_failure`. The validator outcome is a separate column, not a rewrite of the solver status.

Plan: `proposed`, `approved`, `rejected`, `superseded`. Approval stores the validator outcome and fails unless that outcome is `feasible` or `feasible_with_optional_unserved`. A unique constraint on plan version plus an update conditioned on the current status stops two supervisors approving the same version.

Evidence: `uploaded`, `accepted`, `rejected`. Citizen-visible status changes only after acceptance.

Disruption (Stage 6, stored): `recorded`, `recovery_proposed`, `accepted`, `rejected`, `unrecoverable`. Plan status may be `disrupted`. Recovery proposals are ordinary `operational_plans` with `parent_plan_id`.

## Storage

Complaint photographs and cleanup evidence use private buckets. The API checks type and size, decodes the file as an image, strips EXIF, and stores confirmed coordinates in a column of their own. Signed URLs expire. The service-role key stays on the server.

## Indexes

PostGIS indexes are added with the geometry columns in the migration that introduces them. Stage 1 enables PostGIS even though Ward 148 has no polygon yet, so later migrations do not rebuild the extension step.

## Retention

Audit rows and plan versions are kept for the research record. Raw images follow the private-bucket policy. Scenario seeds are stored with experiment runs so a result can be repeated.

## Stage 3 tables

- `road_networks`: source, kind, extent, CRS, node and edge counts, checksum, and the retrieval note.
- `scenario_input_snapshots`: the hash a plan must match before approval.
- `optimization_demands` and `operational_locations`: synthetic quantities and coordinates. They do not fill `collection_tasks.estimated_quantity`.
- `optimization_runs` and `operational_plans`: solver status stays separate from the validator outcome. At most one plan per scenario has status `approved`.
- `plan_assignments`, `plan_stops`, `plan_secondary`, `plan_unserved`, `plan_violations`, `plan_approvals`.

Large graphs stay out of these rows. The hand-checked graph has 7 nodes and 9 edges. The research grid has 16 nodes and 42 edges.

Stage 3.1 migration `20261202023000_stage31_inputs.sql` adds `reposition_from`, `reposition_minutes`, and `reposition_distance_m` to `plan_secondary`, and `task_key` to `operational_locations`. `scenario_input_fingerprint` hashes workers, attendance, shifts, vehicle availability, capacity, current load, crews, facility availability, demands, task identity, locations, and requirements. `approve_operational_plan` compares the plan with that live fingerprint. Triggers refresh the stored snapshot when those rows change. `collection_tasks.estimated_quantity` remains null.

## Stage 4 tables

Migrations `20261202140000_stage4_complaints.sql` and `20261202150000_stage4_audit_insert.sql`.

- `complaints`: reference, reporter, description, citizen-selected coordinates, geography `geom`, location source, `in_research_extent`, location verification (`citizen_selected` | `outside_study_area` | `supervisor_assigned`), optional context ward, supervisor-assigned ward, status, citizen-visible notes, supervisor-only notes, clarification fields, verified waste and resource requirements, service window, `cleanup_task_id`, `incident_id`, idempotency key.
- `complaint_images`: private storage path, decoded size, SHA-256 of the re-encoded JPEG, `perceptual_hash` (64-bit dHash hex), `exif_stripped`.
- `complaint_status_history`: actor, from/to status, internal reason, citizen-visible note.
- `complaint_duplicate_candidates`: spatial/time/hash suggestions with reason codes and evidence JSON. Status `candidate`, `dismissed`, `confirmed` (`merged` retained in the check). No automatic merge.
- `waste_incidents`, `incident_complaint_links`: supervisor-confirmed incident ownership. One incident per complaint.
- `cleanup_evidence`: completion photographs (`uploaded` / `accepted` / `rejected`). Citizen-visible `resolved` only after acceptance.

`collection_tasks.source_complaint_id` is unique. Provenance may be `synthetic_simulation` or `citizen_verified_complaint`. Optional kilograms, if a supervisor supplies them, go to `optimization_demands` with provenance `supervisor_confirmed`. They never fill `collection_tasks.estimated_quantity`.

## Stage 5.7 tables

Migration `20261202220000_stage57_image_predictions.sql`.

- `image_predictions`: advisory detector output for one `complaint_images` row. Status `pending`, `processing`, `completed`, `failed`, `unavailable`. Boxes use `oriented_normalized_xyxy`. Completed rows with zero advisory/uncertain boxes are valid. These rows never set complaint status, kilograms, urgency, team size, or vehicle assignment.
- `detection_jobs`: durable one-row-per-image queue claimed with `SKIP LOCKED`. `claim_id` identifies the active worker claim so a late finish cannot overwrite a recovered job. Authenticated clients cannot read or write this table. `image_predictions` is also not selectable via PostgREST; FastAPI returns filtered analysis after complaint authorization.

## Stage 6 tables

Migration `20261203020000_stage6_disruption.sql`.

- `disruption_events`: simulated vehicle breakdown or worker absence against an approved or disrupted plan. Completed task keys are supervisor-declared. Authenticated clients cannot INSERT this table; `record_operational_disruption` is the write path.
- `operational_plans.parent_plan_id`, `disruption_ids`, `preserved_completed`, and status `disrupted`.
- `frozen` on `plan_assignments`, `plan_stops`, and `plan_secondary`.
