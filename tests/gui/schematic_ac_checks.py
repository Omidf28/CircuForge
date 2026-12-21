"""Exercise the actual desktop worker and response plot with all windows withdrawn."""
import json
import time
import tkinter as tk

import pytest

from circuforge.desktop.app import DesktopApp
from circuforge.simulation.ngspice import executable_path, SimulationError


@pytest.fixture
def desktop(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    original = tk.Toplevel
    windows = []

    def hidden(*args, **kwargs):
        window = original(*args, **kwargs)
        window.withdraw()
        windows.append(window)
        return window

    monkeypatch.setattr(tk, "Toplevel", hidden)
    app = DesktopApp(root, output_root=tmp_path)
    try:
        app.open_schematic()
        yield app, app._board_editors[0], windows
        assert not root.winfo_ismapped()
        assert not any(w.winfo_ismapped() for w in windows if w.winfo_exists())
    finally:
        root.destroy()


def wait_for_run(app):
    limit = time.monotonic() + 22
    while app.controller.busy:
        app.root.update()
        if time.monotonic() > limit:
            pytest.fail("AC worker timeout")
        time.sleep(.01)


def test_schematic_button_and_snapshot(desktop, tmp_path):
    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.simulate_button.invoke()
    assert app.controller.busy
    with pytest.raises(RuntimeError, match="already running"):
        app.controller.start_schematic(editor.sheet, tmp_path)
    wait_for_run(app)
    assert "AC verified" in editor.notice.get()
    assert "AC snapshot" in windows[-1].title()
    report, = tmp_path.glob("*/measurement.json")
    assert json.loads(report.read_text())["crossings_hz"] == pytest.approx([595.6201], rel=1e-5)
    windows[-1].destroy()
    editor.simulate_button.invoke()
    editor.change(editor.sheet.edit, "R2", value="2k")
    wait_for_run(app)
    assert "changed during" in editor.notice.get()
    assert not windows[-1].winfo_exists()


def test_invalid_sheet_and_missing_executable(desktop, tmp_path):
    app, editor, _ = desktop
    editor.select("R1")
    editor.value.set("3k")
    editor.simulate_button.invoke()
    assert "Apply" in editor.notice.get()
    editor.remove()
    editor.simulate_button.invoke()
    assert "Connect" in editor.notice.get()
    assert not app.controller.busy and not list(tmp_path.iterdir())
    editor.history(editor.undo, editor.redo)
    app.executable.set(str(tmp_path / "missing.exe"))
    editor.simulate_button.invoke()
    wait_for_run(app)
    assert "unavailable" in editor.notice.get()
    assert not editor.simulate_button.instate(["disabled"])
    assert not list(tmp_path.glob("*/measurement.json"))
