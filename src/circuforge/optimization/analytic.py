"""Deterministic proposals for ideal unloaded first-order RC filters."""
from bisect import bisect_left
import math

from circuforge.domain.preferred import e24_values
from circuforge.domain.specs import CircuitCandidate, DesignSpec


def analytic_candidate(spec: DesignSpec) -> CircuitCandidate:
    """Choose a deterministic nominal pair for an ideal cutoff target.

    For continuous values, clamp the product to the feasible interval and use
    a geometric R split. For E24, minimize analytic relative cutoff error over
    the bounded nominal pairs. The simulator independently measures the result.
    """
    if not isinstance(spec, DesignSpec):
        raise TypeError("analytic RC proposal requires a validated DesignSpec")
    spec = DesignSpec.model_validate(spec.model_dump())
    spec.require_unloaded("Analytic design")
    r, c = spec.resistance_ohm, spec.capacitance_f
    requested = 1.0 / (2.0 * math.pi * spec.cutoff_hz)
    if spec.value_policy == "e24":
        capacitors = e24_values(c.minimum, c.maximum)

        def neighbors():
            for resistance in e24_values(r.minimum, r.maximum):
                index = bisect_left(capacitors, requested / resistance)
                for capacitance in capacitors[max(0, index - 1):index + 1]:
                    # Cutoff decreases monotonically with C, so only these two
                    # neighbors can minimize relative cutoff error for this R.
                    yield abs(requested / (resistance * capacitance) - 1), resistance, capacitance

        _, resistance, capacitance = min(neighbors())
        return CircuitCandidate(topology=spec.filter_type, resistance_ohm=resistance, capacitance_f=capacitance)

    product = min(r.maximum * c.maximum, max(r.minimum * c.minimum, requested))
    if product == r.minimum * c.minimum:
        resistance, capacitance = r.minimum, c.minimum
    elif product == r.maximum * c.maximum:
        resistance, capacitance = r.maximum, c.maximum
    else:
        lower = max(r.minimum, product / c.maximum)
        upper = min(r.maximum, product / c.minimum)
        resistance = min(r.maximum, max(r.minimum, math.sqrt(lower * upper)))
        capacitance = min(c.maximum, max(c.minimum, product / resistance))
    candidate = CircuitCandidate(topology=spec.filter_type, resistance_ohm=resistance,
                                 capacitance_f=capacitance)
    spec.validate_candidate(candidate)
    return candidate
