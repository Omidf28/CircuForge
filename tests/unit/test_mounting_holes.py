"""RC drill geometry, protected routing, persistence and mechanical exchange."""

import json
from math import dist, hypot, pi, sin

import pytest

from circuforge.desktop.board_mesh import drilled_faces
from circuforge.domain.auto_placement import auto_place
from circuforge.domain.board_placement import (
    BoardSize, Keepout, MountingHole, Placement, geometry_issues, load_board_document, reference_layout, save_layout,
)
from circuforge.domain.board_routing import supports_reference_route
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import PROFILES
from circuforge.evaluation.placement_report import export_placement_report, load_placement_report
from circuforge.synthesis.kicad_board import export_reference_board
from circuforge.synthesis.kicad_placement import load_kicad_placement


def hole(x=13, y=10, diameter=3.2):
    return MountingHole(x_mm=x, y_mm=y, diameter_mm=diameter)


PAIR = hole(), hole(36, 21, 2.2)


@pytest.mark.parametrize("args", [(True, 10), (1, 1), (39, 22), (13, 24), (10.0001, 10),
                                  (10, 10, .99), (10, 10, 8.01), (10, 10, 2.221), (10, 10, float("inf"))])
def test_invalid_drill_or_margin(args):
    with pytest.raises(ValueError):
        reference_layout().with_holes((hole(*args),))


def test_reservations_can_touch_but_not_overlap_or_leave_board():
    board = reference_layout().with_holes((hole(), hole(17.7)))
    assert board.holes[0].reservation.right == board.holes[1].reservation.left
    with pytest.raises(ValueError, match="overlap"):
        board.with_holes((hole(), hole(17.699)))
    with pytest.raises(ValueError):
        board.with_holes(tuple(hole(2+i*3, 2, 1) for i in range(9)))
    with pytest.raises(ValueError):
        board.resized(BoardSize(width_mm=20, height_mm=22))


@pytest.mark.parametrize("locks", [(), ("R1",)])
@pytest.mark.parametrize("areas", [(), (Keepout(left=0, top=0, right=2, bottom=2),)])
def test_version_six_round_trip_and_restore_older_format(tmp_path, locks, areas):
    original = reference_layout().with_keepouts(areas).with_locks(locks)
    layout = original.with_holes(PAIR)
    assert not supports_reference_route(layout)
    assert layout.resized(BoardSize(width_mm=50, height_mm=30), scale_centres=True).holes == PAIR
    assert layout.place(Placement(ref="R1", x_mm=17, y_mm=6)).holes == PAIR
    path = tmp_path / "board.json"
    rules = PROFILES["Narrow with via"]
    save_layout(layout, path, rules=rules)
    doc = load_board_document(path)
    assert doc.layout == layout and doc.rules == rules
    data = json.loads(path.read_bytes())
    assert data["schema_version"] == "circuforge-rc-board-v6"
    for update in ({"holes": []}, {"schema_version": "circuforge-rc-board-v5"}, {"size": None}):
        path.write_text(json.dumps(data | update), encoding="utf-8")
        with pytest.raises(ValueError):
            load_board_document(path)
    report = tmp_path / "report.json"
    export_placement_report(layout, report)
    assert load_placement_report(report) == layout
    assert layout.with_holes(()) == original


@pytest.mark.parametrize("rules", PROFILES.values())
def test_routes_take_detour_outside_hole_margin(rules):
    board = reference_layout().with_holes(PAIR)
    route = route_layout(board, rules=rules)
    for trace in route.require_traces():
        for h in PAIR:
            area = h.reservation
            for i in range(1001):
                x, y = (a + (b-a)*i/1000 for a, b in zip(trace.start, trace.end))
                gap = hypot(max(0, area.left-x, x-area.right), max(0, area.top-y, y-area.bottom))
                assert gap >= rules.clearance_mm + trace.width_mm/2 - 1e-9


def test_locked_conflict_blocks_routing_and_export_until_repaired(tmp_path):
    board = reference_layout().with_holes((hole(19, 9),)).with_locks(("R1",))
    assert geometry_issues(board) == ("R1 overlaps mounting hole H1 margin",)
    assert not auto_place(board).changed
    assert route_layout(board).error and not route_layout(board).traces
    with pytest.raises(ValueError, match="mounting hole"):
        export_reference_board(board, tmp_path / "invalid.kicad_pcb")
    repaired = auto_place(board.with_locks(("J1",)))
    assert repaired.changed and repaired.layout.holes == board.holes
    assert repaired.layout.placements[0] == board.placements[0]
    assert not geometry_issues(repaired.layout)


@pytest.mark.parametrize("holes", [PAIR, (hole(4.75, 4.75, 8),),
                                  tuple(hole(2 + i*3, 2, 1) for i in range(8))])
def test_mesh_open_skins_and_continuous_bores(holes):
    layout = reference_layout().with_holes(holes)
    surfaces = [face for face, _ in drilled_faces(layout, 1.6)]
    removed = sum(24 * (h.diameter_mm/2)**2 * sin(pi/24) for h in holes)
    for z in (0, -1.6):
        faces = [face for face in surfaces if all(p[2] == z for p in face)]
        area = sum(abs(sum(a[0]*b[1] - a[1]*b[0] for a, b in zip(f, f[1:] + f[:1]))) / 2 for f in faces)
        assert area == pytest.approx(40*25 - removed)
    for h in holes:
        walls = [face for face in surfaces if {p[2] for p in face} == {0, -1.6}
                 and all(dist(p[:2], (h.x_mm, h.y_mm)) == pytest.approx(h.diameter_mm/2) for p in face)]
        assert len(walls) == 48
        assert all(walls[i-1][1] == wall[0] and walls[i-1][2] == wall[3] for i, wall in enumerate(walls))


def test_kicad_npth_roundtrip_and_tampering(tmp_path):
    layout = reference_layout().with_holes(PAIR)
    path = tmp_path / "board.kicad_pcb"
    export_reference_board(layout, path)
    assert load_kicad_placement(path) == layout
    text = path.read_text(encoding="utf-8")
    for old, new in (("np_thru_hole", "thru_hole"), ("(drill 3.2)", "(drill 2)"),
                     ('"H2"', '"H1"'), ('"H1"', '"H7"'), ("(drill 2.2)", '(drill 2.2) (net 1 "VIN")')):
        assert old in text
        path.write_text(text.replace(old, new), encoding="utf-8")
        with pytest.raises(ValueError):
            load_kicad_placement(path)
