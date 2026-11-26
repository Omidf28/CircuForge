from itertools import product
import math

import pytest

from circuforge.contracts import DesignRequest
from circuforge.desktop.model import FormValues, build_request, prepare_form_request
from circuforge.domain.preferred import e24_values
from circuforge.domain.specs import CircuitCandidate, DesignSpec
from circuforge.optimization.analytic import analytic_candidate
from circuforge.optimization.baselines import compare, run_baseline
from circuforge.optimization.search import search


def test_e24_preferred_values_and_inclusive_decade_boundaries():
    assert e24_values(10, 100) == (
        10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51,
        56, 62, 68, 75, 82, 91, 100,
    )
    assert e24_values(9.1e-14, 1.1e-13) == (9.1e-14, 1e-13, 1.1e-13)
    assert e24_values(1e12, 1e12) == (1e12,)


@pytest.mark.parametrize("target", [71.0, 139.0, 2300.0, 35_837.0])
def test_e24_proposer_matches_an_exhaustive_relative_error_search(target):
    spec = DesignSpec(value_policy="e24", cutoff_hz=target,
                      resistance_ohm={"minimum": 953, "maximum": 9840},
                      capacitance_f={"minimum": 3.7e-9, "maximum": 2.62e-7})
    resistors = e24_values(spec.resistance_ohm.minimum, spec.resistance_ohm.maximum)
    capacitors = e24_values(spec.capacitance_f.minimum, spec.capacitance_f.maximum)

    def error(r, c):
        return abs(1 / (2 * math.pi * r * c) / target - 1)

    candidate = analytic_candidate(spec)
    spec.validate_candidate(candidate)
    assert error(candidate.resistance_ohm, candidate.capacitance_f) == pytest.approx(
        min(error(r, c) for r, c in product(resistors, capacitors)), abs=1e-14
    )
    assert analytic_candidate(spec) == candidate


def test_e24_ranks_cutoff_error_instead_of_distance_between_rc_products():
    target = 1.0 / (2 * math.pi * 1000 * 104.9e-9)
    spec = DesignSpec(value_policy="e24", cutoff_hz=target,
                      resistance_ohm={"minimum": 1000, "maximum": 1000},
                      capacitance_f={"minimum": 100e-9, "maximum": 110e-9})
    assert analytic_candidate(spec).capacitance_f == 110e-9


def test_e24_rejects_empty_axes_and_non_nominal_manual_values():
    with pytest.raises(ValueError, match="resistance bounds contain no nominal E24"):
        DesignSpec(value_policy="e24", resistance_ohm={"minimum": 101, "maximum": 109})
    with pytest.raises(ValueError, match="capacitance bounds contain no nominal E24"):
        DesignSpec(value_policy="e24", capacitance_f={"minimum": 1.01e-7, "maximum": 1.09e-7})
    spec = DesignSpec(value_policy="e24", max_evaluations=1, timeout_s=2.0)
    with pytest.raises(ValueError, match="not a nominal E24"):
        DesignRequest(spec=spec, candidate=CircuitCandidate(resistance_ohm=1050))


@pytest.mark.parametrize("method", ["random", "grid", "scipy"])
def test_existing_continuous_optimizers_refuse_e24_before_allocating(method, tmp_path):
    spec = DesignSpec(value_policy="e24", max_evaluations=1, timeout_s=2.0)
    with pytest.raises(ValueError, match="requires continuous"):
        DesignRequest(spec=spec, method=method)
    with pytest.raises(ValueError, match="requires continuous"):
        run_baseline(spec, None, method, output=tmp_path / "baseline")
    with pytest.raises(ValueError, match="requires continuous"):
        compare(spec, None, output=tmp_path / "compare")
    with pytest.raises(ValueError, match="requires continuous"):
        search(spec, None)
    assert not list(tmp_path.iterdir())


def test_desktop_e24_preserves_exact_nominal_values_at_decimal_bounds():
    form = FormValues(value_policy="E24", c_min_nf="33", c_max_nf="33")
    request = build_request(form)
    assert request.spec.capacitance_f.minimum == request.spec.capacitance_f.maximum == 3.3e-8
    restored, values = prepare_form_request(request)
    assert restored == request and values.value_policy == "E24"
    assert build_request(values) == request
    manual = build_request(FormValues(value_policy="E24", mode="Simulate R/C", capacitance_nf="0.22"))
    assert manual.candidate.capacitance_f == 2.2e-10
