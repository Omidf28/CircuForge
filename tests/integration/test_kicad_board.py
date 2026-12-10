"""Verify the PCB with the actual KiCad reader and writer, without a display."""

import os
from pathlib import Path
import runpy

import pytest

from circuforge.domain.board_placement import (
    BoardLayout, Placement, placed_pads, reference_layout, save_layout,
)
from circuforge.synthesis.kicad_board import export_reference_board

pytestmark = pytest.mark.integration
_ROOT = Path(__file__).resolve().parents[2]
_IDS = {
    "R1": ("Resistor_SMD", "R_0805_2012Metric", "1k"),
    "C1": ("Capacitor_SMD", "C_0805_2012Metric", "100n"),
    "J1": ("Connector_PinHeader_2.54mm", "PinHeader_1x03_P2.54mm_Vertical", "Signal ports"),
}
_NETS = {"VIN": ["J1.1", "R1.1"], "VOUT": ["C1.1", "J1.2", "R1.2"], "GND": ["C1.2", "J1.3"]}
_EDITED = BoardLayout(placements=(
    Placement(ref="J1", x_mm=9.125, y_mm=8.75, rotation_deg=90),
    Placement(ref="R1", x_mm=14.5, y_mm=7.25, rotation_deg=180),
    Placement(ref="C1", x_mm=25.125, y_mm=18.375, rotation_deg=270),
))


@pytest.fixture(scope="module")
def pcbnew():
    return pytest.importorskip("pcbnew")


def _read_board(pcbnew, path, layout):
    def mm(vector):
        return pcbnew.ToMM(vector.x), pcbnew.ToMM(vector.y)

    board = pcbnew.LoadBoard(str(path))
    assert board is not None
    assert board.GetCopperLayerCount() == 2
    assert not list(board.GetTracks())
    assert not list(board.Zones())
    outline, = board.GetDrawings()
    assert outline.GetLayer() == pcbnew.Edge_Cuts
    assert outline.GetShape() == pcbnew.SHAPE_T_RECT
    assert mm(outline.GetStart()) == (0, 0)
    assert mm(outline.GetEnd()) == (40, 25)
    footprints = {footprint.GetReference(): footprint for footprint in board.GetFootprints()}
    assert len(list(board.GetFootprints())) == len(footprints) == 3
    assert footprints.keys() == _IDS.keys()
    nets = {}
    for part in layout.placements:
        footprint = footprints[part.ref]
        id_ = footprint.GetFPID()
        assert (str(id_.GetLibNickname()), str(id_.GetLibItemName()), footprint.GetValue()) == _IDS[part.ref]
        assert footprint.GetLayer() == pcbnew.F_Cu
        assert mm(footprint.GetPosition()) == pytest.approx((part.x_mm, part.y_mm), abs=1e-6, rel=0)
        angle = -part.rotation_deg % 360
        assert footprint.GetOrientationDegrees() % 360 == angle, f"{part.ref} footprint angle"
        pads = sorted(footprint.Pads(), key=lambda pad: pad.GetNumber())
        expected = placed_pads(part)
        assert [pad.GetNumber() for pad in pads] == [str(i) for i in range(1, len(expected) + 1)]
        for pad, model in zip(pads, expected, strict=True):
            pin = f"{part.ref}.{pad.GetNumber()}"
            nets.setdefault(pad.GetNetname(), []).append(pin)
            assert pad.GetNetname() == model.net, f"{pin} net membership"
            assert mm(pad.GetPosition()) == pytest.approx((model.x_mm, model.y_mm), abs=1e-6, rel=0), pin
            assert pad.GetOrientationDegrees() % 360 == angle, f"{pin} pad angle"
            size = mm(pad.GetSize())
            if angle in (90, 270):
                size = size[::-1]
            assert size == pytest.approx((model.width_mm, model.height_mm), abs=1e-6, rel=0)
            assert mm(pad.GetDrillSize()) == (model.drill_mm, model.drill_mm)
            assert pad.IsOnLayer(pcbnew.F_Cu) and pad.IsOnLayer(pcbnew.F_Mask)
            assert pad.IsOnLayer(pcbnew.B_Cu) == bool(model.drill_mm)
            assert pad.IsOnLayer(pcbnew.B_Mask) == bool(model.drill_mm)
            assert pad.IsOnLayer(pcbnew.F_Paste) == (not model.drill_mm)
    assert {net: sorted(pins) for net, pins in nets.items()} == _NETS
    return board


@pytest.mark.parametrize(("name", "layout"), [("default", reference_layout()), ("edited", _EDITED)])
def test_kicad_board_placement_survives_native_save(pcbnew, tmp_path, name, layout):
    main = runpy.run_path(str(_ROOT / "scripts/kicad_reference_board.py"))["main"]
    target = tmp_path / f"{name} placement.kicad_pcb"
    args = ["--output", str(target)]
    if name == "edited":
        saved = tmp_path / "edited layout.json"
        save_layout(layout, saved)
        args += ["--layout", str(saved)]
    assert main(args) == 0
    board = _read_board(pcbnew, target, layout)
    reopened = tmp_path / "saved by KiCad.kicad_pcb"
    assert pcbnew.SaveBoard(str(reopened), board)
    _read_board(pcbnew, reopened, layout)
    if name == "default" and (artifact_dir := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE")):
        evidence = Path(artifact_dir)
        (evidence / "rc-lowpass.kicad_pcb").write_bytes(target.read_bytes())
        (evidence / "rc-lowpass-kicad-resaved.kicad_pcb").write_bytes(reopened.read_bytes())


def test_kicad_can_edit_a_footprint_and_keep_its_nets(pcbnew, tmp_path):
    target = tmp_path / "reference.kicad_pcb"
    export_reference_board(reference_layout(), target)
    board = _read_board(pcbnew, target, reference_layout())
    header = next(part for part in board.GetFootprints() if part.GetReference() == "J1")
    header.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(11), pcbnew.FromMM(10)))
    header.SetOrientation(pcbnew.EDA_ANGLE(-180, pcbnew.DEGREES_T))
    changed = tmp_path / "edited in KiCad.kicad_pcb"
    assert pcbnew.SaveBoard(str(changed), board)
    edited = reference_layout().place(Placement(ref="J1", x_mm=11, y_mm=10, rotation_deg=180))
    _read_board(pcbnew, changed, edited)


@pytest.mark.parametrize(("before", "after", "message"), [
    ('(net 1 "VIN") (uuid', '(net 2 "VOUT") (uuid', "net membership"),
    ("(at 26 15 -90)", "(at 26 15 90)", "footprint angle"),
    ("(at -0.95 0 -90)", "(at -0.75 0 -90)", "C1.1"),
])
def test_kicad_board_detects_a_changed_pad_or_placement(pcbnew, tmp_path, before, after, message):
    layout = reference_layout()
    target = tmp_path / "reference.kicad_pcb"
    export_reference_board(layout, target)
    original = target.read_text(encoding="utf-8")
    assert before in original
    target.write_text(original.replace(before, after, 1), encoding="utf-8")
    with pytest.raises(AssertionError, match=message):
        _read_board(pcbnew, target, layout)
