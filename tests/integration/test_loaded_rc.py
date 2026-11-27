import math
import json

import pytest

from circuforge.application import run_design
from circuforge.cli import main
from circuforge.contracts import LOADED_CUTOFF_METHOD, DesignRequest
from circuforge.domain.specs import CircuitCandidate, DesignSpec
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

    for path in (output, output / "bundle.zip"):
        assert main(["--ngspice", str(tmp_path / "missing-ngspice.exe"), "tolerance-report",
                     "--design", str(path), "--resistance-percent", "0", "--capacitance-percent", "0"]) == 0
        receipt = json.loads(capsys.readouterr().out)
        assert receipt["new_simulator_calls"] == 0 and receipt["nominal_measured_status"] == result.status
        assert receipt["target_coverage"] == ("outside_target" if miss else "fully_within_target")
        assert receipt["predicted_cutoff_range_hz"] == pytest.approx({"minimum": expected, "maximum": expected})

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
