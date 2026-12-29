import hashlib
import math
from pathlib import Path
import runpy
from zipfile import ZipFile

import pytest


SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
builder = runpy.run_path(str(SCRIPTS / "build_standalone.py"))
checker = runpy.run_path(str(SCRIPTS / "check_standalone.py"))


def test_installed_project_check_requires_both_history_and_exact_content(tmp_path):
    desktop = runpy.run_path(str(SCRIPTS / "windows_desktop.py"))
    fixture = SCRIPTS.parent / "examples/portable-history.cforge"
    target = tmp_path / "transferred project.cforge"
    report = desktop["transfer_test"](fixture, target)
    assert (report["undo"], report["redo"]) == (2, 1)
    assert report["autosave_states"] == 4
    assert report["autosave_results"] == ["AC", "Meter", "Transient"]
    validate = checker["validate_transfer"]
    source = fixture.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    validate(source, target, report)
    with pytest.raises(ValueError, match="Incomplete"):
        validate(source, target, dict(report, versions=2))
    with pytest.raises(ValueError, match="changed"):
        validate(source[:-5], target, report)


def test_spice_archive_checked_before_extraction(tmp_path):
    archive = tmp_path / "ngspice.7z"
    archive.write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="verified"):
        builder["extract_spice"](archive, tmp_path / "runtime")
    assert not (tmp_path / "runtime").exists()


def test_transfer_zip_is_bound_to_checked_installer_and_never_replaced(tmp_path):
    setup = tmp_path / "CircuForge-1.2.3-x64-preview-Setup.exe"
    setup.write_bytes(b"test setup")
    digest = hashlib.sha256(setup.read_bytes()).hexdigest()
    setup.with_suffix(".exe.sha256").write_text(f"{digest}  {setup.name}\n", "ascii")
    report = {"version": "1.2.3", "sha256": digest}
    package = checker["package_transfer"]
    folder = tmp_path / "new"
    with pytest.raises(ValueError, match="receipt"):
        package(folder, setup, dict(report, sha256="0"*64))
    output = package(folder, setup, report)
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == 6 and archive.read(setup.name) == setup.read_bytes()
        assert "compare-pcb.cforge" in archive.namelist()
    checksum = hashlib.sha256(output.read_bytes()).hexdigest()
    assert output.with_suffix(".zip.sha256").read_text() == f"{checksum}  {output.name}\n"
    with pytest.raises(FileExistsError):
        package(folder, setup, report)


def test_uninstall_only_removes_packaged_files_before_their_parents(tmp_path):
    nested = tmp_path / "Runtime files" / "Tk"
    nested.mkdir(parents=True)
    (nested / "widget.tcl").touch()
    (tmp_path / "app.exe").touch()
    commands = builder["removal_list"](tmp_path).splitlines()
    assert len(commands) == 4
    commands.remove(r'Delete "$INSTDIR\app.exe"')
    assert commands == [
        r'Delete "$INSTDIR\Runtime files\Tk\widget.tcl"',
        r'RMDir "$INSTDIR\Runtime files\Tk"',
        r'RMDir "$INSTDIR\Runtime files"',
    ]


def test_nsis_variable_in_filename_rejected(tmp_path):
    (tmp_path / "$TEMP").touch()
    with pytest.raises(ValueError, match="Unsafe"):
        builder["removal_list"](tmp_path)


def test_corrupt_setup_not_run(tmp_path):
    setup = tmp_path / "setup.exe"
    setup.write_bytes(b"changed")
    setup.with_suffix(".exe.sha256").write_text("bad", "ascii")
    with pytest.raises(ValueError, match="checksum"):
        checker["verify"](setup, "0.5.0")


def test_windows_branding_resources(tmp_path):
    from PIL import Image

    branding = runpy.run_path(str(SCRIPTS / "windows_branding.py"))
    branding["render"](tmp_path, "0.5.1")
    with Image.open(tmp_path / "CircuForge.ico") as icon:
        assert icon.ico.sizes() == {(size, size) for size in branding["ICON_SIZES"]}
        assert icon.convert("RGBA").getpixel((0, 0))[3] == 0
    with Image.open(tmp_path / "welcome.bmp") as panel:
        assert panel.mode == "RGB" and panel.size == (164, 314)
        assert panel.getpixel((15, 15)) == panel.getpixel((0, 0))
    assert "(0, 5, 1, 0)" in (tmp_path / "version.txt").read_text()
    with pytest.raises(ValueError):
        branding["render"](tmp_path, "0.5.65536")


def test_previous_checksum_is_bound_to_filename(tmp_path):
    archive = tmp_path / "previous.exe"
    archive.write_bytes(b"test")
    digest = hashlib.sha256(b"test").hexdigest()
    sidecar = archive.with_suffix(".exe.sha256")
    sidecar.write_text(f"{digest}  current.exe\n", "ascii")
    with pytest.raises(ValueError, match="checksum"):
        checker["checked_digest"](archive)
    sidecar.write_text(f"{digest}  previous.exe\n", "ascii")
    assert checker["checked_digest"](archive) == digest


def methods():
    return {name: {"source": "test", "calls": count, "r": 1000., "c": 1e-7,
                   "hz": 1591.488, "passed": True}
            for name, count in [("random", 4), ("grid", 4), ("scipy", 4), ("analytic_rc", 1)]}


def test_realistic_miss_is_not_a_simulator_failure():
    results = methods()
    results["scipy"].update(r=1500., hz=1 / (2 * math.pi * 1500 * 1e-7), passed=False)
    checker["validate_methods"](results, "test")


@pytest.mark.parametrize("change", [
    {"source": "other"}, {"calls": 3}, {"calls": True}, {"hz": float("nan")},
    {"r": 100.}, {"passed": False}, {"hz": 1000.},
])
def test_reject_bad_optimizer_evidence(change):
    results = methods()
    results["analytic_rc"].update(change)
    with pytest.raises(ValueError):
        checker["validate_methods"](results, "test")


def test_reject_absent_method():
    results = methods()
    del results["scipy"]
    with pytest.raises(ValueError, match="Incomplete"):
        checker["validate_methods"](results, "test")


def test_fabrication_readback_checks_bytes_and_manifest(tmp_path):
    path = tmp_path / "board.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("BOM.csv", b"C1")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    validate = checker["validate_archive"]
    validate(path, digest, {"BOM.csv": b"C1"})
    with pytest.raises(ValueError, match="checksum"):
        validate(path, "wrong", {"BOM.csv": b"C1"})
    for expected in ({}, {"BOM.csv": b"R1"}, {"BOM.csv": b"C1", "DFM.csv": b""}):
        with pytest.raises(ValueError, match="differs"):
            validate(path, digest, expected)
