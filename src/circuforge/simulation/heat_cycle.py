"""Analytical response of uncoupled single-pole thermal models."""
import csv
from dataclasses import dataclass
from math import exp, expm1, isfinite, log1p
from pathlib import Path

import numpy as np
from pydantic import Field

from circuforge.domain.specs import Model
from circuforge.simulation.thermal import ThermalReport


class Timing(Model):
    on_s: float = Field(default=60., ge=.01, le=86400., strict=True, allow_inf_nan=False)
    cool_s: float = Field(default=60., ge=.01, le=86400., strict=True, allow_inf_nan=False)


@dataclass(frozen=True)
class HeatCycle:
    report: ThermalReport
    timing: Timing

    @property
    def duration(self):
        return self.timing.on_s + self.timing.cool_s

    @property
    def times(self):
        # Retain the exact switch point, even for very different durations.
        return np.r_[np.linspace(0, self.timing.on_s, 301),
                     np.linspace(self.timing.on_s, self.duration, 301)[1:]]

    def temperatures(self, seconds: float) -> dict[str, float]:
        if not isfinite(seconds) or not 0 <= seconds <= self.duration:
            raise ValueError("Time outside thermal cycle")
        ambient = self.report.ambient_c
        active = min(seconds, self.timing.on_s)
        values = {}
        for ref, row in self.report.parts.items():
            if row.loss_w is None:
                continue
            tau = row.limits.tau_s
            rise = row.loss_w * row.limits.theta_c_per_w * -expm1(-active / tau)
            values[ref] = ambient + rise * exp(-(seconds - active) / tau)
        return values

    def crossings(self) -> dict[str, float]:
        """First reach of the upper limit, including an already-hot start."""
        result = {}
        for ref, peak in self.temperatures(self.timing.on_s).items():
            row = self.report.parts[ref]
            limits = row.limits
            margin = limits.max_c - self.report.ambient_c
            rise = row.loss_w * limits.theta_c_per_w
            if margin <= 0:
                result[ref] = 0.
            elif peak >= limits.max_c and margin < rise:
                result[ref] = min(self.timing.on_s, -limits.tau_s * log1p(-margin / rise))
        return result

    def save(self, path: Path):
        refs = list(self.temperatures(0))
        with path.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["time_s", "power_on", *(ref + "_C" for ref in refs)])
            for t in self.times:
                values = self.temperatures(t)
                writer.writerow([t, int(t < self.timing.on_s), *(values[r] for r in refs)])
