"""Bounded two-layer tree routing for passive schematics."""
from dataclasses import dataclass, replace
from functools import lru_cache
from heapq import heappop, heappush
from math import ceil, dist, fsum

from circuforge.domain.board_placement import Bounds, placed_pads
from circuforge.domain.board_routing import DEFAULT_RULES as RULES, Via
from circuforge.domain.rc_router import Route, _pad_obstacle, _segments, _STEP
from circuforge.domain.schematic import BOARD, Schematic
from circuforge.domain.manual_routing import check_net, check_spacing
from circuforge.domain.trace_shortcuts import bevel_corners, shorten_traces

_LAYERS = ("F.Cu", "B.Cu")
_GRID = int(BOARD.width_mm / _STEP), int(BOARD.height_mm / _STEP)
_VIA_PENALTY_MM = 6.0
_MAX_EXPANSIONS = 350_000
_DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))
_DIAGONALS = ((1, 1), (-1, 1), (1, -1), (-1, -1))
# Integer costs keep heap ties reproducible. Final scoring uses actual lengths.
_STRAIGHT, _DIAGONAL, _BEND = 1000, 1414, 1000
_MOVES = tuple((dx, dy, _DIAGONAL if dx and dy else _STRAIGHT)
               for dx, dy in _DIRECTIONS + _DIAGONALS)


@dataclass(frozen=True)
class RoutingOptions:
    """Optional port sizing presets and rear ground copper for passive drawings."""

    ground_plane: bool = False
    stitch: bool = False
    current_ma: int = 0

    def __post_init__(self):
        if type(self.ground_plane) is not bool or type(self.stitch) is not bool:
            raise ValueError("Ground plane and stitching must be boolean settings.")
        if self.stitch and not self.ground_plane:
            raise ValueError("Enable the ground plane before adding stitching vias.")
        if type(self.current_ma) is not int or not 0 <= self.current_ma <= 1000:
            raise ValueError("Enter a whole current from 0 to 1000 mA.")

    @property
    def port_width_mm(self) -> float:
        """Illustrative layout policy only. No stackup or ampacity model."""
        if self.current_ma == 0:
            return RULES.width_mm
        if self.current_ma <= 250:
            return .30
        return .40 if self.current_ma <= 500 else .50

    def width_for(self, net: str) -> float:
        return self.port_width_mm if net in ("VIN", "VOUT", "GND") else RULES.width_mm


@dataclass(frozen=True)
class _Search:
    diagonal: bool
    via_penalty_mm: float


_ORTHOGONAL = _Search(False, 4.0)
_OCTILE = _Search(True, _VIA_PENALTY_MM)
_FRONT = _Search(True, 0.0)  # no layer transitions


@dataclass(frozen=True)
class OptimizedRoute(Route):
    original_mm: float | None = None
    original_vias: int | None = None
    plane: tuple[Bounds, ...] = ()
    stitches: int = 0

    @property
    def diagonals(self) -> int:
        return sum(t.start[0] != t.end[0] and t.start[1] != t.end[1] for t in self.traces)


def _inside(x, y, radius):
    inset = ceil((.5 + radius) / _STEP)
    return inset <= x <= _GRID[0]-inset and inset <= y <= _GRID[1]-inset


def _expand(cells, distance):
    # Square keepouts conservatively cover round caps. Equality is legal.
    r = ceil(distance / _STEP) - 1
    return {(x+i, y+j) for x, y in cells for i in range(-r, r+1) for j in range(-r, r+1)}


def _terminals(pad):
    x, y = round(pad.x_mm/_STEP), round(pad.y_mm/_STEP)
    return {(x, y, layer) for layer in range(2 if pad.drill_mm else 1)}


def _connect(tree, targets, blocked, no_drill, budget, search, width=RULES.width_mm):
    """Bounded A* between a connected tree and the next pad."""
    # Retain the original pad-to-tree search for the orthogonal control.
    # For octile moves, start at the tree for a tighter single-pad heuristic.
    starts, goals = (tree, targets) if search.diagonal else (targets, tree)
    xs, ys, layers = zip(*goals)
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    faces = set(layers)
    moves = _MOVES if search.diagonal else _MOVES[:4]
    via_cost = round(search.via_penalty_mm * _STRAIGHT / _STEP)
    queue, costs, parents = [], {}, {}
    inset = ceil((.5 + width/2) / _STEP)
    xmax, ymax = _GRID[0]-inset, _GRID[1]-inset

    def offer(node, cost, parent, direction):
        x, y, z = node
        if cost >= costs.get(node, cost+1) or (x, y) in blocked[z]:
            return
        costs[node], parents[node] = cost, parent
        dx = max(left-x, x-right, 0)
        dy = max(top-y, y-bottom, 0)
        h = (dx+dy)*_STRAIGHT
        if search.diagonal:
            h -= min(dx, dy)*(2*_STRAIGHT-_DIAGONAL)
        if z not in faces:
            h += via_cost
        heappush(queue, (cost+h, -cost, node, direction))

    for node in starts:
        offer(node, 0, None, None)
    while queue:
        _, neg, node, previous = heappop(queue)
        if costs[node] != -neg:
            continue
        if node in goals:
            path = []
            while node is not None:
                path.append(node)
                node = parents[node]
            return path[::-1] if search.diagonal else path
        budget[0] -= 1
        if budget[0] < 0:
            raise ValueError("Routing search limit reached. Try moving parts closer.")
        x, y, z = node
        face = blocked[z]
        for dx, dy, length in moves:
            u, v = x+dx, y+dy
            if not (inset <= u <= xmax and inset <= v <= ymax):
                continue
            # Check both orthogonal neighbours so a diagonal cannot cut
            # through an inflated pad, via or track corner between nodes.
            if dx and dy and ((u, y) in face or (x, v) in face):
                continue
            turn = _BEND if previous and previous != (dx, dy) else 0
            offer((u, v, z), length-neg+turn, node, (dx, dy))
        if via_cost and (x, y) not in no_drill and _inside(x, y, RULES.via_mm/2):
            offer((x, y, 1-z), via_cost-neg, node, None)
    raise ValueError("No collision-free path found. Move a part and try again.")


def _route(pads, order, budget, search, options=RoutingOptions()):
    gap, drill = RULES.clearance_mm, RULES.via_mm/2
    # Expand obstacles using both the deposited and incoming track radii.
    occupied = {options.width_for(p.net): [set(), set()] for p in pads}
    no_drill = set().union(*(_pad_obstacle(p, drill+gap) for p in pads))
    traces, vias = [], []
    for net in order:
        width = options.width_for(net)
        radius = width/2
        blocked = [face.copy() for face in occupied[width]]
        pins = []
        for pad in pads:
            if pad.net == net:
                pins.append(_terminals(pad))
            else:
                obstacle = _pad_obstacle(pad, radius+gap)
                blocked[0].update(obstacle)
                if pad.drill_mm:
                    blocked[1].update(obstacle)

        tree = pins.pop(0)
        paths = [[], []]
        while pins:
            target = min(pins, key=lambda pin: min(dist(a[:2], b[:2]) for a in pin for b in tree))
            pins.remove(target)
            path = _connect(tree, target, blocked, no_drill, budget, search, width)
            tree.update(path)
            tree.update(target)
            run = [path[0][:2]]
            for a, b in zip(path, path[1:]):
                if a[2] == b[2]:
                    run.append(b[:2])
                    continue
                # A via can land in the middle of an older run. Keep even
                # single-cell paths so _segments splits that junction.
                paths[a[2]].append(run)
                run = [b[:2]]
                if b[:2] in no_drill:
                    raise ValueError("Via spacing conflict. Try a different placement.")
                vias.append(Via(net, (b[0]*_STEP, b[1]*_STEP)))
                no_drill.update(_expand(run, 2*drill+gap))
                for incoming, faces in occupied.items():
                    keepout = _expand(run, drill+gap+incoming/2)
                    for face in faces:
                        face.update(keepout)
            paths[path[-1][2]].append(run)

        for z, layer in enumerate(_LAYERS):
            cells = {(x, y) for x, y, face in tree if face == z}
            for incoming, faces in occupied.items():
                faces[z].update(_expand(cells, radius+incoming/2+gap))
            no_drill.update(_expand(cells, drill+radius+gap))
            for t in _segments(net, paths[z], width):
                traces.append(replace(t, key=f"{layer}:{t.key}", layer=layer))
    return Route(tuple(traces), vias=tuple(vias))


def schematic_pads(sheet: Schematic):
    """Physical pad IDs. Unassigned pads block copper but are never routed."""
    nets = sheet.nets()
    if issues := sheet.placement_errors():
        raise ValueError("Resolve PCB placement: " + ". ".join(issues))
    pads = {}
    for part in sorted(sheet.parts, key=lambda p: p.ref):
        items = zip(part.pad_pins, placed_pads(part.footprint), strict=True)
        for number, (pin, pad) in enumerate(items, 1):
            pads[f"{part.ref}.{number}"] = replace(pad, net=nets[pin] if pin else "")
    return pads


def _validate(route, pads, order, options=RoutingOptions(), stitches=0):
    for t in route.traces:
        if t.width_mm != options.width_for(t.net):
            raise ValueError("Unexpected track width for " + t.net)
        dx, dy = abs(t.start[0]-t.end[0]), abs(t.start[1]-t.end[1])
        if dx and dy and dx != dy:
            raise ValueError("Track is not horizontal, vertical or 45 degrees.")
    vias = tuple((v.net, v.centre) for v in route.vias)
    if issue := check_spacing(BOARD, pads, route.traces, vias, RULES):
        raise ValueError(issue)
    # Stitching supplements an independently complete routed board. Every
    # stitch splits a GND trace on top and lands on the connected rear pour.
    if stitches:
        from circuforge.domain.schematic_plane import covers_via
        for via in route.vias[-stitches:]:
            incident = sum(t.net == "GND" and t.layer == "F.Cu" and via.centre in (t.start, t.end)
                           for t in route.traces)
            if via.net != "GND" or incident < 2 or not covers_via(route.plane, via):
                raise ValueError("Ground stitch must join front GND to the rear plane.")
        vias = vias[:-stitches]
    for net in order:
        if issue := check_net(pads, route.traces, vias, net):
            raise ValueError(issue)
    return route


def length_mm(route: Route) -> float:
    return fsum(dist(t.start, t.end) for t in route.traces)


def _score(route: Route):
    return (length_mm(route) + _VIA_PENALTY_MM*len(route.vias), len(route.vias), len(route.traces))


def _candidates(pads, order):
    # Nets without a plated header cannot use the back without two vias.
    internal_first = sorted(order, key=lambda n: any(p.drill_mm and p.net == n for p in pads))
    by_x = sorted(pads, key=lambda p: (p.x_mm, p.y_mm))
    yield by_x, internal_first, _OCTILE
    yield by_x[::-1], internal_first, _OCTILE
    yield pads, order[::-1], _OCTILE
    yield pads, order, _OCTILE
    yield pads, order, _FRONT
    yield by_x, internal_first, _FRONT


def _refine(route, pads, order, options):
    terminals = {(x*_STEP, y*_STEP) for p in pads.values() for x, y, _ in _terminals(p)}
    geometry = (list(pads.values()), route.vias, terminals, RULES.clearance_mm)
    traces = shorten_traces(route.traces, *geometry)
    traces = bevel_corners(traces, *geometry, step=_STEP)
    if traces == route.traces:
        return route
    try:
        refined = _validate(replace(route, traces=traces), pads, order, options)
        return min((route, refined), key=_score)
    except ValueError:
        # A rejected shortcut must never invalidate a complete original.
        return route


@lru_cache(maxsize=4)
def route_schematic(sheet: Schematic, options: RoutingOptions = RoutingOptions()) -> OptimizedRoute:
    """Compare checked alternatives without increasing either control metric."""
    pads = schematic_pads(sheet)
    order = sorted({p.net for p in pads.values() if p.net},
                   key=lambda n: (sum(p.net == n for p in pads.values()), n))
    values = list(pads.values())
    budget = [_MAX_EXPANSIONS]

    def attempt(seed, priority, search):
        route = _route(seed, priority, budget, search, options)
        return _validate(route, pads, order, options)

    original = None
    for priority in (order, order[::-1]):
        try:
            original = attempt(values, priority, _ORTHOGONAL)
            break
        except ValueError as exc:
            failure = exc
            if budget[0] <= 0:
                raise

    best = _refine(original, pads, order, options) if original else None
    for seed, priority, search in _candidates(values, order):
        if budget[0] <= 0:
            break
        try:
            route = attempt(seed, priority, search)
        except ValueError:
            continue
        if original and len(route.vias) > len(original.vias):
            continue
        route = _refine(route, pads, order, options)
        if original and length_mm(route) > length_mm(original):
            continue
        if best is None or _score(route) < _score(best):
            best = route
    if best is None:
        raise failure
    result = OptimizedRoute(traces=best.traces, vias=best.vias,
                            original_mm=length_mm(original) if original else None,
                            original_vias=len(original.vias) if original else None)
    if not options.ground_plane:
        return result
    from circuforge.domain.schematic_plane import add_plane
    traces, vias, plane = add_plane(result, pads, stitch=options.stitch)
    if not plane:
        raise ValueError("No connected ground plane could be filled at J1.3.")
    stitches = len(vias)-len(result.vias)
    result = replace(result, traces=traces, vias=vias, plane=plane, stitches=stitches)
    return _validate(result, pads, order, options, stitches)
