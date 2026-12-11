import json

import pytest

from circuforge.domain.board_placement import (
    BoardLayout, Placement, courtyard, geometry_findings, geometry_issues, load_layout, placed_pads, reference_layout,
    save_layout,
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
