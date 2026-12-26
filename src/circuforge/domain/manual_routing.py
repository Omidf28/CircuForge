"""Continuous clearance and connectivity checks for hand-edited RC copper."""

from collections import defaultdict
from math import dist

from circuforge.domain.board_outline import edges
from circuforge.domain.board_placement import BoardLayout, ManualCopper, Track, geometry_issues, placed_pads
from circuforge.domain.board_routing import RoutingRules, Trace, Via


def point_gap(p, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    if dx == dy == 0:
        return dist(p, a)
    t = ((p[0]-a[0])*dx + (p[1]-a[1])*dy) / (dx*dx + dy*dy)
    t = min(1., max(0., t))
    return dist(p, (a[0]+t*dx, a[1]+t*dy))


def segment_gap(a, b, c, d):
    def side(p, q, r):
        return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])

    if side(a, b, c)*side(a, b, d) < 0 and side(c, d, a)*side(c, d, b) < 0:
        return 0.
    return min(point_gap(a, c, d), point_gap(b, c, d), point_gap(c, a, b), point_gap(d, a, b))


def _box_gap(a, b, corners):
    (left, top), _, (right, bottom), _ = corners
    if left <= a[0] <= right and top <= a[1] <= bottom:
        return 0.
    return min(segment_gap(a, b, p, q) for p, q in edges(corners))


def pins(layout):
    return {f"{part.ref}.{i}": pad for part in layout.placements
            for i, pad in enumerate(placed_pads(part), 1)}


def _corners(pad):
    x, y = pad.x_mm, pad.y_mm
    dx, dy = pad.width_mm/2, pad.height_mm/2
    return ((x-dx, y-dy), (x+dx, y-dy), (x+dx, y+dy), (x-dx, y+dy))


def _warning(label, gap, required):
    if gap < required - 1e-9:
        return f"{label} · clearance {max(0, gap):.3f} mm < {required:.3f} mm"
    return ""


def _boundary(size, layout, a, b, radius, clearance):
    # A centreline starting inside cannot leave a simple polygon without
    # intersecting an edge. Check the entire segment, even between grid points.
    edge = min(segment_gap(a, b, p, q) for p, q in edges(size.perimeter))
    if not size.contains((a[0]-radius, a[1]-radius, a[0]+radius, a[1]+radius)):
        return "Copper outside the board outline"
    if warning := _warning("Board edge", edge-radius, .5):
        return warning
    if layout is None:
        return ""
    for i, area in enumerate(layout.exclusions, 1):
        hole = i - len(layout.keepouts)
        label = f"H{hole} margin" if hole > 0 else f"Keep-out {i}"
        if warning := _warning(label, _box_gap(a, b, area.corners)-radius, clearance):
            return warning
    return ""


def clearance_issue(layout: BoardLayout, copper: ManualCopper, rules: RoutingRules) -> str:
    """Report the first conflict. Pad rectangles conservatively bound rounded corners."""
    if issues := geometry_issues(layout):
        return issues[0]
    return check_spacing(layout.size, pins(layout), copper.tracks, copper.vias, rules, layout)


def check_spacing(size, pads, tracks, vias, rules, layout=None):
    """Continuous copper and edge checks, optionally including layout exclusions."""
    gap = rules.clearance_mm
    for name, pad in pads.items():
        corners = _corners(pad)
        if not size.contains((*corners[0], *corners[2]), .5):
            return f"Keep {name} at least 0.5 mm from the board edge."
    for index, (_, centre) in enumerate(vias):
        if not rules.allow_via:
            return "The active profile does not allow a via."
        radius = rules.via_mm/2
        for _, other in vias[:index]:
            if issue := _warning("Via to via", dist(centre, other)-rules.via_mm, gap):
                return issue
        if issue := _boundary(size, layout, centre, centre, radius, gap):
            return issue
        for name, pad in pads.items():
            if issue := _warning(f"Via to {name}", _box_gap(centre, centre, _corners(pad))-radius, gap):
                return issue
    for i, track in enumerate(tracks):
        # Reference editor tracks inherit their profile. Schematic traces
        # carry individual widths that must be checked on both sides.
        half = getattr(track, "width_mm", rules.width_mm) / 2
        a, b = track.start, track.end
        if dist(a, b) < .001:
            return "Use distinct track endpoints at least 0.001 mm apart."
        if issue := _boundary(size, layout, a, b, half, gap):
            return issue
        for name, pad in pads.items():
            if pad.net == track.net or (track.layer == "B.Cu" and not pad.drill_mm):
                continue
            if issue := _warning(f"{track.net} to {name}", _box_gap(a, b, _corners(pad))-half, gap):
                return issue
        for net, centre in vias:
            if net != track.net:
                if issue := _warning(f"{track.net} to via", point_gap(centre, a, b)-half-rules.via_mm/2, gap):
                    return issue
        for other in tracks[:i]:
            if other.layer != track.layer:
                continue
            if other.net == track.net:
                if {a, b} == {other.start, other.end}:
                    return f"Duplicate {track.net} segment"
                continue
            other_half = getattr(other, "width_mm", rules.width_mm) / 2
            space = segment_gap(a, b, other.start, other.end) - (half + other_half)
            if issue := _warning(f"{track.net} to {other.net}", space, gap):
                return issue
    return ""


def on_pad(point, pad):
    # Automatic grid endpoints can be up to 0.125 mm away on each axis.
    return dist(point, (pad.x_mm, pad.y_mm)) <= .2


def net_issue(layout: BoardLayout, copper: ManualCopper, net: str) -> str:
    """Require one connected, terminated graph per net with explicit layer transitions."""
    return check_net(pins(layout), copper.tracks, copper.vias, net)


def check_net(pads, tracks, vias, net):
    terminals = {key: p for key, p in pads.items() if p.net == net}
    graph = defaultdict(set)

    def link(a, b):
        graph[a].add(b)
        graph[b].add(a)

    for t in tracks:
        if t.net == net:
            link((t.layer, t.start), (t.layer, t.end))
    for via_net, centre in vias:
        if via_net == net:
            link(("F.Cu", centre), ("B.Cu", centre))
    for node in list(graph):
        layer, p = node
        for pin, pad in terminals.items():
            if (layer == "F.Cu" or pad.drill_mm) and on_pad(p, pad):
                link(node, pin)
        if len(graph[node]) < 2:
            return f"{net} has a loose end on {layer}."
    start = next(iter(terminals))
    seen, pending = set(), [start]
    while pending:
        node = pending.pop()
        if node not in seen:
            seen.add(node)
            pending.extend(graph[node] - seen)
    if not terminals.keys() <= seen or graph.keys() != seen:
        return f"{net} is incomplete. Connect all its pads."
    return ""


def check_copper(layout, copper, rules):
    if issue := clearance_issue(layout, copper, rules):
        return issue
    for net in ("VIN", "VOUT", "GND"):
        if issue := net_issue(layout, copper, net):
            return issue
    return ""


def snapshot(route):
    return ManualCopper(tracks=tuple(Track(net=t.net, start=t.start, end=t.end, layer=t.layer)
                                     for t in route.traces),
                        vias=tuple((v.net, v.centre) for v in route.vias))


def geometry(copper, rules):
    traces = tuple(Trace(f"manual:{i}", t.net, t.start, t.end, rules.width_mm, t.layer)
                   for i, t in enumerate(copper.tracks))
    vias = tuple(Via(net, centre, rules.via_mm) for net, centre in copper.vias)
    return traces, vias
