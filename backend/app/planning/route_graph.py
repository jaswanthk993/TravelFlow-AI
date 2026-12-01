"""Spatial place graph and route distance/transit calculations using NetworkX."""

import math
from typing import Dict, List, Sequence

import networkx as nx

from app.models import Place


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return radius_km * c


def estimate_city_transit_minutes(distance_km: float) -> int:
    """Convert distance into realistic urban metro/taxi travel minutes."""
    if distance_km < 0.4:
        return 6
    return max(10, min(60, round(distance_km * 2.8 + 8)))


def build_place_graph(places: Sequence[Place]) -> nx.Graph:
    """Build an undirected weighted graph of destination places with distance & transit weights."""
    graph = nx.Graph()
    for place in places:
        graph.add_node(
            place.id,
            name=place.name,
            category=place.category,
            latitude=place.latitude,
            longitude=place.longitude,
        )

    place_list = list(places)
    for idx, src in enumerate(place_list):
        for dst in place_list[idx + 1 :]:
            dist_km = haversine_km(src.latitude, src.longitude, dst.latitude, dst.longitude)
            transit_min = estimate_city_transit_minutes(dist_km)
            graph.add_edge(
                src.id,
                dst.id,
                distance_km=round(dist_km, 2),
                transit_minutes=transit_min,
            )
    return graph


def get_transit_minutes(graph: nx.Graph, src_place_id: str | None, dst_place_id: str | None) -> int:
    """Look up shortest-path transit minutes between two places on the NetworkX graph."""
    if not src_place_id or not dst_place_id or src_place_id == dst_place_id:
        return 0
    if src_place_id not in graph or dst_place_id not in graph:
        return 20
    if graph.has_edge(src_place_id, dst_place_id):
        return int(graph[src_place_id][dst_place_id]["transit_minutes"])
    try:
        return int(nx.shortest_path_length(graph, src_place_id, dst_place_id, weight="transit_minutes"))
    except nx.NetworkXNoPath:
        return 25


def order_places_for_day(
    graph: nx.Graph,
    place_ids: Sequence[str],
    anchor_place_id: str | None = None,
) -> List[str]:
    """Order a day's stops via greedy nearest-neighbor traversal over the NetworkX graph."""
    remaining = list(dict.fromkeys(place_ids))
    if len(remaining) <= 1:
        return remaining

    ordered: List[str] = []
    current = anchor_place_id if anchor_place_id in graph else remaining[0]
    if current in remaining:
        remaining.remove(current)
        ordered.append(current)

    while remaining:
        next_pid = min(remaining, key=lambda pid: get_transit_minutes(graph, current, pid))
        remaining.remove(next_pid)
        ordered.append(next_pid)
        current = next_pid

    return ordered


def compute_route_summary(graph: nx.Graph, ordered_place_ids: Sequence[str]) -> Dict[str, float]:
    """Compute total transit minutes and distance along an ordered sequence of places."""
    total_min = 0
    total_km = 0.0
    for idx in range(len(ordered_place_ids) - 1):
        a = ordered_place_ids[idx]
        b = ordered_place_ids[idx + 1]
        if a == b:
            continue
        if graph.has_edge(a, b):
            total_min += int(graph[a][b]["transit_minutes"])
            total_km += float(graph[a][b]["distance_km"])
        else:
            total_min += get_transit_minutes(graph, a, b)
    return {"total_transit_minutes": total_min, "total_distance_km": round(total_km, 2)}
