"""Conservative connected B.Cu GND pour on a quarter-millimetre grid."""

from collections import defaultdict
from functools import lru_cache
from math import ceil, floor

from circuforge.domain.board_outline import spans
from circuforge.domain.board_placement import BoardLayout, BoardSize, Bounds, Keepout, Pad
from circuforge.domain.manual_routing import pins
from circuforge.domain.rc_router import Route
from circuforge.domain.routing_rules import RoutingRules

STEP = .25
EDGE = .5


def _obstacles(exclusions, pads, route, clearance):
    for area in exclusions:
        yield (area.left, area.top), (area.right, area.bottom), clearance, True
    for pad in pads.values():
        if pad.drill_mm and pad.net != "GND":
            x, y = pad.x_mm, pad.y_mm
            w, h = pad.width_mm/2, pad.height_mm/2
            yield (x-w, y-h), (x+w, y+h), clearance, True
    for via in route.vias:
        if via.net != "GND":
            yield via.centre, via.centre, clearance + via.diameter_mm/2, False
    for track in route.traces:
        if track.layer == "B.Cu" and track.net != "GND":
            a, b = sorted((track.start, track.end), key=lambda p: p[1])
            yield a, b, clearance + track.width_mm/2, False


def _blocked(top, bottom, obstacles):
    """Clip each expanded segment to this strip before projecting onto X."""
    for (x, y), (u, v), margin, box in obstacles:
        if v + margin <= top or y - margin >= bottom:
            continue
        if not box and v != y:
            slope = (u-x)/(v-y)
            u = x + slope * (min(v, bottom+margin)-y)
            x += slope * (max(y, top-margin)-y)
        yield floor((min(x, u)-margin)/STEP), ceil((max(x, u)+margin)/STEP)


@lru_cache(maxsize=16)
def fill(layout: BoardLayout, route: Route, rules: RoutingRules) -> tuple[Bounds, ...]:
    """Return disjoint rectangles reachable from J1.3 by shared cell edges."""
    if not layout.ground_plane or route.error:
        return ()
    return connected_fill(layout.size, pins(layout), route, rules.clearance_mm, layout.exclusions)


def connected_fill(size: BoardSize, pads: dict[str, Pad], route: Route, clearance: float,
                   exclusions: tuple[Keepout, ...] = ()) -> tuple[Bounds, ...]:
    """Flood B.Cu from the plated ground pin using the resolved pad nets."""
    pad = pads.get("J1.3")
    if route.error or pad is None or pad.net != "GND" or not pad.drill_mm:
        return ()
    obstacles = tuple(_obstacles(exclusions, pads, route, clearance))
    seed = None
    neighbors = {}
    previous = []
    for row in range(2, floor((size.height_mm-EDGE)/STEP)):
        top, bottom = row*STEP, (row+1)*STEP
        intervals = (spans(size.vertices, top-EDGE, bottom+EDGE) if size.vertices
                     else [(0, size.width_mm)])
        blocks = sorted(_blocked(top, bottom, obstacles))
        current = []
        for left, right in intervals:
            start, end = ceil((left+EDGE)/STEP), floor((right-EDGE)/STEP)
            for lo, hi in blocks + [(end, end)]:
                stop = min(lo, end)
                if stop > start:
                    node = (row, start, stop)
                    neighbors[node] = []
                    current.append(node)
                    if top <= pad.y_mm < bottom and start*STEP <= pad.x_mm < stop*STEP:
                        seed = node
                    for prior in previous:
                        if prior[1] < stop and prior[2] > start:
                            neighbors[prior].append(node)
                            neighbors[node].append(prior)
                start = max(start, hi)
                if start >= end:
                    break
        previous = current

    pending = [seed] if seed else []
    seen = set()
    while pending:
        node = pending.pop()
        if node not in seen:
            seen.add(node)
            pending.extend(neighbors[node])
    rectangles = []
    last = {}
    for row, a, b in sorted(seen):
        i = last.get((a, b))
        if i is not None and rectangles[i][3] == row*STEP:
            rectangles[i] = (*rectangles[i][:3], (row+1)*STEP)
        else:
            last[a, b] = len(rectangles)
            rectangles.append((a*STEP, row*STEP, b*STEP, (row+1)*STEP))
    return tuple(rectangles)


def contour(rectangles: tuple[Bounds, ...]):
    """Encode one connected KiCad fill with zero-area cuts to interior holes.

    Neighboring strips can share just part of a horizontal edge. Split at
    all junctions, cancel the internal edges and retain only enough paired
    edges to join separate boundary loops into one closed walk.
    """
    levels = defaultdict(set)
    for x, y, u, v in rectangles:
        levels[y].update((x, u))
        levels[v].update((x, u))
    boundary = set()
    seams = []
    for x, y, u, v in rectangles:
        boundary.update((((x, v), (x, y)), ((u, y), (u, v))))
        for height in (y, v):
            row = sorted((p, height) for p in levels[height] if x <= p <= u)
            if height == v:
                row.reverse()
            for a, b in zip(row, row[1:]):
                if (b, a) in boundary:
                    boundary.remove((b, a))
                    seams.append((a, b))
                else:
                    boundary.add((a, b))

    parent = {}

    def root(p):
        parent.setdefault(p, p)
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    graph = defaultdict(list)
    for a, b in sorted(boundary):
        graph[a].append(b)
        parent[root(a)] = root(b)
    for a, b in seams:
        if root(a) != root(b):
            parent[root(a)] = root(b)
            graph[a].append(b)
            graph[b].append(a)

    stack = [min(graph)]
    walk = []
    while stack:
        if graph[stack[-1]]:
            stack.append(graph[stack[-1]].pop())
        else:
            walk.append(stack.pop())
    if any(graph.values()) or walk[0] != walk[-1]:
        raise ValueError("Disconnected ground plane boundary")
    return tuple(reversed(walk[1:]))
