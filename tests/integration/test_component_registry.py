from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest

from circuforge.simulation.ngspice import SimulationError, executable_path


ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "scripts/verify_component_registry.py"
MANIFEST = ROOT / "examples/passive-registry-v1.json"


def test_registry_missing_simulator_preserves_blocker(tmp_path):
    output = tmp_path / "blocked.json"
    main = runpy.run_path(str(VERIFY))["main"]
    args = ["--registry", str(MANIFEST), "--output", str(output),
            "--ngspice", str(tmp_path / "absent-ngspice")]
    assert main(args) == 1
    data = output.read_bytes()
    report = json.loads(data)
    assert report["status"] == "blocked" and report["reason"] == "unavailable"
    assert report["probe_attempts"] == 0 and report["cases"] == []
    assert main(args) == 2 and output.read_bytes() == data


@pytest.mark.integration
def test_all_reference_passives_match_real_ngspice(tmp_path):
    try:
        executable = executable_path()
    except SimulationError as exc:
        pytest.skip(str(exc))
    output = tmp_path / "registry proof.json"
    main = runpy.run_path(str(VERIFY))["main"]
    assert main(["--registry", str(MANIFEST), "--output", str(output), "--ngspice", executable]) == 0
    report = json.loads(output.read_bytes())
    assert report["registry_sha256"] == sha256(MANIFEST.read_bytes()).hexdigest()
    assert report["status"] == "passed" and report["probe_attempts"] == report["passed"] == 20
    assert all(case["sample_count"] == 31 and case["return_code"] == 0 for case in report["cases"])
    assert {case["component"]["kind"] for case in report["cases"]} == {"resistor", "capacitor", "inductor"}
