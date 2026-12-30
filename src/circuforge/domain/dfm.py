"""Local, illustrative manufacturing limits for the two-layer RC board."""

from dataclasses import dataclass
from itertools import combinations
from math import dist, hypot

from circuforge.domain.board_outline import edges
from circuforge.domain.board_placement import BoardLayout, geometry_issues
from circuforge.domain.ground_plane import fill
from circuforge.domain.manual_routing import clearance_issue, pins, point_gap, snapshot
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import DEFAULT_RULES, RoutingRules
from circuforge.domain.schematic import BOARD, Schematic
from circuforge.domain.schematic_router import RoutingOptions, route_schematic, schematic_pads


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str


def review(layout: BoardLayout, rules: RoutingRules = DEFAULT_RULES) -> tuple[Check, ...]:
    """Stop dependent checks when routing fails. Distances are millimetres."""
    problems = geometry_issues(layout)
    route = route_layout(layout, rules=rules)
    error = " ".join(problems) or route.error
    if error:
        return (Check("Placement and routing", False, error),)
    warning = clearance_issue(layout, snapshot(route), rules)
    checks = [Check("Placement and routing", True, "All RC nets connected"),
              Check("Copper geometry", not warning, warning or "Active spacing and edge checks passed")]
    plane = fill(layout, route, rules) if layout.ground_plane else None
    return _dimensions(checks, pins(layout), layout.holes, layout.size, route, rules, plane)


def review_schematic(sheet: Schematic, options: RoutingOptions = RoutingOptions(), route=None) -> tuple[Check, ...]:
    """Review the same validated, immutable routing result used for manufacturing."""
    try:
        from circuforge.domain.pcb_revisions import validate_copper
        route = route_schematic(sheet, options) if route is None else validate_copper(sheet, options, route)
        pads = schematic_pads(sheet)
    except ValueError as exc:
        return (Check("Placement and routing", False, str(exc)),)
    checks = [
        Check("Placement and routing", True, f"{len(pads)} pads on {len(sheet.parts)} parts"),
        Check("Copper geometry", True, "Route spacing and connectivity passed"),
    ]
    openings = [(pin, pad) for pin, pad in pads.items()]
    gaps = [(hypot(max(0, abs(a.x_mm-b.x_mm)-(a.width_mm+b.width_mm)/2),
                   max(0, abs(a.y_mm-b.y_mm)-(a.height_mm+b.height_mm)/2)), i, j)
            for (i, a), (j, b) in combinations(openings, 2) if not a.net or a.net != b.net]
    gap, i, j = min(gaps)
    checks.append(Check("Pad clearance", gap >= DEFAULT_RULES.clearance_mm - 1e-9,
                        f"{i} / {j}  {gap:.3f} mm  (minimum {DEFAULT_RULES.clearance_mm:.3f} mm)"))
    return _dimensions(checks, pads, (), BOARD, route, DEFAULT_RULES,
                       route.plane if options.ground_plane else None)


def _dimensions(checks, pads, mechanical, size, route, rules, plane):

    def minimum(name, values, limit):
        value, item = min(values)
        checks.append(Check(name, value >= limit - 1e-9,
                            f"{item}  {value:.3f} mm  (minimum {limit:.3f} mm)"))

    minimum("Track width", ((t.width_mm, t.net) for t in route.traces), .20)
    minimum("Clearance setting", [(rules.clearance_mm, "Profile")], .20)
    holes = [(key, (p.x_mm, p.y_mm), p.drill_mm) for key, p in pads.items() if p.drill_mm]
    rings = [((min(p.width_mm, p.height_mm)-p.drill_mm)/2, key)
             for key, p in pads.items() if p.drill_mm]
    for i, via in enumerate(route.vias, 1):
        holes.append((f"Via {i}", via.centre, via.drill_mm))
        rings.append(((via.diameter_mm-via.drill_mm)/2, f"Via {i}"))
    holes.extend((f"H{i}", (h.x_mm, h.y_mm), h.diameter_mm) for i, h in enumerate(mechanical, 1))
    minimum("Annular ring", rings, .15)
    minimum("Drill diameter", ((d, key) for key, _, d in holes), .30)
    minimum("Hole wall gap", ((dist(a, b)-(d+e)/2, f"{i} / {j}")
                             for (i, a, d), (j, b, e) in combinations(holes, 2)), .25)
    minimum("Drill to edge", ((point_gap(p, a, b)-d/2, key) for key, p, d in holes
                              for a, b in edges(size.perimeter)), .50)
    # Bounding boxes conservatively enclose the rounded mask apertures.
    openings = [(key, p.x_mm, p.y_mm, p.width_mm, p.height_mm) for key, p in pads.items()]
    openings.extend((f"H{i}", h.x_mm, h.y_mm, h.diameter_mm, h.diameter_mm)
                    for i, h in enumerate(mechanical, 1))
    minimum("Mask web", ((hypot(max(0, abs(x-u)-(w+s)/2), max(0, abs(y-v)-(h+t)/2)), f"{i} / {j}")
                         for (i, x, y, w, h), (j, u, v, s, t) in combinations(openings, 2)), .10)
    if plane is not None:
        area = sum((u-x)*(v-y) for x, y, u, v in plane)
        checks.append(Check("GND plane", area > 0, f"{area:.2f} mm² connected to J1.3"))
    return tuple(checks)
