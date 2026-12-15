"""Exercise the pointer search independently of Tk and KiCad."""

import json
from pathlib import Path

import pytest

from circuforge.domain.board_placement import (
    BoardSize, Keepout, ManualCopper, MountingHole, Track, load_layout, reference_layout, save_layout,
)
from circuforge.domain.manual_routing import clearance_issue, snapshot
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import DEFAULT_RULES, PROFILES
from circuforge.domain.smart_routing import suggest


def draw(board, draft, a, b, layer="F.Cu", net="VIN", rules=DEFAULT_RULES):
    path = suggest(board, draft, rules, net, layer, a, b)
    assert path and path[0] == a and path[-1] == b
    assert path == suggest(board, draft, rules, net, layer, a, b)
    tracks = list(draft.tracks)
    for p, q in zip(path, path[1:]):
        dx, dy = abs(p[0]-q[0]), abs(p[1]-q[1])
        assert dx == 0 or dy == 0 or dx == pytest.approx(dy)
        tracks.append(Track(net=net, layer=layer, start=p, end=q))
    result = ManualCopper(tracks=tuple(tracks), vias=draft.vias)
    assert not clearance_issue(board, result, rules)
    return result


@pytest.mark.parametrize("rules", PROFILES.values())
@pytest.mark.parametrize("kind", ["hole", "slot", "keepout", "via", "track"])
def test_find_detour(kind, rules):
    board = reference_layout()
    draft = ManualCopper()
    if kind == "hole":
        board = board.with_holes((MountingHole(x_mm=13, y_mm=5, diameter_mm=2.2),))
    elif kind == "slot":
        vertices = ((0, 0), (12, 0), (12, 6), (12.1, 6), (12.1, 0), (40, 0), (40, 25), (0, 25))
        board = board.resized(BoardSize(width_mm=40, height_mm=25, vertices=vertices))
    elif kind == "keepout":
        board = board.with_keepouts((Keepout(left=12.111, top=1, right=12.112, bottom=6),))
    elif kind == "via":
        draft = ManualCopper(vias=(("GND", (13, 5)),))
        if not rules.allow_via:
            assert "does not allow" in clearance_issue(board, draft, rules)
            return
    else:
        draft = ManualCopper(tracks=(Track(net="GND", start=(12, 3), end=(12, 6)),))
    result = draw(board, draft, (7, 5), (18.0875, 5), rules=rules)
    assert len(result.tracks) >= len(draft.tracks) + 3


def test_rear_ignores_front_segments_and_smd_but_respects_through_pads():
    board = reference_layout()
    draft = ManualCopper(tracks=(Track(net="GND", start=(12, 3), end=(12, 6)),))
    assert len(draw(board, draft, (7, 5), (18, 5), "B.Cu").tracks) == 2
    assert len(draw(board, draft, (16, 9), (23, 9), "B.Cu").tracks) == 2
    assert not suggest(board, draft, DEFAULT_RULES, "VIN", "B.Cu", (10, 5), (7, 11.54))


@pytest.mark.parametrize("end", [(7, 9), (.62, 4), (41, 10), (7, 11.54), (12, 5), (19, 5)])
def test_blocked_end_or_full_height_barrier(end):
    board = reference_layout().with_keepouts((Keepout(left=12, top=.1, right=14, bottom=24.9),))
    assert not suggest(board, ManualCopper(), DEFAULT_RULES, "VIN", "F.Cu", (7, 9), end)


def test_multiple_vias_round_trip_and_reject_mixed_versions(tmp_path):
    board = reference_layout()
    draft = snapshot(route_layout(board)).without("GND")
    points = [(26, 15.95), (23, 18), (11, 18), (7, 14.08)]
    for i, (a, b) in enumerate(zip(points, points[1:])):
        draft = draw(board, draft, a, b, "B.Cu" if i == 1 else "F.Cu", "GND")
        if i < 2:
            draft = ManualCopper(tracks=draft.tracks, vias=draft.vias + (("GND", b),))
            assert route_layout(board.with_copper(draft)).error
    edited = board.with_copper(draft)
    assert snapshot(route_layout(edited)) == draft
    assert route_layout(edited, allow_via=False).error
    assert draft.without("GND") == snapshot(route_layout(board)).without("GND")
    path = tmp_path / "two.json"
    save_layout(edited, path)
    assert load_layout(path) == edited
    raw = json.loads(path.read_bytes())
    assert raw["schema_version"] == "circuforge-rc-board-v9"
    raw["schema_version"] = "circuforge-rc-board-v8"
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="v9"):
        load_layout(path)
    raw["schema_version"] = "circuforge-rc-board-v9"
    raw["copper"]["via"] = None
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="v9"):
        load_layout(path)


@pytest.mark.parametrize("name,count", [("detour", 0), ("vias", 2)])
def test_editable_samples_are_connected_and_replayable(name, count, tmp_path):
    source = Path(__file__).resolve().parents[2] / "examples" / f"rc-smart-{name}.json"
    board = load_layout(source)
    assert len(board.copper.vias) == count
    route = route_layout(board)
    assert not route.error and snapshot(route) == board.copper
    saved = tmp_path / source.name
    save_layout(board, saved)
    assert saved.read_bytes().strip() == source.read_bytes().strip()


def test_via_limit_and_spacing_even_on_same_net():
    board = reference_layout()
    vias = tuple(("VIN", (4+i*2, 4)) for i in range(8))
    assert not clearance_issue(board, ManualCopper(vias=vias), DEFAULT_RULES)
    with pytest.raises(ValueError):
        ManualCopper(vias=vias + (("VIN", (20, 4)),))
    for x in (4, 5.049):
        draft = ManualCopper(vias=(vias[0], ("VIN", (x, 4))))
        assert "Via to via" in clearance_issue(board, draft, DEFAULT_RULES)
