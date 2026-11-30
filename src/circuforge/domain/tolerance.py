"""Declared component variability; no manufacturing or correlation inference."""
from collections.abc import Callable
from typing import Annotated, Literal

import numpy as np
from pydantic import Field

from circuforge.domain.rc import rc_shape
from circuforge.domain.specs import CircuitCandidate, DesignSpec, Model

Seed = Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)]
MAX_COMPONENT_TOLERANCE = .2
Fraction = Annotated[float, Field(strict=True, ge=0, le=MAX_COMPONENT_TOLERANCE, allow_inf_nan=False)]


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
        return _cutoff_bounds(spec, candidate, self.resistance_fraction, self.capacitance_fraction)


def _cutoff_bounds(spec: DesignSpec, candidate: CircuitCandidate,
                   resistance_fraction: float, capacitance_fraction: float) -> tuple[float, float]:
    r, c = candidate.resistance_ohm, candidate.capacitance_f
    # Each topology's pole resistance increases with R. A larger R or C
    # therefore lowers the cutoff, including under resistive loading.
    slow = rc_shape(candidate.topology, r * (1 + resistance_fraction), spec.source_impedance_ohm, spec.load)
    fast = rc_shape(candidate.topology, r * (1 - resistance_fraction), spec.source_impedance_ohm, spec.load)
    return slow.cutoff_hz(c * (1 + capacitance_fraction)), fast.cutoff_hz(c * (1 - capacitance_fraction))


def maximum_capacitance_tolerance(spec: DesignSpec, candidate: CircuitCandidate,
                                  resistance_fraction: float) -> float | None:
    """Return the largest supported C fraction, or None if even zero fails."""
    slow, fast = ComponentTolerances(resistance_fraction=resistance_fraction,
                                    capacitance_fraction=0.).cutoff_range_hz(spec, candidate)
    target_low, target_high = spec.target_cutoff_range_hz
    # The two endpoints scale by 1/(1+c) and 1/(1-c) for a C fraction c.
    limit = min((slow - target_low) / target_low, (target_high - fast) / target_high,
                MAX_COMPONENT_TOLERANCE)
    return limit if limit >= 0 else None


def maximum_resistance_tolerance(spec: DesignSpec, candidate: CircuitCandidate,
                                 capacitance_fraction: float) -> float | None:
    """Find the largest supported R fraction, or None if even zero fails."""
    fixed_r = ComponentTolerances(resistance_fraction=0., capacitance_fraction=capacitance_fraction)
    spec.validate_candidate(candidate)
    return _maximum_fitting_tolerance(
        spec.target_cutoff_range_hz,
        lambda fraction: _cutoff_bounds(spec, candidate, fraction, fixed_r.capacitance_fraction),
    )


def maximum_equal_component_tolerance(spec: DesignSpec, candidate: CircuitCandidate) -> float | None:
    """Find the largest common fraction with independent R and C variation."""
    spec.validate_candidate(candidate)
    return _maximum_fitting_tolerance(
        spec.target_cutoff_range_hz,
        lambda fraction: _cutoff_bounds(spec, candidate, fraction, fraction),
    )


def component_tolerance_tradeoff(spec: DesignSpec, candidate: CircuitCandidate,
                                 samples: int) -> list[tuple[float, float]]:
    """Sample (R fraction, maximum fitting C fraction) on the feasible boundary."""
    if type(samples) is not int or not 2 <= samples <= 101:
        raise ValueError("tradeoff samples must be an integer from 2 to 101")
    maximum_r = maximum_resistance_tolerance(spec, candidate, 0.)
    if maximum_r is None:
        return []
    resistance_fractions = (
        [0.] if maximum_r == 0 else [maximum_r * (i / (samples - 1)) for i in range(samples)]
    )
    boundary = []
    for resistance in resistance_fractions:
        maximum_c = _maximum_fitting_tolerance(
            spec.target_cutoff_range_hz,
            lambda capacitance: _cutoff_bounds(spec, candidate, resistance, capacitance),
        )
        if maximum_c is None:
            raise ValueError("a sampled resistance fraction falls outside the feasible range")
        boundary.append((resistance, maximum_c))
    return boundary


def _maximum_fitting_tolerance(target_range: tuple[float, float],
                               cutoff_bounds: Callable[[float], tuple[float, float]]) -> float | None:
    target_low, target_high = target_range
    minimum, maximum = cutoff_bounds(0.)
    if minimum < target_low or maximum > target_high:
        return None
    if minimum == target_low or maximum == target_high:
        return 0.

    def fits(fraction: float) -> bool:
        slow, fast = cutoff_bounds(fraction)
        return target_low <= slow and fast <= target_high

    low, high = 0., MAX_COMPONENT_TOLERANCE
    if fits(high):
        return high
    # Widening either component interval can only widen the cutoff interval. Keep a
    # fitting lower bound to a fraction resolution finer than 2e-13.
    for _ in range(40):
        middle = (low + high) / 2
        if fits(middle):
            low = middle
        else:
            high = middle
    return low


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
