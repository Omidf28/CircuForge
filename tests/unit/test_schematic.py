import re
from dataclasses import replace
from pathlib import Path

import pytest

from circuforge.domain.schematic import Pose, Schematic, Symbol, two_stage
from circuforge.synthesis.kicad_board import export_schematic_board
from circuforge.domain import schematic_router as router


def test_transitive_connections_and_rewiring():
    sheet = two_stage()
    assert sheet.nets() == {
        "J1.1": "VIN", "R1.1": "VIN", "J1.2": "VOUT", "R2.2": "VOUT", "C2.1": "VOUT",
        "J1.3": "GND", "C1.2": "GND", "C2.2": "GND", "R1.2": "N1", "R2.1": "N1", "C1.1": "N1"}
    changed = sheet.remove(("R1.2", "C1.1")).connect("J1.1", "C1.1")
    assert changed.nets()["C1.1"] == "VIN"
    assert sheet.nets()["C1.1"] == "N1"


def test_board_placement_persists_without_rewiring(tmp_path):
    sheet = two_stage()
    changed = sheet.place("R2", Pose(x_mm=37.125, y_mm=17.25, rotation_deg=90))
    changed = changed.edit("R2", cell=(1, 3), value="4.7k")
    path = tmp_path / "custom.json"
    changed.save(path)
    restored = Schematic.load(path)
    assert restored == changed and restored.nets() == sheet.nets()
    assert restored.parts[2].position_mm == (37.125, 17.25)
    assert restored.place("R2", None).parts[2].position_mm == (21, 49)
    pcb = tmp_path / "custom.kicad_pcb"
    export_schematic_board(restored, pcb)
    assert "(at 37.125 17.25 -90)" in pcb.read_text()
    assert '(property "Value" "4.7k"' in pcb.read_text()


@pytest.mark.parametrize("angle", [True, 1, 90.0, 45, 360])
def test_invalid_pose_angles(angle):
    with pytest.raises(ValueError):
        Pose(x_mm=5, y_mm=5, rotation_deg=angle)


def test_overlap_and_edges_rejected(tmp_path):
    sheet = two_stage()
    with pytest.raises(ValueError, match="overlaps"):
        sheet.place("C2", Pose(x_mm=21, y_mm=7))
    with pytest.raises(ValueError, match="outside"):
        sheet.place("J1", Pose(x_mm=5, y_mm=20, rotation_deg=90))
    # A schematic grid move can collide with an independently fixed footprint.
    conflict = sheet.place("R1", Pose(x_mm=21, y_mm=21)).edit("C2", cell=(1, 1))
    assert conflict.placement_errors()
    path = tmp_path / "conflict.kicad_pcb"
    with pytest.raises(ValueError, match="overlaps"):
        export_schematic_board(conflict, path)
    assert not path.exists()


def test_draft_round_trip_and_cleanup(tmp_path):
    path = tmp_path / "draft.json"
    sheet = two_stage().remove("C1")
    assert all("C1." not in pin for wire in sheet.wires for pin in wire)
    sheet.save(path)
    assert Schematic.load(path) == sheet
    with pytest.raises(FileExistsError):
        sheet.save(path)
    with pytest.raises(ValueError, match="Connect"):
        sheet.nets()
    path.write_bytes(b"x" * 65537)
    with pytest.raises(ValueError, match="64 KiB"):
        Schematic.load(path)


@pytest.mark.parametrize("a,b", [("C1.1", "R1.2"), ("R1.1", "R1.1"), ("J1.4", "R2.2")])
def test_invalid_wires(a, b):
    with pytest.raises(ValueError):
        two_stage().connect(a, b)


@pytest.mark.parametrize("value", ["0", "00.00k", "1n", "NaN", '1") (net', "1k\n", "-1", "1e20"])
def test_value_grammar(value):
    with pytest.raises(ValueError):
        two_stage().edit("R1", value=value)


def test_reject_invalid_layouts():
    with pytest.raises(ValueError):
        Symbol(ref="R0", value="1k", col=0, row=0)
    with pytest.raises(ValueError):
        two_stage().add("J", (0, 0))
    with pytest.raises(ValueError):
        two_stage().edit("R1", cell=(0, 1))
    with pytest.raises(ValueError):
        two_stage().edit("C2", cell=(5, 0))


@pytest.mark.parametrize("case,reason", [
    (Schematic(), "J1"), (two_stage().connect("C1.2", "R2.2"), "Short between"),
    (two_stage().connect("R1.1", "R1.2"), "shorted"),
    (two_stage().add("C", (1, 3)), "Connect"),
    (two_stage().add("C", (1, 3)).add("R", (2, 3)).connect("C3.1", "R3.1")
     .connect("R3.2", "C3.2"), "isolated")])
def test_invalid_netlist_never_writes(case, reason, tmp_path):
    dest = tmp_path / "invalid.kicad_pcb"
    with pytest.raises(ValueError, match=reason):
        export_schematic_board(case, dest)
    assert not dest.exists()


def test_board_carries_edits_and_is_deterministic(tmp_path):
    sheet = two_stage().edit("R2", cell=(4, 3), value="2.2k").edit("C1", value="47n")
    path = tmp_path / "filter.kicad_pcb"
    export_schematic_board(sheet, path)
    text = path.read_text()
    assert '(at 63 49 0)' in text
    assert '(property "Value" "2.2k"' in text and '(property "Value" "47n"' in text
    assert text.count("(pad ") == 11 and "(segment " not in text
    assert text.count('(net 2 "N1")') == 4
    ids = re.findall(r'\(uuid "([^"]+)"', text)
    assert len(set(ids)) == len(ids) == 32
    with pytest.raises(FileExistsError):
        export_schematic_board(sheet, path)
    other = tmp_path / "copy.kicad_pcb"
    export_schematic_board(Schematic(parts=sheet.parts[::-1], wires=sheet.wires[::-1]), other)
    assert other.read_bytes() == path.read_bytes()


def test_two_layer_crossing_is_repeatable(tmp_path):
    sheet = Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json")
    route = router.route_schematic(sheet)
    assert len(route.vias) == 1 and route.vias[0].net == "VOUT"
    assert {t.net for t in route.traces} == {"VIN", "VOUT", "N1", "GND"}
    assert len(route.traces) == len({t.key for t in route.traces}) == 15
    shuffled = Schematic(parts=sheet.parts[::-1], wires=sheet.wires[::-1])
    assert router.route_schematic(shuffled) == route
    path = tmp_path / "crossing.kicad_pcb"
    export_schematic_board(sheet, path, routed=True)
    text = path.read_text()
    assert text.count("(segment ") == 15
    assert '(layers "F.Cu" "B.Cu") (net 4)' in text
    assert '(layer "F.Cu") (net 2)' in text


@pytest.mark.parametrize("damage", ["crossing", "missing via", "via on pad"])
def test_independent_check_blocks_bad_copper(tmp_path, monkeypatch, damage):
    sheet = two_stage()
    route = router.route_schematic(sheet)
    if damage == "crossing":
        other = replace(route.traces[0], net="N1")
        route = replace(route, traces=route.traces+(other,))
    elif damage == "missing via":
        route = replace(route, vias=route.vias[1:])
    else:
        route = replace(route, vias=(replace(route.vias[0], centre=(7, 18.5)),))
    router.route_schematic.cache_clear()
    monkeypatch.setattr(router, "_route", lambda *args: route)
    path = tmp_path / "invalid.kicad_pcb"
    with pytest.raises(ValueError, match="clearance|loose end|incomplete"):
        export_schematic_board(sheet, path, routed=True)
    assert not path.exists()


def test_route_follows_new_nets_and_rejects_open_pins():
    sheet = two_stage().remove(("R1.2", "C1.1"))
    with pytest.raises(ValueError, match="Connect"):
        router.route_schematic(sheet)
    changed = sheet.connect("J1.1", "C1.1")
    assert router.route_schematic(changed) != router.route_schematic(two_stage())
