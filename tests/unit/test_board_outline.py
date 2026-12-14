"""Geometry invariants shared by the editor, mesh, router and interchange."""

import json
from math import ceil, dist

import pytest

from circuforge.desktop.board_mesh import drilled_faces
from circuforge.domain.auto_placement import auto_place
from circuforge.domain.board_outline import edges, l_shape, rounded
from circuforge.domain.board_placement import (
    BoardSize, Keepout, MountingHole, Placement, geometry_issues, load_board_document,
    reference_layout, save_layout,
)
from circuforge.domain.board_routing import supports_reference_route
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import PROFILES
from circuforge.evaluation.placement_report import export_placement_report, load_placement_report
from circuforge.synthesis.kicad_board import export_reference_board
from circuforge.synthesis.kicad_placement import load_kicad_placement


NOTCH = ((0, 0), (11, 0), (11, 11), (14, 11), (14, 0), (40, 0), (40, 25), (0, 25))
PROFILES_2D = (rounded(40, 25, 4), l_shape(40, 25, 10, 8), NOTCH)


def board(points):
    return reference_layout().resized(BoardSize(width_mm=40, height_mm=25, vertices=points))


@pytest.mark.parametrize("points", [
    ((0, 0), (40, 25), (40, 0), (0, 25)),
    ((0, 0), (40, 0), (40, 25), (20, 0), (0, 25)),
    ((0, 0), (40, 0), (40, 25), (0, 25), (0, 0)),
    ((0, 0), (1, 0), (40, 0), (40, 25), (0, 25)),
    ((0, 0), (40, 0), (40, 25), (.01, 25), (0, 24.99)),
    ((0, 0), (39, 0), (39, 25), (0, 25)),
    ((0, 0), (40, 0), (40, 25), (0, 12.0001)),
    ((0, 0), (40, 0), (40, 25), (True, 25)),
    ((0, 0), (40, 25)),
    NOTCH * 9,
])
def test_reject_invalid_or_ambiguous_contours(points):
    with pytest.raises(ValueError):
        board(points)


@pytest.mark.parametrize("corner", ["Top left", "Top right", "Bottom left", "Bottom right"])
def test_cut_corner_orientation(corner):
    size = board(l_shape(40, 25, 10, 8, corner)).size
    x, y = (1 if corner.endswith("left") else 38), (1 if corner.startswith("Top") else 23)
    assert not size.contains((x, y, x+1, y+1))
    assert size.contains((15, 10, 16, 11))


def area(points):
    return abs(sum(x*v-y*u for (x, y, *_), (u, v, *_) in edges(points))) / 2


@pytest.mark.parametrize("points", [*PROFILES_2D, ((0, 0), (40, 0), (40, 25), (0, 22))])
def test_mesh_top_and_bottom_match_contour_even_with_drills(points):
    layout = board(points)
    drilled = layout.with_holes((MountingHole(x_mm=32, y_mm=6, diameter_mm=3.2),))
    for z in (0, -1.6):
        def skin(b):
            return sum(area(face) for face, _ in drilled_faces(b, 1.6) if all(p[2] == z for p in face))
        assert skin(layout) == pytest.approx(area(points))
        assert skin(drilled) == pytest.approx(area(points) - (1000 - skin(reference_layout().with_holes(drilled.holes))))


def test_concavity_crossing_box_with_four_inside_corners():
    layout = board(NOTCH)
    assert not layout.size.contains((10, 8, 15, 10))
    with pytest.raises(ValueError):
        layout.with_keepouts((Keepout(left=10, top=8, right=15, bottom=10),))
    with pytest.raises(ValueError):
        layout.with_holes((MountingHole(x_mm=12, y_mm=9, diameter_mm=3.2),))
    draft = layout.place(Placement(ref="R1", x_mm=12, y_mm=9))
    assert geometry_issues(draft) and route_layout(draft).error
    assert not auto_place(draft.with_locks(("R1",))).changed


def test_outline_removing_connector_allows_repair_only_if_unlocked():
    layout = board(l_shape(40, 25, 12, 16, "Top left"))
    assert "J1 extends outside" in geometry_issues(layout)[0]
    assert not auto_place(layout.with_locks(("J1",))).changed
    result = auto_place(layout)
    assert result.changed and result.layout.size == layout.size and not geometry_issues(result.layout)


@pytest.mark.parametrize("rules", PROFILES.values())
@pytest.mark.parametrize("width", [.06, 3])
def test_front_and_shortcuts_cannot_jump_notch(width, rules):
    x = 11.1
    layout = board(((0, 0), (x, 0), (x, 11), (x+width, 11), (x+width, 0), *NOTCH[5:]))
    assert not supports_reference_route(layout)
    for trace in route_layout(layout, rules=rules).require_traces():
        steps = ceil(dist(trace.start, trace.end) / .01)
        for i in range(steps+1):
            u, v = (a+(b-a)*i/steps for a, b in zip(trace.start, trace.end))
            assert max(x-u, u-x-width, v-11) >= .5 + rules.width_mm/2 - 1e-8


@pytest.mark.parametrize("points", PROFILES_2D)
def test_layout_report_and_reordered_kicad_round_trip(points, tmp_path):
    original = board(points)
    assert original == board(points[::-1])
    path = tmp_path / "outline.kicad_pcb"
    export_reference_board(original, path)
    assert load_kicad_placement(path) == original
    text = path.read_text(encoding="utf-8")
    header, *parts = text.rstrip()[:-1].split("  (gr_line")
    path.write_text(header + "".join("  (gr_line"+p for p in reversed(parts)) + ")", encoding="utf-8")
    assert load_kicad_placement(path) == original
    path.write_text(header + "".join("  (gr_line"+p for p in parts[1:]) + ")", encoding="utf-8")
    with pytest.raises(ValueError):
        load_kicad_placement(path)
    draft = original.with_locks(("C1",)).with_holes((MountingHole(x_mm=32, y_mm=6, diameter_mm=3.2),))
    draft = draft.with_keepouts((Keepout(left=18, top=18, right=20, bottom=19),))
    saved = tmp_path / "saved.json"
    rules = PROFILES["Wide front only"]
    save_layout(draft, saved, rules=rules)
    data = json.loads(saved.read_bytes())
    assert data["schema_version"] == "circuforge-rc-board-v7"
    doc = load_board_document(saved)
    assert doc.layout == draft and doc.rules == rules
    report = tmp_path / "report.json"
    export_placement_report(draft, report)
    assert load_placement_report(report) == draft
    for changes in ({"schema_version": "circuforge-rc-board-v6"}, {"size": {"width_mm": 40, "height_mm": 25}}):
        saved.write_text(json.dumps(data | changes), encoding="utf-8")
        with pytest.raises(ValueError):
            load_board_document(saved)
