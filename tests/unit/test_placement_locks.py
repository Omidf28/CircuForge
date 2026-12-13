"""Placement locks are hard constraints, including during edge fitting."""

from itertools import combinations
import json

import pytest

from circuforge.domain.auto_placement import auto_place
from circuforge.domain.board_placement import (
    BoardSize, Placement, geometry_issues, load_board_document, reference_layout, save_layout,
)
from circuforge.domain.routing_rules import PROFILES
from circuforge.evaluation.placement_report import export_placement_report, load_placement_report


@pytest.mark.parametrize("refs", [refs for n in range(4) for refs in combinations(("J1", "R1", "C1"), n)])
def test_every_lock_mask(refs):
    original = reference_layout().with_locks(refs)
    result = auto_place(original)
    assert result.layout.locked == original.locked
    assert not geometry_issues(result.layout) and result.evaluated <= 24
    for part in original.placements:
        assert (part in result.layout.placements) == (part.ref in refs or not refs and part.ref == "J1")
    if len(refs) == 3:
        assert not result.changed and result.evaluated == 0
    else:
        assert result.changed and result.after_mm < result.before_mm


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
@pytest.mark.parametrize("ref", ["J1", "R1", "C1"])
def test_locked_part_never_rounded_or_rotated(ref, angle):
    part = Placement(ref=ref, x_mm=12.123456789, y_mm=12.234567891, rotation_deg=angle)
    layout = reference_layout().place(part).with_locks((ref,))
    result = auto_place(layout)
    assert part in result.layout.placements and result.layout.locked == (ref,)
    assert part in layout.resized(BoardSize(width_mm=50, height_mm=40), scale_centres=True).placements


def test_header_does_not_slide_to_fit():
    header = Placement(ref="J1", x_mm=5, y_mm=2.4)
    layout = reference_layout().resized(BoardSize(width_mm=10, height_mm=10)).place(header).with_locks(("J1",))
    result = auto_place(layout)
    assert result.changed and header in result.layout.placements and not geometry_issues(result.layout)


def test_impossible_locked_pair_keeps_draft_until_unlocked():
    layout = reference_layout().place(Placement(ref="R1", x_mm=26, y_mm=15)).with_locks(("C1", "R1"))
    blocked = auto_place(layout)
    assert not blocked.changed and blocked.layout is layout and blocked.evaluated == 0
    repaired = auto_place(layout.with_locks(("C1",)))
    assert repaired.changed and not geometry_issues(repaired.layout)


def test_v4_round_trip_and_return_to_legacy_format(tmp_path):
    size = BoardSize(width_mm=45.125, height_mm=30)
    layout = reference_layout().resized(size).with_locks(("J1", "C1"))
    rules = PROFILES["Wide front only"]
    path = tmp_path / "locks.json"
    save_layout(layout, path, rules=rules)
    document = load_board_document(path)
    assert document.layout == layout and document.rules == rules
    assert json.loads(path.read_bytes())["schema_version"] == "circuforge-rc-board-v4"
    report = tmp_path / "report.json"
    export_placement_report(layout, report)
    assert load_placement_report(report) == layout
    unlocked = tmp_path / "unlocked.json"
    save_layout(layout.with_locks(()), unlocked, rules=rules)
    assert "locked" not in json.loads(unlocked.read_bytes())
    assert load_board_document(unlocked).layout.locked == ()


@pytest.mark.parametrize("locks", [[], ["J1", "J1"], ["U1"], [True], "R1", None])
def test_invalid_locks_are_rejected(tmp_path, locks):
    path = tmp_path / "invalid.json"
    save_layout(reference_layout().with_locks(("J1",)), path)
    raw = json.loads(path.read_bytes())
    path.write_text(json.dumps(raw | {"locked": locks}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_board_document(path)
