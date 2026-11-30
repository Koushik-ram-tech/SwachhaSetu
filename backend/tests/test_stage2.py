from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.stage2.assumptions import validate_assumptions, DEFAULT_ASSUMPTIONS
from app.stage2.db import connection_as
from app.stage2.extract import HOUSEHOLDS, block_rows, validate_block
from app.stage2.generate import create_scenario, generate_scenario
from app.settings import get_settings
from tests.test_authorization import sign_in

client = TestClient(app)
EJIPURA = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"


@pytest.fixture(scope="module", autouse=True)
def imported_extract() -> None:
    response = client.post("/imports/ejipura-2017", headers=auth("administrator@swachhasetu.local"))
    assert response.status_code == 200, response.text
    with connection_as(ADMIN) as connection:
        connection.execute(
            "delete from public.scenarios where code in ('day-a', 'day-b', 'rollback-day', 'bad-capacity')"
        )
SUPERVISOR = "22222222-2222-4222-8222-222222222222"
ADMIN = "55555555-5555-4555-8555-555555555555"


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


def test_extract_validation_rejects_bad_rows() -> None:
    assert validate_block({"block_code": "01", "household_count": 680}) == []
    assert validate_block({"block_code": "", "household_count": None})
    assert any("negative" in item for item in validate_block({"block_code": "01", "household_count": -1}))
    assert sum(HOUSEHOLDS) == 12801
    assert len(block_rows()) == 20
    bad = dict(DEFAULT_ASSUMPTIONS)
    bad = {**bad, "vehicles": {"auto_tipper": {"count": 1, "capacity_kg": -5, "streams": ["wet"]}}}
    assert validate_assumptions(bad)


def test_historical_import_is_idempotent_and_keeps_discrepancies() -> None:
    headers = auth("administrator@swachhasetu.local")
    first = client.post("/imports/ejipura-2017", headers=headers)
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "imported_with_unresolved_discrepancies"
    assert first.json()["accepted_count"] == 20
    second = client.post("/imports/ejipura-2017", headers=headers)
    assert second.status_code == 200
    blocks = client.get(f"/historical/blocks?ward_id={EJIPURA}", headers=auth("supervisor@swachhasetu.local"))
    assert blocks.status_code == 200
    body = blocks.json()
    assert len(body) == 20
    assert {row["block_code"] for row in body} == {f"{index:02d}" for index in range(1, 21)}
    assert all(row["provenance"] == "official_historical" for row in body)
    assert all(row["geometry_missing"] for row in body)
    assert "21" not in {row["block_code"] for row in body}
    gaps = client.get("/historical/discrepancies", headers=auth("supervisor@swachhasetu.local"))
    codes = {row["code"] for row in gaps.json()}
    assert "households_summary_versus_block_sum" in codes
    assert "compactors_summary_versus_identifiers" in codes
    assert all(row["status"] == "unresolved" for row in gaps.json())
    inventory = client.get("/historical/inventory", headers=headers).json()
    assert any(run["status"] == "blocked" for run in inventory["imports"])
    assert inventory["sources"][0]["license_status"] == "unresolved_no_license_provided"


def test_invalid_import_does_not_add_blocks() -> None:
    from app.stage2.importer import import_extract

    with connection_as(ADMIN) as connection:
        before = connection.execute("select count(*) as count from public.collection_blocks").fetchone()["count"]
        rejected = import_extract(
            connection,
            [{"block_code": "01", "household_count": 1}, {"block_code": "01", "household_count": 1}],
            record_blocked_binary=False,
        )
    assert rejected["status"] == "rejected"
    with connection_as(ADMIN) as connection:
        after = connection.execute("select count(*) as count from public.collection_blocks").fetchone()["count"]
    assert after == before


def test_scenarios_are_reproducible_and_isolated() -> None:
    supervisor = auth("supervisor@swachhasetu.local")
    other = auth("supervisor.b@swachhasetu.local")
    created = client.post(
        "/scenarios",
        headers=supervisor,
        json={
            "ward_id": EJIPURA,
            "code": "day-a",
            "scenario_date": "2026-12-02",
            "random_seed": 148,
        },
    )
    assert created.status_code == 201, created.text
    scenario_id = created.json()["id"]
    again = client.post(f"/scenarios/{scenario_id}/generate", headers=supervisor)
    assert again.status_code == 200
    assert again.json()["idempotent"] is True
    assert again.json()["routine_tasks"] == again.json()["routine_tasks"]
    first_count = again.json()["simulated_workers"]
    custom = dict(DEFAULT_ASSUMPTIONS)
    custom["workforce"] = {**DEFAULT_ASSUMPTIONS["workforce"], "pourakarmika": 1}
    other_day = client.post(
        "/scenarios",
        headers=supervisor,
        json={
            "ward_id": EJIPURA,
            "code": "day-b",
            "scenario_date": "2026-12-03",
            "random_seed": 7,
            "assumptions": custom,
        },
    )
    assert other_day.status_code == 201, other_day.text
    summary_b = client.get(f"/operations/summary?scenario_id={other_day.json()['id']}", headers=supervisor)
    assert summary_b.json()["simulated_workers"] != first_count
    denied = client.get(f"/operations/summary?scenario_id={scenario_id}", headers=other)
    assert denied.status_code == 403
    tasks = client.get(f"/tasks?scenario_id={scenario_id}", headers=supervisor)
    assert tasks.status_code == 200
    assert any(row["mandatory"] for row in tasks.json())
    assert any(not row["mandatory"] for row in tasks.json())
    assert all(row["estimated_quantity"] is None for row in tasks.json())
    assert all(row["geometry_missing"] for row in tasks.json())
    refused = client.post(
        "/scenarios",
        headers=supervisor,
        json={
            "ward_id": EJIPURA,
            "code": "bad-capacity",
            "scenario_date": "2026-12-04",
            "random_seed": 1,
            "assumptions": {
                **DEFAULT_ASSUMPTIONS,
                "vehicles": {"auto_tipper": {"count": 1, "capacity_kg": -1, "streams": ["wet"]}},
            },
        },
    )
    assert refused.status_code == 422


def test_generation_failure_rolls_back() -> None:
    with pytest.raises(RuntimeError):
        with connection_as(SUPERVISOR) as connection:
            created = create_scenario(
                connection,
                user_id=SUPERVISOR,
                ward_id=EJIPURA,
                code="rollback-day",
                scenario_date=date(2026, 12, 5),
                seed=3,
            )
            generate_scenario(connection, created["id"], fault_after="workers")
    with connection_as(SUPERVISOR) as connection:
        found = connection.execute(
            "select id from public.scenarios where code = 'rollback-day'"
        ).fetchone()
    assert found is None


def test_attendance_fleet_and_role_boundaries() -> None:
    supervisor = auth("supervisor@swachhasetu.local")
    scenario_id = None
    workers: list[dict] = []
    for scenario in client.get("/scenarios?ward_id=" + EJIPURA, headers=supervisor).json():
        candidate = client.get(f"/workforce?scenario_id={scenario['id']}", headers=supervisor).json()
        if any(row["worker_role"] == "pourakarmika" for row in candidate) and any(
            row["worker_role"] == "auto_tipper_driver" for row in candidate
        ):
            scenario_id = scenario["id"]
            workers = candidate
            break
    assert scenario_id is not None
    sweeper = next(row for row in workers if row["worker_role"] == "pourakarmika")
    driver = next(row for row in workers if row["worker_role"] == "auto_tipper_driver")
    blocked = client.patch(
        f"/workforce/{driver['id']}/attendance",
        headers=supervisor,
        json={"status": "absent"},
    )
    assert blocked.status_code == 409
    changed = client.patch(
        f"/workforce/{sweeper['id']}/attendance",
        headers=supervisor,
        json={"status": "absent"},
    )
    assert changed.status_code == 200
    summary = client.get(f"/operations/summary?scenario_id={scenario_id}", headers=supervisor).json()
    assert summary["absent_workers"] >= 1
    vehicles = client.get(f"/fleet?scenario_id={scenario_id}", headers=supervisor).json()
    tipper = next(row for row in vehicles if row["category_code"] == "auto_tipper")
    overload = client.patch(f"/fleet/{tipper['id']}", headers=supervisor, json={"current_load": 999999})
    assert overload.status_code == 422
    negative = client.patch(f"/fleet/{tipper['id']}", headers=supervisor, json={"current_load": -1})
    assert negative.status_code == 422
    unavailable = client.patch(
        f"/fleet/{tipper['id']}",
        headers=supervisor,
        json={"availability": "unavailable"},
    )
    assert unavailable.status_code == 409
    citizen = client.get(f"/workforce?scenario_id={scenario_id}", headers=auth("citizen@swachhasetu.local"))
    assert citizen.status_code == 403
    worker = client.patch(
        f"/workforce/{sweeper['id']}/attendance",
        headers=auth("worker@swachhasetu.local"),
        json={"status": "present"},
    )
    assert worker.status_code == 403
    driver_token = client.patch(
        f"/fleet/{tipper['id']}",
        headers=auth("driver@swachhasetu.local"),
        json={"availability": "maintenance"},
    )
    assert driver_token.status_code == 403
    foreign = client.get(f"/historical/blocks?ward_id={EJIPURA}", headers=auth("supervisor.b@swachhasetu.local"))
    assert foreign.json() == []


def test_duplicate_crew_is_rejected() -> None:
    with connection_as(SUPERVISOR) as connection:
        vehicle = connection.execute(
            "select id from public.vehicles where synthetic_code = 'SIM-AT-01' limit 1"
        ).fetchone()
        helper = connection.execute(
            """
            select id from public.workers
            where worker_role = 'auto_tipper_helper'
            order by synthetic_code limit 1
            """
        ).fetchone()
        with pytest.raises(psycopg.Error):
            connection.execute(
                """
                insert into public.vehicle_crews (id, vehicle_id, worker_id, crew_role)
                values (gen_random_uuid(), %s, %s, 'helper')
                """,
                (vehicle["id"], helper["id"]),
            )


def test_missing_fields_windows_shifts_and_restricted_waste() -> None:
    from app.stage2.importer import import_extract

    with connection_as(ADMIN) as connection:
        rejected = import_extract(connection, [{"household_count": "none"}], record_blocked_binary=False)
    assert rejected["status"] == "rejected"
    assert rejected["errors"]
    with connection_as(SUPERVISOR) as connection:
        rule = connection.execute(
            """
            select allowed from public.compatibility_rules
            where waste_stream = 'special_care' and vehicle_category = 'auto_tipper'
            """
        ).fetchone()
        assert rule["allowed"] is False
        scenario = connection.execute(
            "select id, ward_id from public.scenarios where code = 'day-a'"
        ).fetchone()
        worker = connection.execute(
            "select id from public.workers where scenario_id = %s limit 1",
            (scenario["id"],),
        ).fetchone()
    with pytest.raises(psycopg.Error):
        with connection_as(SUPERVISOR) as connection:
            connection.execute(
                """
                insert into public.collection_tasks (
                  id, scenario_id, ward_id, task_key, category, mandatory,
                  earliest_at, latest_at, duration_minutes, provenance, status
                ) values (
                  gen_random_uuid(), %s, %s, 'bad-window', 'street_cleaning', false,
                  now(), now(), 10, 'synthetic_simulation', 'planned'
                )
                """,
                (scenario["id"], scenario["ward_id"]),
            )
    with pytest.raises(psycopg.Error):
        with connection_as(SUPERVISOR) as connection:
            connection.execute(
                """
                insert into public.shifts (id, scenario_id, name, starts_at, ends_at, rest_minutes)
                values (gen_random_uuid(), %s, 'second shift', now(), now() + interval '2 hours', 0)
                """,
                (scenario["id"],),
            )
            connection.execute(
                """
                insert into public.worker_shifts (worker_id, shift_id)
                select %s, id from public.shifts where name = 'second shift'
                """,
                (worker["id"],),
            )


def test_releasing_a_crew_allows_a_vehicle_to_be_marked_unavailable() -> None:
    supervisor = auth("supervisor@swachhasetu.local")
    scenario_id = next(
        row["id"]
        for row in client.get("/scenarios?ward_id=" + EJIPURA, headers=supervisor).json()
        if row["code"] == "day-a"
    )
    vehicles = client.get(f"/fleet?scenario_id={scenario_id}", headers=supervisor).json()
    compactor = next(row for row in vehicles if row["category_code"] == "compactor")
    for member in compactor["crew"]:
        released = client.delete(
            f"/fleet/{compactor['id']}/crew/{member['worker_id']}",
            headers=supervisor,
        )
        assert released.status_code == 200
    updated = client.patch(
        f"/fleet/{compactor['id']}",
        headers=supervisor,
        json={"availability": "unavailable"},
    )
    assert updated.status_code == 200
    summary = client.get(f"/operations/summary?scenario_id={scenario_id}", headers=supervisor).json()
    assert summary["available_compactors"] == 0


def test_reset_is_scoped_to_one_scenario() -> None:
    supervisor = auth("supervisor@swachhasetu.local")
    scenarios = client.get("/scenarios?ward_id=" + EJIPURA, headers=supervisor).json()
    target = next(row for row in scenarios if row["code"] == "day-b")
    kept = next(row for row in scenarios if row["code"] == "day-a")
    unconfirmed = client.post(f"/scenarios/{target['id']}/reset", headers=supervisor, json={"confirm": False})
    assert unconfirmed.status_code == 422
    confirmed = client.post(f"/scenarios/{target['id']}/reset", headers=supervisor, json={"confirm": True})
    assert confirmed.status_code == 200
    remaining = client.get(f"/tasks?scenario_id={target['id']}", headers=supervisor).json()
    assert remaining == []
    still_there = client.get(f"/tasks?scenario_id={kept['id']}", headers=supervisor).json()
    assert still_there
    blocks = client.get(f"/historical/blocks?ward_id={EJIPURA}", headers=supervisor).json()
    assert len(blocks) == 20
