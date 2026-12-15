"""Bounded, single-layer pointer guidance for the manual RC editor."""

from heapq import heappop, heappush
from math import dist

from circuforge.domain.board_outline import edges
from circuforge.domain.board_placement import BoardLayout, ManualCopper, Net
from circuforge.domain.board_routing import Point, RoutingRules
from circuforge.domain.manual_routing import _box_gap, _corners, pins, segment_gap
from circuforge.domain.trace_shortcuts import shortcuts

_STEP = .5
_LIMIT = 512
_MOVES = tuple((x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y)


def _collision_test(layout, copper, rules, net, layer):
    """Cull distant obstacles before checking the entire proposed segment."""
    obstacles = []
    radius = rules.width_mm / 2
    margin = radius + rules.clearance_mm

    def add(points, space):
        xs, ys = zip(*points)
        obstacles.append((min(xs)-space, min(ys)-space, max(xs)+space, max(ys)+space,
                          points, space))

    for edge in edges(layout.size.perimeter):
        add(edge, radius + .5)
    for area in layout.exclusions:
        add(area.corners, margin)
    for pad in pins(layout).values():
        if pad.net != net and (layer == "F.Cu" or pad.drill_mm):
            add(_corners(pad), margin)
    for other, point in copper.vias:
        if other != net:
            add((point, point), margin + rules.via_mm/2)
    for track in copper.tracks:
        if track.net != net and track.layer == layer:
            add((track.start, track.end), margin + radius)

    def clear(a, b):
        left, right = sorted((a[0], b[0]))
        top, bottom = sorted((a[1], b[1]))
        for x0, y0, x1, y1, shape, space in obstacles:
            if right < x0 or left > x1 or bottom < y0 or top > y1:
                continue
            gap = segment_gap(a, b, *shape) if len(shape) == 2 else _box_gap(a, b, shape)
            if gap < space - 1e-9:
                return False
        return True

    return clear


def _straighten(points):
    result = []
    for p in points:
        if len(result) >= 2:
            a, b = result[-2:]
            if abs(dist(a, b) + dist(b, p) - dist(a, p)) < 1e-9:
                result.pop()
        result.append(p)
    return tuple(result)


def suggest(layout: BoardLayout, copper: ManualCopper, rules: RoutingRules, net: Net,
            layer: str, start: Point, end: Point) -> tuple[Point, ...]:
    """Return an octilinear preview including exact endpoints, or no proposal.

    Search from the pad's own grid origin. At each expansion try both shortest
    exits to the off-grid cursor. The editor validates the complete draft again.
    """
    clear = _collision_test(layout, copper, rules, net, layer)
    for x, y in (start, end):
        if not layout.size.contains((x, y, x, y)) or not clear((x, y), (x, y)):
            return ()
    if dist(start, end) < .001:
        return ()
    frontier = [(0., 0., start)]
    parent = {start: None}
    costs = {start: 0.}
    for _ in range(_LIMIT):
        if not frontier:
            break
        _, cost, a = heappop(frontier)
        if cost > costs[a]:
            continue
        for path in ([(a,)] if a == end else shortcuts(a, end)):
            tail = [a]
            for x, y in path[1:]:
                p = round(x, 6), round(y, 6)
                if p != tail[-1]:
                    tail.append(p)
            if all(dist(p, q) >= .001 and clear(p, q) for p, q in zip(tail, tail[1:])):
                prefix = []
                while (a := parent[a]) is not None:
                    prefix.append(a)
                return _straighten(prefix[::-1] + tail)
        for dx, dy in _MOVES:
            b = round(a[0]+dx*_STEP, 6), round(a[1]+dy*_STEP, 6)
            score = cost + dist(a, b)
            if score >= costs.get(b, float("inf")) or not clear(a, b):
                continue
            parent[b], costs[b] = a, score
            heappush(frontier, (score + 1.25*dist(b, end), score, b))
    return ()
