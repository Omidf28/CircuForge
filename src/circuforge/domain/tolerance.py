"""Declared component variability; no manufacturing or correlation inference."""
from typing import Annotated, Literal

import numpy as np
from pydantic import Field

from circuforge.domain.rc import rc_shape
from circuforge.domain.specs import CircuitCandidate, DesignSpec, Model

Seed = Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)]
Fraction = Annotated[float, Field(strict=True, ge=0, le=.2, allow_inf_nan=False)]


class ToleranceModel(Model):
    distribution: Literal["independent_uniform"] = "independent_uniform"
    resistance_fraction: Fraction = .01
    capacitance_fraction: Fraction = .05


class ComponentTolerances(Model):
    resistance_fraction: Fraction
    capacitance_fraction: Fraction

    def cutoff_range_hz(self, spec: DesignSpec, candidate: CircuitCandidate) -> tuple[float, float]:
        """Return the first-order cutoff endpoints for fixed source and load."""
        spec.validate_candidate(candidate)
        r, c = candidate.resistance_ohm, candidate.capacitance_f
        # Each topology's pole resistance increases with R. A larger R or C
        # therefore lowers the cutoff, including under resistive loading.
        slow = rc_shape(candidate.topology, r * (1 + self.resistance_fraction),
                        spec.source_impedance_ohm, spec.load)
        fast = rc_shape(candidate.topology, r * (1 - self.resistance_fraction),
                        spec.source_impedance_ohm, spec.load)
        return (slow.cutoff_hz(c * (1 + self.capacitance_fraction)),
                fast.cutoff_hz(c * (1 - self.capacitance_fraction)))


class SamplingPlan(Model):
    seed: Seed
    samples: Annotated[int, Field(strict=True, ge=2, le=256)]
    stream: Literal["training", "holdout"]


def sample_factors(model: ToleranceModel, plan: SamplingPlan) -> np.ndarray:
    stream = 1 if plan.stream == "training" else 2
    rng = np.random.default_rng(np.random.SeedSequence([plan.seed, stream]))
    half_widths = np.array([model.resistance_fraction, model.capacitance_fraction])
    return 1 + rng.uniform(-1., 1., (plan.samples, 2)) * half_widths


def perturb(candidate: CircuitCandidate, factors) -> CircuitCandidate:
    values = np.asarray(factors, dtype=float)
    if values.shape != (2,) or not np.all(np.isfinite(values)) or np.any(values <= 0):
        raise ValueError("provide two finite positive multiplicative component factors")
    return CircuitCandidate(topology=candidate.topology,
                            resistance_ohm=candidate.resistance_ohm * float(values[0]),
                            capacitance_f=candidate.capacitance_f * float(values[1]))
