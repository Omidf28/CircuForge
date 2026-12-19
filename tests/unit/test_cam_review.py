import csv
from pathlib import Path
from zipfile import ZipFile

import pytest

from circuforge.domain.board_placement import ManualCopper, Placement, load_layout, reference_layout
from circuforge.domain.dfm import review
from circuforge.domain.gerber import LIMIT, open_artwork, parse_film
from circuforge.synthesis.fabrication import export_fabrication, fabrication_files, pick_place


def test_preview_matches_exported_layers_and_standalone_file(tmp_path):
    board = load_layout(Path(__file__).resolve().parents[2] / "examples/rc-ground-plane.json")
    archive = tmp_path / "board.zip"
    export_fabrication(board, archive)
    films = open_artwork(archive)
    assert len(films) == 7
    files = fabrication_files(board)
    for name, marks in films.items():
        standalone = tmp_path / name
        standalone.write_bytes(files[name])
        assert open_artwork(standalone) == {name: marks}
    assert films["rc-Edge.Cuts.gbr"][1].bounds == (40, 0, 40, 25)
    assert films["rc-B.Cu.gbr"][-1].bounds == (.5, 12.75, 39.5, 24.5)
    assert any(m.shape == "line" and m.width == .25 for m in films["rc-F.Cu.gbr"])
    assert len(review(board)) == 10
    assert b"0.200 mm" in files["DFM.csv"]


@pytest.mark.parametrize("angle,x,y", [(0, 10, -12.54), (90, 7.46, -10),
                                        (180, 10, -7.46), (270, 12.54, -10)])
def test_centroids_and_rotation(angle, x, y):
    board = reference_layout().place(Placement(ref="J1", x_mm=10, y_mm=10, rotation_deg=angle))
    rows = {r["Reference"]: r for r in csv.DictReader(pick_place(board).decode().splitlines())}
    header = rows["J1"]
    assert header["Mount"] == "THT" and header["Side"] == "Top"
    assert (float(header["X_mm"]), float(header["Y_mm"])) == (x, y)
    assert int(header["Rotation_CCW_deg"]) == -angle % 360
    assert rows["C1"]["Rotation_CCW_deg"] == "270"
    assert rows["R1"]["Mount"] == "SMD"


def test_report_matches_actual_minima_and_incomplete_nets_fail():
    board = reference_layout()
    checks = {c.name: c for c in review(board)}
    assert len(checks) == 9 and all(c.passed for c in checks.values())
    for name, value in (("Annular ring", "0.350"), ("Hole wall gap", "1.540"), ("Mask web", "0.800")):
        assert value in checks[name].detail
    assert not review(board.with_copper(ManualCopper()))[0].passed


def test_failing_drill_check_blocks_publication(monkeypatch, tmp_path):
    from dataclasses import replace
    from circuforge.domain import dfm

    board = reference_layout()
    pads = dfm.pins(board)
    pads["J1.1"] = replace(pads["J1.1"], drill_mm=1.5)
    monkeypatch.setattr(dfm, "pins", lambda _: pads)
    check = next(c for c in review(board) if c.name == "Annular ring")
    assert not check.passed and "0.100" in check.detail
    with pytest.raises(ValueError, match="Annular ring"):
        export_fabrication(board, tmp_path / "bad.zip")
    assert not (tmp_path / "bad.zip").exists()


@pytest.mark.parametrize("old,new", [(b"MOMM", b"MOIN"), (b"M02*", b""), (b"LPD", b"LPC"),
                                     (b"G01*", b"G02*"), (b"D10*", b"D99*"), (b"D02*", b"D01*")])
def test_unsupported_artwork_fails_closed(old, new):
    data = fabrication_files(reference_layout())["rc-Edge.Cuts.gbr"]
    with pytest.raises(ValueError):
        parse_film(data.replace(old, new))


@pytest.mark.parametrize("name", ["../layer.gbr", "nested/foo.gbr", "foo.txt"])
def test_reject_non_layer_archives(tmp_path, name):
    archive = tmp_path / "bad.zip"
    with ZipFile(archive, "w") as z:
        z.writestr(name, fabrication_files(reference_layout())["rc-Edge.Cuts.gbr"])
    with pytest.raises(ValueError):
        open_artwork(archive)


def test_oversized_layer(tmp_path):
    path = tmp_path / "large.gbr"
    path.write_bytes(b"x" * (LIMIT+1))
    with pytest.raises(ValueError, match="limit"):
        open_artwork(path)
