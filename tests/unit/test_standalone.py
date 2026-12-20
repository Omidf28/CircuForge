from pathlib import Path
import runpy

import pytest


SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
builder = runpy.run_path(str(SCRIPTS / "build_standalone.py"))
checker = runpy.run_path(str(SCRIPTS / "check_standalone.py"))


def test_spice_archive_checked_before_extraction(tmp_path):
    archive = tmp_path / "ngspice.7z"
    archive.write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="verified"):
        builder["extract_spice"](archive, tmp_path / "runtime")
    assert not (tmp_path / "runtime").exists()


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
