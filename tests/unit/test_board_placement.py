import json
from decimal import Decimal

import pytest

from circuforge.domain.board_placement import (
    BoardLayout, Placement, courtyard, geometry_findings, geometry_issues, load_layout, placed_pads, reference_layout,
    save_layout,
)
from circuforge.evaluation.placement_comparison import compare_geometry, compare_placements, export_placement_comparison
from circuforge.evaluation.placement_report import (
    MAX_PLACEMENT_REPORT_BYTES, export_placement_report, load_placement_report,
)


def test_round_trip_preserves_parts_pins_and_rotations(tmp_path):
    layout = reference_layout().place(Placement(ref="J1", x_mm=12.25, y_mm=17.5, rotation_deg=90))
    path = tmp_path / "layout with spaces.json"
    save_layout(layout, path)
    restored = load_layout(path)
    assert restored == layout
    expected_nets = {"J1": ["VIN", "VOUT", "GND"], "R1": ["VIN", "VOUT"], "C1": ["VOUT", "GND"]}
    assert {part.ref: [pad.net for pad in placed_pads(part)] for part in restored.placements} == expected_nets
    header = restored.placements[0]
    assert [(pad.x_mm, pad.y_mm) for pad in placed_pads(header)] == [(12.25, 17.5), (9.71, 17.5), (7.17, 17.5)]
    assert courtyard(header) == pytest.approx((5.4, 15.7, 14.05, 19.3))
    with pytest.raises(FileExistsError):
        save_layout(reference_layout(), path)
    assert load_layout(path) == layout


def test_geometry_reports_rotated_bounds_and_overlap():
    layout = reference_layout()
    assert not geometry_issues(layout)
    assert geometry_issues(layout.place(Placement(ref="J1", x_mm=5, y_mm=10, rotation_deg=90))) == (
        "J1 extends outside the board",
    )
    moved = layout.place(Placement(ref="R1", x_mm=26, y_mm=15))
    assert geometry_issues(moved) == ("R1 overlaps C1",)
    combined = moved.place(Placement(ref="J1", x_mm=5, y_mm=10, rotation_deg=90))
    outside, overlap = geometry_findings(combined)
    assert outside.refs == ("J1",) and outside.overlap is None
    assert overlap.refs == ("R1", "C1") and overlap.overlap == pytest.approx((25.02, 14.05, 26.98, 15.95))
    assert geometry_issues(combined) == (outside.message, overlap.message)
    touching = layout.place(Placement(ref="R1", x_mm=1.68, y_mm=3))
    assert not geometry_issues(touching)


def test_compare_geometry_tracks_issue_identity_when_bounds_and_order_change():
    clean = reference_layout()
    assert compare_geometry(clean, clean) == ()
    overlap = clean.place(Placement(ref="R1", x_mm=26, y_mm=15))
    baseline = overlap.place(Placement(ref="J1", x_mm=0, y_mm=9))
    # Keep the overlap while moving it beyond the boundary in the current snapshot.
    edited = overlap.place(Placement(ref="C1", x_mm=26, y_mm=0))
    edited = edited.place(Placement(ref="R1", x_mm=26.5, y_mm=1))
    current = BoardLayout(placements=tuple(reversed(edited.placements)))
    new, resolved, present = compare_geometry(baseline, current)
    assert new.status == "new" and new.finding.refs == ("C1",)
    assert resolved.status == "resolved" and resolved.finding.refs == ("J1",)
    assert present.status == "still present" and present.finding.refs == ("C1", "R1")
    assert present.finding.overlap != geometry_findings(baseline)[1].overlap


def test_placement_report_reproduces_snapshot_and_warning_bounds(tmp_path):
    layout = reference_layout().place(Placement(ref="R1", x_mm=26, y_mm=15))
    first = tmp_path / "placed board.json"
    second = tmp_path / "repeated report.json"
    export_placement_report(layout, first)
    export_placement_report(layout, second)
    assert first.read_bytes() == second.read_bytes()
    assert load_placement_report(first) == layout
    report = json.loads(first.read_bytes())
    assert report["schema_version"] == "circuforge-placement-report-v1"
    assert BoardLayout.model_validate(report["layout"]) == layout
    assert report["board"] == {"width_mm": 40, "height_mm": 25, "copper_layers": 2}
    assert report["geometry"]["status"] == "issues_found"
    overlap, = report["geometry"]["findings"]
    assert overlap["refs"] == ["R1", "C1"]
    assert overlap["overlap_bounds_mm"] == pytest.approx((25.02, 14.05, 26.98, 15.95))
    assert report["courtyards"]["R1"]["bounds_mm"] == pytest.approx((24.32, 14.05, 27.68, 15.95))
    assert set(report["pads"]) == {"J1.1", "J1.2", "J1.3", "R1.1", "R1.2", "C1.1", "C1.2"}
    pad = report["pads"]["C1.1"]
    assert (pad["net"], pad["x_mm"], pad["y_mm"]) == ("VOUT", 26, 14.05)
    with pytest.raises(FileExistsError):
        export_placement_report(reference_layout(), first)
    assert first.read_bytes() == second.read_bytes()


@pytest.mark.parametrize(("field", "change"), [
    ("pads", lambda data: data["J1.2"].update(net="VIN")),
    ("geometry", lambda data: data.update(status="issues_found")),
    ("board", lambda data: data.update(copper_layers=3)),
    ("courtyards", lambda data: data["J1"].update(bounds_mm=[0, 0, 1, 1])),
])
def test_load_placement_report_rejects_inconsistent_fields(tmp_path, field, change):
    path = tmp_path / "report.json"
    export_placement_report(reference_layout(), path)
    report = json.loads(path.read_bytes())
    change(report[field])
    path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(ValueError, match=rf"report {field} does not match"):
        load_placement_report(path)


def test_load_placement_report_accepts_reformatting_and_rejects_ambiguous_json(tmp_path):
    path = tmp_path / "report.json"
    export_placement_report(reference_layout(), path)
    data = json.loads(path.read_bytes())
    formatted = json.dumps(data, sort_keys=True, separators=(",", ":"))
    path.write_text(formatted, encoding="utf-8")
    assert load_placement_report(path) == reference_layout()
    path.write_text(formatted.replace('"width_mm":40.0', '"width_mm":40.0,"width_mm":40.0', 1), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate field"):
        load_placement_report(path)
    path.write_text("[" * 1100 + "0" + "]" * 1100, encoding="utf-8")
    # The JSON decoder may reject the depth before the report shape check.
    with pytest.raises(ValueError):
        load_placement_report(path)
    path.write_bytes(b" " * (MAX_PLACEMENT_REPORT_BYTES + 1))
    with pytest.raises(ValueError, match="size limit"):
        load_placement_report(path)


def test_compare_placements_matches_reference_ids_and_signed_changes():
    baseline = reference_layout().place(Placement(ref="J1", x_mm=7, y_mm=9, rotation_deg=270))
    current = BoardLayout(placements=tuple(reversed(baseline.placements)))
    current = current.place(Placement(ref="J1", x_mm=12.25, y_mm=8.9, rotation_deg=90))
    current = current.place(Placement(ref="R1", x_mm=19.1234567, y_mm=9, rotation_deg=270))
    changes = {item.current.ref: item for item in compare_placements(baseline, current)}
    header = changes["J1"]
    assert (header.dx_mm, header.dy_mm, header.rotation_deg) == (Decimal("5.25"), Decimal("-.1"), 180)
    resistor = changes["R1"]
    assert (resistor.dx_mm, resistor.dy_mm, resistor.rotation_deg) == (Decimal(".1234567"), 0, -90)
    capacitor = changes["C1"]
    assert capacitor.current == capacitor.baseline and capacitor.rotation_deg == 0


def test_export_comparison_preserves_precision_and_signed_turn(tmp_path):
    baseline = reference_layout()
    current = baseline.place(Placement(ref="R1", x_mm=19.1234567, y_mm=8.9, rotation_deg=270))
    changes = compare_placements(baseline, current)
    with pytest.raises(ValueError, match=r"\.csv extension"):
        export_placement_comparison(changes, tmp_path / "comparison.json")
    path = tmp_path / "placement comparison.CSV"
    export_placement_comparison(changes, path)
    rows = path.read_bytes().splitlines(keepends=True)
    assert len(rows) == 4
    assert b"R1,19.0,9.0,0,19.1234567,8.9,270,0.1234567,-0.1,-90\n" in rows


@pytest.mark.parametrize(("angle", "second_pin"), [(0, (10, 12.54)), (90, (7.46, 10)),
                                                    (180, (10, 7.46)), (270, (12.54, 10))])
def test_header_rotation_uses_pin_one_as_its_anchor(angle, second_pin):
    part = Placement(ref="J1", x_mm=10, y_mm=10, rotation_deg=angle)
    anchor, second, _ = placed_pads(part)
    assert (anchor.x_mm, anchor.y_mm) == (10, 10)
    assert (second.x_mm, second.y_mm) == pytest.approx(second_pin)


@pytest.mark.parametrize("change", [
    {"ref": "C1"}, {"x_mm": "10"}, {"y_mm": float("inf")}, {"rotation_deg": 45},
    {"rotation_deg": True}, {"footprint": "change the design"},
])
def test_layout_rejects_changes_to_schema_and_identity(change):
    data = json.loads(reference_layout().model_dump_json())
    data["placements"][0].update(change)
    with pytest.raises(ValueError):
        BoardLayout.model_validate(data)
