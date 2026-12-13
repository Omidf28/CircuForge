"""Bounded, deterministic placement search for the three-part RC board."""

from dataclasses import dataclass
from itertools import product
from math import dist, fsum

from circuforge.domain.board_placement import BoardLayout, Placement, courtyard, geometry_issues, placed_pads
from circuforge.domain.rc_router import Route, route_layout
from circuforge.domain.routing_rules import DEFAULT_RULES, RoutingRules


@dataclass(frozen=True)
class PlacementResult:
    layout: BoardLayout
    before_mm: float | None
    after_mm: float | None
    evaluated: int
    changed: bool


def _length(route: Route) -> float | None:
    if route.error or not route.traces:
        return None
    return fsum(dist(trace.start, trace.end) for trace in route.traces)


def _fit(layout: BoardLayout) -> BoardLayout | None:
    """Translate the group only when necessary to fit inside the board."""
    boxes = [courtyard(part) for part in layout.placements]
    offsets = []
    for axis, limit in enumerate((layout.size.width_mm, layout.size.height_mm)):
        low = .5 - min(box[axis] for box in boxes)
        high = limit - .5 - max(box[axis + 2] for box in boxes)
        if low > high:
            return None
        offsets.append(min(max(0., low), high))
    dx, dy = offsets
    if not dx and not dy:
        return layout
    return BoardLayout(size=layout.size, placements=tuple(
        Placement(ref=p.ref, x_mm=round(p.x_mm + dx, 6), y_mm=round(p.y_mm + dy, 6),
                  rotation_deg=p.rotation_deg) for p in layout.placements
    ))


def _candidates(layout: BoardLayout, header: Placement):
    # Work in header coordinates. VIN, VOUT and GND run along local +Y.
    # Point the two VOUT terminals towards one another near the middle pin.
    angle = header.rotation_deg
    ux, uy = ((1, 0), (0, 1), (-1, 0), (0, -1))[angle // 90]
    # Clamp even drafts at the coordinate limit before constructing neighbours.
    x = min(max(header.x_mm, 0.), layout.size.width_mm)
    y = min(max(header.y_mm, 0.), layout.size.height_mm)
    header = Placement(ref="J1", x_mm=x, y_mm=y, rotation_deg=angle)
    vin, _, gnd = placed_pads(header)
    span = dist((vin.x_mm, vin.y_mm), (gnd.x_mm, gnd.y_mm))

    def passive(ref, across, along):
        return Placement(ref=ref, x_mm=round(x + ux * across - uy * along, 6),
                         y_mm=round(y + uy * across + ux * along, 6),
                         rotation_deg=(angle + 90) % 360)

    # On the negative side the reference text faces J1, so allow more room.
    for across, inset in product((3., 3.25, 3.5, -3.75, -4., -4.25), (.75, .5, .25, 0.)):
        resistor = passive("R1", across, inset)
        capacitor = passive("C1", across, span - inset)
        parts = {"J1": header, "R1": resistor, "C1": capacitor}
        candidate = BoardLayout(size=layout.size, placements=tuple(parts[p.ref] for p in layout.placements))
        fitted = _fit(candidate)
        if fitted is not None and not geometry_issues(fitted):
            yield fitted


def auto_place(layout: BoardLayout, rules: RoutingRules = DEFAULT_RULES) -> PlacementResult:
    """Compare actual routed copper lengths. Keep ties and failures unchanged."""
    original = route_layout(layout, rules=rules)
    before = _length(original)
    best, length = layout, before
    header = next(p for p in layout.placements if p.ref == "J1")
    candidates = tuple(dict.fromkeys(_candidates(layout, header)))
    anchored = [candidate for candidate in candidates if header in candidate.placements]
    count = 0
    for candidate in anchored or candidates:
        if candidate == layout:
            continue
        count += 1
        route = route_layout(candidate, rules=rules)
        score = _length(route)
        if score is not None and (length is None or score < length - 1e-6):
            best, length = candidate, score
    return PlacementResult(best, before, length, count, best != layout)
