"""Transient heat spreading in a uniform plate attached to lumped components."""
import csv
from dataclasses import dataclass
from functools import cached_property
from io import StringIO
import json
from math import floor, isfinite
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from pydantic import Field
from scipy.linalg import eigh
from scipy.optimize import brentq

from circuforge.domain.schematic import BOARD, Schematic
from circuforge.domain.specs import Model
from circuforge.simulation.heat_cycle import HeatCycle


NX, NY = 15, 12
DX_MM, DY_MM = BOARD.width_mm / NX, BOARD.height_mm / NY
THICKNESS_M = .0016
CELLS = NX * NY


class BoardMaterial(Model):
    """Illustrative effective properties, independent of routed copper."""
    conductivity: float = Field(default=5., ge=.05, le=400., strict=True, allow_inf_nan=False)
    capacity_mj_m3k: float = Field(default=1.5, ge=.1, le=10., strict=True, allow_inf_nan=False)
    convection: float = Field(default=10., ge=.1, le=500., strict=True, allow_inf_nan=False)
    contact_percent: float = Field(default=75., ge=0, le=100., strict=True, allow_inf_nan=False)


def centre_mm(index: int) -> tuple[float, float]:
    return ((index % NX + .5) * DX_MM, (index // NX + .5) * DY_MM)


def contacts(x_mm: float, y_mm: float):
    """Distribute a contact to the nearest cell centres, conserving conductance."""
    x = min(NX - 1, max(0., x_mm / DX_MM - .5))
    y = min(NY - 1, max(0., y_mm / DY_MM - .5))
    i, j = floor(x), floor(y)
    for col, wx in ((i, 1 - (x-i)), (i+1, x-i)):
        for row, wy in ((j, 1 - (y-j)), (j+1, y-j)):
            if wx * wy > 0:
                yield row * NX + col, wx * wy


@dataclass(frozen=True)
class Network:
    capacity: np.ndarray
    conductance: np.ndarray
    power: np.ndarray


@dataclass(frozen=True)
class BoardCycle(HeatCycle):
    sheet: Schematic
    material: BoardMaterial

    def __post_init__(self):
        if issues := self.sheet.placement_errors():
            raise ValueError(issues[0])
        if set(self.report.parts) != {part.ref for part in self.sheet.parts} or not self.refs:
            raise ValueError("Expected heat estimates for this PCB")
        for ref in self.refs:
            if self.report.parts[ref].limits.theta_c_per_w < .01:
                raise ValueError("Board model requires at least 0.01 °C/W for each part")

    @cached_property
    def refs(self):
        return tuple(ref for ref, row in self.report.parts.items() if row.loss_w is not None)

    @cached_property
    def network(self) -> Network:
        # Node order is row-major board cells, then the modeled components.
        n = CELLS + len(self.refs)
        g = np.zeros((n, n))
        capacity = np.zeros(n)
        power = np.zeros(n)

        def link(i, j, value):
            g[i, i] += value
            g[j, j] += value
            g[i, j] -= value
            g[j, i] -= value

        m = self.material
        dx, dy = DX_MM / 1000, DY_MM / 1000
        capacity[:CELLS] = m.capacity_mj_m3k * 1e6 * dx * dy * THICKNESS_M
        for cell in range(CELLS):
            g[cell, cell] += 2 * m.convection * dx * dy
            if cell % NX:
                link(cell, cell - 1, m.conductivity * dy * THICKNESS_M / dx)
            if cell >= NX:
                link(cell, cell - NX, m.conductivity * dx * THICKNESS_M / dy)

        positions = {p.ref: p.position_mm for p in self.sheet.parts}
        fraction = m.contact_percent / 100
        for i, ref in enumerate(self.refs, CELLS):
            part = self.report.parts[ref]
            theta = part.limits.theta_c_per_w
            capacity[i] = part.limits.tau_s / theta
            power[i] = part.loss_w
            # Split the original conductance. With cold board cells the
            # total conductance and the existing time constant are unchanged.
            g[i, i] += (1 - fraction) / theta
            for cell, weight in contacts(*positions[ref]):
                link(i, cell, weight * fraction / theta)
        return Network(capacity, g, power)

    @cached_property
    def _modes(self):
        # C T' + G T = P for temperatures relative to ambient. Symmetric
        # capacity scaling makes the eigenvectors orthogonal, including at
        # repeated eigenvalues. One decomposition serves the entire slider.
        net = self.network
        scale = 1 / np.sqrt(net.capacity)
        try:
            rates, basis = eigh(net.conductance * scale[:, None] * scale[None, :])
        except np.linalg.LinAlgError as exc:
            raise ValueError("Cannot resolve the selected board time scales") from exc
        if rates[0] <= rates[-1] * 1e-12:
            raise ValueError("Thermal time scales too far apart for a reliable board estimate")
        vectors = basis * scale[:, None]
        forcing = np.einsum("ij,i->j", vectors, net.power)
        return rates, vectors * (forcing / rates)

    def _rise(self, times, *, parts_only=False):
        rates, coefficients = self._modes
        if parts_only:
            coefficients = coefficients[-len(self.refs):]
        t = np.asarray(times, dtype=float)[..., None]
        on = np.minimum(t, self.timing.on_s)
        response = -np.expm1(-rates * on) * np.exp(-rates * (t-on))
        values = np.einsum("...k,ik->...i", response, coefficients)
        if not np.isfinite(values).all():
            raise ValueError("Board temperatures exceed the numerical range")
        return np.maximum(values, 0.)

    def _at(self, seconds, *, parts_only=False):
        if not isfinite(seconds) or not 0 <= seconds <= self.duration:
            raise ValueError("Time outside thermal cycle")
        return self.report.ambient_c + self._rise(seconds, parts_only=parts_only)

    def temperatures(self, seconds: float) -> dict[str, float]:
        return dict(zip(self.refs, self._at(seconds, parts_only=True).tolist()))

    def field(self, seconds: float) -> np.ndarray:
        return self._at(seconds)[:CELLS].reshape(NY, NX)

    @cached_property
    def samples(self):
        return self.report.ambient_c + self._rise(self.times)

    @cached_property
    def _inspection(self):
        # A cooler neighbour may continue warming after power-off. Include
        # closely spaced samples around the switch even on day-long runs.
        extra = np.geomspace(1e-7, self.timing.cool_s, 300)
        grid = np.unique(np.minimum(self.duration, np.r_[self.times, self.timing.on_s + extra]))
        return grid, self.report.ambient_c + self._rise(grid, parts_only=True)

    def crossings(self) -> dict[str, float]:
        grid, temperatures = self._inspection
        result = {}
        for i, ref in enumerate(self.refs):
            limit = self.report.parts[ref].limits.max_c
            hits = np.flatnonzero(temperatures[:, i] >= limit)
            if hits.size:
                j = hits[0]
                result[ref] = 0. if not j else brentq(
                    lambda t: self.temperatures(t)[ref] - limit, grid[j-1], grid[j])
        return result

    def metadata(self):
        return {"model": "uniform-plate-v1"}

    def save(self, path: Path):
        """Save the model and matched time series in a new archive."""
        output = StringIO()
        writer = csv.writer(output)
        count = self.samples.shape[1] - len(self.refs)
        faces = ("cell",) if count == CELLS else ("front", "back")
        writer.writerow(["time_s", "power_on", *(ref + "_C" for ref in self.refs),
                         *(f"{face}_{i}_C" for face in faces for i in range(CELLS))])
        for t, row in zip(self.times, self.samples, strict=True):
            writer.writerow([t, int(t < self.timing.on_s), *row[count:], *row[:count]])
        model = {**self.metadata(), "material": self.material.model_dump(),
                 "units": {"conductivity": "W/(m K)", "capacity_mj_m3k": "MJ/(m³ K)",
                           "convection": "W/(m² K) per face", "contact_percent": "% of conductance"},
                 "timing": self.timing.model_dump(), "limits": self.report.summary(),
                 "first_detected_s": self.crossings(), "columns": NX, "rows": NY,
                 "thickness_mm": THICKNESS_M * 1000,
                 "centres_mm": [centre_mm(i) for i in range(CELLS)]}
        metadata = json.dumps(model, indent=2, allow_nan=False)
        with ZipFile(path, "x", ZIP_DEFLATED) as z:
            z.writestr("board-model.json", metadata)
            z.writestr("schematic.json", self.sheet.model_dump_json(indent=2, exclude_none=True))
            z.writestr("temperatures.csv", output.getvalue())
