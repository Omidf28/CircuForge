from pathlib import Path

import pytest

from circuforge.domain.board_placement import ManualCopper, Track, load_layout, reference_layout
from circuforge.domain.manual_routing import clearance_issue, snapshot
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import DEFAULT_RULES, PROFILES
from circuforge.domain.shove import shove


def test_reference_example_replays_without_mutating_unrelated_tracks():
    board = reference_layout()
    fixed = snapshot(route_layout(board)).without("VIN")
    a, b, c = (7, 9), (12, 11.4), (18.0875, 9)
    first = Track(net="VIN", start=a, end=b)
    assert clearance_issue(board, ManualCopper(tracks=fixed.tracks + (first,)), DEFAULT_RULES)
    draft = shove(board, fixed, (first,), DEFAULT_RULES)
    assert draft == shove(board, fixed, (first,), DEFAULT_RULES)
    assert draft.tracks[-1] == first
    assert all(t in draft.tracks for t in fixed.tracks[1:])
    edited = shove(board, draft, (Track(net="VIN", start=b, end=c),), DEFAULT_RULES)
    assert board.with_copper(edited) == load_layout(Path(__file__).resolve().parents[2] /
                                                  "examples/rc-shove.json")
    assert not route_layout(board.with_copper(edited)).error


@pytest.mark.parametrize("layer", ["F.Cu", "B.Cu"])
@pytest.mark.parametrize("rules", PROFILES.values())
def test_parallel_shove_keeps_anchors_and_layer(layer, rules):
    old = Track(net="GND", layer=layer, start=(4, 5), end=(24, 5))
    new = Track(net="VIN", layer=layer, start=(10, 4.8), end=(16, 4.8))
    board = reference_layout()
    result = shove(board, ManualCopper(tracks=(old,)), (new,), rules)
    assert result and not clearance_issue(board, result, rules)
    chain = result.tracks[:-1]
    assert chain[0].start == old.start and chain[-1].end == old.end
    assert all(t.layer == layer and t.net == old.net for t in chain)
    assert all(a.end == b.start for a, b in zip(chain, chain[1:]))


def test_opposite_layer_and_exact_clearance_do_not_move():
    old = Track(net="GND", start=(4, 5), end=(24, 5))
    fixed = ManualCopper(tracks=(old,))
    for layer, y in [("B.Cu", 5), ("F.Cu", 4.5)]:
        new = Track(net="VIN", layer=layer, start=(10, y), end=(16, y))
        assert shove(reference_layout(), fixed, (new,), DEFAULT_RULES).tracks == (old, new)


@pytest.mark.parametrize("point", [(4, 5), (14, 6), (7, 11.54), (10, .2)])
def test_anchor_via_pad_or_edge_blocks_change(point):
    old = Track(net="GND", start=(4, 5), end=(24, 5))
    fixed = ManualCopper(tracks=(old,), vias=(("GND", (14, 6)),))
    new = Track(net="VIN", start=(10, 4), end=point)
    assert shove(reference_layout(), fixed, (new,), DEFAULT_RULES) is None
    assert fixed.tracks == (old,) and fixed.vias == (("GND", (14, 6)),)


def test_segment_budget_blocks_expansion():
    tracks = tuple(Track(net="GND", start=(i+1, 5), end=(i+1.25, 5))
                   for i in range(32))
    fixed = ManualCopper(tracks=tracks + tuple(t.model_copy(update={"layer": "B.Cu"}) for t in tracks))
    new = Track(net="VIN", start=(10, 2), end=(16, 2))
    assert shove(reference_layout(), fixed, (new,), DEFAULT_RULES) is None
