"""Load the editable PCB through KiCad's native PCB API in the KiCad job."""
import json
import subprocess
from collections import Counter
from math import dist, fsum
from pathlib import Path

import pytest

from circuforge.domain.schematic import Pose, Schematic, two_stage
from circuforge.domain.schematic_router import RoutingOptions, route_schematic
from circuforge.synthesis.kicad_board import export_schematic_board


def test_editable_schematic_board(tmp_path):
    pcbnew = pytest.importorskip("pcbnew")
    sheet = two_stage().edit("R2", value="4.7k", cell=(4, 3))
    sheet = sheet.remove(("R1.2", "C1.1")).connect("J1.1", "C1.1")
    sheet = sheet.place("R2", Pose(x_mm=42.125, y_mm=21.25, rotation_deg=90))
    sheet = sheet.place("J1", Pose(x_mm=12, y_mm=20, rotation_deg=270))
    path = tmp_path / "two-stage.kicad_pcb"
    export_schematic_board(sheet, path)
    for attempt in range(2):
        board = pcbnew.LoadBoard(str(path))
        assert board.GetCopperLayerCount() == 2 and not list(board.GetTracks())
        parts = {part.GetReference(): part for part in board.GetFootprints()}
        assert len(parts) == 5
        assert parts["R2"].GetValue() == "4.7k"
        point = parts["R2"].GetPosition()
        assert (pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)) == pytest.approx((42.125, 21.25))
        assert parts["R2"].GetOrientationDegrees() % 360 == pytest.approx(270)
        for ref, expected in (("R2", [(42.125, 20.3375), (42.125, 22.1625)]),
                              ("J1", [(12, 20), (14.54, 20), (17.08, 20)])):
            for pad in parts[ref].Pads():
                pos = pad.GetPosition()
                assert (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)) == pytest.approx(
                    expected[int(pad.GetNumber())-1])
        assert {f"{ref}.{pad.GetNumber()}": pad.GetNetname()
                for ref, part in parts.items() for pad in part.Pads()} == {
            "J1.1": "VIN", "R1.1": "VIN", "C1.1": "VIN", "J1.2": "VOUT", "R2.2": "VOUT",
            "C2.1": "VOUT", "J1.3": "GND", "C1.2": "GND", "C2.2": "GND",
            "R1.2": "N1", "R2.1": "N1"}
        if not attempt:
            path = tmp_path / "reopened.kicad_pcb"
            pcbnew.SaveBoard(str(path), board)


@pytest.mark.parametrize("name,ref", [
    ("RL low-pass", "L1"), ("Zener clamp", "D1"), ("Alternating LEDs", "D2"),
    ("PNP switch", "Q1"), ("NPN switch", "Q1"),
    ("NMOS switch", "M1"), ("PMOS switch", "M1"),
])
def test_native_device_routing(tmp_path, name, ref):
    from circuforge.domain.schematic_examples import EXAMPLES

    sheet = EXAMPLES[name]()
    x, y = next(p.position_mm for p in sheet.parts if p.ref == ref)
    sheet = sheet.place(ref, Pose(x_mm=x, y_mm=y, rotation_deg=270))
    _check_native_devices(tmp_path, sheet)


@pytest.mark.parametrize("package", ["Op amp DIP-8", "Op amp SOIC-8"])
@pytest.mark.parametrize("angle", [0, 90])
def test_native_powered_amp(tmp_path, package, angle):
    from circuforge.domain.schematic_examples import powered_amp

    sheet = powered_amp(package).place("U1", Pose(x_mm=35., y_mm=21., rotation_deg=angle))
    _check_native_devices(tmp_path, sheet)


@pytest.mark.parametrize("angle", [0, 90])
def test_native_timer_and_controls(tmp_path, angle):
    from circuforge.domain.schematic_examples import led_flasher

    sheet = led_flasher()
    for part in sheet.parts:
        if part.ref[0] in "TWSB":
            x, y = part.position_mm
            sheet = sheet.place(part.ref, Pose(x_mm=x, y_mm=y, rotation_deg=angle))
    _check_native_devices(tmp_path, sheet)


def _check_native_devices(tmp_path, sheet):
    pcbnew = pytest.importorskip("pcbnew")
    from circuforge.domain.schematic_router import schematic_pads

    expected = schematic_pads(sheet)
    path = tmp_path / "devices.kicad_pcb"
    export_schematic_board(sheet, path, routed=True)
    for attempt in range(2):
        board = pcbnew.LoadBoard(str(path))
        pads = {f"{part.GetReference()}.{p.GetNumber()}": p
                for part in board.GetFootprints() for p in part.Pads()}
        assert pads.keys() == expected.keys()
        if "T1.1" in pads:
            assert len(pads) == 37
            nets = {pin: pad.GetNetname() for pin, pad in pads.items()}
            assert nets["T1.1"] == "GND" and nets["T1.3"] == "VOUT"
            assert nets["T1.2"] == nets["T1.6"] == nets["W1.2"] == nets["W1.3"]
            assert nets["T1.4"] == nets["B1.1"] == nets["R4.2"]
            assert nets["T1.8"] == nets["P1.1"] == nets["S1.1"]
        if "U1.1" in pads:
            assert [pads[f"U1.{i}"].GetNetname() for i in range(1, 9)] == [
                "", "VOUT", "VIN", "GND", "", "VOUT", "N1", ""]
            assert all(pads[f"U1.{i}"].GetNetCode() == 0 for i in (1, 5, 8))
        for pin, pad in pads.items():
            spec = expected[pin]
            assert pad.GetNetname() == spec.net
            pos = pad.GetPosition()
            assert (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)) == pytest.approx((spec.x_mm, spec.y_mm))
            assert pcbnew.ToMM(pad.GetDrillSize().x) == pytest.approx(spec.drill_mm)
        _check_drc(path)
        if not attempt:
            path = tmp_path / "saved.kicad_pcb"
            pcbnew.SaveBoard(str(path), board)


def _ladder(case):
    sheet = two_stage()
    if case == "compact":
        sheet = Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json")
    elif case == "rotated":
        sheet = sheet.place("R2", Pose(x_mm=42.125, y_mm=21.25, rotation_deg=90))
    return sheet


def _check_drc(path):
    report = path.with_suffix(".json")
    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all",
                    "-o", str(report), str(path)], check=True, timeout=60)
    data = json.loads(report.read_text("utf-8"))
    assert not data["unconnected_items"]
    assert not [v for v in data["violations"] if v["severity"] == "error"]
    assert not [v for v in data["violations"] if v["type"] == "via_dangling"]


@pytest.mark.parametrize("case", ["spread", "compact", "rotated"])
def test_native_routed_ladder(tmp_path, case):
    pcbnew = pytest.importorskip("pcbnew")
    sheet = _ladder(case)
    route = route_schematic(sheet)
    path = tmp_path / "ladder.kicad_pcb"
    export_schematic_board(sheet, path, routed=True)
    board = pcbnew.LoadBoard(str(path))
    tracks = list(board.GetTracks())
    assert len(tracks) == len(route.traces)+len(route.vias)
    assert {track.GetNetname() for track in tracks} == set(sheet.nets().values())
    expected = {"compact": (82.183766, 0, 8), "spread": (219.617532, 0, 10),
                "rotated": (183.195959, 1, 11)}[case]
    for name in ("original", "reopened"):
        if name == "reopened":
            path = tmp_path / "saved.kicad_pcb"
            pcbnew.SaveBoard(str(path), board)
            board = pcbnew.LoadBoard(str(path))
        lines = []
        vias = 0
        diagonals = 0
        for track in board.GetTracks():
            if isinstance(track, pcbnew.PCB_VIA):
                vias += 1
                assert track.GetNetname() == "VOUT"
                continue
            a, b = track.GetStart(), track.GetEnd()
            dx, dy = abs(a.x-b.x), abs(a.y-b.y)
            assert max(dx, dy) and (dx == dy or min(dx, dy) == 0)
            diagonals += int(dx == dy)
            lines.append(dist((a.x, a.y), (b.x, b.y))/1_000_000)
        assert fsum(lines) == pytest.approx(expected[0], abs=1e-6)
        assert (vias, diagonals) == expected[1:]
        _check_drc(path)


@pytest.mark.parametrize("case", ["compact", "rotated", "restored", "assist-0", "assist-1"])
def test_native_stitched_ladder_before_and_after_refill(tmp_path, case):
    pcbnew = pytest.importorskip("pcbnew")
    options = RoutingOptions(ground_plane=True, stitch=True, current_ma=500)
    path = tmp_path / "stitched.kicad_pcb"
    if case == "restored" or case.startswith("assist-"):
        from circuforge.domain.pcb_completion import completion_trials
        from circuforge.domain.pcb_revisions import BoardVersion, compare_boards, restore_board
        from circuforge.portable import load_project

        project = load_project(Path(__file__).parents[2] / "examples/compare-pcb.cforge")
        old, plain, rotated = (BoardVersion(v.drawing, v.board) for v in project.history if v.board)
        if case == "restored":
            moved = restore_board(old, rotated, compare_boards(old, rotated))
            via = next(c for c in compare_boards(moved, plain) if c.field == "Via")
            mixed = restore_board(moved, plain, [via])
            assert len(mixed.board.route.traces) == 24
        else:
            vias = [c for c in compare_boards(plain, rotated) if c.field == "Via"]
            via = vias[int(case[-1])]
            extra = next(a for a in completion_trials(plain, rotated, [via]) if a)
            mixed = restore_board(plain, rotated, [via, *extra])
            assert len(mixed.board.route.traces) == 23
            assert via in compare_boards(plain, mixed)
        sheet, route = mixed.sheet, mixed.board.route
        assert mixed.board.options == options
        assert route.stitches == 1 and len(route.vias) == 2
        export_schematic_board(sheet, path, routed=True, options=options, route=route)
    else:
        sheet = _ladder(case)
        route = route_schematic(sheet, options)
        export_schematic_board(sheet, path, routed=True, options=options)
        assert route.stitches == 2
    assert {t.net: t.width_mm for t in route.traces} == {
        "VIN": .4, "VOUT": .4, "GND": .4, "N1": .25}
    expected = Counter((t.net, t.layer, pcbnew.FromMM(t.width_mm), frozenset((t.start, t.end)))
                       for t in route.traces)
    vias = Counter((v.net, v.centre, pcbnew.FromMM(v.diameter_mm), pcbnew.FromMM(v.drill_mm))
                   for v in route.vias)

    def mm(point):
        return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)

    for stage in ("generated", "refilled"):
        board = pcbnew.LoadBoard(str(path))
        if case == "restored" or case.startswith("assist-"):
            part, = (fp for fp in board.GetFootprints() if fp.GetReference() == "R2")
            assert mm(part.GetPosition()) == pytest.approx((42.125, 21.25))
            assert part.GetOrientationDegrees() % 360 == pytest.approx(270)
        zone, = board.Zones()
        assert not zone.GetIsRuleArea()
        assert zone.GetNetname() == "GND" and zone.GetLayer() == pcbnew.B_Cu
        assert zone.GetFilledPolysList(pcbnew.B_Cu).OutlineCount() == 1
        tracks = list(board.GetTracks())
        assert Counter((t.GetNetname(), board.GetLayerName(t.GetLayer()), t.GetWidth(),
                        frozenset((mm(t.GetStart()), mm(t.GetEnd()))))
                       for t in tracks if t.GetClass() == "PCB_TRACK") == expected
        assert Counter((t.GetNetname(), mm(t.GetPosition()), t.GetWidth(), t.GetDrillValue())
                       for t in tracks if t.GetClass() == "PCB_VIA") == vias
        _check_drc(path)
        if stage == "generated":
            board.BuildConnectivity()
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
            path = tmp_path / "refilled.kicad_pcb"
            assert pcbnew.SaveBoard(str(path), board)
