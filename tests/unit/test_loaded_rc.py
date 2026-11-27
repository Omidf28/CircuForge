import math
from itertools import product
from types import SimpleNamespace

import numpy as np
import pytest

from circuforge.contracts import DesignRequest
from circuforge.desktop.model import FormValues, build_request, prepare_form_request
from circuforge.domain.preferred import e24_values
from circuforge.domain.specs import CircuitCandidate, DesignSpec
from circuforge.optimization.analytic import analytic_candidate
from circuforge.optimization.baselines import compare, run_baseline
from circuforge.optimization.base import Evaluator
from circuforge.optimization.search import search
from circuforge.simulation.metrics import Response, analytic_cutoff, analytic_response, cutoff_hz, passband_gain
from circuforge.synthesis.rc import netlist


@pytest.mark.parametrize("field,value", [
    ("source_impedance_ohm", "1000"), ("source_impedance_ohm", True),
    ("source_impedance_ohm", 1e-4), ("source_impedance_ohm", 1e13),
    ("load", "1k"), ("load", 0), ("load", True), ("load", 1e-4), ("load", float("inf")),
])
def test_loaded_spec_accepts_only_bounded_typed_resistances(field, value):
    with pytest.raises(ValueError):
        DesignSpec(**{field: value})


@pytest.mark.parametrize("topology,source,load,gain,pole_r", [
    ("rc_lowpass", 1000.0, 1000.0, 1 / 3, 2000 / 3),
    ("rc_highpass", 1000.0, 1000.0, 1 / 3, 1500.0),
    ("rc_lowpass", 1000.0, "infinite", 1.0, 2000.0),
    ("rc_highpass", 0.0, 1000.0, 1.0, 500.0),
])
def test_pole_complex_phase_and_passband(topology, source, load, gain, pole_r):
    candidate = CircuitCandidate(topology=topology)
    spec = DesignSpec(filter_type=topology, source_impedance_ohm=source, load=load)
    expected = 1 / (math.tau * pole_r * 100e-9)
    assert passband_gain(candidate, spec) == pytest.approx(gain)
    assert analytic_cutoff(candidate, spec) == pytest.approx(expected)
    at_pole = analytic_response(candidate, np.array([expected, expected * 2]), spec)
    assert abs(at_pole.transfer[0]) == pytest.approx(gain / math.sqrt(2))
    assert at_pole.phase_deg[0] == pytest.approx(-45 if topology == "rc_lowpass" else 45)
    sweep = analytic_response(candidate, np.geomspace(expected / 50, expected * 70, 402), spec)
    assert cutoff_hz(sweep, topology, passband=gain) == pytest.approx(expected, rel=1e-4)
    if gain < 0.7:
        with pytest.raises(ValueError, match="bracket"):
            cutoff_hz(sweep, topology)


def test_loaded_feasibility_uses_changed_pole_resistance():
    bounds = {"resistance_ohm": {"minimum": 1000, "maximum": 1000},
              "capacitance_f": {"minimum": 100e-9, "maximum": 100e-9}}
    target = 1 / (math.tau * (2000 / 3) * 100e-9)
    spec = DesignSpec(**bounds, source_impedance_ohm=1000.0, load=1000.0, cutoff_hz=target)
    assert spec.has_external_resistance
    with pytest.raises(ValueError, match="infeasible"):
        DesignSpec(**bounds, cutoff_hz=target)


def test_typed_netlist_places_source_in_series_and_load_in_parallel():
    spec = DesignSpec(source_impedance_ohm=1000.0, load=1000.0, source_amplitude_v=.5)
    text = netlist(spec, CircuitCandidate())
    assert "V1 drive 0 AC 0.5\nRSRC drive in 1000\nR1 in out 1000\n" in text
    assert "RLOAD out 0 1000\n" in text
    unloaded = netlist(DesignSpec(), CircuitCandidate())
    assert unloaded.startswith("CircuForge ideal unloaded rc_lowpass\nV1 in 0 AC 1\n")
    assert "RSRC" not in unloaded and "RLOAD" not in unloaded


def test_loaded_optimization_is_rejected_before_allocating(tmp_path):
    spec = DesignSpec(source_impedance_ohm=1000, max_evaluations=1, timeout_s=2.0)
    for method in ("grid", "random", "scipy"):
        with pytest.raises(ValueError, match="Use analytic_rc or simulate"):
            DesignRequest(spec=spec, method=method)
        with pytest.raises(ValueError, match="Use analytic_rc or simulate"):
            run_baseline(spec, None, method, output=tmp_path / "baseline")
    with pytest.raises(ValueError, match="Use analytic_rc or simulate"):
        compare(spec, None, output=tmp_path / "compare")
    with pytest.raises(ValueError, match="Use analytic_rc or simulate"):
        search(spec, None)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("topology", ["rc_lowpass", "rc_highpass"])
def test_loaded_e24_design_matches_exhaustive_relative_error(topology):
    spec = DesignSpec(filter_type=topology, source_impedance_ohm=470, load=2200, cutoff_hz=2300,
                      value_policy="e24", resistance_ohm={"minimum": 330, "maximum": 4700},
                      capacitance_f={"minimum": 22e-9, "maximum": 330e-9})

    def error(r, c):
        pole = (1 / (1 / (470 + r) + 1 / 2200) if topology == "rc_lowpass" else
                470 + 1 / (1 / r + 1 / 2200))
        return abs(1 / (math.tau * pole * c * spec.cutoff_hz) - 1)

    pairs = product(e24_values(330, 4700), e24_values(22e-9, 330e-9))
    candidate = analytic_candidate(spec)
    spec.validate_candidate(candidate)
    assert error(candidate.resistance_ohm, candidate.capacitance_f) == pytest.approx(
        min(error(r, c) for r, c in pairs), abs=1e-14)


@pytest.mark.parametrize("topology", ["rc_lowpass", "rc_highpass"])
def test_loaded_continuous_design_inverts_pole_with_fixed_capacitance(topology):
    spec = DesignSpec(filter_type=topology, source_impedance_ohm=470, load=2200, cutoff_hz=2300,
                      resistance_ohm={"minimum": 100, "maximum": 100_000},
                      capacitance_f={"minimum": 68e-9, "maximum": 68e-9})
    candidate = analytic_candidate(spec)
    spec.validate_candidate(candidate)
    assert candidate.capacitance_f == 68e-9
    assert analytic_cutoff(candidate, spec) == pytest.approx(2300, rel=1e-12)


def test_desktop_round_trip_preserves_loaded_request_and_brackets_its_pole():
    form = FormValues(mode="Simulate R/C", source_impedance_ohm="1e3", load_ohm="1000", value_policy="E24")
    request = build_request(form)
    assert request.spec.load == request.spec.source_impedance_ohm == 1000
    cutoff = analytic_cutoff(request.candidate, request.spec)
    assert request.spec.sweep.start_hz < cutoff < request.spec.sweep.stop_hz
    restored, values = prepare_form_request(request)
    assert restored == request and build_request(values) == request
    assert values.source_impedance_ohm == values.load_ohm == "1000"


def test_loaded_verification_rejects_correct_gain_with_wrong_phase():
    spec = DesignSpec(source_impedance_ohm=1000, load=1000)
    candidate = CircuitCandidate()
    reference = analytic_response(candidate, np.geomspace(10, 1e5, 401), spec)
    wrong_phase = Response(reference.frequency_hz, reference.transfer * 1j)
    simulator = SimpleNamespace(simulate=lambda *args: SimpleNamespace(response=wrong_phase, elapsed_s=0.0))
    result = Evaluator(spec, simulator).evaluate(candidate)
    assert result.status == "verification_error" and not result.verified
    assert result.analytic_relative_error < .001 and "complex response" in result.reason
