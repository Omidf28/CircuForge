"""Shorten routed RC chains without moving terminals, branches or vias."""

from collections import Counter
from dataclasses import replace
from math import copysign, dist, sqrt

from circuforge.domain.board_placement import BoardSize, Keepout, Pad
from circuforge.domain.board_routing import Point, Trace, Via


def _separated(a: Trace, points: tuple[Point, ...], gap: float) -> bool:
    """Require a separating axis for the entire segment, including both ends."""
    for x, y, scale in ((1, 0, 1), (0, 1, 1), (1, 1, sqrt(2)), (1, -1, sqrt(2))):
        lo, hi = sorted((x * a.start[0] + y * a.start[1], x * a.end[0] + y * a.end[1]))
        bounds = [x * px + y * py for px, py in points]
        if max(min(bounds) - hi, lo - max(bounds)) >= gap * scale:
            return True
    return False


def _clear(trace: Trace, others: list[Trace], pads: list[Pad], vias: tuple[Via, ...], clearance: float) -> bool:
    radius = trace.width_mm / 2
    for pad in pads:
        if pad.net == trace.net or (trace.layer == "B.Cu" and not pad.drill_mm):
            continue
        corners = tuple((pad.x_mm + i * pad.width_mm / 2, pad.y_mm + j * pad.height_mm / 2)
                        for i in (-1, 1) for j in (-1, 1))
        if not _separated(trace, corners, radius + clearance):
            return False
    for via in vias:
        if via.centre not in (trace.start, trace.end):
            if not _separated(trace, (via.centre,), radius + via.diameter_mm / 2 + clearance):
                return False
    for other in others:
        if other.layer != trace.layer:
            continue
        shared = {trace.start, trace.end}.intersection((other.start, other.end))
        if shared and other.net == trace.net:
            # A positive dot product means overlapping or acute outgoing arms.
            p = next(iter(shared))
            a = trace.end if trace.start == p else trace.start
            b = other.end if other.start == p else other.start
            if (a[0] - p[0]) * (b[0] - p[0]) + (a[1] - p[1]) * (b[1] - p[1]) > 0:
                return False
        elif not _separated(trace, (other.start, other.end), radius + other.width_mm / 2 + clearance):
            return False
    return True


def _shortcuts(a: Point, b: Point):
    """Try the diagonal at either end of a shortest octilinear connection."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if a == b:
        return
    if not dx or not dy or abs(dx) == abs(dy):
        yield (a, b)
        return
    size = min(abs(dx), abs(dy))
    x, y = copysign(size, dx), copysign(size, dy)
    yield (a, (a[0] + x, a[1] + y), b)
    yield (a, (b[0] - x, b[1] - y), b)


def shorten_traces(traces: tuple[Trace, ...], pads: list[Pad], vias: tuple[Via, ...],
                   terminals: set[Point], clearance: float, keepouts: tuple[Keepout, ...] = (),
                   size: BoardSize | None = None) -> tuple[Trace, ...]:
    """Replace consecutive runs only when shorter and no more complex."""
    degree = Counter((t.net, t.layer, p) for t in traces for p in (t.start, t.end))
    fixed = terminals.union(v.centre for v in vias)
    result = list(traces)
    i = 0
    while i < len(result):
        first = result[i]
        stop = i + 1
        while stop < len(result):
            point = result[stop - 1].end
            nxt = result[stop]
            if (point != nxt.start or point in fixed or degree[first.net, first.layer, point] != 2
                    or (first.net, first.layer) != (nxt.net, nxt.layer)):
                break
            stop += 1
        for j in range(stop, i + 1, -1):
            run = result[i:j]
            length = sum(dist(t.start, t.end) for t in run)
            others = result[:i] + result[j:]
            for points in _shortcuts(first.start, run[-1].end):
                if sum(dist(a, b) for a, b in zip(points, points[1:])) >= length:
                    continue
                proposal = [replace(first, start=a, end=b, key=f"short:{first.layer}:{first.net}:{a}:{b}")
                            for a, b in zip(points, points[1:])]
                if all(_clear(t, others, pads, vias, clearance)
                       and (size is None or not size.vertices or size.contains(
                           (*map(min, t.start, t.end), *map(max, t.start, t.end)), .5 + t.width_mm / 2))
                       and all(_separated(t, area.corners, t.width_mm / 2 + clearance) for area in keepouts)
                       for t in proposal):
                    result[i:j] = proposal
                    break
            else:
                continue
            break
        i += 1
    return tuple(result)
