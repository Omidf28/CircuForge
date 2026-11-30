import csv
import math
import json

import pytest

from circuforge.application import run_design
from circuforge.cli import main
from circuforge.contracts import LOADED_CUTOFF_METHOD, DesignRequest
from circuforge.domain.specs import CircuitCandidate, DesignSpec
from circuforge.domain.tolerance import ComponentTolerances
from circuforge.evaluation.design_acceptance import audit_design, read_saved_design_zip
from circuforge.simulation.ngspice import Ngspice, SimulationError, executable_path


@pytest.mark.integration
@pytest.mark.parametrize("topology,source,load,pole_r,miss", [
    ("rc_lowpass", 1000.0, 1000.0, 2000 / 3, False),
    ("rc_highpass", 1000.0, 1000.0, 1500.0, True),
    ("rc_lowpass", 1000.0, "infinite", 2000.0, False),
    ("rc_highpass", 0.0, 1000.0, 500.0, False),
])
def test_loaded_ngspice_results_and_raw_zip_audit(topology, source, load, pole_r, miss, tmp_path, capsys):
    try:
        executable_path()
    except SimulationError as exc:
        pytest.skip(str(exc))
    expected = 1 / (math.tau * pole_r * 100e-9)
    request = DesignRequest(
        spec=DesignSpec(filter_type=topology, cutoff_hz=expected * (1.04 if miss else 1),
                        source_impedance_ohm=source, load=load, source_amplitude_v=.375,
                        max_evaluations=1, timeout_s=2.0),
        candidate=CircuitCandidate(topology=topology),
    )
    output = tmp_path / "loaded measurement"
    result = run_design(request, Ngspice(), output)
    assert result.status == ("target_missed" if miss else "passed") and result.simulator_calls == 1
    assert result.best.measured_cutoff_hz == pytest.approx(expected, rel=1e-3)
    assert result.assumptions[:2] == request.spec.boundary_assumptions and result.cutoff_method == LOADED_CUTOFF_METHOD
    assert audit_design(output, request) == read_saved_design_zip(output / "bundle.zip") == result

    budgets = []
    for path in (output, output / "bundle.zip"):
        prefix = ["--ngspice", str(tmp_path / "missing-ngspice.exe")]
        options = ["--design", str(path), "--resistance-percent", "0", "--capacitance-percent", "0"]
        assert main([*prefix, "tolerance-report", *options]) == 0
        receipt = json.loads(capsys.readouterr().out)
        assert receipt["new_simulator_calls"] == 0 and receipt["nominal_measured_status"] == result.status
        assert receipt["target_coverage"] == ("outside_target" if miss else "fully_within_target")
        assert receipt["predicted_cutoff_range_hz"] == pytest.approx({"minimum": expected, "maximum": expected})
        assert main([*prefix, "tolerance-budget", *options]) == 0
        budget = json.loads(capsys.readouterr().out)
        assert budget["analysis"] == "analytic_rc_component_tolerance_budget"
        budgets.append(budget)
        assert {key: budget[key] for key in receipt if key != "analysis"} == {
            key: value for key, value in receipt.items() if key != "analysis"
        }
        assert budget["maximum_supported_component_fraction"] == .2
        c_limit = budget["maximum_capacitance_fraction_at_selected_resistance"]
        r_limit = budget["maximum_resistance_fraction_at_selected_capacitance"]
        if miss:
            assert c_limit is None and r_limit is None
            continue
        assert c_limit == pytest.approx(.001 / 1.001)
        low, high = request.spec.target_cutoff_range_hz
        assert 0 < r_limit < .2
        for fraction, fits in ((r_limit, True), (r_limit + 1e-7, False)):
            low_r, high_r = ComponentTolerances(resistance_fraction=fraction, capacitance_fraction=0.).cutoff_range_hz(
                request.spec, request.candidate)
            assert (low <= low_r and high_r <= high) == fits
    assert budgets[0] == budgets[1]
    assert main(["tolerance-budget", "--design", str(output / "bundle.zip"), "--resistance-percent", "0",
                 "--capacitance-percent", "0", "--equal-limit"]) == 0
    equal_budget = json.loads(capsys.readouterr().out)
    equal_limit = equal_budget.pop("maximum_equal_component_fraction")
    assert equal_budget == budgets[1]
    tradeoff_options = ["--resistance-percent", "0", "--capacitance-percent", "0", "--tradeoff-samples", "5"]
    tradeoffs = []
    for path in (output, output / "bundle.zip"):
        assert main(["--ngspice", str(tmp_path / "missing-ngspice.exe"), "tolerance-budget",
                     "--design", str(path), *tradeoff_options]) == 0
        tradeoff_report = json.loads(capsys.readouterr().out)
        tradeoffs.append(tradeoff_report.pop("component_tolerance_tradeoff"))
        assert tradeoff_report == budgets[1]
    assert tradeoffs[0] == tradeoffs[1]
    csv_output = tmp_path / "tradeoff table.csv"
    csv_options = ["tolerance-budget", "--design", str(output / "bundle.zip"),
                   "--resistance-percent", "0", "--capacitance-percent", "0", "--tradeoff-csv", str(csv_output)]
    assert main(["--ngspice", str(tmp_path / "missing-ngspice.exe"), *csv_options]) == 0
    csv_report = json.loads(capsys.readouterr().out)
    csv_rows = csv_report.pop("component_tolerance_tradeoff")
    assert csv_report == budgets[1] and len(csv_rows) == (0 if miss else 51)
    with csv_output.open(newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream)
        assert next(reader) == ["resistance_percent", "maximum_capacitance_percent"]
        assert [tuple(map(float, row)) for row in reader] == [
            (100 * row["resistance_fraction"], 100 * row["maximum_capacitance_fraction"]) for row in csv_rows
        ]
    prior_bytes = csv_output.read_bytes()
    assert main([*csv_options, "--tradeoff-samples", "5"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "already exists" in json.loads(captured.err)["error"]
    assert csv_output.read_bytes() == prior_bytes
    if miss:
        assert equal_limit is None
        assert tradeoffs[0] == []
    else:
        assert 0 < equal_limit < r_limit and equal_limit < c_limit
        assert len(tradeoffs[0]) == 5 and tradeoffs[0][-1]["resistance_fraction"] == r_limit
        assert tradeoffs[0][0]["maximum_capacitance_fraction"] == pytest.approx(c_limit, abs=2e-13)
        for fraction, fits in ((equal_limit, True), (equal_limit + 1e-7, False)):
            minimum, maximum = ComponentTolerances(resistance_fraction=fraction,
                                                  capacitance_fraction=fraction).cutoff_range_hz(
                request.spec, request.candidate)
            assert (low <= minimum and maximum <= high) == fits
    assert main(["tolerance-budget", "--design", str(output), *tradeoff_options[:-1], "102"]) == 2
    assert "integer from 2 to 101" in json.loads(capsys.readouterr().err)["error"]

    assert main(["tolerance-report", "--design", str(output), "--resistance-percent", "1",
                 "--capacitance-percent", "5"]) == 0
    assert json.loads(capsys.readouterr().out)["target_coverage"] == "partially_within_target"


@pytest.mark.integration
@pytest.mark.parametrize("topology,target,policy,status", [
    ("rc_highpass", 1500.0, "continuous", "passed"),
    ("rc_lowpass", 3500.0, "e24", "target_missed"),
])
def test_loaded_analytic_design_measures_one_pair(topology, target, policy, status, tmp_path):
    try:
        executable_path()
    except SimulationError as exc:
        pytest.skip(str(exc))
    spec = DesignSpec(filter_type=topology, cutoff_hz=target, source_impedance_ohm=1000,
                      load=1000, max_evaluations=5, timeout_s=2.0, value_policy=policy,
                      resistance_ohm={"minimum": 1000, "maximum": 1000},
                      capacitance_f={"minimum": 62e-9, "maximum": 75e-9})
    request = DesignRequest(spec=spec, method="analytic_rc")
    output = tmp_path / "analytic design"
    result = run_design(request, Ngspice(), output)
    assert result.status == status and result.simulator_calls == 1
    assert result.best.verified
    if policy == "e24":
        assert result.best.candidate.capacitance_f == 68e-9
    assert audit_design(output, request) == read_saved_design_zip(output / "bundle.zip") == result
