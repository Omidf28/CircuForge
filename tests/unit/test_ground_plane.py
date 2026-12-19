"""Check the stored plane independently from KiCad's own zone refill."""

import json
from pathlib import Path

import pytest

from circuforge.domain.board_outline import l_shape, rounded
from circuforge.domain.board_placement import (
    BoardSize, Keepout, MountingHole, load_layout, reference_layout, save_layout,
)
from circuforge.domain.board_routing import Trace, Via
from circuforge.domain.ground_plane import contour, fill
from circuforge.domain.manual_routing import _box_gap
from circuforge.domain.rc_router import Route, route_layout
from circuforge.domain.routing_rules import DEFAULT_RULES, PROFILES
from circuforge.synthesis.kicad_board import export_reference_board


def plane():
    return reference_layout().with_ground_plane(True)


def test_plane_is_optional_and_never_replaces_incomplete_copper(tmp_path):
    board = plane()
    route = route_layout(board)
    assert not fill(reference_layout(), route, DEFAULT_RULES)
    assert not fill(board, Route(error="unfinished"), DEFAULT_RULES)
    rectangles = fill(board, route, DEFAULT_RULES)
    assert sum((u-x)*(v-y) for x, y, u, v in rectangles) == 923.5
    for routed in (False, True):
        path = tmp_path / f"{routed}.kicad_pcb"
        export_reference_board(board, path, routed=routed)
        text = path.read_text()
        assert text.count("(filled_polygon") == int(routed)
        assert ("(filled_areas_thickness no)" in text) == routed
        assert ('(zone (net 3) (net_name "GND") (layer "B.Cu")' in text) == routed


@pytest.mark.parametrize("profile", PROFILES.values())
@pytest.mark.parametrize("ends", [((28, 7), (12, 16)), ((12, 16), (28, 7)),
                                  ((13, 5), (13, 21)), ((13, 5), (23, 5))])
def test_rear_tracks_and_vias_clear_entire_rectangles(profile, ends):
    trace = Trace("test", "VIN", *ends, profile.width_mm, "B.Cu")
    via = Via("VOUT", (31, 5), profile.via_mm)
    rectangles = fill(plane(), Route((trace,), vias=(via,)), profile)
    assert rectangles
    polygon = contour(rectangles)
    area = sum(x*v-u*y for (x, y), (u, v) in zip(polygon, polygon[1:] + polygon[:1]))/2
    assert area == sum((u-x)*(v-y) for x, y, u, v in rectangles)
    for x, y, u, v in rectangles:
        box = ((x, y), (u, y), (u, v), (x, v))
        assert _box_gap(*ends, box) >= profile.clearance_mm + trace.width_mm/2 - 1e-9
        assert _box_gap(via.centre, via.centre, box) >= profile.clearance_mm + via.diameter_mm/2 - 1e-9


def test_keepout_disconnects_island_and_hole_margin_stays_empty():
    barrier = Keepout(left=20, top=0, right=21, bottom=25)
    hole = MountingHole(x_mm=12, y_mm=6, diameter_mm=3)
    board = plane().with_keepouts((barrier,)).with_holes((hole,))
    rectangles = fill(board, Route(), DEFAULT_RULES)
    assert rectangles
    for x, y, u, v in rectangles:
        assert u <= 19.75
        assert u <= hole.reservation.left-.25 or x >= hole.reservation.right+.25 or (
            v <= hole.reservation.top-.25 or y >= hole.reservation.bottom+.25)


@pytest.mark.parametrize("vertices", [l_shape(40, 25, 6, 6), rounded(40, 25, 4)])
def test_plane_follows_contour(vertices):
    board = plane().resized(BoardSize(width_mm=40, height_mm=25, vertices=vertices))
    rectangles = fill(board, Route(), DEFAULT_RULES)
    assert rectangles and all(board.size.contains(bounds, .5) for bounds in rectangles)


@pytest.mark.parametrize("name", [None, "rc-chain", "rc-smart-vias", "rc-shove"])
def test_plane_version_preserves_legacy_data(name, tmp_path):
    board = (load_layout(Path(__file__).resolve().parents[2] / "examples" / f"{name}.json")
             if name else reference_layout())
    path = tmp_path / "plane.json"
    save_layout(board.with_ground_plane(True), path)
    assert load_layout(path).with_ground_plane(False) == board
    raw = json.loads(path.read_bytes())
    assert raw["schema_version"].endswith("-v11")
    raw["schema_version"] = raw.pop("base_version")
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="v11"):
        load_layout(path)
