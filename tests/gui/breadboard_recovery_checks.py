"""Interrupt only a disposable, withdrawn editor. No portable file participates in recovery."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import pytest

import circuforge
from circuforge.domain.breadboard_file import socket
from circuforge.domain.schematic import Schematic
from circuforge.domain.schematic_examples import led_flasher
from circuforge.simulation.ngspice import executable_path, SimulationError

if __name__ == "__main__":
    from autosave_checks import _app
else:
    from tests.gui.autosave_checks import _app


def _digest(view):
    signature = sha256(view.snapshot().model_dump_json().encode())
    if view.capture is not None:
        for samples in (view.capture.time_s, view.capture.voltage("J1.2"), view.capture.current("D1.1")):
            signature.update(samples.tobytes())
    return signature.hexdigest()


def _wait(app, view):
    limit = time.monotonic() + 25
    while view.capture is None and time.monotonic() < limit:
        app.root.update()
        time.sleep(.01)
    assert view.capture is not None, view.reading.get()
    assert "1.310 Hz" in view.reading.get()


def _exit_editor(folder, code):
    recipe = Path(__file__).resolve().parents[2] / "examples/breadboard-flasher.json"
    parts = json.loads(recipe.read_text())
    with _app(folder) as app:
        app.executable.set(executable_path())
        editor = app.open_schematic(drawing=Schematic())
        editor.breadboard_button.invoke()
        view = editor.breadboard
        for ref, hole, value in parts["parts"]:
            assert view.board.add_part(ref[0], socket(hole), value) == ref
        view.refresh()
        for a, b, color in parts["jumpers"]:
            view.color.set(color)
            view.pending = socket(a)
            view.connect(socket(b))
        assert view.board.drawing().nets() == led_flasher().nets()
        view.view(90)
        view.board.move("R1", socket("G22"))
        view.refresh()
        view.selected = view.board.links[13]
        view.color.set("Blue")
        view.recolor()
        view.undo()
        assert len(view.board.redo) == 1
        view.mode.set("Current")
        view.sample(socket("A20"))
        _wait(app, view)
        assert not editor.sheet.parts and not editor.save_error
        assert not view.window.winfo_ismapped()
        if code == 77:
            view.selected = view.board.links[13]
            view.remove()
            assert view.run.instate(["disabled"])
        assert view.save_status.get() == "Autosaved"
        print(editor.session.last, _digest(view), flush=True)
        if code != 76:
            os._exit(code)

        connection = app.projects.connection

        @contextmanager
        def interrupt():
            with connection() as db:
                db.execute("PRAGMA cache_size=1")
                yield db
                number, digest = db.execute(
                    "SELECT revision,digest FROM breadboards ORDER BY revision DESC LIMIT 1").fetchone()
                assert db.in_transaction and number > editor.session.last and digest is None
                os._exit(code)

        app.projects.connection = interrupt
        view.blank()
        raise AssertionError("Failed to reach commit boundary")


@pytest.mark.parametrize("code", [75, 76, 77], ids=["measured", "interrupted-write", "unplugged"])
def test_breadboard_crash(tmp_path, code):
    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    folder = tmp_path / "مدار LED"
    env = dict(os.environ, PYTHONPATH=str(Path(circuforge.__file__).resolve().parents[1]),
               CIRCUFORGE_NGSPICE=str(spice))
    result = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(folder), str(code)],
                            cwd=tmp_path, env=env, capture_output=True, timeout=100,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert result.returncode == code, result.stderr.decode(errors="replace")
    number, digest = result.stdout.decode().splitlines()[-1].split()
    assert not list(folder.rglob("*.cforge"))
    with _app(folder) as app:
        app.executable.set(spice)
        with app.projects.connection() as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
        browser = app.open_projects()
        assert browser.revision.number == int(number)
        assert "3D breadboard" in browser.status.cget("text")
        assert browser.open_button.cget("text") == "Recover draft"
        assert browser.bench_button.winfo_manager() == "grid"
        browser.bench_button.invoke()
        editor = app._board_editors[-1]
        assert not editor.sheet.parts
        view = editor.breadboard
        assert not view.window.winfo_ismapped()
        assert _digest(view) == digest
        assert not app.controller.busy and editor.session.last == int(number)
        assert view.board.pins["R1.1"] == socket("G22")
        if code == 77:
            assert view.capture is None and len(view.board.links) == 25
            assert view.run.instate(["disabled"])
            view.undo()
        else:
            assert view.probe.current and view.probe.positive == socket("A20")
            assert view.probe.stats["rms"] == pytest.approx(2.392, abs=.001)
            expected = view.probe.signal.copy()
            view.simulate()
            _wait(app, view)
            np.testing.assert_array_equal(view.probe.signal, expected)
            view.redo()
            assert view.board.colors[13] == "Blue"
            view.undo()
        assert view.board.drawing().nets() == led_flasher().nets()
        view.apply.invoke()
        saved, lost = app.projects.load_bench(editor.session.last)
        assert not lost and saved.draft.origin == editor.sheet == view.board.drawing()


def test_retry_failed_edit_and_resume_closed_board(tmp_path):
    with _app(tmp_path) as app:
        editor = app.open_schematic(drawing=led_flasher())
        editor.breadboard_button.invoke()
        view = editor.breadboard
        view.view(90)
        previous = editor.session.last
        with app.projects.connection() as db:
            db.execute("""CREATE TRIGGER fail_save BEFORE INSERT ON breadboards
                          BEGIN SELECT RAISE(ABORT,'no space'); END""")
        view.selected = view.board.links[0]
        view.color.set("Purple")
        view.recolor()
        assert editor.save_error and view.retry.instate(["!disabled"])
        assert editor.session.last == previous and view.board.colors[0] == "Purple"
        with app.projects.connection() as db:
            db.execute("DROP TRIGGER fail_save")
        view.retry.invoke()
        assert not editor.save_error and editor.session.last != previous
        assert view.retry.instate(["disabled"])
        draft = view.snapshot()
        view.window.destroy()
        editor.record("Checkpoint", "Recovered LED")
        assert app.projects.load_bench(editor.session.last)[0].draft == draft
        with app.projects.connection() as db:
            db.execute("UPDATE breadboards SET draft=x'00' WHERE revision=?", (editor.session.last,))
        app.open_projects().open_button.invoke()
        other = app._board_editors[-1]
        assert other.sheet == editor.sheet and other.breadboard_file is None
        assert "unreadable" in other.notice.get()


if __name__ == "__main__":
    _exit_editor(Path(sys.argv[1]), int(sys.argv[2]))
