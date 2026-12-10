from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil

import pytest

from circuforge.domain.board_placement import (
    BoardLayout, Placement, geometry_issues, reference_layout, save_layout,
)

pytestmark = pytest.mark.integration
_ROOT = Path(__file__).resolve().parents[2]
_COMMAND = runpy.run_path(str(_ROOT / "scripts/check_kicad_placement.py"))
_ROTATED = BoardLayout(placements=(
    Placement(ref="J1", x_mm=9.125, y_mm=8.75, rotation_deg=90),
    Placement(ref="R1", x_mm=14.5, y_mm=7.25, rotation_deg=180),
    Placement(ref="C1", x_mm=25.125, y_mm=18.375, rotation_deg=270),
))
_SILK_AT_EDGE = reference_layout().place(Placement(ref="R1", x_mm=19, y_mm=1.75))


@pytest.mark.parametrize(("name", "layout", "expected"), [
    ("reference", reference_layout(), 0),
    ("rotated", _ROTATED, 0),
    ("silkscreen-edge", _SILK_AT_EDGE, 1),
])
def test_native_placement_drc(tmp_path, name, layout, expected):
    cli = shutil.which(os.environ.get("CIRCUFORGE_KICAD_CLI", "kicad-cli"))
    if cli is None:
        pytest.skip("kicad-cli unavailable")

    assert not geometry_issues(layout)
    target = tmp_path / "placement receipt.json"
    args = ["--output", str(target), "--kicad-cli", cli]
    if name != "reference":
        saved = tmp_path / "saved placement.json"
        save_layout(layout, saved)
        args += ["--layout", str(saved)]
    assert _COMMAND["main"](args) == expected

    receipt = json.loads(target.read_text(encoding="utf-8"))
    assert receipt["open_connections_match"]
    assert receipt["verified_open_connections_by_net"] == {"VIN": 1, "VOUT": 2, "GND": 1}
    observed = receipt["kicad_report"]["violations"]
    design_types = {observed[index]["type"] for index in receipt["other_violation_indices"]}
    if expected:
        assert receipt["status"] == "findings"
        assert design_types == {"silk_edge_clearance"}
    else:
        assert receipt["status"] == "passed" and not design_types
    if name == "reference":
        raw = (_ROOT / "examples/rc-lowpass.kicad_pcb").read_bytes().replace(b"\r\n", b"\n")
        assert receipt["board_sha256"] == sha256(raw).hexdigest()

    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        (Path(evidence) / f"{name}-placement-check.json").write_bytes(target.read_bytes())
