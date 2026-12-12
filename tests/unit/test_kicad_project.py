import json
from pathlib import Path
from stat import S_IFLNK
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pytest

from circuforge.domain.board_placement import BoardLayout, Placement, reference_layout
from circuforge.domain.component_registry import read_passive_registry
from circuforge.domain.rc_router import route_layout
from circuforge.synthesis.kicad_placement import MAX_PCB_BYTES
from circuforge.synthesis.kicad_project import (
    export_reference_project, load_kicad_project_placement, load_reference_rc_passives,
)

_REGISTRY = Path(__file__).resolve().parents[2] / "examples/passive-registry-v1.json"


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


def test_reroute_is_deterministic_and_avoids_foreign_copper(tmp_path):
    from circuforge.domain.board_placement import placed_pads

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
        assert (x1 == x2) != (y1 == y2)
        assert .625 <= x1 <= x2 <= 39.375 and .625 <= y1 <= y2 <= 24.375
        for other in traces:
            if trace.net != other.net:
                a, b = sorted((other.start[0], other.end[0]))
                c, d = sorted((other.start[1], other.end[1]))
                assert max(a - x2, x1 - b, c - y2, y1 - d) >= .5
        for part in layout.placements:
            for pad in placed_pads(part):
                if pad.net != trace.net:
                    dx = max(pad.x_mm - x2, x1 - pad.x_mm) - pad.width_mm / 2
                    dy = max(pad.y_mm - y2, y1 - pad.y_mm) - pad.height_mm / 2
                    assert max(dx, dy) >= .375


def test_via_is_only_used_after_front_search_and_clears_pads_and_tracks():
    from circuforge.domain.board_placement import placed_pads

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
            x1, x2 = sorted((track.start[0], track.end[0]))
            y1, y2 = sorted((track.start[1], track.end[1]))
            assert max(x1-x, x-x2, y1-y, y-y2) >= .775
    ordinary = reference_layout().place(Placement(ref="R1", x_mm=18, y_mm=8, rotation_deg=180))
    assert route_layout(ordinary) == route_layout(ordinary, allow_via=False)
    assert not route_layout(ordinary).vias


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
