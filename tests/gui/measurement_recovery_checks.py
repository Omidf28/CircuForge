"""Reopen real measurements without a simulator or access to the run directory."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest

import circuforge
from circuforge.desktop import portable_files
from circuforge.desktop.meter import MeterView
from circuforge.portable import encode_samples, load_project, save_project
from circuforge.simulation.ngspice import SimulationError, executable_path
from tests.gui.autosave_checks import SAMPLE, _app
from tests.gui.schematic_ac_checks import desktop, interpreter, wait_for_run


def _digests(editor):
    return {mode: sha256(encode_samples(mode, item)[1]).hexdigest()
            for mode, item in editor.measurements.items()}


def _measure_then_exit(folder: Path, executable: str):
    folder.mkdir(exist_ok=False)
    with _app(folder) as app:
        app.executable.set(executable)
        editor = app.open_schematic()
        editor.generator.select("Pulse")
        editor.generator.settings["Pulse"]["frequency_hz"].set("1750")
        editor.generator.settings["Pulse"]["duty_percent"].set("33")
        for button in (editor.simulate_button, editor.transient, editor.meter):
            button.invoke()
            wait_for_run(app)
            assert not editor.save_error, editor.notice.get()
        assert set(editor.measurements) == {"AC", "Transient", "Meter"}
        meter = next(view for window in editor.window.winfo_children()
                     for view in window.winfo_children() if isinstance(view, MeterView))
        meter.open_thermal()
        thermal = meter.thermal
        thermal.choose("R2")
        thermal.settings["ambient"].set("43")
        thermal.settings["rated"].set("57")
        thermal.open_cycle()
        thermal.history.cool.set("117")
        thermal.history.refresh()
        assert not editor.save_error and not editor.window.winfo_ismapped()
        print(json.dumps(_digests(editor)), flush=True)
        os._exit(75)


def test_live_results_after_process_exit(tmp_path, monkeypatch):
    try:
        executable = executable_path()
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    source = tmp_path / "new project"
    module = "import sys\nfrom pathlib import Path\nfrom tests.gui.measurement_recovery_checks import _measure_then_exit"
    code = module + "\n_measure_then_exit(Path(sys.argv[1]), sys.argv[2])"
    paths = [Path(circuforge.__file__).resolve().parents[1], Path(__file__).resolve().parents[2]]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, paths)))
    result = subprocess.run([sys.executable, "-c", code, str(source), str(executable)], env=env,
                            cwd=tmp_path, capture_output=True, timeout=100,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert result.returncode == 75, result.stderr.decode(errors="replace")
    expected = json.loads(result.stdout.splitlines()[-1])
    dest = tmp_path / "بازیابی"
    dest.mkdir()
    shutil.copyfile(source / "schematics.sqlite3", dest / "schematics.sqlite3")
    monkeypatch.setenv("CIRCUFORGE_NGSPICE", "unavailable.exe")
    with _app(dest) as app:
        app.executable.set("unavailable.exe")
        browser = app.open_projects()
        assert browser.open_button.cget("text") == "Recover draft"
        count = len(browser.versions)
        browser.open_button.invoke()
        editor = app._board_editors[-1]
        assert _digests(editor) == expected
        assert editor.generator.snapshot() == editor.measurements["Meter"].generator
        assert editor.generator.snapshot().duty_percent == 33
        assert editor.generator.snapshot().frequency_hz == 1750
        assert editor.thermal_settings.ambient_c == 43
        assert editor.thermal_settings.overrides["R2"].rated_w == .057
        assert editor.thermal_settings.timing.cool_s == 117
        assert len(editor.session.versions()) == count
        assert not editor.undo and not editor.redo
        for mode in expected:
            portable_files.show(editor, app, mode)
            assert "No new simulation" in editor.notice.get() and not app.controller.busy
        assert len(editor.session.versions()) == count
        with app.projects.connection() as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("SELECT count(*) FROM captures").fetchone() == (3,)


def test_import_then_electrical_edit_and_undo(desktop, tmp_path):
    app, _, _ = desktop
    assert app.open_portable(SAMPLE, pytest.fail)
    first = app._board_editors[-1]
    expected = _digests(first)
    first.change(first.sheet.edit, "R1", value="3k")
    first.close()
    app.open_projects().open_button.invoke()
    editor = app._board_editors[-1]
    assert not portable_files.matching_results(editor)
    assert not portable_files.snapshot(editor).results
    editor.history_buttons["undo"].invoke()
    assert _digests(editor) == expected
    assert set(portable_files.matching_results(editor)) == set(expected)
    editor.change(editor.sheet.layout, wire=editor.sheet.wires[0], label="Sense")
    app.open_projects().open_button.invoke()
    recovered = app._board_editors[-1]
    target = tmp_path / "after-recovery.cforge"
    save_project(portable_files.snapshot(recovered), target)
    assert set(load_project(target).results) == set(expected)
    assert recovered.thermal_settings == first.thermal_settings


def test_generator_autosaves_without_losing_valid_preset(desktop):
    app, editor, _ = desktop
    bar = editor.generator
    assert editor.session.last is None
    bar.settings["Triangle"]["frequency_hz"].set("1725")
    bar.settings["Sine"]["amplitude_v"].set("2.25")
    deadline = time.monotonic() + 4
    while not editor.session.last and time.monotonic() < deadline:
        app.root.update()
        time.sleep(.01)
    assert len(editor.session.versions()) == 1
    bar.settings["Sine"]["amplitude_v"].set("bad")
    bar.flush()
    assert len(editor.session.versions()) == 1
    editor.change(editor.sheet.edit, "R1", value="6k")
    assert not editor.save_error
    bar.select("Pulse")
    bar.settings["Pulse"]["frequency_hz"].set("1500")
    editor.close()
    app.open_projects().open_button.invoke()
    saved = app._board_editors[-1]
    assert saved.snapshot() == editor.snapshot()
    assert saved.generator.snapshot("Triangle").frequency_hz == 1725
    assert saved.generator.snapshot("Sine").amplitude_v == 2.25
    assert saved.generator.snapshot().frequency_hz == 1500
    assert len(saved.undo) == 1 and not saved.redo


def test_late_measurement_from_another_document_is_ignored(desktop):
    app, editor, _ = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.simulate_button.invoke()
    editor.replace(editor.sheet)
    wait_for_run(app)
    assert "changed during" in editor.notice.get()
    assert editor.session.last is None and not editor.measurements


def test_damaged_capture_reports_only_the_missing_mode(desktop):
    app, _, _ = desktop
    assert app.open_portable(SAMPLE, pytest.fail)
    original = app._board_editors[-1]
    with app.projects.connection() as db:
        db.execute("""UPDATE captures SET payload=? WHERE digest IN (
                      SELECT digest FROM revision_captures WHERE mode='Transient')""", (b"broken",))
    app.open_projects().open_button.invoke()
    recovered = app._board_editors[-1]
    assert "Could not restore Transient" in recovered.notice.get()
    assert set(portable_files.matching_results(recovered)) == {"AC", "Meter"}
    assert recovered.snapshot() == original.snapshot()
    assert recovered.thermal_settings == original.thermal_settings
