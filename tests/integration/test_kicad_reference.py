import os
from pathlib import Path
import runpy
import shutil

import pytest

from circuforge.domain.component_registry import read_passive_registry
from circuforge.synthesis.kicad_rc import export_reference_rc


@pytest.mark.integration
def test_kicad_reads_reference_and_detects_a_broken_connection(tmp_path):
    cli = shutil.which(os.environ.get("CIRCUFORGE_KICAD_CLI", "kicad-cli"))
    if cli is None:
        pytest.skip("kicad-cli unavailable")
    root = Path(__file__).resolve().parents[2]
    verify = runpy.run_path(str(root / "scripts/kicad_reference_rc.py"))["verify_schematic"]
    registry, _ = read_passive_registry(root / "examples/passive-registry-v1.json")
    target = tmp_path / "reference lowpass.kicad_sch"
    export_reference_rc(registry, target)
    passed = verify(target, cli)
    assert passed["status"] == "passed"
    assert passed["actual_nets"]["VOUT"] == ["C1.1", "J1.2", "R1.2"]
    text = target.read_text(encoding="utf-8")
    endpoint = "(xy 105.41 68.58)"
    assert text.count(endpoint) == 1
    target.write_text(text.replace(endpoint, "(xy 106.68 68.58)"), encoding="utf-8")
    failed = verify(target, cli)
    assert failed["status"] == "mismatch"
    assert "C1.1" not in failed["actual_nets"]["VOUT"]

    port_out, port_gnd = '(label "VOUT" (at 69.85 62.23', '(label "GND" (at 69.85 64.77'
    assert text.count(port_out) == text.count(port_gnd) == 1
    swapped = text.replace(port_out, '(label "GND" (at 69.85 62.23')
    swapped = swapped.replace(port_gnd, '(label "VOUT" (at 69.85 64.77')
    target.write_text(swapped, encoding="utf-8")
    failed = verify(target, cli)
    assert failed["status"] == "mismatch"
    assert failed["actual_nets"]["VOUT"] == ["C1.1", "J1.3", "R1.2"]
