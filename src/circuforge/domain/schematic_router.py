"""Bounded two-layer tree routing for passive schematics."""
from dataclasses import replace
from functools import lru_cache
from heapq import heappop, heappush
from math import ceil, dist

from circuforge.domain.board_placement import placed_pads
from circuforge.domain.board_routing import DEFAULT_RULES as RULES, Via
from circuforge.domain.rc_router import Route, _pad_obstacle, _segments, _STEP
from circuforge.domain.schematic import BOARD, Schematic
from circuforge.domain.manual_routing import check_net, check_spacing

_LAYERS = ("F.Cu", "B.Cu")
_GRID = int(BOARD.width_mm / _STEP), int(BOARD.height_mm / _STEP)
_VIA_COST = 16  # four millimetres of travel
_DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))
Node = tuple[int, int, int]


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


def _connect(tree, targets, blocked, no_drill, budget):
    """A* from the new pad to the existing tree, including plated header access."""
    # Distance to the tree's bounding box is an admissible lower bound.
    xs, ys, layers = zip(*tree)
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    faces = set(layers)
    queue, costs, parents = [], {}, {}

    def offer(node, cost, parent, direction):
        x, y, z = node
        if cost >= costs.get(node, float("inf")) or (x, y) in blocked[z]:
            return
        costs[node], parents[node] = cost, parent
        h = max(left-x, x-right, 0) + max(top-y, y-bottom, 0)
        if z not in faces:
            h += _VIA_COST
        heappush(queue, (cost+h, -cost, node, direction))

    for node in targets:
        offer(node, 0, None, None)
    while queue:
        _, neg, node, previous = heappop(queue)
        if costs[node] != -neg:
            continue
        if node in tree:
            path = []
            while node is not None:
                path.append(node)
                node = parents[node]
            return path
        budget[0] -= 1
        if budget[0] < 0:
            raise ValueError("Routing search limit reached. Try moving parts closer.")
        x, y, z = node
        for dx, dy in _DIRECTIONS:
            if _inside(x+dx, y+dy, RULES.width_mm/2):
                bend = previous is not None and previous != (dx, dy)
                offer((x+dx, y+dy, z), -neg+1+int(bend), node, (dx, dy))
        if (x, y) not in no_drill and _inside(x, y, RULES.via_mm/2):
            offer((x, y, 1-z), -neg+_VIA_COST, node, None)
    raise ValueError("No collision-free path found. Move a part and try again.")


def _route(pads, order, budget):
    gap, radius, drill = RULES.clearance_mm, RULES.width_mm/2, RULES.via_mm/2
    occupied = [set(), set()]
    no_drill = set().union(*(_pad_obstacle(p, drill+gap) for p in pads))
    traces, vias = [], []
    for net in order:
        blocked = [face.copy() for face in occupied]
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
            path = _connect(tree, target, blocked, no_drill, budget)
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
                for face in occupied:
                    face.update(_expand(run, drill+gap+radius))
            paths[path[-1][2]].append(run)

        for z, layer in enumerate(_LAYERS):
            cells = {(x, y) for x, y, face in tree if face == z}
            occupied[z].update(_expand(cells, 2*radius+gap))
            no_drill.update(_expand(cells, drill+radius+gap))
            for t in _segments(net, paths[z], RULES.width_mm):
                traces.append(replace(t, key=f"{layer}:{t.key}", layer=layer))
    return Route(tuple(traces), vias=tuple(vias))


@lru_cache(maxsize=4)
def route_schematic(sheet: Schematic) -> Route:
    """Return complete copper only. Retry with reversed net priority if trapped."""
    nets = sheet.nets()
    if issues := sheet.placement_errors():
        raise ValueError("Resolve PCB placement: " + ". ".join(issues))
    pads = {pin: replace(pad, net=nets[pin]) for part in sorted(sheet.parts, key=lambda p: p.ref)
            for pin, pad in zip(part.pins, placed_pads(part.footprint), strict=True)}
    order = sorted(set(nets.values()), key=lambda n: (sum(p.net == n for p in pads.values()), n))
    budget = [350_000]
    try:
        route = _route(pads.values(), order, budget)
    except ValueError:
        if budget[0] <= 0:
            raise
        route = _route(pads.values(), reversed(order), budget)
    vias = tuple((v.net, v.centre) for v in route.vias)
    if issue := check_spacing(BOARD, pads, route.traces, vias, RULES):
        raise ValueError(issue)
    for net in order:
        if issue := check_net(pads, route.traces, vias, net):
            raise ValueError(issue)
    return route
