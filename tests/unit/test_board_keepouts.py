"""Mechanical exclusions through placement, copper, persistence and PCB exchange."""

import json
from math import ceil, dist, hypot

import pytest

from circuforge.domain.auto_placement import auto_place
from circuforge.domain.board_placement import (
    BoardLayout, BoardSize, Keepout, Placement, geometry_issues, load_board_document, reference_layout, save_layout,
)
from circuforge.domain.board_routing import DEFAULT_RULES, supports_reference_route
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import PROFILES
from circuforge.evaluation.placement_comparison import compare_geometry
from circuforge.evaluation.placement_report import export_placement_report, load_placement_report
from circuforge.synthesis.kicad_board import export_reference_board
from circuforge.synthesis.kicad_placement import load_kicad_placement


AREA = Keepout(left=12, top=7, right=14, bottom=13)


def _gap(point, area):
    x, y = point
    return hypot(max(area.left - x, x - area.right, 0), max(area.top - y, y - area.bottom, 0))


def _check_copper(layout, rules=DEFAULT_RULES):
    route = route_layout(layout, rules=rules)
    assert route.require_traces()
    for area in layout.keepouts:
        for via in route.vias:
            assert _gap(via.centre, area) >= via.diameter_mm / 2 + rules.clearance_mm - 1e-9
        for t in route.traces:
            steps = ceil(dist(t.start, t.end) / .01)
            for i in range(steps + 1):
                point = tuple(a + (b - a) * i / steps for a, b in zip(t.start, t.end))
                assert _gap(point, area) >= t.width_mm / 2 + rules.clearance_mm - 1e-9
    return route


@pytest.mark.parametrize("rules", PROFILES.values())
def test_reference_detour_and_diagonal_clearance(rules):
    board = reference_layout().with_keepouts((AREA,))
    assert not supports_reference_route(board)
    route = _check_copper(board, rules)
    assert any(t.start[0] != t.end[0] and t.start[1] != t.end[1] for t in route.traces)


@pytest.mark.parametrize("left,top", [(4.75, 1.5), (4.65, 3.5)])
def test_block_via_or_rear_trace(left, top):
    original = BoardLayout(placements=(
        Placement(ref="J1", x_mm=2, y_mm=2), Placement(ref="R1", x_mm=4, y_mm=10),
        Placement(ref="C1", x_mm=7, y_mm=1.5, rotation_deg=180),
    ))
    area = Keepout(left=left, top=top, right=left+.1, bottom=top+.1)
    before = route_layout(original)
    after = _check_copper(original.with_keepouts((area,)))
    assert after.vias and after.traces != before.traces
    assert any(t.layer == "B.Cu" for t in after.traces)
    if top == 1.5:
        assert after.vias != before.vias


def test_barrier_cannot_be_crossed_on_either_face(tmp_path):
    board = reference_layout().with_keepouts((Keepout(left=12.11, right=12.111, top=0, bottom=25),))
    route = route_layout(board)
    assert route.error and not route.traces and not route.vias
    target = tmp_path / "blocked.kicad_pcb"
    with pytest.raises(ValueError, match="No complete route"):
        export_reference_board(board, target, routed=True)
    assert not target.exists()


@pytest.mark.parametrize("ref", ["R1", "J1", "C1"])
def test_repair_free_part_and_respect_locks(ref, tmp_path):
    initial = reference_layout()
    part = next(p for p in initial.placements if p.ref == ref)
    x, y = part.x_mm, part.y_mm
    area = Keepout(left=x-.5, top=y-.5, right=x+.5, bottom=y+.5)
    draft = initial.with_keepouts((area,))
    assert geometry_issues(draft) == (f"{ref} overlaps keep-out 1",)
    with pytest.raises(ValueError, match="keep-out"):
        export_reference_board(draft, tmp_path / "draft.kicad_pcb")
    locked = draft.with_locks((ref,))
    assert auto_place(locked).layout == locked
    result = auto_place(draft)
    assert result.changed and not geometry_issues(result.layout)
    assert result.layout.keepouts == (area,)
    _check_copper(result.layout)


def test_two_overlaps_on_same_part_are_distinct(tmp_path):
    areas = (Keepout(left=18, top=8, right=19, bottom=9), Keepout(left=19, top=9, right=20, bottom=10))
    board = reference_layout().with_keepouts(areas)
    assert len(compare_geometry(reference_layout(), board)) == 2
    report = tmp_path / "report.json"
    export_placement_report(board, report)
    assert load_placement_report(report) == board


@pytest.mark.parametrize("locks", [(), ("J1", "C1")])
def test_v5_size_locks_and_profile_roundtrip(locks, tmp_path):
    board = reference_layout().with_keepouts((AREA,)).with_locks(locks)
    with pytest.raises(ValueError, match="inside"):
        board.resized(BoardSize(width_mm=12, height_mm=25))
    board = board.resized(BoardSize(width_mm=50, height_mm=30), scale_centres=True)
    assert board.keepouts == (AREA,)
    path = tmp_path / "saved.json"
    rules = PROFILES["Wide front only"]
    save_layout(board, path, rules=rules)
    document = load_board_document(path)
    assert document.layout == board and document.rules == rules
    raw = json.loads(path.read_bytes())
    assert raw["schema_version"] == "circuforge-rc-board-v5"
    for invalid in ({"keepouts": []}, {"schema_version": "circuforge-rc-board-v4"},
                    {"size": None}, {"routing": {}}, {"keepouts": [AREA.model_dump()] * 2}):
        path.write_text(json.dumps(raw | invalid), encoding="utf-8")
        with pytest.raises(ValueError):
            load_board_document(path)


@pytest.mark.parametrize("bad", [dict(left=-1), dict(top=True), dict(left=12.0001), dict(right=41),
                                 dict(bottom=7), dict(right=11), dict(left=float("nan")), dict(net="VIN")])
def test_invalid_rectangle(bad):
    with pytest.raises(ValueError):
        reference_layout().with_keepouts((Keepout(**(AREA.model_dump() | bad)),))


def test_limit_and_legacy_restore(tmp_path):
    areas = tuple(Keepout(left=i, top=0, right=i+1, bottom=1) for i in range(9))
    with pytest.raises(ValueError):
        reference_layout().with_keepouts(areas)
    layout = reference_layout().with_keepouts(areas[:8]).with_keepouts(())
    assert layout.model_dump_json() == reference_layout().model_dump_json()
    assert supports_reference_route(layout)


def test_kicad_unrouted_round_trip_and_unsupported_zones(tmp_path):
    layout = reference_layout().with_keepouts((AREA, Keepout(left=0, top=0, right=2, bottom=2)))
    path = tmp_path / "areas.kicad_pcb"
    export_reference_board(layout, path)
    assert load_kicad_placement(path) == layout
    original = path.read_text(encoding="utf-8")
    for old, new in (("tracks not_allowed", "tracks allowed"), ('"F.Cu" "B.Cu"', '"F.Cu"'),
                     ("(xy 12 7)", "(xy 11 7)"), ("(xy 14 7) (xy 14 13)", "(xy 14 13) (xy 14 7)")):
        assert old in original
        path.write_text(original.replace(old, new), encoding="utf-8")
        with pytest.raises(ValueError):
            load_kicad_placement(path)
