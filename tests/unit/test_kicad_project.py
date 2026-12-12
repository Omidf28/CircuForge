import json
from pathlib import Path
from stat import S_IFLNK
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pytest

from circuforge.domain.board_placement import BoardLayout, Placement, reference_layout
from circuforge.domain.component_registry import read_passive_registry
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


def test_routed_project_is_reproducible_and_requires_default_placement(tmp_path):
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
    edited = layout.place(Placement(ref="J1", x_mm=12.25, y_mm=11.5, rotation_deg=90))
    rejected = tmp_path / "edited routed.zip"
    with pytest.raises(ValueError, match="default reference footprint"):
        export_reference_project(registry, edited, rejected, routed=True)
    assert not rejected.exists()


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
