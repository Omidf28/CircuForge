"""Check auto placement against physical geometry and the exported route model."""

from math import dist

import pytest

from circuforge.desktop.package_measure import measurements
from circuforge.domain import auto_placement
from circuforge.domain.auto_placement import auto_place
from circuforge.domain.board_placement import BoardSize, Placement, geometry_issues, reference_layout
from circuforge.domain.rc_router import Route, route_layout
from circuforge.domain.routing_rules import PROFILES


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
@pytest.mark.parametrize("rules", PROFILES.values(), ids=PROFILES.keys())
def test_shorter_complete_route_with_fixed_header(angle, rules):
    header = Placement(ref="J1", x_mm=10, y_mm=10, rotation_deg=angle)
    layout = reference_layout().place(header)
    result = auto_place(layout, rules)
    assert result.changed and result.after_mm < result.before_mm
    assert 0 < result.evaluated <= 24 and header in result.layout.placements
    assert result.layout.size == layout.size and not geometry_issues(result.layout)
    assert all(m.gap_mm > 0 and not m.collision for m in measurements(result.layout))
    for candidate, length in ((layout, result.before_mm), (result.layout, result.after_mm)):
        route = route_layout(candidate, rules=rules)
        assert not route.error and {t.net for t in route.traces} == {"VIN", "VOUT", "GND"}
        assert all(t.width_mm == rules.width_mm for t in route.traces)
        assert rules.allow_via or not route.vias
        assert length == pytest.approx(sum(dist(t.start, t.end) for t in route.traces))


def test_auto_place_reference_and_tie_retention():
    layout = reference_layout()
    result = auto_place(layout)
    assert result == auto_place(layout)
    assert result.before_mm == pytest.approx(53.00596030004948)
    assert result.after_mm == pytest.approx(11.267766952966369)
    again = auto_place(result.layout)
    assert not again.changed and again.layout is result.layout
    assert again.before_mm == again.after_mm


@pytest.mark.parametrize("x,y", [(7, 9), (5, 5), (-1000, 1000)])
def test_repair_invalid_draft_without_changing_outline(x, y):
    layout = reference_layout().resized(BoardSize(width_mm=10, height_mm=10))
    for p in layout.placements:
        layout = layout.place(Placement(ref=p.ref, x_mm=x, y_mm=y))
    assert geometry_issues(layout)
    result = auto_place(layout)
    assert result.changed and result.before_mm is None and result.after_mm > 0
    assert result.layout.size == layout.size and not geometry_issues(result.layout)
    assert not route_layout(result.layout).error


def test_failed_search_never_supplies_a_partial_or_worse_layout(monkeypatch):
    layout = reference_layout()
    failed = Route(error="No complete route")
    monkeypatch.setattr(auto_placement, "route_layout", lambda *args, **kwargs: failed)
    result = auto_place(layout)
    assert result.evaluated == 24 and result.layout is layout
    assert result.after_mm is None and not result.changed
