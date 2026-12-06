from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Travel:
    distance_m: int
    minutes: int


@dataclass(frozen=True)
class Worker:
    id: str
    role: str
    available: bool = True
    shift_start: int = 0
    shift_end: int = 240
    rest_min: int = 0
    release_min: int = 0
    qualifications: tuple[str, ...] = ()


@dataclass(frozen=True)
class Vehicle:
    id: str
    category: str
    capacity_kg: int
    initial_load_kg: int = 0
    streams: tuple[str, ...] = ("wet", "dry")
    available: bool = True
    start_node: str = "depot"
    end_node: str = "transfer"
    helper_count: int = 1
    driver_role: str = "auto_tipper_driver"


@dataclass(frozen=True)
class Task:
    id: str
    kind: str
    mandatory: bool
    node_id: str
    service_min: int
    demand_kg: int | None = None
    stream: str | None = None
    team_size: int = 1
    vehicle_category: str | None = None
    window_start: int = 0
    window_end: int = 240


@dataclass
class Problem:
    """One optimization instance. Historical rows are not stored here."""

    depot_node: str
    transfer_node: str
    facility_node: str
    matrix: dict[tuple[str, str], Travel | None]
    workers: list[Worker]
    vehicles: list[Vehicle]
    tasks: list[Task]
    graph_kind: str
    unload_min: int = 10
    facility_open: tuple[int, int] = (0, 240)
    facility_streams: tuple[str, ...] = ("wet", "dry")
    secondary_mandatory: bool = True
    speed_m_per_min: int = 500
    load_min: int = 0
    require_compactor_return: bool = False
    completed_task_ids: frozenset[str] = field(default_factory=frozenset)
    pending_loads: list[tuple] = field(default_factory=list)


@dataclass
class Assignment:
    worker_id: str
    task_id: str
    start_min: int
    end_min: int
    kind: str
    frozen: bool = False


@dataclass
class Stop:
    vehicle_id: str
    sequence: int
    node_id: str
    task_id: str | None
    kind: str
    arrive_min: int
    depart_min: int
    load_after_kg: int
    stream: str | None
    frozen: bool = False


@dataclass
class SecondaryMove:
    vehicle_id: str
    source_vehicle_id: str
    stream: str
    quantity_kg: int
    available_min: int
    start_min: int
    end_min: int
    origin_node: str
    destination_node: str
    reposition_from: str | None = None
    reposition_minutes: int = 0
    reposition_distance_m: int = 0
    frozen: bool = False


@dataclass
class Unserved:
    task_id: str
    reason: str


@dataclass
class Plan:
    assignments: list[Assignment] = field(default_factory=list)
    stops: list[Stop] = field(default_factory=list)
    secondary: list[SecondaryMove] = field(default_factory=list)
    unserved: list[Unserved] = field(default_factory=list)
    crews: list[tuple[str, str, str]] = field(default_factory=list)


@dataclass
class Violation:
    code: str
    detail: str


@dataclass
class SolveResult:
    solver_status: str
    validator_outcome: str
    plan: Plan
    violations: list[Violation]
    metrics: dict[str, float | int | None]
    runtime_ms: int
    notes: list[str]
    method: str = "proposed"
