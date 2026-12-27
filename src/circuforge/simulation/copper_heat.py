"""Two finite-volume slabs with area-averaged metal and plated conductors."""
from dataclasses import asdict, dataclass
from functools import cached_property
from math import pi

import numpy as np

from circuforge.domain.schematic_router import OptimizedRoute, schematic_pads
from circuforge.simulation.board_heat import (
    BoardCycle, CELLS, DX_MM, DY_MM, NX, NY, THICKNESS_M, Network, contacts,
)

STACKS = ("Bare stack", "Traces + pads", "Add plane", "All copper")
FOIL_M = 35e-6
PLATING_M = 20e-6
K_CU = 390.
CV_CU = 3.45e6
K_Z = .3
SUBDIVISIONS = 80


def coverage(sheet, route, plane):
    """Rasterize the union on each face. Cut finished holes after all copper."""
    n = SUBDIVISIONS
    x = (np.arange(NX*n) + .5)*DX_MM/n
    y = (np.arange(NY*n) + .5)*DY_MM/n
    mask = np.zeros((2, len(y), len(x)), dtype=bool)

    def box(left, top, right, bottom):
        return (slice(*y.searchsorted([top, bottom])), slice(*x.searchsorted([left, right])))

    def circle(a, b, diameter, fill):
        radius = diameter / 2
        rows, cols = box(a-radius, b-radius, a+radius, b+radius)
        inside = (x[cols]-a)**2 + (y[rows, None]-b)**2 <= radius**2
        mask[:, rows, cols][:, inside] = fill

    if plane:
        for bounds in route.plane:
            mask[1][box(*bounds)] = True
    for trace in route.traces:
        a, b = trace.start
        u, v = trace.end
        dx, dy = u-a, v-b
        r = trace.width_mm / 2
        rows, cols = box(min(a, u)-r, min(b, v)-r, max(a, u)+r, max(b, v)+r)
        xx, yy = x[cols]-a, y[rows, None]-b
        t = np.clip((xx*dx + yy*dy)/(dx*dx + dy*dy), 0., 1.)
        layer = 0 if trace.layer == "F.Cu" else 1
        mask[layer, rows, cols] |= (xx-t*dx)**2 + (yy-t*dy)**2 <= r*r
    holes = []
    for pad in schematic_pads(sheet).values():
        a, b = pad.x_mm, pad.y_mm
        if pad.drill_mm:
            circle(a, b, pad.width_mm, True)
            holes.append((a, b, pad.drill_mm))
        else:
            w, h = pad.width_mm/2, pad.height_mm/2
            mask[0][box(a-w, b-h, a+w, b+h)] = True
    for via in route.vias:
        circle(*via.centre, via.diameter_mm, True)
        holes.append((*via.centre, via.drill_mm))
    for hole in holes:
        circle(*hole, False)
    return mask.reshape(2, NY, n, NX, n).mean(axis=(2, 4)).reshape(2, CELLS)


@dataclass(frozen=True)
class CopperCycle(BoardCycle):
    route: OptimizedRoute
    stack: str = "All copper"

    def __post_init__(self):
        super().__post_init__()
        if self.stack not in STACKS or not isinstance(self.route, OptimizedRoute):
            raise ValueError("Select a captured PCB route and a valid stack")

    @cached_property
    def fraction(self):
        if self.stack == STACKS[0]:
            return np.zeros((2, CELLS))
        return coverage(self.sheet, self.route, self.stack in STACKS[2:])

    @cached_property
    def network(self):
        m = self.material
        area = DX_MM * DY_MM * 1e-6
        half = THICKNESS_M/2
        n = 2*CELLS + len(self.refs)
        g = np.zeros((n, n))
        power = np.zeros(n)
        capacity = np.zeros(n)

        def link(i, j, value):
            g[i, i] += value
            g[j, j] += value
            g[i, j] -= value
            g[j, i] -= value

        for layer, fill in enumerate(self.fraction):
            sheet_k = m.conductivity*half + K_CU*FOIL_M*fill
            for cell in range(CELLS):
                i = cell + layer*CELLS
                g[i, i] += m.convection * area
                capacity[i] = area*(m.capacity_mj_m3k*1e6*half + CV_CU*FOIL_M*fill[cell])
                # Adjacent half-cell thermal resistances are in series.
                for step, aspect in ((1, DY_MM/DX_MM), (NX, DX_MM/DY_MM)):
                    if (step == 1 and cell % NX) or (step == NX and cell >= NX):
                        link(i, i-step, 2*aspect/(1/sheet_k[cell] + 1/sheet_k[cell-step]))
                if layer:
                    link(cell, i, K_Z*area/half)

        barrels = []
        if self.stack != STACKS[0]:
            barrels.extend((p.x_mm, p.y_mm, p.drill_mm) for p in schematic_pads(self.sheet).values()
                           if p.drill_mm)
        if self.stack == "All copper":
            barrels.extend((*v.centre, v.drill_mm) for v in self.route.vias)
        for x, y, drill in barrels:
            metal = pi * PLATING_M * (drill*.001 + PLATING_M)
            for cell, weight in contacts(x, y):
                link(cell, cell+CELLS, K_CU * metal * weight / THICKNESS_M)
                for i in (cell, cell+CELLS):
                    capacity[i] += CV_CU * metal * weight * half

        positions = {p.ref: p.position_mm for p in self.sheet.parts}
        fraction = m.contact_percent / 100
        for i, ref in enumerate(self.refs, 2*CELLS):
            part = self.report.parts[ref]
            theta = part.limits.theta_c_per_w
            capacity[i] = part.limits.tau_s / theta
            power[i] = part.loss_w
            g[i, i] = (1-fraction)/theta
            for cell, weight in contacts(*positions[ref]):
                link(i, cell, weight*fraction/theta)
        return Network(capacity, g, power)

    def field(self, seconds, layer=0):
        if layer not in (0, 1):
            raise ValueError("Choose the front or back slab")
        return self._at(seconds)[layer*CELLS:(layer+1)*CELLS].reshape(NY, NX)

    def metadata(self):
        return {"model": "two-slab-v1", "stack": self.stack, "route": asdict(self.route),
                "foil_m": FOIL_M, "plating_m": PLATING_M, "copper_w_mk": K_CU,
                "copper_j_m3k": CV_CU, "vertical_w_mk": K_Z, "subdivisions": SUBDIVISIONS,
                "front_fraction": self.fraction[0].tolist(), "back_fraction": self.fraction[1].tolist()}
