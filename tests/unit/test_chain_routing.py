"""Check bounded propagation and exact protection of the selected copper."""

import json
from itertools import product
from pathlib import Path

import pytest

from circuforge.domain.board_placement import ManualCopper, Track, load_layout, reference_layout, save_layout
from circuforge.domain.manual_routing import snapshot
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import CLEARANCES, DEFAULT_RULES, TRACK_WIDTHS, VIA_DIAMETERS, RoutingRules
from circuforge.domain.shove import length, optimize, shove


EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def by_net(copper, net):
    return tuple(t for t in copper.tracks if t.net == net)


def test_second_row_moves_only_when_free():
    board = reference_layout()
    fixed = snapshot(route_layout(board)).without("VIN")
    added = (Track(net="VIN", start=(7, 9), end=(12, 15.1)),)
    chain = shove(board, fixed, added, DEFAULT_RULES)
    locked = ManualCopper(tracks=fixed.tracks, locked_nets=("GND",))
    local = shove(board, locked, added, DEFAULT_RULES)
    assert length(chain) < length(local)
    assert by_net(chain, "GND") != by_net(fixed, "GND") == by_net(local, "GND")
    assert local.locked_nets == ("GND",)
    assert shove(board, ManualCopper(tracks=fixed.tracks, locked_nets=("VOUT",)),
                 added, DEFAULT_RULES) is None
    assert fixed == snapshot(route_layout(board)).without("VIN")


@pytest.mark.parametrize("locks", [("VIN",), ("GND",), ("VOUT",), ("VIN", "GND", "VOUT")])
def test_optimization_preserves_locked_geometry(locks):
    board = load_layout(EXAMPLES / "rc-chain.json")
    original = ManualCopper(tracks=board.copper.tracks, locked_nets=locks)
    result = optimize(board, original, DEFAULT_RULES)
    assert result.locked_nets == locks and result.vias == original.vias
    for net in locks:
        assert by_net(result, net) == by_net(original, net)
        with pytest.raises(ValueError, match="Unlock"):
            result.without(net)
    assert not route_layout(board.with_copper(result)).error
    if "VIN" in locks:
        assert result == original
    else:
        assert length(original) - length(result) > 5


@pytest.mark.parametrize("file,net", [("rc-shove.json", "VIN"), ("rc-manual-via.json", "GND"),
                                      ("rc-smart-vias.json", "GND")])
def test_locked_legacy_routes_round_trip(file, net, tmp_path):
    board = load_layout(EXAMPLES / file)
    copper = board.copper
    locked = board.with_copper(ManualCopper(tracks=copper.tracks, vias=copper.vias, locked_nets=(net,)))
    path = tmp_path / "locked.json"
    save_layout(locked, path)
    assert load_layout(path) == locked
    raw = json.loads(path.read_bytes())
    assert raw["schema_version"].endswith("-v10")
    assert optimize(locked, locked.copper, DEFAULT_RULES).vias == copper.vias
    raw["schema_version"] = "circuforge-rc-board-v9"
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="v10"):
        load_layout(path)


@pytest.mark.parametrize("locks", [[], ["VIN", "VIN"], ["other"], "VIN"])
def test_invalid_route_locks_are_rejected(locks, tmp_path):
    raw = json.loads((EXAMPLES / "rc-chain.json").read_bytes())
    raw["copper"]["locked_nets"] = locks
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError):
        load_layout(path)


def test_propagation_limit_and_unfinished_route():
    fixed = ManualCopper(tracks=tuple(Track(net="GND", start=(3, y), end=(15, y)) for y in range(2, 9)))
    added = (Track(net="VIN", start=(10, 1), end=(10, 9)),)
    board = reference_layout()
    assert shove(board, fixed, added, DEFAULT_RULES) is None
    assert optimize(board, fixed, DEFAULT_RULES) == fixed


@pytest.mark.parametrize("name", ["chain", "smart-vias", "shove", "smart-detour", "manual-via", "manual"])
def test_all_rule_combinations_preserve_constraints(name):
    board = load_layout(EXAMPLES / f"rc-{name}.json")
    original = board.copper
    for values in product(TRACK_WIDTHS, CLEARANCES, VIA_DIAMETERS, (True, False)):
        rules = RoutingRules(*values)
        result = optimize(board, original, rules)
        if route_layout(board, rules=rules).error:
            assert result == original
            continue
        assert not route_layout(board.with_copper(result), rules=rules).error
        assert result.vias == original.vias and result.locked_nets == original.locked_nets
        assert result == original or length(result) < length(original)
        for net in original.locked_nets:
            assert by_net(result, net) == by_net(original, net)
