"""Bounded, deterministic placement search for the three-part RC board."""

from dataclasses import dataclass
from itertools import product
from math import dist, fsum

from circuforge.domain.board_placement import (
    BoardLayout, Placement, courtyard, geometry_findings, geometry_issues, placed_pads,
)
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
    """Translate only the free group when necessary to fit inside the board."""
    boxes = [courtyard(part) for part in layout.placements if part.ref not in layout.locked]
    if not boxes:
        return None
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
    return layout.with_placements(tuple(
        p if p.ref in layout.locked else _translate(p, dx, dy) for p in layout.placements
    ))


def _translate(part: Placement, dx: float, dy: float) -> Placement:
    return Placement(ref=part.ref, x_mm=round(part.x_mm + dx, 6), y_mm=round(part.y_mm + dy, 6),
                     rotation_deg=part.rotation_deg)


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

    fixed = {p.ref: p for p in layout.placements if p.ref in layout.locked}
    if len(fixed) == 3 or any(set(issue.refs) <= fixed.keys() for issue in geometry_findings(layout)):
        return
    # On the negative side the reference text faces J1, so allow more room.
    across_values = (3., 3.25, 3.5, -3.75, -4., -4.25)
    anchors = ("J1",)
    if fixed and "J1" not in fixed:
        # A locked passive can be wider than the generated quarter-turn
        # pose. Try fitting the free parts against either end of the net.
        anchors = tuple(sorted(fixed))
        across_values = (3., 3.75, 4.25, -3.75, -4.25, -4.75)
    insets = (.75, .5, .25, 0.) if len(anchors) == 1 else (.75, .25)
    for across, inset, anchor in product(across_values, insets, anchors):
        resistor = passive("R1", across, inset)
        capacitor = passive("C1", across, span - inset)
        parts = {"J1": header, "R1": resistor, "C1": capacitor}
        if anchor != "J1":
            dx = fixed[anchor].x_mm - parts[anchor].x_mm
            dy = fixed[anchor].y_mm - parts[anchor].y_mm
            parts = {ref: _translate(p, dx, dy) for ref, p in parts.items() if ref not in fixed}
        # Use the original objects, including fractional coordinates and angles.
        parts.update(fixed)
        candidate = layout.with_placements(tuple(parts[p.ref] for p in layout.placements))
        fitted = _fit(candidate)
        if fitted is not None and not geometry_issues(fitted):
            yield fitted


def _around_keepouts(layout: BoardLayout, header: Placement):
    """Try shifting the cluster to each side if J1 cannot anchor a legal layout."""
    left, top, right, bottom = courtyard(header)
    for area in layout.exclusions:
        for dx, dy in ((area.left - right - .5, 0), (area.right - left + .5, 0),
                       (0, area.top - bottom - .5), (0, area.bottom - top + .5)):
            shifted = _translate(header, dx, dy)
            # One legal compact arrangement per side limits route searches.
            candidate = next(_candidates(layout, shifted), None)
            if candidate is not None:
                yield candidate


def _inside_outline(layout: BoardLayout, header: Placement):
    """Try interior anchors when an edited contour removes the old header site."""
    for fx, fy in product((.25, .5, .75), repeat=2):
        shifted = Placement(ref="J1", x_mm=layout.size.width_mm * fx, y_mm=layout.size.height_mm * fy,
                            rotation_deg=header.rotation_deg)
        candidate = next(_candidates(layout, shifted), None)
        if candidate is not None:
            yield candidate


def auto_place(layout: BoardLayout, rules: RoutingRules = DEFAULT_RULES) -> PlacementResult:
    """Compare actual routed copper lengths. Keep ties and failures unchanged."""
    original = route_layout(layout, rules=rules)
    before = _length(original)
    if layout.copper is not None:
        return PlacementResult(layout, before, before, 0, False)
    best, length = layout, before
    header = next(p for p in layout.placements if p.ref == "J1")
    candidates = tuple(dict.fromkeys(_candidates(layout, header)))
    if not candidates and layout.exclusions and not layout.locked:
        candidates = tuple(dict.fromkeys(_around_keepouts(layout, header)))[:24]
    if not candidates and layout.size.vertices and not layout.locked:
        candidates = tuple(dict.fromkeys(_inside_outline(layout, header)))
    anchored = [candidate for candidate in candidates if not layout.locked and header in candidate.placements]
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
