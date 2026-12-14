"""Manual copper must be continuous and clear before reaching a routed PCB."""

import json
from pathlib import Path

import pytest

from circuforge.domain.auto_placement import auto_place
from circuforge.domain.board_placement import (
    MAX_TRACKS, BoardSize, Keepout, ManualCopper, MountingHole, Placement, Track, load_board_document,
    load_layout, reference_layout, save_layout,
)
from circuforge.domain.board_routing import supports_reference_route
from circuforge.domain.manual_routing import clearance_issue, segment_gap, snapshot
from circuforge.domain.rc_router import display_route, route_layout
from circuforge.domain.routing_rules import DEFAULT_RULES, PROFILES, RoutingRules
from circuforge.evaluation.placement_report import export_placement_report, load_placement_report
from circuforge.synthesis.kicad_board import export_reference_board


def line(a, b, net="VIN", layer="F.Cu"):
    return Track(net=net, start=a, end=b, layer=layer)


def issue(*tracks, layout=None, via=None, rules=DEFAULT_RULES):
    return clearance_issue(layout or reference_layout(), ManualCopper(tracks=tracks, via=via), rules)


def manual():
    board = reference_layout()
    return board.with_copper(snapshot(route_layout(board)))


def rear_board():
    board = manual()
    front = line((26, 15.95), (23, 18), "GND")
    rear = line((23, 18), (7, 14.08), "GND", "B.Cu")
    return board.with_copper(ManualCopper(tracks=board.copper.without("GND").tracks + (front, rear),
                                         via=("GND", (23, 18))))


@pytest.mark.parametrize("a,b,c,d,expected", [
    ((0, 0), (5, 5), (2, 4), (5, 1), 0),
    ((0, 0), (5, 0), (2, 0), (8, 0), 0),
    ((0, 0), (5, 0), (5, 0), (5, 1), 0),
    ((0, 0), (5, 0), (3, 1), (3, 4), 1),
    ((1, 1), (1, 1), (4, 5), (4, 5), 5),
])
def test_continuous_distance(a, b, c, d, expected):
    assert segment_gap(a, b, c, d) == pytest.approx(expected)
    assert segment_gap(d, c, b, a) == pytest.approx(expected)


def test_clearance_includes_both_radii_active_rules_and_layers():
    first = line((9, 3), (17, 3))
    second = line((9, 3.5), (17, 3.5), "GND")
    assert not issue(first, second)
    assert "0.250 mm < 0.300 mm" in issue(first, second, rules=RoutingRules(clearance_mm=.30))
    assert "0.249 mm" in issue(first, line((9, 3.499), (17, 3.499), "GND"))
    assert "VIN" in issue(first, line((11, 1), (13, 4), "GND"))
    assert not issue(first, line((11, 1), (13, 4), "GND", "B.Cu"))


def test_pads_on_correct_layers_and_via_diameter():
    assert "R1.1" in issue(line((15, 9), (19, 9), "GND"))
    assert not issue(line((15, 9), (19, 9), "GND", "B.Cu"))
    assert "J1.1" in issue(line((5, 9), (9, 9), "GND", "B.Cu"))
    assert "Via to R1" in issue(via=("VIN", (18, 9)))
    assert "to via" in issue(line((10, 4), (14, 4)), via=("GND", (12, 4.7)))
    assert "to via" in issue(line((10, 4), (14, 4), layer="B.Cu"), via=("GND", (12, 4.7)))
    assert not issue(line((10, 4), (14, 4)), via=("GND", (12, 4.8)))
    assert "to via" in issue(line((10, 4), (14, 4)), via=("GND", (12, 4.8)), rules=RoutingRules(via_mm=1.2))


def test_track_interior_cannot_cross_edge_thin_strip_or_drill_reservation():
    t = line((10, 5), (16, 5))
    board = reference_layout()
    cut = ((0, 0), (12, 0), (12, 6), (12.1, 6), (12.1, 0), (40, 0), (40, 25), (0, 25))
    size = BoardSize(width_mm=40, height_mm=25, vertices=cut)
    assert "Board edge" in issue(t, layout=board.resized(size))
    k = Keepout(left=12.111, top=1, right=12.112, bottom=8)
    assert "Keep-out" in issue(t, layout=board.with_keepouts((k,)))
    h = MountingHole(x_mm=13, y_mm=5, diameter_mm=2.2)
    assert "H1" in issue(t, layout=board.with_holes((h,)))
    assert "H1" in issue(via=("GND", (13, 5)), layout=board.with_holes((h,)))
    assert "Board edge" in issue(line((.624, 1), (.624, 4)))
    assert not issue(line((.625, 1), (.625, 4)))


@pytest.mark.parametrize("draft", [
    ManualCopper(),
    manual().copper.without("VOUT"),
    ManualCopper(tracks=manual().copper.tracks[:-1]),
    ManualCopper(tracks=manual().copper.tracks + (line((1, 1), (2, 2)),)),
    ManualCopper(tracks=manual().copper.tracks + (line((1, 1), (1, 1)),)),
    ManualCopper(tracks=manual().copper.tracks + (manual().copper.tracks[0],)),
    ManualCopper(tracks=manual().copper.tracks + (line((2, 2), (4, 2)), line((4, 2), (3, 3)),
                                                 line((3, 3), (2, 2)))),
    ManualCopper(tracks=rear_board().copper.tracks),
    ManualCopper(tracks=manual().copper.tracks, via=("VIN", (15, 15))),
])
def test_partial_or_invalid_copper_preview_only(draft, tmp_path):
    layout = reference_layout().with_copper(draft)
    preview = display_route(layout, DEFAULT_RULES)
    assert preview.error and len(preview.traces) == len(draft.tracks)
    routed = route_layout(layout)
    assert routed.error and not routed.traces and not routed.vias
    pcb = tmp_path / "invalid.kicad_pcb"
    with pytest.raises(ValueError):
        export_reference_board(layout, pcb, routed=True)
    assert not pcb.exists()
    path = tmp_path / "draft.json"
    save_layout(layout, path)
    assert load_layout(path) == layout


def test_pad_move_cannot_silently_reroute_or_export_old_tracks():
    original = manual()
    moved = original.place(Placement(ref="R1", x_mm=23, y_mm=7))
    assert moved.copper == original.copper
    assert route_layout(moved).error
    assert not auto_place(moved).changed
    assert not supports_reference_route(original)
    assert supports_reference_route(original.with_copper(None))


def test_one_via_can_only_connect_matching_layers_and_nets(tmp_path):
    board = rear_board()
    assert not route_layout(board).error
    assert route_layout(board, allow_via=False).error
    assert route_layout(board, rules=PROFILES["Wide front only"]).error
    assert route_layout(board.with_copper(ManualCopper(tracks=board.copper.tracks, via=("VIN", (23, 18))))).error
    pcb = tmp_path / "rear.kicad_pcb"
    export_reference_board(board, pcb, routed=True)
    assert '(layer "B.Cu")' in pcb.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["rc-lowpass-holes", "rc-lowpass-keepout", "rc-outline-notch", "rc-outline-rounded"])
def test_v8_preserves_shape_locks_rules_and_report(name, tmp_path):
    original = load_layout(Path(__file__).resolve().parents[2] / "examples" / (name+".json"))
    rules = PROFILES["Narrow with via"]
    board = original.with_locks(("J1",)).with_copper(snapshot(route_layout(original, rules=rules)))
    path = tmp_path / "board.json"
    save_layout(board, path, rules=rules)
    doc = load_board_document(path)
    assert doc.layout == board and doc.rules == rules and not route_layout(doc.layout, rules=rules).error
    report = tmp_path / "report.json"
    export_placement_report(board, report)
    assert load_placement_report(report) == board
    raw = json.loads(path.read_bytes())
    assert raw["schema_version"] == "circuforge-rc-board-v8"
    for change in ({"schema_version": "circuforge-rc-board-v7"}, {"copper": None}, {"copper": {}},
                   {"copper": {"tracks": raw["copper"]["tracks"][:1]*(MAX_TRACKS+1)}}):
        path.write_text(json.dumps(raw | change), encoding="utf-8")
        with pytest.raises(ValueError):
            load_layout(path)


@pytest.mark.parametrize("change", [{"layer": "Edge.Cuts"}, {"net": "VCC"}, {"start": [True, 4]},
                                    {"end": [0, float("nan")]}, {"width_mm": .1}, {"start": [1, 101]}])
def test_reject_untrusted_copper_fields(change):
    with pytest.raises(ValueError):
        Track.model_validate(line((10, 3), (15, 4)).model_dump() | change)
