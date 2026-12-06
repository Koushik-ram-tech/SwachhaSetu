# Final acceptance matrix (Stage 8.1)

Date: 4 December 2026 (academic hosting pack). Local academic prototype. **Implemented** means code and tests exist on this machine. **Simulated** means synthetic staff, vehicles, or photographs. **Measured** means a recorded number from a named run. Not a municipal certification.

Legend: **PASS** (implemented + tested), **PARTIAL** (implemented with documented limits), **N/A** (out of essential scope).

| Requirement | Implementation | Tests | Evidence | Limitations | Status |
| --- | --- | --- | --- | --- | --- |
| Citizen registration and authentication | `frontend` SignIn/Register; Supabase Auth; `backend/app/auth.py` | `test_authorization.py`, Playwright foundation | Stage 1 screenshots | Seeded password local-only | PASS (simulated users) |
| Role-based workspaces | `RequireRole`, `nav.ts` | Playwright five roles | Stage 1 | Field lists are ward-wide codes, not 1:1 accounts | PASS |
| Complaint photograph + location | `stage4/routes.py`, `images.py`, Leaflet picker | `test_stage4_*`, `complaints.spec.ts` | Stage 4 screenshots | Study box ≠ official polygon | PASS |
| Private image storage | bucket `complaint-photographs`; service-role after JWT | `test_stage4` REST/storage denial | Stage 4 | Not legally certified storage | PASS |
| Advisory litter detection | `stage5/*`, default off; academic host may enable CPU ResNet with private `inference_only.pt` | `test_stage57_*`, `test_stage82_hosting.py` | STAGE5_FASTAPI; D37; frozen metrics **not recomputed** | Weights not in git/images; boxes never set kg | PASS local; hosted not provisioned |
| Duplicate candidate generation | `stage7/candidates.py`, PostGIS | `test_stage7_duplicates.py` A–E | STAGE7 | Thresholds unvalidated; dHash ≠ location proof | PASS |
| Supervisor confirm / reject | SQL `confirm_complaint_duplicate` / `reject_*` | Stage 7 F/G; Playwright duplicates | stage7-screenshots | No relationship reversal | PASS |
| Shared cleanup requirement | incident links + shared `cleanup_task_id` | Stage 7 H; Stage 8.1 three-way | STAGE7 | Two existing tasks → 409 | PASS |
| Manual complaint verification | supervisor verify form | Stage 4 verify tests | Stage 4 | Advisory boxes never set kg | PASS |
| Workforce allocation | OR-Tools CP-SAT `stage3` | `test_stage3_*` | OPTIMIZATION_MODEL hand-checks | Synthetic roster | PASS (simulated) |
| Vehicle capacity | demands + validator | `test_stage3_sync.py` | Stage 3.1 | No load cells | PASS (simulated) |
| Primary collection routing | OR-Tools Routing | planner e2e | Stage 3 screenshots | OSM extract optional; often synthetic graph | PASS |
| Secondary transportation | `secondary.py` | mass-balance tests | Stage 3 | Not full two-echelon | PASS |
| Coordinated cleanup | sync arrival | Stage 3.1 | ops-sync-demo | Window overlap required | PASS |
| Independent plan validation | `validate.py` | forbids stub success | OPTIMIZATION_MODEL | Six outcomes | PASS |
| Supervisor approval | `approve_operational_plan` | stale 409 tests | Stage 3 | Fingerprint match required | PASS |
| Vehicle breakdown recovery | Stage 6 | `test_stage6_recovery.py` | STAGE6_* | Supervisor-declared completed work | PASS (simulated) |
| Worker absence recovery | Stage 6 / 6.1 | `test_stage61_stabilization.py` | STAGE6.1 | Scenario-wide availability boolean | PASS |
| Consecutive disruptions | union unavailable codes | Stage 6.1 tests | STAGE6.1 | — | PASS |
| Stale proposal rejection | fingerprint | planner + recovery tests | Stage 3/6 | — | PASS |
| Approved field assignment visibility | worker 403 on draft | recovery e2e | STAGE6 | Not personalized accounts | PASS |
| Completion evidence | `cleanup_evidence` | Stage 7 E; Stage 8.1 accept | STAGE7 | Not GPS-verified | PASS |
| Supervisor acceptance of evidence | `accept_cleanup_evidence` | Stage 8.1 unauthorized 403 | STAGE7 | — | PASS |
| Citizen resolution status | `resolved` / `linked` copy | Stage 7 F; Stage 8.1 linked resolve | STAGE7 | Not a municipal completion certificate | PASS |

Playwright does **not** yet walk all 17 numbered steps in one file. Pieces are covered across planner, complaints, analysis, recovery, and duplicates specs.

## Research evaluation package (preserved measurements; frozen test not reopened)

| Topic | Stored result | Kind |
| --- | --- | --- |
| TACO-1 v2 split | 1050/225/225, seed 42 | Measured dataset prep |
| ResNet-50 FPN val | mAP50–95 **0.4021** epoch 7 | Measured training (D26) |
| MobileNetV3-L FPN val | mAP50–95 **0.3247** epoch 14 | Measured (D27) |
| Frozen test (D29) | ResNet mAP50–95 **0.3901**, recall@0.50 **0.608**; MobileNet **0.3050** / **0.455** | Measured once; **not recomputed in 8.1** |
| Small objects | Val AP small ResNet **0.0111**, MobileNet **0.0005** | Measured limitation |
| Selection | ResNet-50 FPN primary, display 0.50, uncertain 0.25–0.50 | Decision D28 |
| App inference | Synthetic JPEG smoke; detection off by default | Measured smoke, not TACO test |
| Routing / workforce / vehicles | Hand-checked OPTIMIZATION_MODEL cases + pytest | Synthetic + solver-measured |
| Disruption | Stage 6 scenarios A–J in docs | Simulated |
| Duplicates | Stage 7 A–L pytest | Functional demo, **no precision/recall** |
| Completion evidence | Stage 7 E + 8.1 linked resolve | Simulated photographs |

No cost savings, municipal missed-collection rates, or Bengaluru accuracy claims.

## Stage 8.1 consistency tests

`backend/tests/test_stage81_consistency.py`: three-complaint one incident; concurrent overlapping confirms → one `collection_tasks` row; linked member cannot create a second task; evidence accept resolves linked reports; citizen/worker cannot accept; confirm does not change `plan_assignments` on approved plans; other-citizen photograph still denied; deployment cap remains 20 in Settings/Dockerfile/compose/start-api.

## Explicit non-goals (roadmap)

Relationship reversal; personalized field accounts; public detector; AWS apply; 17-step single Playwright epic; duplicate-classification accuracy.
