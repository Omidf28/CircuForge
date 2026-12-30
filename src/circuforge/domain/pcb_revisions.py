"""Historical PCB geometry. Never synthesize missing copper for an old revision."""
from collections import defaultdict
from dataclasses import dataclass, replace
from math import isfinite

from circuforge.domain.board_routing import Trace, Via
from circuforge.domain.schematic import BOARD, Pose, Schematic
from circuforge.domain.schematic_router import (
    OptimizedRoute, RoutingOptions, _validate, schematic_pads,
)
from circuforge.domain.schematic_plane import add_plane
from circuforge.domain.specs import Model


class BoardState(Model):
    options: RoutingOptions = RoutingOptions()
    route: OptimizedRoute | None = None

    def checked(self, sheet: Schematic):
        if self.route is not None:
            validate_copper(sheet, self.options, self.route)
        return self


def _check_overlap(traces):
    """A stitch can split one run into two. Do not retain both representations."""
    spans = defaultdict(list)
    for trace in traces:
        (x, y), (u, v) = sorted((trace.start, trace.end))
        if x == u:
            line, interval = ("vertical", x), (y, v)
        else:
            slope = 0 if y == v else (1 if v > y else -1)
            line, interval = (slope, y - slope*x), (x, u)
        spans[trace.net, trace.layer, line].append(interval)
    for (net, layer, _), intervals in spans.items():
        intervals.sort()
        if any(a[1] > b[0] for a, b in zip(intervals, intervals[1:])):
            raise ValueError(f"Overlapping {net} tracks on {layer}. Select the related removals too.")


def validate_copper(sheet, options, route, *, refill=False):
    """Check archived or combined geometry against the actual board, not an autoroute."""
    pads = schematic_pads(sheet)
    nets = {p.net for p in pads.values() if p.net}
    if route.stitches and not options.stitch:
        raise ValueError("Select the stitching option together with its GND vias.")
    if (route.error or not 1 <= len(route.traces) <= 512 or len(route.vias) > 96
            or not 0 <= route.stitches <= min(8, len(route.vias))):
        raise ValueError("Invalid route size or stitching settings.")
    if len({t.key for t in route.traces}) != len(route.traces):
        raise ValueError("Duplicate track identifier.")
    for t in route.traces:
        if (not t.key or len(t.key) > 240 or not t.key.isprintable() or t.layer not in ("F.Cu", "B.Cu")
                or t.width_mm != options.width_for(t.net)):
            raise ValueError("Check track identifiers, layers and the width preset.")
    for v in route.vias:
        if (v.diameter_mm, v.drill_mm) != (.8, .4):
            raise ValueError("Unexpected via dimensions.")
    for item in (*route.traces, *route.vias):
        points = (item.centre,) if isinstance(item, Via) else (item.start, item.end)
        if item.net not in nets or any(not 0 <= x <= BOARD.width_mm or not 0 <= y <= BOARD.height_mm
                                       or x % .25 or y % .25 for x, y in points):
            raise ValueError("Unknown net or off-grid copper.")
    if route.original_mm is not None and not isfinite(route.original_mm):
        raise ValueError("Invalid length.")
    _check_overlap(route.traces)
    # Validate coordinates before generating a fill. A stitch still has to land
    # on complete front copper and a connected rear plane.
    plane = add_plane(route, pads, stitch=False)[2] if options.ground_plane else ()
    if refill:
        route = replace(route, plane=plane)
    elif route.plane != plane:
        raise ValueError("Rear ground fill does not match copper.")
    return _validate(route, pads, sorted(nets), options, route.stitches)


@dataclass(frozen=True)
class BoardVersion:
    sheet: Schematic
    board: BoardState

    def nets(self):
        return self.sheet.nets()


@dataclass(frozen=True)
class BoardChange:
    key: tuple
    field: str
    item: str
    current: str
    source: str
    net: str = ""

    @property
    def action(self):
        return "Add" if not self.current else "Remove" if not self.source else "Change"


def track_key(t):
    return ("Track", t.net, t.layer, *sorted((t.start, t.end)))


def via_key(v):
    return ("Via", v.net, v.centre)


def _items(version):
    route = version.board.route
    if not route:
        return {}
    items = {track_key(t): t for t in route.traces}
    for i, v in enumerate(route.vias):
        items[via_key(v)] = (v, i >= len(route.vias) - route.stitches)
    return items


def _xy(p):
    return f"{p[0]:g}, {p[1]:g}"


def _describe(item):
    if isinstance(item, Trace):
        return f"{_xy(item.start)} → {_xy(item.end)} · {item.width_mm:g}"
    if item:
        return _xy(item[0].centre) + (" · stitch" if item[1] else " · via")
    return ""


def _pose(p):
    return Pose(x_mm=p.position_mm[0], y_mm=p.position_mm[1],
                rotation_deg=p.pcb.rotation_deg if p.pcb else 0)


def compare_boards(base, source):
    for v in (base, source):
        if not v.sheet.supports_pcb or not v.sheet.parts:
            raise ValueError("Choose two nonempty PCB drawings.")
    changes = []
    old = {p.ref: p for p in base.sheet.parts}
    new = {p.ref: p for p in source.sheet.parts}
    if old.keys() != new.keys():
        raise ValueError("Part lists differ. Compare the schematic first.")
    for ref in sorted(old):
        if old[ref].footprint.ref != new[ref].footprint.ref:
            raise ValueError(f"{ref} package differs. Restore the schematic model first.")
        a, b = _pose(old[ref]), _pose(new[ref])
        if (a.x_mm, a.y_mm) != (b.x_mm, b.y_mm):
            changes.append(BoardChange(("Position", ref), "XY mm", ref,
                                       _xy(old[ref].position_mm), _xy(new[ref].position_mm)))
        if a.rotation_deg != b.rotation_deg:
            changes.append(BoardChange(("Angle", ref), "Rotation", ref,
                                       f"{a.rotation_deg}°", f"{b.rotation_deg}°"))
    if (base.board.route or source.board.route) and base.nets() != source.nets():
        raise ValueError("Pin networks differ. Restore schematic wiring first.")
    for attr, label in (("ground_plane", "B.Cu fill"), ("stitch", "Stitching"), ("current_ma", "Preset mA")):
        a, b = (getattr(v.board.options, attr) for v in (base, source))
        if a != b:
            changes.append(BoardChange(("Option", attr), label, "Board", str(a), str(b)))
    before, after = _items(base), _items(source)
    for key in sorted(before.keys() | after.keys()):
        a, b = before.get(key), after.get(key)
        if a and b and (a == b or isinstance(a, Trace) and a.width_mm == b.width_mm):
            continue
        field = key[2] if key[0] == "Track" else "Via"
        changes.append(BoardChange(key, field, key[1] + " " + key[0], _describe(a), _describe(b), key[1]))
    return tuple(changes)


def restore_board(base, source, selected, *, placement_only=False):
    chosen = set(selected)
    available = set(compare_boards(base, source))
    if not chosen <= available:
        raise ValueError("Compare the boards again before restoring.")
    keys = {c.key for c in chosen}
    parts = []
    incoming = {p.ref: p for p in source.sheet.parts}
    for p in base.sheet.parts:
        xy, angle = ("Position", p.ref) in keys, ("Angle", p.ref) in keys
        if xy or angle:
            a, b = _pose(p), _pose(incoming[p.ref])
            pos = b if xy else a
            pose = Pose(x_mm=pos.x_mm, y_mm=pos.y_mm, rotation_deg=(b if angle else a).rotation_deg)
            p = p.model_copy(update={"pcb": pose})
        parts.append(p)
    sheet = base.sheet.model_copy(update={"parts": tuple(parts)})
    if issues := sheet.placement_errors():
        raise ValueError(issues[0])
    if placement_only:
        if not chosen or any(c.key[0] not in ("Position", "Angle") for c in chosen):
            raise ValueError("For an unrouted copy select only position and rotation rows.")
        return BoardVersion(sheet, BoardState(options=base.board.options))
    options = replace(base.board.options, **{k[1]: getattr(source.board.options, k[1])
                                            for k in keys if k[0] == "Option"})
    items, incoming_items = _items(base), _items(source)
    for key in items.keys() | incoming_items.keys():
        if key in keys:
            if key in incoming_items:
                items[key] = incoming_items[key]
            else:
                del items[key]
    route = None
    if items:
        if items == incoming_items and options == source.board.options:
            route = validate_copper(sheet, options, source.board.route)
        elif items == _items(base) and options == base.board.options:
            route = validate_copper(sheet, options, base.board.route)
        else:
            traces = []
            vias, stitches = [], []
            for key, item in sorted(items.items()):
                if isinstance(item, Trace):
                    traces.append(replace(item, key=f"merged:{len(traces)}:{key}"))
                else:
                    v, stitch = item
                    (stitches if stitch else vias).append(v)
            merged = OptimizedRoute(traces=tuple(traces), vias=tuple(vias + stitches), stitches=len(stitches))
            route = validate_copper(sheet, options, merged, refill=True)
    return BoardVersion(sheet, BoardState(options=options, route=route))
