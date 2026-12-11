import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from circuforge.domain.board_placement import Placement, reference_layout
from circuforge.domain.component_registry import read_passive_registry
from circuforge.synthesis.kicad_project import export_reference_project, load_reference_rc_passives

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


def test_project_export_with_invalid_geometry_leaves_no_archive(tmp_path):
    registry, _ = read_passive_registry(_REGISTRY)
    bad = reference_layout().place(Placement(ref="R1", x_mm=0, y_mm=9))
    with pytest.raises(ValueError, match="extends outside"):
        export_reference_project(registry, bad, tmp_path / "invalid.zip")
    assert not list(tmp_path.iterdir())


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
