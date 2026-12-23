"""Front-first routing with a single through-via fallback for the RC board."""

from collections import deque
from dataclasses import dataclass, replace
from functools import lru_cache
from heapq import heappop, heappush
from itertools import permutations
from math import ceil, floor

from circuforge.domain.board_outline import spans
from circuforge.domain.board_placement import (
    BoardLayout, BoardSize, Keepout, Pad, geometry_issues, placed_pads,
)
from circuforge.domain.board_routing import (
    DEFAULT_RULES, TRACK_WIDTHS, RoutingRules, Trace, Via, reference_traces, supports_reference_route,
)
from circuforge.domain.trace_shortcuts import shorten_traces
from circuforge.domain.manual_routing import check_copper, geometry

Cell = tuple[int, int]
_STEP = 0.25
_EDGE = 0.5
# Every supported width needs the same three-cell inset on this grid.
_INSET = ceil((_EDGE + max(TRACK_WIDTHS) / 2) / _STEP)
_DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))


@dataclass(frozen=True)
class Route:
    traces: tuple[Trace, ...] = ()
    error: str = ""
    vias: tuple[Via, ...] = ()

    def require_traces(self) -> tuple[Trace, ...]:
        if self.error:
            raise ValueError(self.error)
        return self.traces


def _pad_obstacle(pad: Pad, margin: float) -> set[Cell]:
    # Block the complete bounding box, including rounded pad corners.
    dx, dy = pad.width_mm / 2 + margin, pad.height_mm / 2 + margin
    return {(x, y)
            for x in range(ceil((pad.x_mm - dx) / _STEP), floor((pad.x_mm + dx) / _STEP) + 1)
            for y in range(ceil((pad.y_mm - dy) / _STEP), floor((pad.y_mm + dy) / _STEP) + 1)}


def _keepout_cells(areas: tuple[Keepout, ...], margin: float) -> set[Cell]:
    # Expanded rectangles are wider than a grid step even for the narrowest
    # supported track. No orthogonal step can jump across one between cells.
    return {(x, y) for area in areas
            for x in range(ceil((area.left - margin) / _STEP), floor((area.right + margin) / _STEP) + 1)
            for y in range(ceil((area.top - margin) / _STEP), floor((area.bottom + margin) / _STEP) + 1)}


@lru_cache(maxsize=4)
def _outside(size: BoardSize, radius: float) -> frozenset[Cell]:
    if not size.vertices:
        return frozenset()
    # Neighbouring vertical moves share half a grid step each, so even a
    # sub-grid notch between two centre points remains impassable.
    margin = _EDGE + radius
    cells = set()
    xmax = floor(size.width_mm / _STEP)
    for j in range(_INSET, floor(size.height_mm / _STEP) - _INSET + 1):
        y = j * _STEP
        extent = margin + _STEP/2
        allowed = spans(size.vertices, y-extent, y+extent)
        start = _INSET
        for x, u in allowed:
            cells.update((i, j) for i in range(start, ceil((x+margin)/_STEP)))
            start = max(start, floor((u-margin)/_STEP)+1)
        cells.update((i, j) for i in range(start, xmax-_INSET+1))
    return frozenset(cells)


def _connect(tree: set[Cell], target: Cell, blocked: set[Cell], grid: Cell) -> list[Cell]:
    """Multi-source A* with Manhattan distance and a tie preference for straight runs."""
    if target in blocked or not tree.isdisjoint(blocked):
        return []

    def distance(cell):
        return abs(cell[0] - target[0]) + abs(cell[1] - target[1])

    queue = []
    cost = {}
    parent: dict[Cell, Cell | None] = {}
    for cell in tree:
        cost[cell] = 0
        parent[cell] = None
        heappush(queue, (distance(cell), 0, 0, cell, (0, 0)))
    while queue:
        _, negative_steps, bends, cell, previous = heappop(queue)
        steps = -negative_steps
        if steps != cost[cell]:
            continue
        if cell == target:
            path = []
            while cell is not None:
                path.append(cell)
                cell = parent[cell]
            return path
        for direction in _DIRECTIONS:
            x, y = cell[0] + direction[0], cell[1] + direction[1]
            if not (_INSET <= x <= grid[0] - _INSET and _INSET <= y <= grid[1] - _INSET):
                continue
            nxt = (x, y)
            if nxt in blocked or cost.get(nxt, steps + 2) <= steps + 1:
                continue
            parent[nxt] = cell
            cost[nxt] = steps + 1
            turns = bends + int(steps > 0 and direction != previous)
            heappush(queue, (steps + 1 + distance(nxt), -steps - 1, turns, nxt, direction))
    return []


def _segments(net: str, paths: list[list[Cell]], width: float) -> list[Trace]:
    # Keep branch junctions as explicit endpoints even on straight runs.
    junctions = {p for path in paths for p in (path[0], path[-1])}
    traces = []
    for path in paths:
        start = path[0]
        for i, end in enumerate(path[1:], 1):
            if end not in junctions:
                # Grid paths have unit steps, including 45-degree moves.
                a, b = path[i-1], path[i+1]
                if (a[0]+b[0], a[1]+b[1]) == (2*end[0], 2*end[1]):
                    continue
            traces.append(Trace(f"auto:{net}:{start}:{end}", net,
                                (start[0] * _STEP, start[1] * _STEP),
                                (end[0] * _STEP, end[1] * _STEP), width))
            start = end
    return traces


def _via_branch(net: str, pins: list[Cell], pads: list[Pad], blocked: set[Cell],
                foreign: set[Cell], rules: RoutingRules, grid: Cell,
                keepouts: tuple[Keepout, ...] = (), size: BoardSize | None = None) -> Route | None:
    """Connect the SMD tree to J1 through a free via and its plated header pin."""
    header, first, *rest = pins
    if first in blocked:
        return None
    tree = {first}
    paths = []
    for target in rest:
        path = _connect(tree, target, blocked, grid)
        if not path:
            return None
        paths.append(path)
        tree.update(path)

    # Vias must clear every pad (including the same net) on both faces.
    radius = rules.via_mm / 2
    inset = ceil((_EDGE + radius) / _STEP)
    forbidden = set().union(*(_pad_obstacle(pad, radius + rules.clearance_mm) for pad in pads))
    forbidden.update(_keepout_cells(keepouts, radius + rules.clearance_mm))
    margin = rules.width_mm / 2 + rules.clearance_mm
    reach = ceil((radius + margin) / _STEP) - 1
    offsets = range(-reach, reach + 1)
    forbidden.update((x + dx, y + dy) for x, y in foreign for dx in offsets for dy in offsets)
    bottom = set().union(*(_pad_obstacle(p, margin) for p in pads if p.drill_mm and p.net != net))

    bottom.update(_keepout_cells(keepouts, margin))
    if size is not None:
        bottom.update(_outside(size, rules.width_mm / 2))
        forbidden.update(_outside(size, radius))
    # Walk outwards from the SMD tree. B.Cu clears through pads and keep-outs.
    queue = deque(sorted(tree))
    parent: dict[Cell, Cell | None] = dict.fromkeys(tree)
    while queue:
        cell = queue.popleft()
        x, y = cell
        if (cell not in forbidden and inset <= x <= grid[0] - inset and inset <= y <= grid[1] - inset):
            back = _connect({header}, cell, bottom, grid)
            if not back:
                return None
            branch = []
            while cell is not None:
                branch.append(cell)
                cell = parent[cell]
            front = _segments(net, [*paths, branch], rules.width_mm)
            rear = [replace(t, layer="B.Cu", key="back:" + t.key)
                    for t in _segments(net, [back], rules.width_mm)]
            return Route(tuple(front + rear), vias=(Via(net, (x * _STEP, y * _STEP), rules.via_mm),))
        for dx, dy in _DIRECTIONS:
            nxt = (x + dx, y + dy)
            if (_INSET <= nxt[0] <= grid[0] - _INSET and _INSET <= nxt[1] <= grid[1] - _INSET
                    and nxt not in blocked and nxt not in parent):
                parent[nxt] = cell
                queue.append(nxt)
    return None


def _score(route: Route) -> float:
    length = sum(abs(t.end[0] - t.start[0]) + abs(t.end[1] - t.start[1]) for t in route.traces)
    return length + _STEP * len(route.traces)


def display_route(layout: BoardLayout, rules: RoutingRules) -> Route:
    """Show unfinished copper in the editor only. Export always calls route_layout."""
    route = route_layout(layout, rules=rules)
    if route.error and layout.copper is not None:
        traces, vias = geometry(layout.copper, rules)
        return Route(traces, route.error, vias)
    return route


@lru_cache(maxsize=32)
def route_layout(layout: BoardLayout, *, rules: RoutingRules = DEFAULT_RULES, allow_via: bool = True) -> Route:
    """Return a complete route or an explanation. Never expose a partial net."""
    if layout.copper is not None:
        if layout.copper.vias and not allow_via:
            return Route(error="Manual copper requires a via.")
        if issue := check_copper(layout, layout.copper, rules):
            return Route(error=issue)
        traces, vias = geometry(layout.copper, rules)
        return Route(traces, vias=vias)
    if (rules.width_mm, rules.clearance_mm) == (.25, .25) and supports_reference_route(layout):
        return Route(reference_traces(layout))
    if issues := geometry_issues(layout):
        return Route(error="Resolve placement geometry before routing. " + ". ".join(issues))
    width, height = layout.size.width_mm, layout.size.height_mm
    grid = floor(width / _STEP), floor(height / _STEP)
    terminals: dict[str, list[Cell]] = {}
    obstacles: dict[str, set[Cell]] = {}
    pads = []
    for part in sorted(layout.placements, key=lambda item: ("J1", "R1", "C1").index(item.ref)):
        for number, pad in enumerate(placed_pads(part), 1):
            pads.append(pad)
            dx, dy = pad.width_mm / 2, pad.height_mm / 2
            if not layout.size.contains((pad.x_mm-dx, pad.y_mm-dy, pad.x_mm+dx, pad.y_mm+dy), _EDGE):
                return Route(error=f"Move {part.ref}.{number} at least 0.5 mm from the board edge.")
            # All RC pads contain the nearest grid point, even after a quarter turn.
            terminals.setdefault(pad.net, []).append((round(pad.x_mm / _STEP), round(pad.y_mm / _STEP)))
            margin = rules.width_mm / 2 + rules.clearance_mm
            obstacles.setdefault(pad.net, set()).update(_pad_obstacle(pad, margin))

    # Try each of the six net orders. Later nets cannot cross existing copper.
    candidates = []
    fallback = []
    reserved = _keepout_cells(layout.exclusions, rules.width_mm / 2 + rules.clearance_mm)
    reserved.update(_outside(layout.size, rules.width_mm / 2))
    reach = ceil((rules.width_mm + rules.clearance_mm) / _STEP) - 1
    offsets = range(-reach, reach + 1)
    via_enabled = allow_via and rules.allow_via
    for order in permutations(("VOUT", "VIN", "GND")):
        tracks = []
        occupied: set[Cell] = set()
        foreign: set[Cell] = set()
        for net in order:
            blocked = occupied.union(reserved, *(cells for name, cells in obstacles.items() if name != net))
            source, *targets = terminals[net]
            tree = {source}
            paths = []
            for target in targets:
                path = _connect(tree, target, blocked, grid)
                if not path:
                    break
                paths.append(path)
                tree.update(path)
            if len(paths) != len(targets):
                if via_enabled and net == order[-1] and not candidates:
                    fallback.append((tuple(tracks), net, blocked, foreign))
                break
            tracks.extend(_segments(net, paths, rules.width_mm))
            foreign.update(tree)
            occupied.update((x + dx, y + dy) for x, y in tree
                            for dx in offsets for dy in offsets)
        else:
            candidates.append(Route(tuple(tracks)))
    if not candidates:
        for prefix, net, blocked, foreign in fallback:
            branch = _via_branch(net, terminals[net], pads, blocked, foreign, rules, grid, layout.exclusions, layout.size)
            if branch:
                candidates.append(Route(prefix + branch.traces, vias=branch.vias))
    if not candidates:
        hint = "Move a part or adjust routing settings." if via_enabled else "Allow one via or move a part."
        return Route(error=f"No complete route found. {hint}")
    route = min(candidates, key=_score)
    fixed = {(x * _STEP, y * _STEP) for cells in terminals.values() for x, y in cells}
    return replace(route, traces=shorten_traces(route.traces, pads, route.vias, fixed,
                                                rules.clearance_mm, layout.exclusions, layout.size))
