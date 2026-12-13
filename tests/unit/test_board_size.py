"""Resizing must preserve physical packages and update every board boundary."""

import json

import pytest

from circuforge.domain.board_placement import (
    BoardSize, Placement, geometry_issues, load_board_document, placed_pads, reference_layout, save_layout,
)
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import PROFILES
from circuforge.evaluation.placement_report import export_placement_report, load_placement_report
from circuforge.synthesis.kicad_board import export_reference_board
from circuforge.synthesis.kicad_placement import load_kicad_placement


@pytest.mark.parametrize("value", [True, "40", 9.999, 100.001, 12.3456, float("inf"), float("nan")])
def test_bad_dimensions(value):
    with pytest.raises(ValueError):
        BoardSize(width_mm=value, height_mm=25)


def test_reference_route_cannot_bypass_resized_edges(tmp_path):
    layout = reference_layout().resized(BoardSize(width_mm=20, height_mm=15))
    assert layout.placements == reference_layout().placements
    assert geometry_issues(layout) and not route_layout(layout).traces
    with pytest.raises(ValueError):
        export_reference_board(layout, tmp_path / "invalid.kicad_pcb", routed=True)
    assert not (tmp_path / "invalid.kicad_pcb").exists()


@pytest.mark.parametrize("width,height", [(32, 20), (50, 32.5), (70, 45), (100, 100)])
def test_scaled_centres_route_and_round_trip(tmp_path, width, height):
    size = BoardSize(width_mm=width, height_mm=height)
    layout = reference_layout().resized(size, scale_centres=True)
    header, _, cap = layout.placements
    assert placed_pads(header)[1].y_mm == pytest.approx(11.54 * height / 25)
    assert placed_pads(header)[2].y_mm - header.y_mm == pytest.approx(5.08)
    assert cap.rotation_deg == 90 and cap.x_mm == pytest.approx(26 * width / 40)
    for trace in route_layout(layout).require_traces():
        for x, y in (trace.start, trace.end):
            assert .625 <= x <= width - .625 and .625 <= y <= height - .625
    pcb = tmp_path / "resized.kicad_pcb"
    export_reference_board(layout, pcb)
    assert load_kicad_placement(pcb) == layout
    report = tmp_path / "report.json"
    export_placement_report(layout, report)
    assert load_placement_report(report) == layout
    assert json.loads(report.read_bytes())["board"]["width_mm"] == width


def test_v3_keeps_rules_and_size_after_move(tmp_path):
    layout = reference_layout().resized(BoardSize(width_mm=45.125, height_mm=28))
    moved = layout.place(Placement(ref="R1", x_mm=18, y_mm=10))
    path = tmp_path / "document.json"
    rules = PROFILES["Wide front only"]
    save_layout(moved, path, rules=rules)
    result = load_board_document(path)
    assert result.layout == moved and moved.size == layout.size and result.rules == rules
    raw = json.loads(path.read_bytes())
    assert raw["schema_version"] == "circuforge-rc-board-v3"
    for change in ({"size": None}, {"routing": None}, {"schema_version": "circuforge-rc-board-v2"}):
        path.write_text(json.dumps(raw | change), encoding="utf-8")
        with pytest.raises(ValueError):
            load_board_document(path)
