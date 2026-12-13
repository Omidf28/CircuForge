from collections import defaultdict
import json
from math import dist
from pathlib import Path
import runpy
from stat import S_IFLNK
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pytest

from circuforge.domain.board_placement import (
    BoardLayout, Pad, Placement, load_board_document, load_layout, placed_pads, reference_layout, save_layout,
)
from circuforge.domain.board_routing import CLEARANCES, TRACK_WIDTHS, RoutingRules, Trace, Via
from circuforge.domain.trace_shortcuts import shorten_traces
from circuforge.domain.component_registry import read_passive_registry
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import DEFAULT_RULES, PROFILES
from circuforge.synthesis.kicad_placement import MAX_PCB_BYTES
from circuforge.synthesis.kicad_project import (
    export_reference_project, load_kicad_project_placement, load_reference_rc_passives,
)

_REGISTRY = Path(__file__).resolve().parents[2] / "examples/passive-registry-v1.json"


@pytest.mark.parametrize("rules", [*PROFILES.values(), RoutingRules(.3, .2, 1., False)])
def test_saved_rules_round_trip_and_preserve_default_bytes(tmp_path, rules):
    layout = reference_layout()
    target = tmp_path / "saved board.json"
    save_layout(layout, target, rules=rules)
    raw = target.read_bytes()
    if rules == DEFAULT_RULES:
        assert raw == (layout.model_dump_json(indent=2) + "\n").encode()
    else:
        assert json.loads(raw)["schema_version"] == "circuforge-rc-board-v2"
    assert load_layout(target) == layout
    assert load_board_document(target).rules == rules
    with pytest.raises(FileExistsError):
        save_layout(layout, target)
    assert target.read_bytes() == raw


@pytest.mark.parametrize("bad", ["missing", "unknown", "invalid", "duplicate", "version", "bool"])
def test_bad_saved_rules_do_not_fall_back_to_defaults(tmp_path, bad):
    path = tmp_path / "bad.json"
    save_layout(reference_layout(), path, rules=PROFILES["Wide front only"])
    raw = json.loads(path.read_bytes())
    if bad == "missing":
        del raw["routing"]["clearance_mm"]
    elif bad == "unknown":
        raw["routing"]["extra"] = 1
    elif bad == "invalid":
        raw["routing"]["width_mm"] = .123
    elif bad == "version":
        raw["schema_version"] = "circuforge-rc-board-v1"
    elif bad == "bool":
        raw["routing"]["allow_via"] = 1
    text = json.dumps(raw)
    if bad == "duplicate":
        text = text.replace('"routing":', '"routing": {}, "routing":')
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        load_layout(path)


def test_cli_rules_precedence_and_reference_guard(tmp_path):
    export = runpy.run_path(str(_REGISTRY.parents[1] / "scripts/kicad_reference_project.py"))["main"]
    saved = tmp_path / "saved.json"
    save_layout(reference_layout(), saved, rules=PROFILES["Wide front only"])
    original = saved.read_bytes()
    output = tmp_path / "test.zip"
    common = ["--registry", str(_REGISTRY), "--layout", str(saved), "--output", str(output)]
    assert export([*common, "--routed-reference"]) == 2 and not output.exists()
    assert export([*common, "--profile", "Default"]) == 2 and not output.exists()
    assert export([*common, "--autoroute", "--profile", "Narrow with via", "--width-mm", ".30"]) == 0
    with ZipFile(output) as bundle:
        settings, = json.loads(bundle.read("rc-lowpass.kicad_pro"))["net_settings"]["classes"]
        assert settings["track_width"] == .3 and settings["clearance"] == .25 and settings["via_diameter"] == 1.2
    assert saved.read_bytes() == original


def test_bundled_reference_passives_match_the_verified_registry():
    registry, _ = read_passive_registry(_REGISTRY)
    expected = {part for part in registry.components
                if (part.id, part.revision) in {("ideal-r-05", 1), ("ideal-c-04", 1)}}
    bundled = load_reference_rc_passives()
    assert len(expected) == len(bundled.components) == 2
    assert set(bundled.components) == expected


def test_project_zip_contains_the_editable_pair_and_preserves_existing_output(tmp_path):
    registry, _ = read_passive_registry(_REGISTRY)
    target = tmp_path / "linked project.zip"
    export_reference_project(registry, reference_layout(), target)
    with ZipFile(target) as bundle:
        assert bundle.testzip() is None
        assert set(bundle.namelist()) == {"rc-lowpass.kicad_pro", "rc-lowpass.kicad_sch", "rc-lowpass.kicad_pcb"}
        assert json.loads(bundle.read("rc-lowpass.kicad_pro"))["meta"]["filename"] == "rc-lowpass.kicad_pro"
    original = target.read_bytes()
    with pytest.raises(FileExistsError):
        export_reference_project(registry, reference_layout(), target)
    assert target.read_bytes() == original
    assert load_kicad_project_placement(target) == reference_layout()
    assert target.read_bytes() == original


def test_project_export_with_invalid_geometry_leaves_no_archive(tmp_path):
    registry, _ = read_passive_registry(_REGISTRY)
    bad = reference_layout().place(Placement(ref="R1", x_mm=0, y_mm=9))
    with pytest.raises(ValueError, match="extends outside"):
        export_reference_project(registry, bad, tmp_path / "invalid.zip")
    assert not list(tmp_path.iterdir())


def test_routed_project_is_reproducible_and_rejects_edge_clearance_failure(tmp_path):
    registry = load_reference_rc_passives()
    layout = reference_layout()
    routed = tmp_path / "routed.zip"
    replay = tmp_path / "replay.zip"
    unrouted = tmp_path / "placement.zip"
    export_reference_project(registry, layout, routed, routed=True)
    reordered = BoardLayout(placements=tuple(reversed(layout.placements)))
    export_reference_project(registry, reordered, replay, routed=True)
    export_reference_project(registry, layout, unrouted)
    assert routed.read_bytes() == replay.read_bytes()
    with ZipFile(routed) as closed, ZipFile(unrouted) as open_board:
        assert closed.read("rc-lowpass.kicad_sch") == open_board.read("rc-lowpass.kicad_sch")
        assert closed.read("rc-lowpass.kicad_pcb").count(b"(segment ") == 7
        assert b"(segment " not in open_board.read("rc-lowpass.kicad_pcb")
    edited = layout.place(Placement(ref="R1", x_mm=19, y_mm=1))
    rejected = tmp_path / "edited routed.zip"
    with pytest.raises(ValueError, match="0.5 mm from the board edge"):
        export_reference_project(registry, edited, rejected, routed=True)
    assert not rejected.exists()


def _point_distance(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    fraction = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)
    t = max(0, min(1, fraction))
    return dist(p, (a[0] + t * dx, a[1] + t * dy))


def _segment_distance(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return 0
    return min(_point_distance(a, c, d), _point_distance(b, c, d),
               _point_distance(c, a, b), _point_distance(d, a, b))


@pytest.mark.parametrize("field,value", [
    ("width_mm", 0), ("width_mm", .251), ("clearance_mm", float("nan")),
    ("clearance_mm", -.1), ("via_mm", True), ("via_mm", .4), ("allow_via", 1),
])
def test_invalid_routing_settings(field, value):
    with pytest.raises(ValueError):
        RoutingRules(**{field: value})


@pytest.mark.parametrize("width", TRACK_WIDTHS)
@pytest.mark.parametrize("clearance", CLEARANCES)
def test_custom_rules_respect_copper_gaps(width, clearance):
    layout = reference_layout()
    rules = RoutingRules(width, clearance, allow_via=False)
    route = route_layout(layout, rules=rules)
    assert not route.vias
    for t in route.require_traces():
        assert t.width_mm == width and t.layer == "F.Cu"
        for other in route.traces:
            if t.net != other.net:
                assert _segment_distance(t.start, t.end, other.start, other.end) >= width + clearance - 1e-9
        for part in layout.placements:
            for pad in placed_pads(part):
                if pad.net == t.net:
                    continue
                corners = [(pad.x_mm + i * pad.width_mm / 2, pad.y_mm + j * pad.height_mm / 2)
                           for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
                for a, b in zip(corners, corners[1:] + corners[:1]):
                    assert _segment_distance(t.start, t.end, a, b) >= width / 2 + clearance - 1e-9


def test_routing_settings_never_fall_back_to_default_copper(tmp_path):
    layout = BoardLayout(placements=(
        Placement(ref="J1", x_mm=2, y_mm=2),
        Placement(ref="R1", x_mm=4, y_mm=10),
        Placement(ref="C1", x_mm=7, y_mm=1.5, rotation_deg=180),
    ))
    target = tmp_path / "blocked.zip"
    for rules in (RoutingRules(allow_via=False), RoutingRules(.5, .4, 1.2)):
        blocked = route_layout(layout, rules=rules)
        assert blocked.error and not blocked.traces and not blocked.vias
        with pytest.raises(ValueError, match="No complete route"):
            export_reference_project(load_reference_rc_passives(), layout, target, routed=True, rules=rules)
        assert not target.exists()
    assert route_layout(layout).vias


def test_reroute_is_deterministic_and_avoids_foreign_copper(tmp_path):

    layout = reference_layout().place(Placement(ref="J1", x_mm=12.25, y_mm=11.5, rotation_deg=90))
    reordered = BoardLayout(placements=tuple(reversed(layout.placements)))
    traces = route_layout(layout).require_traces()
    assert traces == route_layout(reordered).require_traces()
    registry = load_reference_rc_passives()
    for name, current in (("edited", layout), ("replay", reordered)):
        export_reference_project(registry, current, tmp_path / f"{name}.zip", routed=True)
    assert (tmp_path / "edited.zip").read_bytes() == (tmp_path / "replay.zip").read_bytes()
    for trace in traces:
        assert trace.width_mm == 0.25
        x1, x2 = sorted((trace.start[0], trace.end[0]))
        y1, y2 = sorted((trace.start[1], trace.end[1]))
        assert trace.start != trace.end and (x1 == x2 or y1 == y2 or x2 - x1 == y2 - y1)
        assert .625 <= x1 <= x2 <= 39.375 and .625 <= y1 <= y2 <= 24.375
        for other in traces:
            if trace.net != other.net:
                assert _segment_distance(trace.start, trace.end, other.start, other.end) >= .5
        for part in layout.placements:
            for pad in placed_pads(part):
                if pad.net != trace.net:
                    corners = [(pad.x_mm + i * pad.width_mm / 2, pad.y_mm + j * pad.height_mm / 2)
                               for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
                    for a, b in zip(corners, corners[1:] + corners[:1]):
                        assert _segment_distance(trace.start, trace.end, a, b) >= .375


def test_via_is_only_used_after_front_search_and_clears_pads_and_tracks():
    layout = BoardLayout(placements=(
        Placement(ref="J1", x_mm=2, y_mm=2),
        Placement(ref="R1", x_mm=4, y_mm=10),
        Placement(ref="C1", x_mm=7, y_mm=1.5, rotation_deg=180),
    ))
    front = route_layout(layout, allow_via=False)
    assert front.error and not front.traces and not front.vias
    result = route_layout(layout)
    assert result == route_layout(BoardLayout(placements=tuple(reversed(layout.placements))))
    via, = result.vias
    assert via.net == "GND" and via.diameter_mm == .8 and via.drill_mm == .4
    x, y = via.centre
    assert .9 <= x <= 39.1 and .9 <= y <= 24.1
    assert {t.layer for t in result.traces if via.centre in (t.start, t.end)
            and t.net == via.net} == {"F.Cu", "B.Cu"}
    for part in layout.placements:
        for pad in placed_pads(part):
            assert max(abs(pad.x_mm-x) - pad.width_mm/2, abs(pad.y_mm-y) - pad.height_mm/2) >= .65
    for track in result.traces:
        if track.net != via.net:
            assert _point_distance(via.centre, track.start, track.end) >= .775
    ordinary = reference_layout().place(Placement(ref="R1", x_mm=18, y_mm=8, rotation_deg=180))
    assert route_layout(ordinary) == route_layout(ordinary, allow_via=False)
    assert not route_layout(ordinary).vias


def test_diagonal_preserves_junctions_and_rejects_midspan_obstacles():
    corner = (Trace("a", "VIN", (2, 2), (10, 2)), Trace("b", "VIN", (10, 2), (10, 10)))
    direct, = shorten_traces(corner, [], (), set(), .25)
    assert (direct.start, direct.end) == ((2, 2), (10, 10))
    assert shorten_traces(corner, [], (), {(10, 2)}, .25) == corner
    assert shorten_traces(corner, [Pad("GND", 6, 6, 1, 1)], (), set(), .25) == corner
    assert shorten_traces(corner, [], (Via("GND", (6, 6)),), set(), .25) == corner
    cross = Trace("c", "GND", (5, 7), (7, 5))
    assert shorten_traces((*corner, cross), [], (), set(), .25) == (*corner, cross)
    branch = Trace("d", "VIN", (10, 2), (12, 2))
    assert shorten_traces((*corner, branch), [], (), set(), .25) == (*corner, branch)


@pytest.mark.parametrize("ref,x,y,angle,previous_length,previous_bends", [
    ("J1", 12.25, 11.5, 90, 57.75, 9), ("J1", 9.125, 11.25, 90, 67.25, 9),
    ("R1", 18, 8, 180, 62.75, 7), ("C1", 4, 19, 270, 47.5, 10),
    ("via", 3, 12, 270, 43, 12), ("via", 4, 10, 0, 36.75, 8),
])
def test_shortcuts_improve_p8_c40_fixtures(ref, x, y, angle, previous_length, previous_bends):
    if ref == "via":
        layout = BoardLayout(placements=(
            Placement(ref="J1", x_mm=2, y_mm=2),
            Placement(ref="R1", x_mm=x, y_mm=y, rotation_deg=angle),
            Placement(ref="C1", x_mm=11-x, y_mm=1.5, rotation_deg=180),
        ))
    else:
        layout = reference_layout().place(Placement(ref=ref, x_mm=x, y_mm=y, rotation_deg=angle))
    traces = route_layout(layout).require_traces()
    directions = defaultdict(list)
    for t in traces:
        for p, q in ((t.start, t.end), (t.end, t.start)):
            directions[t.net, t.layer, p].append((q[0] - p[0], q[1] - p[1]))
    bends = sum(len(d) == 2 and d[0][0] * d[1][1] != d[1][0] * d[0][1] for d in directions.values())
    assert sum(dist(t.start, t.end) for t in traces) < previous_length
    assert bends < previous_bends


def test_project_reexports_identical_bytes_until_the_layout_changes(tmp_path):
    registry = load_reference_rc_passives()
    layout = reference_layout()
    edited = layout.place(Placement(ref="J1", x_mm=12.25, y_mm=11.5, rotation_deg=90))
    before = tmp_path / "default.zip"
    first = tmp_path / "first.zip"
    second = tmp_path / "second with spaces.zip"
    export_reference_project(registry, layout, before)
    export_reference_project(registry, edited, first)
    export_reference_project(registry, edited, second)

    assert first.read_bytes() == second.read_bytes()
    with ZipFile(before) as original, ZipFile(first) as moved:
        assert original.read("rc-lowpass.kicad_sch") == moved.read("rc-lowpass.kicad_sch")
        assert original.read("rc-lowpass.kicad_pro") == moved.read("rc-lowpass.kicad_pro")
        assert original.read("rc-lowpass.kicad_pcb") != moved.read("rc-lowpass.kicad_pcb")
    assert load_kicad_project_placement(first) == edited


@pytest.mark.parametrize("invalid_member", ["missing", "nested", "extra", "symlink", "oversized"])
def test_project_import_rejects_invalid_archive_members(tmp_path, invalid_member):
    source = tmp_path / "invalid.zip"
    with ZipFile(source, "w", compression=ZIP_DEFLATED) as bundle:
        bundle.writestr("rc-lowpass.kicad_pro", b"{}")
        bundle.writestr("rc-lowpass.kicad_sch", b"")
        if invalid_member == "nested":
            bundle.writestr("board/rc-lowpass.kicad_pcb", b"")
        elif invalid_member == "extra":
            bundle.writestr("rc-lowpass.kicad_pcb", b"")
            bundle.writestr("extra.txt", b"")
        elif invalid_member == "symlink":
            entry = ZipInfo("rc-lowpass.kicad_pcb")
            entry.create_system = 3
            entry.external_attr = (S_IFLNK | 0o777) << 16
            bundle.writestr(entry, b"other.kicad_pcb")
        elif invalid_member == "oversized":
            bundle.writestr("rc-lowpass.kicad_pcb", b" " * (MAX_PCB_BYTES + 1))
    with pytest.raises(ValueError, match="KiCad project ZIP|reference KiCad project files"):
        load_kicad_project_placement(source)
    assert list(tmp_path.iterdir()) == [source]


def test_project_import_rejects_crc_error_or_invalid_board_geometry(tmp_path):
    source = tmp_path / "reference.zip"
    export_reference_project(load_reference_rc_passives(), reference_layout(), source)
    valid = source.read_bytes()
    assert b"(kicad_pcb (version" in valid
    source.write_bytes(valid.replace(b"(kicad_pcb (version", b"(bad_board (version", 1))
    with pytest.raises(ValueError, match="Could not read the KiCad project ZIP"):
        load_kicad_project_placement(source)

    invalid = tmp_path / "invalid board.zip"
    with ZipFile(source) as original, ZipFile(invalid, "w", compression=ZIP_DEFLATED) as edited:
        for member in original.namelist():
            content = original.read(member) if not member.endswith(".kicad_pcb") else b"(kicad_pcb (version 20240108))"
            edited.writestr(member, content)
    with pytest.raises(ValueError, match="layers"):
        load_kicad_project_placement(invalid)
