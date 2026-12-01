from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.stage3.baselines import baseline_a, baseline_b
from app.stage3.graph import leg_coordinates, travel_between
from app.stage3.osm_import import EXTRACT, graph_from_osm_xml, load_ejipura_graph, placement_nodes
from app.stage3.solve import solve
from tests.test_authorization import sign_in

client = TestClient(app)


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


def test_tiny_extract_keeps_one_way_and_drops_prohibited_roads() -> None:
    xml = """
    <osm generator="test">
      <bounds minlat="12.93" minlon="77.61" maxlat="12.96" maxlon="77.65"/>
      <node id="1" lat="12.9400000" lon="77.6200000" timestamp="2024-01-01T00:00:00Z"/>
      <node id="2" lat="12.9410000" lon="77.6210000" timestamp="2024-01-02T00:00:00Z"/>
      <node id="3" lat="12.9420000" lon="77.6220000"/>
      <node id="4" lat="12.9430000" lon="77.6230000"/>
      <way id="10">
        <nd ref="1" /><nd ref="2" />
        <tag k="highway" v="residential" />
        <tag k="oneway" v="yes" />
      </way>
      <way id="11">
        <nd ref="2" /><nd ref="3" />
        <tag k="highway" v="service" />
        <tag k="access" v="private" />
      </way>
      <way id="12">
        <nd ref="3" /><nd ref="4" />
        <tag k="highway" v="residential" />
        <tag k="junction" v="roundabout" />
      </way>
      <way id="13">
        <nd ref="1" /><nd ref="4" />
        <tag k="highway" v="footway" />
      </way>
      <relation id="90">
        <tag k="type" v="restriction" />
        <tag k="restriction" v="no_left_turn" />
      </relation>
    </osm>
    """
    graph = graph_from_osm_xml(xml)
    pairs = {(edge[0], edge[1]) for edge in graph.edges}
    assert ("1", "2") in pairs
    assert ("2", "1") not in pairs
    assert ("3", "2") not in pairs
    assert ("3", "4") in pairs and ("4", "3") not in pairs
    assert graph.meta["dropped_access_restrictions"] == 1
    assert graph.meta["excluded_non_motorized"] == 1
    assert graph.meta["turn_restrictions_not_applied"] == 1
    assert graph.meta["roundabout_way_count"] == 1
    assert "user" not in graph.meta
    matrix = travel_between(graph, ["1", "2", "4"])
    assert matrix[("1", "2")] is not None
    assert matrix[("2", "1")] is None
    line = leg_coordinates(graph, "1", "2")
    assert line is not None and len(line) >= 2


def test_ejipura_extract_imports_a_directed_drive_graph() -> None:
    assert EXTRACT.is_file()
    graph = load_ejipura_graph()
    assert graph.kind == "openstreetmap"
    assert graph.meta["file_checksum"]
    assert graph.meta["downloaded_bounds"]["south"] == 12.932
    assert graph.meta["downloaded_bounds"]["north"] == 12.958
    assert graph.meta["research_extent"]["south"] == 12.9352450
    assert graph.meta["turn_restrictions_not_applied"] > 0
    assert graph.meta["dropped_access_restrictions"] > 0
    assert graph.meta["excluded_non_motorized"] > 0
    assert len(graph.nodes) > 1000
    assert len(graph.edges) > len(graph.nodes)
    asymmetric = 0
    seen = {(edge[0], edge[1]) for edge in graph.edges}
    for src, dst in list(seen)[:5000]:
        if (dst, src) not in seen:
            asymmetric += 1
            break
    assert asymmetric == 1
    places = placement_nodes(graph)
    assert len(places) > 100
    hop = travel_between(graph, [places[0], places[len(places) // 2]])
    forward = hop[(places[0], places[len(places) // 2])]
    assert forward is not None and forward.distance_m > 0
    assert "user" not in graph.meta


def test_road_scenario_solves_on_the_imported_network() -> None:
    headers = auth("supervisor@swachhasetu.local")
    created = client.post("/optimization/road-demo", headers=headers)
    assert created.status_code == 201, created.text
    scenario_id = created.json()["scenario_id"]
    prepared = client.post(f"/optimization/scenarios/{scenario_id}/prepare", headers=headers)
    assert prepared.status_code == 200, prepared.text
    assert prepared.json()["ready"] is True
    assert prepared.json()["summary"]["network_kind"] == "openstreetmap"
    solved = client.post(f"/optimization/scenarios/{scenario_id}/solve", headers=headers)
    assert solved.status_code == 200, solved.text
    body = solved.json()
    assert body["network"]["kind"] == "openstreetmap"
    detail = client.get(f"/optimization/plans/{body['plan_id']}", headers=headers)
    assert detail.status_code == 200, detail.text
    plan = detail.json()
    assert plan["route_legs"]
    assert any(len(leg["coordinates"]) >= 2 for leg in plan["route_legs"])
    weights = client.get(f"/tasks?scenario_id={scenario_id}", headers=headers)
    assert all(row["estimated_quantity"] is None for row in weights.json())
    from app.stage3.adapt import build_problem
    from app.stage2.db import connection_as

    with connection_as("22222222-2222-4222-8222-222222222222") as connection:
        _errors, problem, _graph = build_problem(connection, scenario_id)
    assert problem is not None
    proposed = solve(problem, time_limit_s=8)
    fixed = baseline_a(problem)
    routed = baseline_b(problem)
    assert proposed.metrics["metric_version"] == 2
    assert {proposed.validator_outcome, fixed.validator_outcome, routed.validator_outcome}
    assert proposed.metrics["primary_distance_m"] == body["metrics"]["primary_distance_m"]
