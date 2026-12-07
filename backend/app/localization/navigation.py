"""Return-to-vehicle guidance at three capability levels (spec §13).

Level A — verified indoor graph + localisation reference: A* routing that refuses
          vehicle-only, restricted and unknown edges and validates continuity.
Level B — recorded walking route (pedestrian dead reckoning): reversed path with growing
          uncertainty; never presented as turn-by-turn.
Level C — landmarks: floor / zone / spot / photo / known landmarks + an explicit list of what is
          unavailable.
No invented maps: if no verified graph exists, Level A is simply not offered.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Literal

EdgeKind = Literal["corridor", "stairs", "elevator", "escalator", "pedestrian_ramp", "vehicle_lane", "restricted", "unknown"]
WALKABLE: set[str] = {"corridor", "stairs", "elevator", "escalator", "pedestrian_ramp"}
ACCESSIBLE: set[str] = {"corridor", "elevator", "pedestrian_ramp"}


@dataclass(frozen=True)
class Node:
    id: str
    floor: int
    x: float  # metres, local garage frame
    y: float
    kind: str = "point"   # point | elevator | stairs | entrance | parking_space | zone
    label: str | None = None


@dataclass(frozen=True)
class Edge:
    a: str
    b: str
    kind: EdgeKind
    length_m: float | None = None


@dataclass
class IndoorGraph:
    facility_id: str
    version: str
    verified: bool
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)

    def neighbours(self, node_id: str, accessible_only: bool) -> list[tuple[str, float, Edge]]:
        out = []
        allowed = ACCESSIBLE if accessible_only else WALKABLE
        for e in self.edges:
            if e.kind not in allowed:
                continue  # never through vehicle lanes, restricted areas or unknown paths
            if e.a == node_id:
                other = e.b
            elif e.b == node_id:
                other = e.a
            else:
                continue
            out.append((other, e.length_m if e.length_m is not None else self._dist(node_id, other), e))
        return out

    def _dist(self, a: str, b: str) -> float:
        na, nb = self.nodes[a], self.nodes[b]
        return math.hypot(na.x - nb.x, na.y - nb.y) + abs(na.floor - nb.floor) * 3.0


@dataclass
class Route:
    node_ids: list[str]
    length_m: float
    edge_kinds: list[str]


class RouteError(Exception):
    pass


def validate_graph(g: IndoorGraph) -> list[str]:
    problems = []
    ids = set(g.nodes)
    for e in g.edges:
        if e.a not in ids or e.b not in ids:
            problems.append(f"edge {e.a}->{e.b} references a missing node")
        elif e.kind in ("corridor", "pedestrian_ramp") and g.nodes[e.a].floor != g.nodes[e.b].floor:
            problems.append(f"same-floor edge {e.a}->{e.b} joins different floors")
    return problems


def a_star(g: IndoorGraph, start: str, goal: str, accessible_only: bool = False) -> Route:
    if not g.verified:
        raise RouteError("indoor map is not verified; level A routing disabled")
    if start not in g.nodes or goal not in g.nodes:
        raise RouteError("start or goal not in map")
    problems = validate_graph(g)
    if problems:
        raise RouteError("; ".join(problems))
    open_heap: list[tuple[float, float, str]] = [(0.0, 0.0, start)]
    came: dict[str, tuple[str, Edge]] = {}
    best = {start: 0.0}
    while open_heap:
        _, cost, cur = heapq.heappop(open_heap)
        if cur == goal:
            path, kinds = [goal], []
            while path[-1] != start:
                prev, edge = came[path[-1]]
                kinds.append(edge.kind)
                path.append(prev)
            path.reverse()
            kinds.reverse()
            return Route(path, round(cost, 1), kinds)
        if cost > best.get(cur, math.inf):
            continue
        for nxt, w, edge in g.neighbours(cur, accessible_only):
            nc = cost + w
            if nc < best.get(nxt, math.inf):
                best[nxt] = nc
                came[nxt] = (cur, edge)
                heapq.heappush(open_heap, (nc + g._dist(nxt, goal) * 0.999, nc, nxt))
    raise RouteError("no walkable route" + (" with step-free access" if accessible_only else ""))


# --------------------------------------------------------------------------- level B
@dataclass(frozen=True)
class PdrStep:
    dx: float  # metres east
    dy: float  # metres north
    dz: float = 0.0


@dataclass
class ReverseGuidance:
    bearing_deg: float
    distance_m: float
    vertical_m: float
    uncertainty_m: float
    reversed_path: list[tuple[float, float]]
    note: str


def reverse_recorded_route(steps: list[PdrStep], drift_fraction: float = 0.05) -> ReverseGuidance:
    """Turn a car->here PDR trace into here->car guidance.

    PDR heading drift typically grows with distance; we model 1-sigma error as a fraction of the
    path length walked (default 5 %, to be calibrated in the pilot). No turn-by-turn claims.
    """
    if not steps:
        raise ValueError("no recorded route")
    pts = [(0.0, 0.0)]
    z = 0.0
    walked = 0.0
    for s in steps:
        pts.append((pts[-1][0] + s.dx, pts[-1][1] + s.dy))
        z += s.dz
        walked += math.hypot(s.dx, s.dy)
    end_x, end_y = pts[-1]
    back = [(x - end_x, y - end_y) for x, y in reversed(pts)]
    dx, dy = -end_x, -end_y
    bearing = (math.degrees(math.atan2(dx, dy)) + 360) % 360
    return ReverseGuidance(
        bearing_deg=round(bearing, 1), distance_m=round(math.hypot(dx, dy), 1), vertical_m=round(-z, 1),
        uncertainty_m=round(max(3.0, walked * drift_fraction), 1), reversed_path=back,
        note="Direction and distance are estimates from your walking route, not turn-by-turn directions.",
    )


# --------------------------------------------------------------------------- capability
def choose_level(*, verified_graph: bool, localisation_reference: bool, recorded_route: bool,
                 has_landmarks: bool) -> tuple[str, list[str]]:
    reasons = []
    if verified_graph and localisation_reference:
        return "A_verified_map", reasons
    if not verified_graph:
        reasons.append("no verified indoor map for this facility")
    elif not localisation_reference:
        reasons.append("indoor map exists but your position inside it is unknown")
    if recorded_route:
        return "B_recorded_route", reasons
    reasons.append("no reliable walking route was recorded")
    if has_landmarks:
        return "C_landmarks", reasons
    reasons.append("no floor, zone, spot, photo or landmark was captured")
    return "none", reasons
