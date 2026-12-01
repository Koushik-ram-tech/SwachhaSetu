from fastapi.testclient import TestClient

from app.main import app
from tests.test_authorization import sign_in

client = TestClient(app)


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


def test_osm_xml_import_keeps_one_way_roads() -> None:
    from app.stage3.osm_import import graph_from_osm_xml

    xml = """
    <osm>
      <node id="1" lat="12.9400000" lon="77.6200000" />
      <node id="2" lat="12.9410000" lon="77.6210000" />
      <node id="3" lat="12.9420000" lon="77.6220000" />
      <way id="10">
        <nd ref="1" /><nd ref="2" />
        <tag k="highway" v="residential" />
        <tag k="oneway" v="yes" />
      </way>
      <way id="11">
        <nd ref="2" /><nd ref="3" />
        <tag k="highway" v="service" />
        <tag k="motor_vehicle" v="no" />
      </way>
    </osm>
    """
    graph = graph_from_osm_xml(xml)
    assert graph.kind == "openstreetmap"
    assert ("1", "2") in {(edge[0], edge[1]) for edge in graph.edges}
    assert ("2", "1") not in {(edge[0], edge[1]) for edge in graph.edges}
    assert graph.meta["dropped_access_restrictions"] == 1
    assert graph.checksum()


def test_operational_attendance_changes_the_solver_and_blocks_the_old_plan() -> None:
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/operational-demo", headers=headers)
    assert created.status_code == 201, created.text
    scenario_id = created.json()["scenario_id"]
    people = client.get(f"/workforce?scenario_id={scenario_id}", headers=headers)
    assert people.status_code == 200, people.text
    for person in people.json():
        if str(person["synthetic_code"]).startswith("SIM-PK"):
            restored = client.patch(f"/workforce/{person['id']}/attendance", json={"status": "present"}, headers=headers)
            assert restored.status_code == 200, restored.text
    prepared = client.post(f"/optimization/scenarios/{scenario_id}/prepare", headers=headers)
    assert prepared.status_code == 200, prepared.text
    assert prepared.json()["ready"] is True
    solved = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    assert solved.status_code == 200, solved.text
    body = solved.json()
    assert body["validator_outcome"] in {"feasible", "feasible_with_optional_unserved"}
    assert "cleanup-sync" in body["input_summary"]["tasks"]
    assert any(stop["task_id"] == "cleanup-sync" for stop in body["stops"])
    assert any(row["task_id"] == "cleanup-sync" and row["kind"] == "field" for row in body["assignments"])
    offered = {worker["id"]: worker["available"] for worker in body["input_summary"]["workers"]}
    assert offered["SIM-PK-03"] is True
    approved = client.post(f"/optimization/plans/{body['plan_id']}/approve", headers=headers)
    assert approved.status_code == 200, approved.text

    people = client.get(f"/workforce?scenario_id={scenario_id}", headers=headers)
    assert people.status_code == 200, people.text
    absent = next(person for person in people.json() if person["synthetic_code"] == "SIM-PK-03")
    marked = client.patch(f"/workforce/{absent['id']}/attendance", json={"status": "absent"}, headers=headers)
    assert marked.status_code == 200, marked.text
    stale = client.post(f"/optimization/plans/{body['plan_id']}/approve", headers=headers)
    assert stale.status_code == 409, stale.text
    detail = client.get(f"/optimization/plans/{body['plan_id']}", headers=headers)
    assert detail.json()["stale"] is True

    again = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    assert again.status_code == 200, again.text
    refreshed = again.json()
    available = {worker["id"]: worker["available"] for worker in refreshed["input_summary"]["workers"]}
    assert available["SIM-PK-03"] is False
    assert all(row["worker_id"] != "SIM-PK-03" for row in refreshed["assignments"])
    weights = client.get(f"/tasks?scenario_id={scenario_id}", headers=headers)
    assert weights.status_code == 200
    assert all(row["estimated_quantity"] is None for row in weights.json())
    assert {row["task_key"] for row in weights.json()} >= {"collect-wet", "sweep-1", "cleanup-sync"}
    assert refreshed["validator_outcome"] in {"feasible", "feasible_with_optional_unserved"}
    second = client.post(f"/optimization/plans/{refreshed['plan_id']}/approve", headers=headers)
    assert second.status_code == 200, second.text
    vehicles = client.get(f"/fleet?scenario_id={scenario_id}", headers=headers)
    tipper = next(vehicle for vehicle in vehicles.json() if vehicle["category_code"] == "auto_tipper")
    changed = client.patch(f"/fleet/{tipper['id']}", json={"capacity": 900}, headers=headers)
    assert changed.status_code == 200, changed.text
    blocked = client.post(f"/optimization/plans/{refreshed['plan_id']}/approve", headers=headers)
    assert blocked.status_code == 409
    client.patch(f"/fleet/{tipper['id']}", json={"capacity": tipper["capacity"]}, headers=headers)
    client.patch(f"/workforce/{absent['id']}/attendance", json={"status": "present"}, headers=headers)
