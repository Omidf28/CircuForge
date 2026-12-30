import csv
from pathlib import Path
from zipfile import ZipFile

import pytest

from circuforge.domain.board_placement import ManualCopper, MountingHole, load_layout, reference_layout, save_layout
from circuforge.domain.routing_rules import PROFILES
from circuforge.fabrication import main
from circuforge.synthesis.fabrication import export_fabrication
from circuforge.domain.schematic import Schematic
from circuforge.domain.schematic_router import RoutingOptions, route_schematic
from circuforge.domain.gerber import open_artwork
from circuforge.synthesis.fabrication import export_schematic_fabrication, schematic_files


EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def test_flasher_manufacturing_layers_and_bom():
    from circuforge.domain.schematic_examples import led_flasher

    files = schematic_files(led_flasher())
    assert b"37 pads on 15 parts" in files["DFM.csv"]
    assert b"FAIL" not in files["DFM.csv"]
    assert files["rc-F.SilkS.gbr"].count(b"D01*") > 50
    for table in ("BOM.csv", "PickPlace.csv"):
        rows = {r["Reference"]: r for r in csv.DictReader(files[table].decode().splitlines())}
        for ref, name in (("T1", "NE555"), ("W1", "Trimmer"), ("S1", "Slide"), ("B1", "Push")):
            assert name in rows[ref]["Footprint"]
            assert rows[ref]["Mount"] == "THT"


LAYERS = ("F.Cu", "B.Cu", "F.Mask", "B.Mask", "F.Paste", "Edge.Cuts", "F.SilkS")


def test_complete_default_export(tmp_path):
    path = tmp_path / "board files.zip"
    main(["--output", str(path)])
    with ZipFile(path) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {f"rc-{name}.gbr" for name in LAYERS} | {
            "rc-PTH.drl", "BOM.csv", "PickPlace.csv", "DFM.csv"}
        for layer in LAYERS:
            text = z.read(f"rc-{layer}.gbr").decode()
            assert "%FSLAX46Y46*%" in text and "%MOMM*%" in text and text.endswith("M02*\n")
        assert b"X7000000Y-9000000D02*\nX18087500Y-9000000D01*" in z.read("rc-F.Cu.gbr")
        assert b"X0Y0D02*\nX40000000Y0D01*\nX40000000Y-25000000D01*\nX0Y-25000000D01*\nX0Y0D01*" in z.read(
            "rc-Edge.Cuts.gbr")
        assert z.read("rc-B.Cu.gbr") == z.read("rc-B.Mask.gbr")
        assert z.read("rc-F.Paste.gbr").count(b"D03*") == 24
        assert b"X7000000Y-9000000" not in z.read("rc-F.Paste.gbr")
        rows = list(csv.DictReader(z.read("BOM.csv").decode().splitlines()))
        assert [(r["Reference"], r["Quantity"], r["Value"], r["Mount"]) for r in rows] == [
            ("C1", "1", "100n", "SMD"), ("J1", "1", "Signal ports", "THT"), ("R1", "1", "1k", "SMD")]
        assert "0805" in rows[0]["Footprint"] and "1x03" in rows[1]["Footprint"]
        drill = z.read("rc-PTH.drl").decode().splitlines()
        assert "T01C1.000000" in drill
        assert [s for s in drill if s.startswith("X")] == [
            "X7.000000Y-9.000000", "X7.000000Y-11.540000", "X7.000000Y-14.080000"]


def test_holes_are_unplated_and_not_bom_parts(tmp_path):
    board = reference_layout().with_holes((MountingHole(x_mm=36, y_mm=21, diameter_mm=2.2),))
    export_fabrication(board, tmp_path / "holes.zip")
    with ZipFile(tmp_path / "holes.zip") as z:
        assert b"T01C2.200000" in z.read("rc-NPTH.drl")
        assert b"X36.000000Y-21.000000" in z.read("rc-NPTH.drl")
        assert b"X36.000000" not in z.read("rc-PTH.drl")
        assert b"H1" not in z.read("BOM.csv")


def test_ground_and_vias(tmp_path):
    output = tmp_path / "vias.zip"
    main(["--layout", str(EXAMPLES / "rc-ground-plane.json"), "--output", str(output)])
    with ZipFile(output) as z:
        assert b"39.000000X7.250000" in z.read("rc-B.Cu.gbr")
        assert b"T01C0.400000" in z.read("rc-PTH.drl")
        for x in (11, 23):
            assert f"X{x}.000000Y-18.000000".encode() in z.read("rc-PTH.drl")
            for side in ("F", "B"):
                hit = f"X{x}000000Y-18000000D03*".encode()
                assert hit in z.read(f"rc-{side}.Cu.gbr")
                assert hit not in z.read(f"rc-{side}.Mask.gbr")


@pytest.mark.parametrize("example", ["rc-chain", "rc-ground-plane", "rc-manual", "rc-smart-detour"])
def test_reproducible_across_reopen(example, tmp_path):
    board = load_layout(EXAMPLES / f"{example}.json")
    save_layout(board, tmp_path / "copy.json")
    export_fabrication(board, tmp_path / "first.zip")
    export_fabrication(load_layout(tmp_path / "copy.json"), tmp_path / "second.zip")
    assert (tmp_path / "first.zip").read_bytes() == (tmp_path / "second.zip").read_bytes()


def test_reject_incomplete_invalid_profile_and_overwrite(tmp_path):
    target = tmp_path / "board.zip"
    with pytest.raises(ValueError):
        export_fabrication(reference_layout().with_copper(ManualCopper()), target)
    with pytest.raises(ValueError):
        export_fabrication(load_layout(EXAMPLES / "rc-ground-plane.json"), target,
                           rules=PROFILES["Wide front only"])
    assert not target.exists()
    target.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        export_fabrication(reference_layout(), target)
    assert target.read_bytes() == b"keep"


@pytest.mark.parametrize("stitched", [True, False])
def test_custom_ladder_fabrication(tmp_path, stitched):
    sheet = Schematic.load(EXAMPLES / "passive-placement.json").edit("C2", value="47n")
    options = RoutingOptions(ground_plane=stitched, stitch=stitched, current_ma=500 if stitched else 0)
    route = route_schematic(sheet, options)
    archive = tmp_path / "ladder.zip"
    export_schematic_fabrication(sheet, archive, options=options)
    films = open_artwork(archive)
    assert set(films) == {f"rc-{layer}.gbr" for layer in LAYERS}
    assert len(films["rc-F.Paste.gbr"]) == 48
    assert len(films["rc-B.Mask.gbr"]) == 3
    assert len(films["rc-F.Mask.gbr"]) == 51
    assert len(films["rc-B.Cu.gbr"]) == 3 + len(route.plane) + len(route.vias) + sum(
        t.layer == "B.Cu" for t in route.traces)
    assert len(films["rc-Edge.Cuts.gbr"]) == 4
    if stitched:
        assert {m.bounds for m in films["rc-B.Cu.gbr"] if m.shape == "R"} >= set(route.plane)
    with ZipFile(archive) as z:
        assert z.testzip() is None and len(z.namelist()) == 11
        assert {name: z.read(name) for name in z.namelist()} == schematic_files(sheet, options)
        parts = {r["Reference"]: r for r in csv.DictReader(z.read("BOM.csv").decode().splitlines())}
        assert set(parts) == {"J1", "C1", "C2", "R1", "R2"}
        assert parts["C2"]["Value"] == "47n" and parts["C1"]["Value"] == "100n"
        assert parts["R2"]["Footprint"] == parts["R1"]["Footprint"]
        positions = {r["Reference"]: r for r in csv.DictReader(z.read("PickPlace.csv").decode().splitlines())}
        assert positions["C2"]["Rotation_CCW_deg"] == "270"
        assert positions["J1"]["Y_mm"] == "-28.000000"
        drills = z.read("rc-PTH.drl").decode().splitlines()
        assert len([row for row in drills if row.startswith("X")]) == (6 if stitched else 3)
        checks = list(csv.DictReader(z.read("DFM.csv").decode().splitlines()))
        assert len(checks) == (11 if stitched else 10)
        assert all(row["Status"] == "PASS" for row in checks)
    reverse = Schematic(parts=sheet.parts[::-1], wires=sheet.wires[::-1])
    copy = tmp_path / "reverse.zip"
    export_schematic_fabrication(reverse, copy, options=options)
    assert copy.read_bytes() == archive.read_bytes()


def test_custom_dfm_blocks_output_and_never_overwrites(tmp_path, monkeypatch):
    from circuforge.domain.dfm import Check
    sheet = Schematic.load(EXAMPLES / "passive-placement.json")
    path = tmp_path / "blocked.zip"
    with pytest.raises(ValueError):
        export_schematic_fabrication(sheet.remove("J1"), path)
    monkeypatch.setattr("circuforge.synthesis.fabrication.review_schematic",
                        lambda *_: (Check("Mask web", False, "Too narrow"),))
    with pytest.raises(ValueError, match="DFM failed: Mask web"):
        export_schematic_fabrication(sheet, path)
    assert not path.exists()
    path.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        export_schematic_fabrication(sheet, path)
    assert path.read_bytes() == b"keep"
