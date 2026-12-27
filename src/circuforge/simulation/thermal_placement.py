"""Small deterministic, route-in-the-loop search for a measured passive PCB."""
from concurrent.futures import CancelledError
from dataclasses import dataclass, replace
from math import dist
from threading import Event

import numpy as np

from circuforge.domain.schematic import BOARD, Pose, Schematic
from circuforge.domain.schematic_router import RoutingOptions, length_mm, route_schematic
from circuforge.simulation.board_heat import CELLS
from circuforge.simulation.copper_heat import CopperCycle

BUDGET = 12
_STRIPS = ((11, 18), (11, 12), (16, 20), (8, 16), (12, 24), (9, 10))


@dataclass(frozen=True)
class Metrics:
    part_c: float
    board_c: float
    length_mm: float
    vias: int

    def gain(self, base: "Metrics", ambient: float) -> float:
        """Equal thermal and routing weights. Never trade away a baseline metric."""
        gains = (base.part_c - self.part_c, base.board_c - self.board_c,
                 base.length_mm - self.length_mm, base.vias - self.vias)
        if min(gains) < -1e-8:
            return 0.
        scales = (base.part_c - ambient, base.board_c - ambient, base.length_mm, base.vias)
        return sum(g / max(1., s) for g, s in zip(gains, scales, strict=True)) / 4


@dataclass(frozen=True)
class Proposal:
    cycle: CopperCycle
    before: Metrics
    after: Metrics
    attempted: int
    evaluated: int


def measure(cycle: CopperCycle) -> Metrics:
    # Include early cooldown even for a very long cooling interval.
    tail = np.geomspace(1e-7, cycle.timing.cool_s, 120)
    extra = cycle.report.ambient_c + cycle._rise(cycle.timing.on_s + tail)
    values = np.vstack((cycle.samples, extra))
    return Metrics(float(values[:, 2*CELLS:].max()), float(values[:, :2*CELLS].max()),
                   length_mm(cycle.route), len(cycle.route.vias))


def _seeds(sheet, movable):
    """Fan out along a strip perpendicular to the header's nearest edge."""
    x, y = next(p.position_mm for p in sheet.parts if p.ref == "J1")
    w, h = BOARD.width_mm, BOARD.height_mm
    vertical = min(x, w-x) <= min(y, h-y)
    origin, cross, span, breadth = (x, y, w, h) if vertical else (y, x, h, w)
    ordered = sorted(movable, key=lambda p: (p.position_mm[int(vertical)], p.ref))
    for depth, pitch in _STRIPS:
        step = min(pitch, (breadth-10) / max(1, len(ordered)-1))
        half = step * (len(ordered)-1) / 2
        centre = min(breadth-5-half, max(5+half, round((cross+breadth/2)/2)))
        along = origin + (depth if origin <= span/2 else -depth)
        positions = {}
        for i, part in enumerate(ordered):
            across = centre - half + step*i
            positions[part.ref] = (along, across) if vertical else (across, along)
        yield positions


def _shift(sheet: Schematic, positions) -> Schematic:
    for ref, (x, y) in positions.items():
        part = next(p for p in sheet.parts if p.ref == ref)
        sheet = sheet.place(ref, Pose(x_mm=round(x, 3), y_mm=round(y, 3),
                                      rotation_deg=part.footprint.rotation_deg))
    return sheet


def optimize(cycle: CopperCycle, options: RoutingOptions, locked: frozenset[str] = frozenset(),
             *, cancel: Event | None = None, budget: int = BUDGET) -> Proposal:
    """Keep the port, locked poses, wiring, drive and all thermal assumptions fixed."""
    if cycle.stack != "All copper":
        raise ValueError("Choose All copper for placement")
    if type(budget) is not int or not 1 <= budget <= BUDGET:
        raise ValueError(f"Choose a search budget of 1 to {BUDGET}")
    sheet = cycle.sheet
    if not locked.issubset({p.ref for p in sheet.parts}):
        raise ValueError("Unknown locked part")
    movable = [p for p in sheet.parts if p.ref != "J1" and p.ref not in locked]
    if not movable:
        raise ValueError("Unlock at least one passive part")
    if not any(cycle.report.parts[ref].loss_w > 0 for ref in cycle.refs):
        raise ValueError("Need a nonzero measured heat source")
    if cancel and cancel.is_set():
        raise CancelledError
    if route_schematic(sheet, options) != cycle.route:
        raise ValueError("Routing differs from the meter capture. Route and measure again.")
    before = measure(cycle)
    existing_alerts = set(cycle.crossings())
    best = Proposal(cycle, before, before, 0, 0)
    score = 0.
    attempted = evaluated = 0
    seen = {tuple(p.position_mm for p in sheet.parts)}
    seeds = iter(_seeds(sheet, movable))
    port = next(p.position_mm for p in sheet.parts if p.ref == "J1")
    ranked = sorted(movable, key=lambda p: (
        cycle.report.parts[p.ref].loss_w or 0., dist(port, p.position_mm)), reverse=True)
    for i in range(len(_STRIPS) + 8*len(ranked)):
        if attempted >= budget:
            break
        if cancel and cancel.is_set():
            raise CancelledError
        positions = next(seeds, None)
        start = sheet
        if positions is None:
            # Coordinate search around the best fully routed candidate so far.
            start = best.cycle.sheet
            k = i-len(_STRIPS)
            ref = ranked[(k//4) % len(ranked)].ref
            x, y = next(p.position_mm for p in start.parts if p.ref == ref)
            dx, dy = ((-1, 0), (0, -1), (1, 0), (0, 1))[k % 4]
            step = 4 if k < len(ranked)*4 else 2
            positions = {ref: (x+step*dx, y+step*dy)}
        try:
            updated = _shift(start, positions)
        except ValueError:
            continue
        key = tuple(p.position_mm for p in updated.parts)
        if key in seen:
            continue
        seen.add(key)
        attempted += 1
        try:
            route = route_schematic(updated, options)
            if route.stitches < cycle.route.stitches:
                continue
            candidate = replace(cycle, sheet=updated, route=route)
            after = measure(candidate)
            gain = after.gain(before, cycle.report.ambient_c)
            evaluated += 1
            if gain > score + 1e-8 and set(candidate.crossings()) <= existing_alerts:
                best = Proposal(candidate, before, after, 0, 0)
                score = gain
        except ValueError:
            continue
    if not evaluated:
        raise ValueError("No valid alternatives found. Original placement kept.")
    return replace(best, attempted=attempted, evaluated=evaluated)
