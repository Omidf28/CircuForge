import re
from math import dist, fsum
from dataclasses import replace
from pathlib import Path

import pytest

from circuforge.domain.schematic import Pose, Schematic, Symbol, two_stage
from circuforge.synthesis.kicad_board import export_schematic_board
from circuforge.domain import schematic_router as router


def test_turns_preserve_simulation_and_placement(tmp_path):
    from circuforge.domain.schematic_edits import transform
    from circuforge.synthesis.schematic_ac import schematic_netlist

    original = two_stage().place("R2", Pose(x_mm=37.125, y_mm=17.25, rotation_deg=90))
    changed = original
    refs = {p.ref for p in original.parts}
    for i in range(1, 5):
        changed = transform(changed, refs, rotate=True)
        assert all((p.turns or 0) == i % 4 for p in changed.parts)
        assert schematic_netlist(changed) == schematic_netlist(original)
        assert [p.pcb for p in changed.parts] == [p.pcb for p in original.parts]
        path = tmp_path / f"turn{i}.json"
        changed.save(path)
        assert Schematic.load(path) == changed
    assert changed == original and '"turns"' not in path.read_text()
    for bad in (True, 0, -1, 4, "1"):
        with pytest.raises(ValueError):
            Symbol(ref="R1", value="1k", row=0, col=0, turns=bad)


def test_atomic_clip_and_selection_edits():
    from circuforge.domain.schematic_edits import delete_parts, fragment, paste, transform

    base = two_stage().place("R2", Pose(x_mm=37.125, y_mm=17.25, rotation_deg=90))
    pair = {"R1", "R2"}
    sheet = transform(base.edit("R2", value="470"), pair, rotate=True)
    clip = fragment(sheet, pair)
    assert clip.wires == (("R1.2", "R2.1"),)
    assert not any(p.pcb for p in clip.parts)
    added = paste(sheet, clip, (0, 3))
    assert added.wires == sheet.wires + (("R3.2", "R4.1"),)
    assert [(p.ref, p.value, p.turns, p.cell) for p in added.parts[-2:]] == [
        ("R3", "1k", 1, (0, 3)), ("R4", "470", 1, (2, 3))]
    assert delete_parts(added, {"R3", "R4"}) == sheet
    shifted = transform(added, {"R3", "R4"}, delta=(2, 0))
    assert [p.cell for p in shifted.parts[-2:]] == [(2, 3), (4, 3)]
    for cell in [(0, 2), (8, 3), (-1, 0)]:
        with pytest.raises(ValueError):
            paste(sheet, clip, cell)
    with pytest.raises(ValueError):
        paste(sheet, fragment(sheet, {"J1"}), (0, 3))
    with pytest.raises(ValueError):
        transform(sheet, pair, delta=(1, 2))
    assert sheet.wires == base.wires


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


def test_extended_sheet_fixed_board_and_roundtrip(tmp_path):
    from circuforge.domain.schematic_edits import transform

    original = two_stage()
    extended = transform(original, {p.ref for p in original.parts}, delta=(5, 4))
    assert [p.position_mm for p in extended.parts] == [p.position_mm for p in original.parts]
    assert extended.nets() == original.nets()
    assert extended.placement_errors() == ()
    saved = tmp_path / "extended.json"
    extended.save(saved)
    assert Schematic.load(saved) == extended
    pcb = tmp_path / "extended.kicad_pcb"
    export_schematic_board(extended, pcb)
    assert pcb.is_file()
    added = extended.add("C", (9, 7))
    assert added.placement_errors() == ()
    with pytest.raises(ValueError):
        added.edit("C3", cell=(9, 8))


def test_live_electrical_conflicts_on_incomplete_sheet():
    partial = Schematic().add("R", (0, 0)).add("C", (1, 0))
    partial = partial.check_connection("R1.1", "C1.1")
    with pytest.raises(ValueError, match="shorted"):
        partial.check_connection("C1.1", "R1.2")
    with pytest.raises(ValueError, match="already"):
        partial.check_connection("C1.1", "R1.1")
    partial = partial.add("J", (0, 1)).add("P", (2, 1)).add("U", (3, 1))
    with pytest.raises(ValueError, match="supply"):
        partial.check_connection("J1.3", "P1.1")
    with pytest.raises(ValueError, match="driver"):
        partial.check_connection("U1.3", "J1.1")
    with pytest.raises(ValueError, match="Short between"):
        partial.check_connection("J1.1", "J1.3")
    follower = partial.check_connection("U1.2", "U1.3")
    with pytest.raises(ValueError, match="Connect"):
        follower.nets()


def test_wire_styles_preserve_netlist_and_clear_deleted_anchors():
    from circuforge.synthesis.schematic_ac import schematic_netlist
    sheet = two_stage()
    wire = sheet.wires[1]
    styled = sheet.layout(wire=wire, label="Stage_1").layout(wire=wire, lane=8)
    assert schematic_netlist(sheet) == schematic_netlist(styled)
    assert styled.edit("R1", value="2k").styles == styled.styles
    assert styled.remove(wire).styles is None
    assert styled.remove("R1").styles is None
    assert styled.layout(tidy=True).styles[0].label == "Stage_1"
    assert styled.layout(wire=sheet.wires[2], label="میانی").styles[-1].label == "میانی"
    with pytest.raises(ValueError):
        styled.layout(wire=sheet.wires[0], label="stage_1")
    with pytest.raises(ValueError):
        styled.layout(wire=wire, lane=9)
    with pytest.raises(ValueError):
        styled.layout(wire=wire, label="bad label!")


def test_reject_invalid_layouts():
    with pytest.raises(ValueError):
        Symbol(ref="R0", value="1k", col=0, row=0)
    with pytest.raises(ValueError):
        two_stage().add("J", (0, 0))
    with pytest.raises(ValueError):
        two_stage().edit("R1", cell=(0, 1))
    with pytest.raises(ValueError):
        two_stage().edit("C2", cell=(10, 0))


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


def test_diagonal_routing_is_repeatable(tmp_path):
    sheet = Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json")
    route = router.route_schematic(sheet)
    assert not route.vias and all(t.layer == "F.Cu" for t in route.traces)
    assert {t.net for t in route.traces} == {"VIN", "VOUT", "N1", "GND"}
    assert len(route.traces) == len({t.key for t in route.traces}) == 14
    shuffled = Schematic(parts=sheet.parts[::-1], wires=sheet.wires[::-1])
    assert router.route_schematic(shuffled) == route
    path = tmp_path / "crossing.kicad_pcb"
    export_schematic_board(sheet, path, routed=True)
    text = path.read_text()
    assert text.count("(segment ") == 14
    assert "(via " not in text
    assert '(layer "F.Cu") (net 2)' in text
    assert text == (Path(__file__).parents[2] / "examples/passive-routed.kicad_pcb").read_text()


def rotated_ladder():
    return two_stage().place("R2", Pose(x_mm=42.125, y_mm=21.25, rotation_deg=90))


@pytest.mark.parametrize("sheet,baseline,expected", [
    (two_stage(), (243.25, 5), (219.617532, 0, 10)),
    (Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json"),
     (86.0, 1), (82.183766, 0, 8)),
    (rotated_ladder(), (211.25, 4), (183.195959, 1, 11)),
])
def test_ladder_shorter_and_fewer_vias(sheet, baseline, expected):
    route = router.route_schematic(sheet)
    assert (route.original_mm, route.original_vias) == baseline
    length = fsum(dist(t.start, t.end) for t in route.traces)
    assert length < baseline[0] and len(route.vias) < baseline[1]
    assert length == pytest.approx(expected[0], abs=1e-6)
    assert (len(route.vias), route.diagonals) == expected[1:]
    for t in route.traces:
        dx, dy = (abs(a-b) for a, b in zip(t.start, t.end))
        assert max(dx, dy) > 0 and (dx == dy or min(dx, dy) == 0)


def test_diagonal_cannot_clip_blocked_corner():
    start, goal = (10, 10, 0), (11, 11, 0)
    path = router._connect({start}, {goal}, [{(11, 10)}, set()], set(), [10], router._FRONT)
    assert path == [start, (10, 11, 0), goal]


def test_optional_search_failure_keeps_checked_route(monkeypatch):
    original = router._route

    def limited(pads, order, budget, search, options):
        if search.diagonal:
            budget[0] = 0
            raise ValueError("Limit")
        return original(pads, order, budget, search, options)

    monkeypatch.setattr(router, "_route", limited)
    sheet = two_stage().edit("R1", value="3k")
    route = router.route_schematic(sheet)
    assert router.length_mm(route) <= route.original_mm
    assert len(route.vias) == route.original_vias == 5


def test_bevel_preserves_junctions_and_clips_free_corner():
    from circuforge.domain.board_routing import Trace
    from circuforge.domain.trace_shortcuts import bevel_corners
    first = Trace("a", "N1", (5, 5), (5, 10))
    second = Trace("b", "N1", (5, 10), (10, 10))
    branch = Trace("c", "N1", (5, 10), (5, 15))
    for arms, fixed in [((first, second, branch), set()), ((first, second), {first.end})]:
        assert bevel_corners(arms, [], (), fixed, .25, step=.25) == arms
    result = bevel_corners((first, second), [], (), set(), .25, step=.25)
    assert [(t.start, t.end) for t in result] == [
        ((5, 5), (5, 9)), ((5, 9), (6, 10)), ((6, 10), (10, 10))]


@pytest.mark.parametrize("damage", ["crossing", "missing via", "via on pad", "bad angle"])
def test_independent_check_blocks_bad_copper(tmp_path, monkeypatch, damage):
    sheet = rotated_ladder()
    route = router.route_schematic(sheet)
    if damage == "crossing":
        t = next(t for t in route.traces if t.net != "VIN"
                 and abs(t.start[0]-t.end[0]) == abs(t.start[1]-t.end[1]) > 4)
        x, y = ((a+b)/2 for a, b in zip(t.start, t.end))
        other = replace(t, net="VIN", start=(x-1, y), end=(x+1, y))
        route = replace(route, traces=route.traces+(other,))
    elif damage == "missing via":
        route = replace(route, vias=route.vias[1:])
    elif damage == "bad angle":
        route = replace(route, traces=(replace(route.traces[0], end=(11, 12.25)),)+route.traces[1:])
    else:
        route = replace(route, vias=(replace(route.vias[0], centre=(7, 18.5)),))
    router.route_schematic.cache_clear()
    monkeypatch.setattr(router, "_route", lambda *args: route)
    path = tmp_path / "invalid.kicad_pcb"
    with pytest.raises(ValueError, match="clearance|loose end|incomplete|45 degrees"):
        export_schematic_board(sheet, path, routed=True)
    assert not path.exists()


def test_route_follows_new_nets_and_rejects_open_pins():
    sheet = two_stage().remove(("R1.2", "C1.1"))
    with pytest.raises(ValueError, match="Connect"):
        router.route_schematic(sheet)
    changed = sheet.connect("J1.1", "C1.1")
    assert router.route_schematic(changed) != router.route_schematic(two_stage())


@pytest.mark.parametrize("ma,width", [
    (0, .25), (1, .30), (250, .30), (251, .40), (500, .40), (501, .50), (1000, .50)])
def test_port_presets(ma, width):
    options = router.RoutingOptions(current_ma=ma)
    assert options.width_for("N1") == .25
    assert all(options.width_for(n) == width for n in ("GND", "VIN", "VOUT"))


@pytest.mark.parametrize("settings", [
    {"current_ma": v} for v in (True, -1, 1001, "500", 250.0)
] + [{"stitch": True}, {"stitch": 1}, {"ground_plane": 1}])
def test_reject_invalid_routing_options(settings):
    with pytest.raises(ValueError):
        router.RoutingOptions(**settings)


def test_mixed_width_clearance_uses_both_radii():
    from circuforge.domain.board_routing import Trace
    a = Trace("a", "VIN", (5, 5), (10, 5), .5)
    b = Trace("b", "N1", (5, 5.6), (10, 5.6), .25)
    for pair in ((a, b), (b, a)):
        assert "clearance" in router.check_spacing(router.BOARD, {}, pair, (), router.RULES)
    b = replace(b, start=(5, 5.625), end=(10, 5.625))
    assert not router.check_spacing(router.BOARD, {}, (a, b), (), router.RULES)


def test_compact_stitched_sample_and_options_isolation(tmp_path):
    examples = Path(__file__).parents[2] / "examples"
    sheet = Schematic.load(examples / "passive-placement.json")
    options = router.RoutingOptions(ground_plane=True, stitch=True, current_ma=500)
    route = router.route_schematic(sheet, options)
    plain = router.route_schematic(sheet, replace(options, stitch=False))
    assert route.stitches == 2 and len(route.vias) == 3
    assert route.plane == plain.plane
    assert len(route.traces) == len(plain.traces)+2
    assert router.length_mm(route) == pytest.approx(router.length_mm(plain))
    assert not router.route_schematic(sheet).plane
    path = tmp_path / "stitched.kicad_pcb"
    export_schematic_board(sheet, path, routed=True, options=options)
    assert path.read_text() == (examples / "passive-stitched.kicad_pcb").read_text()
    assert path.read_text().count("(zone ") == 1
    assert len(set(re.findall(r'\(uuid "([^"]+)"', path.read_text()))) == 54
