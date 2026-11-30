from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

import networkx as nx

from app.stage3.model import Travel

# OSM place=quarter box for "Ejipura" (Nominatim place_id 252700449, node 429921855).
# This is a locality extent, not an official BBMP ward polygon.
EXTENT = {
    "source": "OpenStreetMap via Nominatim place=quarter Ejipura",
    "nominatim_place_id": 252700449,
    "osm_node": 429921855,
    "retrieved_on": "2026-12-01",
    "south": 12.9352450,
    "west": 77.6174776,
    "north": 12.9552450,
    "east": 77.6374776,
    "label": "approximate research extent",
}
SPEED_M_PER_MIN = 500  # 30 km/h. minutes * 500 = metres.


@dataclass(frozen=True)
class RoadGraph:
    kind: str
    nodes: dict[str, tuple[float, float]]
    edges: tuple[tuple[str, str, int, int], ...]
    meta: dict[str, object]

    def checksum(self) -> str:
        payload = json.dumps({"nodes": self.nodes, "edges": self.edges}, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()


def hand_checked_graph() -> RoadGraph:
    """Directed example network. Times match OPTIMIZATION_MODEL.md. Not a city road extract."""

    nodes = {
        "depot": (12.9400, 77.6220),
        "A": (12.9420, 77.6240),
        "B": (12.9440, 77.6280),
        "U": (12.9460, 77.6260),
        "transfer": (12.9480, 77.6300),
        "facility": (12.9500, 77.6330),
        "isolated": (12.9380, 77.6200),
    }
    minutes = {
        ("depot", "A"): 10,
        ("A", "depot"): 10,
        ("depot", "B"): 20,
        ("B", "depot"): 20,
        ("depot", "U"): 10,
        ("U", "depot"): 10,
        ("A", "U"): 20,
        ("B", "transfer"): 15,
        ("transfer", "facility"): 25,
    }
    edges = tuple(
        (src, dst, minutes[(src, dst)] * SPEED_M_PER_MIN, minutes[(src, dst)]) for src, dst in minutes
    )
    return RoadGraph(
        kind="synthetic_hand_checked",
        nodes=nodes,
        edges=edges,
        meta={
            "speed_m_per_min": SPEED_M_PER_MIN,
            "speed_basis": "30 km/h simulation assumption",
            "one_way": ["B->transfer", "transfer->facility"],
            "crs": "EPSG:4326",
            "extent": EXTENT,
        },
    )


def research_grid() -> RoadGraph:
    """Small directed grid inside the research extent, used when a road extract is not loaded."""

    south, west = EXTENT["south"], EXTENT["west"]
    north, east = EXTENT["north"], EXTENT["east"]
    rows, cols = 4, 4
    nodes: dict[str, tuple[float, float]] = {}
    for row in range(rows):
        for col in range(cols):
            lat = south + (north - south) * row / (rows - 1)
            lon = west + (east - west) * col / (cols - 1)
            nodes[f"g{row}{col}"] = (round(lat, 6), round(lon, 6))
    edges: list[tuple[str, str, int, int]] = []
    for row in range(rows):
        for col in range(cols):
            here = f"g{row}{col}"
            if col + 1 < cols:
                edges.append(_link(here, f"g{row}{col + 1}", nodes))
            if row + 1 < rows:
                edges.append(_link(here, f"g{row + 1}{col}", nodes))
                edges.append(_link(f"g{row + 1}{col}", here, nodes))
            if row % 2 == 1 and col > 0:
                edges.append(_link(here, f"g{row}{col - 1}", nodes))
    return RoadGraph(
        kind="synthetic_research_grid",
        nodes=nodes,
        edges=tuple(edges),
        meta={
            "speed_m_per_min": SPEED_M_PER_MIN,
            "crs": "EPSG:4326",
            "extent": EXTENT,
            "note": "Synthetic grid inside the approximate extent. Not the Bengaluru road network.",
        },
    )


def _link(src: str, dst: str, nodes: dict[str, tuple[float, float]]) -> tuple[str, str, int, int]:
    distance = max(1, int(round(_haversine_m(nodes[src], nodes[dst]))))
    minutes = max(1, int(round(distance / SPEED_M_PER_MIN)))
    return (src, dst, distance, minutes)


def _haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    from math import asin, cos, radians, sin, sqrt

    lat1, lon1 = radians(a[0]), radians(a[1])
    lat2, lon2 = radians(b[0]), radians(b[1])
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * asin(sqrt(h))


def travel_matrix(graph: RoadGraph) -> dict[tuple[str, str], Travel | None]:
    """Shortest directed path. Missing paths stay None and are not given a fake finite cost."""

    network = nx.DiGraph()
    for node in graph.nodes:
        network.add_node(node)
    for src, dst, distance_m, minutes in graph.edges:
        network.add_edge(src, dst, distance_m=distance_m, minutes=minutes)
    matrix: dict[tuple[str, str], Travel | None] = {}
    for origin in graph.nodes:
        for destination in graph.nodes:
            if origin == destination:
                matrix[(origin, destination)] = Travel(0, 0)
                continue
            try:
                path = nx.shortest_path(network, origin, destination, weight="minutes")
            except nx.NetworkXNoPath:
                matrix[(origin, destination)] = None
                continue
            distance = 0
            minutes = 0
            for left, right in zip(path, path[1:]):
                distance += network.edges[left, right]["distance_m"]
                minutes += network.edges[left, right]["minutes"]
            matrix[(origin, destination)] = Travel(distance, minutes)
    return matrix


def path_nodes(graph: RoadGraph, origin: str, destination: str) -> list[str] | None:
    network = nx.DiGraph()
    for src, dst, _distance, minutes in graph.edges:
        network.add_edge(src, dst, minutes=minutes)
    try:
        return list(nx.shortest_path(network, origin, destination, weight="minutes"))
    except nx.NetworkXNoPath:
        return None
