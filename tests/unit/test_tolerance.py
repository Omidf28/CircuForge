"""Sampling/quantile fixtures are mathematical unit data, not simulator evidence."""
import json
import copy
import math
from itertools import product
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from pydantic import ValidationError

from circuforge.cli import main
from circuforge.domain.specs import CircuitCandidate, DesignSpec
from circuforge.domain.tolerance import (ComponentTolerances, SamplingPlan, ToleranceModel,
                                        component_tolerance_tradeoff,
                                        maximum_capacitance_tolerance, maximum_equal_component_tolerance,
                                        maximum_resistance_tolerance,
                                        perturb, sample_factors)
from circuforge.evaluation.statistics import empirical_statistics
from circuforge.optimization.base import Evaluation
from circuforge.optimization.robustness import Experiment, load_experiment, run_trial
from circuforge.simulation.ngspice import SimulationError

MANIFEST = Path(__file__).resolve().parents[2] / "examples/robustness-v1.json"


@pytest.mark.parametrize("topology", ["rc_lowpass", "rc_highpass"])
def test_cutoff_tolerance_bounds_match_loaded_corner_equations(topology):
    spec = DesignSpec(filter_type=topology, source_impedance_ohm=470, load=2200)
    candidate = CircuitCandidate(topology=topology, resistance_ohm=1000, capacitance_f=68e-9)
    tolerances = ComponentTolerances(resistance_fraction=.01, capacitance_fraction=.05)

    def cutoff(r, c):
        pole = (1 / (1 / (470 + r) + 1 / 2200) if topology == "rc_lowpass" else
                470 + 1 / (1 / r + 1 / 2200))
        return 1 / (math.tau * pole * c)

    corners = [cutoff(r, c) for r, c in product((990, 1010), (68e-9 * .95, 68e-9 * 1.05))]
    assert tolerances.cutoff_range_hz(spec, candidate) == pytest.approx((min(corners), max(corners)))


@pytest.mark.parametrize("topology", ["rc_lowpass", "rc_highpass"])
@pytest.mark.parametrize("source,load", [(0, "infinite"), (470, "infinite"), (470, 2200)])
@pytest.mark.parametrize("fixed", [0., .01, .1])
@pytest.mark.parametrize("solve_for", ["capacitance", "resistance", "equal"])
def test_maximum_tolerance_matches_independent_corner_search(topology, source, load, fixed, solve_for):
    r, c = 1000., 68e-9

    def cutoff(r, c):
        def parallel(value):
            return value if load == "infinite" else 1 / (1 / value + 1 / load)

        pole = parallel(r + source) if topology == "rc_lowpass" else source + parallel(r)
        return 1 / (math.tau * pole * c)

    target = cutoff(r, c) * (1 + fixed if solve_for == "equal" else 1.01)
    spec = DesignSpec(filter_type=topology, cutoff_hz=target, source_impedance_ohm=source,
                      load=load, relative_error_tolerance=.03)
    candidate = CircuitCandidate(topology=topology, resistance_ohm=r, capacitance_f=c)

    def fits(fraction):
        resistance = fixed if solve_for == "capacitance" else fraction
        capacitance = fixed if solve_for == "resistance" else fraction
        samples = [cutoff(rr, cc) for rr, cc in product((r * (1 - resistance), r * (1 + resistance)),
                                                       (c * (1 - capacitance), c * (1 + capacitance)))]
        return target * .97 <= min(samples) and max(samples) <= target * 1.03

    if solve_for == "equal":
        actual = maximum_equal_component_tolerance(spec, candidate)
    else:
        solve = maximum_capacitance_tolerance if solve_for == "capacitance" else maximum_resistance_tolerance
        actual = solve(spec, candidate, fixed)
    if not fits(0):
        assert actual is None
        return
    low, high = 0., .2
    for _ in range(45):
        mid = (low + high) / 2
        if fits(mid):
            low = mid
        else:
            high = mid
    assert actual == pytest.approx(low, abs=2e-13)
    assert not fits(actual + 1e-8)


def test_exact_target_edge_allows_zero_component_tolerance():
    target = 1024 / 1.0625
    spec = DesignSpec(cutoff_hz=target, relative_error_tolerance=.0625)
    candidate = CircuitCandidate(resistance_ohm=256., capacitance_f=1 / (math.tau * 256 * 1024))
    assert maximum_capacitance_tolerance(spec, candidate, 0.) == 0.
    assert maximum_resistance_tolerance(spec, candidate, 0.) == 0.
    assert maximum_equal_component_tolerance(spec, candidate) == 0.
    assert component_tolerance_tradeoff(spec, candidate, 101) == [(0., 0.)]


@pytest.mark.parametrize("samples", [1, 102, 2.5, True])
def test_component_tradeoff_rejects_unsupported_sample_counts(samples):
    with pytest.raises(ValueError, match="integer from 2 to 101"):
        component_tolerance_tradeoff(DesignSpec(), CircuitCandidate(), samples)


@pytest.mark.parametrize("topology", ["rc_lowpass", "rc_highpass"])
@pytest.mark.parametrize("source,load", [(0., "infinite"), (470., 2200.)])
def test_component_tradeoff_samples_the_feasible_boundary(topology, source, load):
    def cutoff(r, c):
        def parallel(value):
            return value if load == "infinite" else 1 / (1 / value + 1 / load)

        pole = parallel(r + source) if topology == "rc_lowpass" else source + parallel(r)
        return 1 / (math.tau * pole * c)

    r, c = 1000., 100e-9
    target = cutoff(r, c) * 1.01
    spec = DesignSpec(filter_type=topology, source_impedance_ohm=source, load=load,
                      cutoff_hz=target, relative_error_tolerance=.03)
    candidate = CircuitCandidate(topology=topology, resistance_ohm=r, capacitance_f=c)
    boundary = component_tolerance_tradeoff(spec, candidate, 101)
    assert len(boundary) == 101
    assert boundary[0][0] == 0 and boundary[-1][1] < 1e-12
    for (left_r, left_c), (right_r, right_c) in zip(boundary, boundary[1:]):
        assert left_r < right_r and right_c < left_c
    for resistance, capacitance in boundary:
        slow_nominal_c = cutoff(r * (1 + resistance), c)
        fast_nominal_c = cutoff(r * (1 - resistance), c)
        expected = min(slow_nominal_c / (target * .97) - 1, 1 - fast_nominal_c / (target * 1.03))
        assert capacitance == pytest.approx(expected, abs=3e-13)
        actual = ComponentTolerances(resistance_fraction=resistance, capacitance_fraction=capacitance)
        minimum, maximum = actual.cutoff_range_hz(spec, candidate)
        low, high = spec.target_cutoff_range_hz
        assert low <= minimum <= maximum <= high


def test_resistance_tolerance_can_cover_the_entire_supported_range():
    spec = DesignSpec(cutoff_hz=1 / (math.tau * 1010 * 100e-9), source_impedance_ohm=1000,
                      relative_error_tolerance=.01)
    candidate = CircuitCandidate(resistance_ohm=10., capacitance_f=100e-9)
    assert maximum_resistance_tolerance(spec, candidate, .001) == .2
    points = component_tolerance_tradeoff(spec, candidate, 2)
    assert len(points) == 2 and points[-1][0] == .2 and points[-1][1] > 0.


@pytest.mark.parametrize("bad", [-.01, .21, float("nan"), True])
@pytest.mark.parametrize("solve", [maximum_capacitance_tolerance, maximum_resistance_tolerance])
def test_tolerance_limit_rejects_invalid_fixed_tolerance(bad, solve):
    with pytest.raises(ValidationError):
        solve(DesignSpec(), CircuitCandidate(), bad)


@pytest.mark.parametrize("command", ["tolerance-report", "tolerance-budget"])
def test_tolerance_cli_rejects_corrupt_zip_and_invalid_input(tmp_path, capsys, command):
    archive = tmp_path / "corrupt.zip"
    archive.write_bytes(b"invalid ZIP")
    args = [command, "--design", str(archive), "--resistance-percent", "1",
            "--capacitance-percent"]
    assert main([*args, "5"]) == 2
    assert json.loads(capsys.readouterr().err)["error"] == "invalid saved design evidence"
    assert main([*args, "nan"]) == 2
    assert "capacitance_fraction" in json.loads(capsys.readouterr().err)["error"]


def test_independent_streams_replay_and_respect_declared_component_envelopes():
    model = ToleranceModel()
    plan = SamplingPlan(seed=42, samples=128, stream="training")
    a = sample_factors(model, plan)
    assert np.array_equal(a, sample_factors(model, plan))
    assert not np.array_equal(a, sample_factors(model, SamplingPlan(seed=42, samples=128, stream="holdout")))
    assert np.all((a >= [0.99, .95]) & (a <= [1.01, 1.05]))
    assert not np.array_equal(a[:, 0], a[:, 1])


def test_zero_tolerances_reduce_exactly_to_nominal_values():
    model = ToleranceModel(resistance_fraction=0., capacitance_fraction=0.)
    factors = sample_factors(model, SamplingPlan(seed=7, samples=4, stream="holdout"))
    candidate = CircuitCandidate()
    assert np.array_equal(factors, np.ones((4, 2)))
    assert all(perturb(candidate, f) == candidate for f in factors)


@pytest.mark.parametrize("bad", [-.01, .21, float("nan"), True])
def test_invalid_tolerance_is_rejected(bad):
    with pytest.raises(ValidationError):
        ToleranceModel(resistance_fraction=bad)


@pytest.mark.parametrize("bad", [True, -1, 2**32])
def test_invalid_sampling_seed_is_rejected(bad):
    with pytest.raises(ValidationError):
        SamplingPlan(seed=bad, samples=8, stream="training")


def test_empirical_quantiles_and_failed_sample_policy():
    values = [Evaluation(candidate=CircuitCandidate(), status="evaluated", constraints_satisfied=True, verified=True,
                         measured_cutoff_hz=x, relative_error=x / 100, objective=x / 10, target_passed=i % 2 == 0)
              for i, x in enumerate([1., 2., 4., 8.])]
    stats = empirical_statistics(values)
    assert stats["pass_rate"] == .5 and stats["samples"] == 4
    assert stats["cutoff_hz"] == pytest.approx({"q05": 1.15, "q50": 3., "q95": 7.4})
    assert stats["relative_error"]["q95"] == pytest.approx(.074)
    with pytest.raises(ValueError, match="failures"):
        empirical_statistics([*values, values[0].model_copy(update={"verified": False})])


@pytest.mark.parametrize("damage", ["cap", "block", "zero", "fixed", "sweep", "physical", "seed", "correlation", "duplicate"])
def test_unsafe_or_ambiguous_experiment_is_rejected(damage):
    data = json.loads(MANIFEST.read_text())
    if damage == "cap":
        data["max_spice_calls"] = 1
    elif damage == "block":
        data["training_calls"] = 65
    elif damage == "zero":
        data["tolerance"].update(resistance_fraction=0., capacitance_fraction=0.)
    elif damage == "fixed":
        s = data["cases"][0]["spec"]
        s["resistance_ohm"] = {"minimum": 1000., "maximum": 1000.}
        s["capacitance_f"] = {"minimum": 1.59e-7, "maximum": 1.59e-7}
    elif damage == "sweep":
        data["cases"][0]["spec"]["sweep"]["start_hz"] = 900.
    elif damage == "physical":
        s = data["cases"][0]["spec"]
        s["resistance_ohm"] = {"minimum": 1e-3, "maximum": 1100.}
    elif damage == "seed":
        data["seeds"] = [7, 7]
    elif damage == "duplicate":
        repeated = copy.deepcopy(data["cases"][0])
        repeated["id"] = "renamed-copy"
        data["cases"].append(repeated)
    else:
        data["tolerance"]["distribution"] = "correlated_gaussian"
    with pytest.raises(ValidationError):
        Experiment.model_validate(data)


def test_config_accounts_for_every_training_and_holdout_call():
    config = load_experiment(MANIFEST)
    assert config.calls_per_trial == 96 and config.configured_calls == 768
    for case in config.cases:
        simulation = config.simulation_spec(case.spec)
        assert simulation.resistance_ohm.minimum < case.spec.resistance_ohm.minimum
        assert simulation.capacitance_f.maximum > case.spec.capacitance_f.maximum
        assert simulation.relative_error_tolerance == case.spec.relative_error_tolerance == .001


def test_all_failed_training_calls_are_preserved_and_never_create_statistics(tmp_path):
    data = json.loads(MANIFEST.read_text())
    data.update(training_calls=8, training_samples=3, holdout_samples=8)
    for case in data["cases"]:
        case["spec"]["max_evaluations"] = 8
    config = Experiment.model_validate(data)

    class FailingSimulator:
        info = SimpleNamespace(version="controlled failure fixture", executable="unavailable-test-fixture")

        def simulate(self, spec, candidate):
            raise SimulationError("launch_error", "controlled failure without substituted output")

    report = run_trial(config, config.cases[0], 7, "robust", FailingSimulator(), tmp_path / "trial")
    assert report["stage"] == "blocked" and report["simulator_calls"] == report["failures"] == 8
    assert report["selected_group"] is report["holdout_statistics"] is None
    assert not report["holdout_calls"]
    assert all(g["objective"] is None for g in report["training_groups"])
    assert (tmp_path / "trial/evaluations/call-0008/evaluation.json").exists()
