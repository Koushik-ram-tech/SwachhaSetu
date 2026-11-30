"""Documented simulation assumptions.

These numbers are not a choice between the unresolved 2017 counts.
"""

from __future__ import annotations

ASSUMPTION_VERSION = "stage2-demo-1"

DEFAULT_ASSUMPTIONS: dict[str, object] = {
    "version": ASSUMPTION_VERSION,
    "workforce": {
        "pourakarmika": 4,
        "auto_tipper_driver": 2,
        "auto_tipper_helper": 2,
        "compactor_driver": 1,
        "compactor_helper": 1,
        "supervisor": 1,
        "note": "Synthetic roster. It is not the summary of 165 sweepers, 22 drivers, or 3 supervisors.",
    },
    "vehicles": {
        "auto_tipper": {
            "count": 2,
            "capacity_kg": 1000,
            "streams": ["wet", "dry"],
            "note": "Kilogram capacity is a simulation assumption. The extract does not give a weighed capacity.",
        },
        "compactor": {
            "count": 1,
            "capacity_kg": 10000,
            "streams": ["wet", "dry"],
            "note": "10 tonnes follows the summary class label only. The unresolved count of 2 versus 3 is not used.",
        },
    },
    "attendance": "Generated present. A supervisor can mark a person absent afterwards.",
    "service_duration_minutes": {
        "household_collection": 40,
        "street_sweeping": 30,
        "street_cleaning": 30,
        "roadside_cleanup": 25,
        "primary_unloading": 20,
        "secondary_transport": 45,
    },
    "service_window": {"start": "06:00", "end": "14:00"},
    "rest_minutes": 30,
    "demand": "No kilogram quantity is calculated from household counts.",
    "team_size": {
        "cleanup": 2,
        "basis": "Scenario assumption for a two-person sweeping team. Not an official staffing standard.",
    },
    "blocks": "Routine tasks follow the 20 extracted sheets. Missing sheets are not created.",
    "facilities": "Synthetic transfer and processing points. They are not named Bengaluru plants.",
}


def validate_assumptions(value: dict[str, object]) -> list[str]:
    errors: list[str] = []
    workforce = value.get("workforce")
    vehicles = value.get("vehicles")
    if not isinstance(workforce, dict) or not isinstance(vehicles, dict):
        return ["workforce and vehicles assumptions are required"]
    for role, count in workforce.items():
        if role in {"note"}:
            continue
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            errors.append(f"workforce {role} must be a non-negative integer")
    for category, spec in vehicles.items():
        if not isinstance(spec, dict):
            errors.append(f"vehicle {category} is missing its specification")
            continue
        count = spec.get("count")
        capacity = spec.get("capacity_kg")
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            errors.append(f"vehicle {category} count must be a non-negative integer")
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 0:
            errors.append(f"vehicle {category} capacity cannot be negative")
        streams = spec.get("streams", [])
        if "special_care" in streams or "construction_demolition" in streams or "uncertain" in streams:
            errors.append(f"vehicle {category} cannot be given a restricted waste stream")
    team = value.get("team_size")
    if isinstance(team, dict):
        size = team.get("cleanup")
        if not isinstance(size, int) or isinstance(size, bool) or size < 1:
            errors.append("cleanup team size must be at least 1")
        if not str(team.get("basis", "")).strip():
            errors.append("cleanup team size needs a documented basis")
    return errors
