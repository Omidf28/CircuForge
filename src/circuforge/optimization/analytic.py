"""Deterministic cutoff proposals for first-order RC filters."""
from bisect import bisect_left
import math

from circuforge.domain.preferred import e24_values
from circuforge.domain.rc import rc_shape
from circuforge.domain.specs import CircuitCandidate, DesignSpec


def analytic_candidate(spec: DesignSpec) -> CircuitCandidate:
    """Choose a deterministic nominal pair for an ideal cutoff target.

    For continuous values, clamp the pole product to the feasible interval
    and use a geometric midpoint in pole resistance. For E24, minimize the
    analytic relative cutoff error over the bounded nominal pairs.
    """
    if not isinstance(spec, DesignSpec):
        raise TypeError("analytic RC proposal requires a validated DesignSpec")
    spec = DesignSpec.model_validate(spec.model_dump())
    r, c = spec.resistance_ohm, spec.capacitance_f
    requested = 1.0 / (2.0 * math.pi * spec.cutoff_hz)

    def pole_resistance(resistance: float) -> float:
        return rc_shape(spec.filter_type, resistance, spec.source_impedance_ohm, spec.load).pole_resistance_ohm

    if spec.value_policy == "e24":
        capacitors = e24_values(c.minimum, c.maximum)

        def neighbors():
            for resistance in e24_values(r.minimum, r.maximum):
                pole = pole_resistance(resistance)
                index = bisect_left(capacitors, requested / pole)
                for capacitance in capacitors[max(0, index - 1):index + 1]:
                    # Cutoff decreases monotonically with C, so only these two
                    # neighbors can minimize relative cutoff error for this R.
                    yield abs(requested / (pole * capacitance) - 1), resistance, capacitance

        _, resistance, capacitance = min(neighbors())
        return CircuitCandidate(topology=spec.filter_type, resistance_ohm=resistance, capacitance_f=capacitance)

    min_pole, max_pole = pole_resistance(r.minimum), pole_resistance(r.maximum)
    min_product, max_product = min_pole * c.minimum, max_pole * c.maximum
    product = min(max_product, max(min_product, requested))
    if product == min_product:
        resistance, capacitance = r.minimum, c.minimum
    elif product == max_product:
        resistance, capacitance = r.maximum, c.maximum
    else:
        lower = max(min_pole, product / c.maximum)
        upper = min(max_pole, product / c.minimum)
        desired_pole = min(max_pole, max(min_pole, math.sqrt(lower * upper)))
        resistance = desired_pole
        if spec.has_external_resistance:
            # Both pole models are monotone in R. Bracketing avoids
            # subtraction near a finite-load asymptote.
            left, right = r.minimum, r.maximum
            for _ in range(64):
                midpoint = math.sqrt(left * right)
                if midpoint <= left or midpoint >= right:
                    break
                if pole_resistance(midpoint) < desired_pole:
                    left = midpoint
                else:
                    right = midpoint
            resistance = min((left, right), key=lambda value: abs(pole_resistance(value) - desired_pole))
        capacitance = min(c.maximum, max(c.minimum, product / pole_resistance(resistance)))
    candidate = CircuitCandidate(topology=spec.filter_type, resistance_ohm=resistance,
                                 capacitance_f=capacitance)
    spec.validate_candidate(candidate)
    return candidate
