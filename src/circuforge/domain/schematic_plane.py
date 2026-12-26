"""Connected back copper and optional ground stitches for passive drawings."""

from dataclasses import replace
from math import copysign, dist, fsum, isclose

from circuforge.domain.board_placement import Bounds, Pad
from circuforge.domain.board_routing import Point, Trace, Via
from circuforge.domain.ground_plane import EDGE, STEP, connected_fill
from circuforge.domain.manual_routing import _box_gap, _corners, point_gap
from circuforge.domain.rc_router import Route
from circuforge.domain.routing_rules import DEFAULT_RULES
from circuforge.domain.schematic import BOARD

_MAX_STITCHES = 8
_REACH_MM = 5.0
_PITCH_MM = 2.5
_GAP = DEFAULT_RULES.clearance_mm


def covers_via(rectangles: tuple[Bounds, ...], via: Via) -> bool:
    """Require the entire annulus bounding square inside the connected pour.

    The fill rectangles have disjoint interiors. Summing intersection areas
    accounts for an annulus straddling several strips of the same plane.
    """
    x, y = via.centre
    r = via.diameter_mm / 2
    area = fsum(max(0., min(x+r, right) - max(x-r, left))
                * max(0., min(y+r, bottom) - max(y-r, top))
                for left, top, right, bottom in rectangles)
    return isclose(area, via.diameter_mm**2, abs_tol=1e-9)


def _clear(via: Via, route: Route, pads: dict[str, Pad]) -> bool:
    p = via.centre
    x, y = p
    radius = via.diameter_mm / 2
    if not BOARD.contains((x-radius, y-radius, x+radius, y+radius), EDGE):
        return False
    margin = radius + _GAP
    if any(dist(p, other.centre) < margin + other.diameter_mm/2 for other in route.vias):
        return False
    if any(_box_gap(p, p, _corners(pad)) < margin for pad in pads.values()):
        return False
    return all(point_gap(p, t.start, t.end) >= margin + t.width_mm/2
               for t in route.traces if t.net != "GND")


def _sites(traces: tuple[Trace, ...]):
    """Interior points of axial and 45-degree ground tracks on the routing grid."""
    for index, t in enumerate(traces):
        if t.net != "GND" or t.layer != "F.Cu":
            continue
        x, y = t.start
        dx, dy = t.end[0]-x, t.end[1]-y
        if dx and dy and abs(dx) != abs(dy):
            continue
        sx = copysign(STEP, dx) if dx else 0.
        sy = copysign(STEP, dy) if dy else 0.
        for i in range(1, round(max(abs(dx), abs(dy))/STEP)):
            yield index, (x+i*sx, y+i*sy)


def _split(traces: tuple[Trace, ...], cuts: dict[int, list[Point]]) -> tuple[Trace, ...]:
    result = []
    for index, t in enumerate(traces):
        if index not in cuts:
            result.append(t)
            continue
        points = [t.start, *sorted(cuts[index], key=lambda p: dist(t.start, p)), t.end]
        for i, (a, b) in enumerate(zip(points, points[1:])):
            result.append(replace(t, key=f"stitch:{t.key}:{i}", start=a, end=b))
    return tuple(result)


def add_plane(route: Route, pads: dict[str, Pad], *, stitch: bool
              ) -> tuple[tuple[Trace, ...], tuple[Via, ...], tuple[Bounds, ...]]:
    """Keep all routed copper and optionally tie grounded SMD pads to the pour."""
    route.require_traces()
    plane = connected_fill(BOARD, pads, route, _GAP)
    if not plane:
        raise ValueError("Cannot connect the ground plane to J1.3.")
    if not stitch:
        return route.traces, route.vias, plane

    sites = list(_sites(route.traces))
    stitches: list[Via] = []
    cuts: dict[int, list[Point]] = {}
    for _, pad in sorted(pads.items()):
        if pad.net != "GND" or pad.drill_mm:
            continue
        centre = pad.x_mm, pad.y_mm
        nearby = ((dist(centre, p), p, index) for index, p in sites)
        for _, p, index in sorted(site for site in nearby if site[0] <= _REACH_MM):
            if any(dist(p, v.centre) < _PITCH_MM for v in stitches):
                continue
            via = Via("GND", p)
            if covers_via(plane, via) and _clear(via, route, pads):
                stitches.append(via)
                cuts.setdefault(index, []).append(p)
                break
        if len(stitches) == _MAX_STITCHES:
            break
    return _split(route.traces, cuts), route.vias + tuple(stitches), plane
