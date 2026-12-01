"""Import a local OpenStreetMap XML extract. No network calls and no contributor identifiers."""

from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from pathlib import Path

import networkx as nx

from app.stage3.graph import EXTENT, SPEED_M_PER_MIN, RoadGraph, _haversine_m

VEHICLE_HIGHWAYS = {
    "motorway",
    "trunk",
    "primary",
    "secondary",
    "tertiary",
    "unclassified",
    "residential",
    "living_street",
    "service",
    "motorway_link",
    "trunk_link",
    "primary_link",
    "secondary_link",
    "tertiary_link",
}
NON_MOTORIZED = {"footway", "path", "steps", "pedestrian", "cycleway", "bridleway", "corridor"}
DENIED = {"no", "private", "military", "customers"}
LIMITED = {"destination", "permissive", "designated"}
EXTRACT = Path(__file__).resolve().parents[3] / "data" / "cache" / "stage3" / "ejipura.osm"
_CACHED: RoadGraph | None = None
_CACHED_DIGEST: str | None = None


def load_ejipura_graph() -> RoadGraph:
    """Parse the checked-in local extract once per process."""

    global _CACHED, _CACHED_DIGEST
    if not EXTRACT.is_file():
        raise FileNotFoundError(f"No local extract at {EXTRACT}")
    digest = hashlib.sha256(EXTRACT.read_bytes()).hexdigest()
    if _CACHED is not None and _CACHED_DIGEST == digest:
        return _CACHED
    _CACHED = graph_from_osm_file(EXTRACT)
    _CACHED_DIGEST = digest
    return _CACHED


def graph_from_osm_file(path: Path) -> RoadGraph:
    payload = path.read_bytes()
    graph = _graph_from_events(ET.iterparse(path, events=("end",)))
    graph.meta["file_checksum"] = hashlib.sha256(payload).hexdigest()
    graph.meta["file_bytes"] = len(payload)
    graph.meta["source_file"] = path.name
    return graph


def graph_from_osm_xml(xml_text: str) -> RoadGraph:
    root = ET.fromstring(xml_text)
    return _graph_from_events((("end", element) for element in root.iter()))


def placement_nodes(graph: RoadGraph) -> list[str]:
    """Accessible nodes inside the research extent that can reach one another."""

    network = nx.DiGraph()
    network.add_edges_from((src, dst) for src, dst, _distance, _time in graph.edges)
    if network.number_of_edges() == 0:
        return []
    largest = max(nx.strongly_connected_components(network), key=len)
    chosen: list[str] = []
    for node in largest:
        lat, lon = graph.nodes[node]
        if EXTENT["south"] <= lat <= EXTENT["north"] and EXTENT["west"] <= lon <= EXTENT["east"]:
            chosen.append(node)
    chosen.sort(key=lambda node: (graph.nodes[node][0], graph.nodes[node][1], node))
    return chosen


def _graph_from_events(events) -> RoadGraph:
    nodes: dict[str, tuple[float, float]] = {}
    edges: dict[tuple[str, str], tuple[str, str, int, int]] = {}
    bounds: dict[str, float] | None = None
    dropped_access = 0
    excluded_non_motorized = 0
    excluded_other = 0
    excluded_hgv = 0
    limited_included = 0
    vehicle_ways = 0
    oneway_ways = 0
    roundabout_ways = 0
    turn_restrictions = 0
    maxspeed_used = 0
    maxspeed_unparsed = 0
    timestamp_min: str | None = None
    timestamp_max: str | None = None
    generator = ""
    for _event, element in events:
        if element.tag == "osm":
            generator = element.attrib.get("generator", "")
        elif element.tag == "bounds":
            bounds = {
                "south": float(element.attrib["minlat"]),
                "west": float(element.attrib["minlon"]),
                "north": float(element.attrib["maxlat"]),
                "east": float(element.attrib["maxlon"]),
            }
        elif element.tag == "node":
            nodes[element.attrib["id"]] = (float(element.attrib["lat"]), float(element.attrib["lon"]))
            stamp = element.attrib.get("timestamp", "")[:10]
            if stamp:
                timestamp_min = stamp if timestamp_min is None or stamp < timestamp_min else timestamp_min
                timestamp_max = stamp if timestamp_max is None or stamp > timestamp_max else timestamp_max
            element.clear()
        elif element.tag == "way":
            tags = {tag.attrib["k"]: tag.attrib["v"] for tag in element if tag.tag == "tag"}
            highway = tags.get("highway")
            if highway in NON_MOTORIZED:
                excluded_non_motorized += 1
            elif highway not in VEHICLE_HIGHWAYS:
                if highway:
                    excluded_other += 1
            elif _denied(tags):
                dropped_access += 1
                if tags.get("hgv") == "no":
                    excluded_hgv += 1
            else:
                vehicle_ways += 1
                if _limited(tags):
                    limited_included += 1
                refs = [item.attrib["ref"] for item in element if item.tag == "nd" and item.attrib["ref"] in nodes]
                forward, backward = _directions(tags)
                if tags.get("junction") in {"roundabout", "circular"}:
                    roundabout_ways += 1
                if not backward or not forward:
                    oneway_ways += 1
                speed, parsed = _speed_m_per_min(tags.get("maxspeed"))
                if parsed is True:
                    maxspeed_used += 1
                elif parsed is False:
                    maxspeed_unparsed += 1
                for left, right in zip(refs, refs[1:]):
                    if left == right:
                        continue
                    if forward:
                        _keep(edges, left, right, nodes, speed)
                    if backward:
                        _keep(edges, right, left, nodes, speed)
            element.clear()
        elif element.tag == "relation":
            tags = {tag.attrib["k"]: tag.attrib["v"] for tag in element if tag.tag == "tag"}
            if tags.get("type") == "restriction":
                turn_restrictions += 1
            element.clear()
    kept_nodes = {node: nodes[node] for src, dst, _distance, _time in edges.values() for node in (src, dst)}
    network = nx.DiGraph()
    network.add_edges_from(edges)
    strong = list(nx.strongly_connected_components(network)) if network.number_of_nodes() else []
    weak = list(nx.weakly_connected_components(network)) if network.number_of_nodes() else []
    largest = max((len(item) for item in strong), default=0)
    return RoadGraph(
        kind="openstreetmap",
        nodes=kept_nodes,
        edges=tuple(edges.values()),
        meta={
            "source": "OpenStreetMap data obtained through the BBBike Extract Service",
            "license": "ODbL 1.0",
            "attribution": "© OpenStreetMap contributors",
            "generator": generator,
            "crs": "EPSG:4326",
            "downloaded_bounds": bounds,
            "research_extent": EXTENT,
            "extent": EXTENT,
            "network_type": "drive",
            "speed_m_per_min": SPEED_M_PER_MIN,
            "speed_basis": "30 km/h where the way has no plain numeric km/h maxspeed. This is not live traffic.",
            "time_unit": "seconds",
            "vehicle_way_count": vehicle_ways,
            "oneway_way_count": oneway_ways,
            "roundabout_way_count": roundabout_ways,
            "dropped_access_restrictions": dropped_access,
            "excluded_non_motorized": excluded_non_motorized,
            "excluded_other_highways": excluded_other,
            "excluded_hgv_no": excluded_hgv,
            "limited_access_included": limited_included,
            "turn_restrictions_not_applied": turn_restrictions,
            "maxspeed_used": maxspeed_used,
            "maxspeed_unparsed": maxspeed_unparsed,
            "largest_strong_component": largest,
            "strong_component_count": len(strong),
            "weak_component_count": len(weak),
            "node_timestamp_min": timestamp_min,
            "node_timestamp_max": timestamp_max,
            "note": (
                "Downloaded bounds and the approximate research extent are stored separately. "
                "Neither is an official ward boundary. Contributor usernames are not stored. "
                "Turn restrictions were counted and are not enforced. "
                "Footways, paths, steps, tracks, and private or prohibited roads are excluded. "
                "Destination and permissive roads remain and are labelled limited."
            ),
        },
    )


def _denied(tags: dict[str, str]) -> bool:
    if tags.get("access") in DENIED or tags.get("motor_vehicle") in DENIED or tags.get("motorcar") in DENIED or tags.get("vehicle") in DENIED:
        return True
    return tags.get("hgv") == "no"


def _limited(tags: dict[str, str]) -> bool:
    return any(tags.get(key) in LIMITED for key in ("access", "motor_vehicle", "motorcar", "vehicle"))


def _directions(tags: dict[str, str]) -> tuple[bool, bool]:
    raw = tags.get("oneway")
    if tags.get("junction") in {"roundabout", "circular"} and raw not in {"no", "-1", "reverse"}:
        raw = "yes"
    if raw in {"yes", "1", "true"}:
        return True, False
    if raw in {"-1", "reverse"}:
        return False, True
    return True, True


def _speed_m_per_min(value: str | None) -> tuple[float, bool | None]:
    if value is None:
        return float(SPEED_M_PER_MIN), None
    text = value.strip().lower()
    if text.isdigit():
        kmh = int(text)
        if 5 <= kmh <= 130:
            return kmh * 1000 / 60, True
    return float(SPEED_M_PER_MIN), False


def _keep(edges: dict[tuple[str, str], tuple[str, str, int, int]], src: str, dst: str, nodes: dict[str, tuple[float, float]], speed: float) -> None:
    distance = max(1, int(round(_haversine_m(nodes[src], nodes[dst]))))
    seconds = max(1, int(round(distance / speed * 60)))
    current = edges.get((src, dst))
    if current is None or seconds < current[3]:
        edges[(src, dst)] = (src, dst, distance, seconds)
