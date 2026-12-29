"""Crash only a disposable editor process. Reopen its SQLite file through the UI."""
from contextlib import contextmanager
import gc
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tkinter as tk

import pytest

import circuforge
from circuforge.desktop.app import DesktopApp
from circuforge.desktop.project_store import ProjectStore
from circuforge.portable import load_project


SAMPLE = Path(__file__).resolve().parents[2] / "examples/compare-pcb.cforge"


def _fingerprint(editor):
    timeline = editor.edit_timeline(editor.snapshot())
    return sha256(timeline.encode_for(editor.snapshot())).hexdigest()


@contextmanager
def _app(folder):
    # Release callbacks from previous withdrawn windows on the Tk thread.
    gc.collect()
    root = tk.Tk()
    root.withdraw()
    original = tk.Toplevel

    def hidden(*args, **kwargs):
        window = original(*args, **kwargs)
        window.withdraw()
        return window

    try:
        tk.Toplevel = hidden
        yield DesktopApp(root, projects_root=folder, output_root=folder / "results")
    finally:
        tk.Toplevel = original
        root.update_idletasks()
        root.destroy()
        gc.collect()


def _crash(folder, interrupt_write):
    with _app(folder) as app:
        assert app.open_portable(SAMPLE, pytest.fail)
        editor = app._board_editors[-1]
        routed = editor.snapshot()
        editor.commit_board(None)
        editor.commit_board(routed.board.route)
        editor.change(editor.sheet.layout, wire=editor.sheet.wires[0], label="Sense")
        editor.preview(0)
        board = editor.board
        board.ref.set("R2")
        board.refresh()
        board.rotate()
        board.back.invoke()
        editor.change(editor.sheet.edit, "R1", value="3k")
        editor.change(editor.sheet.remove, editor.sheet.wires[0])
        editor.jump_history(3)
        editor.history_buttons["redo"].invoke()
        editor.history_buttons["undo"].invoke()
        assert not editor.save_error and len(editor.undo) == len(editor.redo) == 3
        assert not editor.window.winfo_ismapped()
        # Only an expected digest and revision ID leave the child, never a backup.
        print(editor.session.last, _fingerprint(editor), flush=True)
        if not interrupt_write:
            os._exit(73)

        connection = app.projects.connection

        @contextmanager
        def interrupted():
            with connection() as db:
                db.execute("PRAGMA cache_size=1")
                yield db
                # The changed drawing and branched timeline have been inserted,
                # but the database context manager has not yet committed them.
                assert db.in_transaction
                number, packed = db.execute("SELECT id,timeline FROM versions ORDER BY id DESC LIMIT 1").fetchone()
                assert number > editor.session.last and packed and not editor.redo
                os._exit(74)

        app.projects.connection = interrupted
        editor.change(editor.sheet.edit, "R1", value="8k")
        raise AssertionError("The interrupted edit did not reach the commit boundary")


@pytest.mark.parametrize("exit_code", [73, 74], ids=["after-commit", "before-commit"])
def test_crash_and_recover_draft(tmp_path, exit_code):
    folder = tmp_path / "مدار recovery"
    env = dict(os.environ, PYTHONPATH=str(Path(circuforge.__file__).resolve().parents[1]),
               CIRCUFORGE_NGSPICE="unavailable.exe")
    result = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(folder), str(exit_code)],
                            cwd=tmp_path, env=env, capture_output=True, timeout=60,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert result.returncode == exit_code, result.stderr.decode(errors="replace")
    number, digest = result.stdout.decode().splitlines()[-1].split()
    with _app(folder) as app:
        with app.projects.connection() as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        browser = app.open_projects()
        assert browser.open_button.cget("text") == "Recover draft"
        assert browser.revision.number == int(number)
        revisions = app.projects.list_versions(browser.revision.project)
        browser.open_button.invoke()
        editor = app._board_editors[-1]
        assert not editor.window.winfo_ismapped()
        assert _fingerprint(editor) == digest
        assert set(editor.measurements) == {"AC", "Transient", "Meter"}
        sample = load_project(SAMPLE)
        assert editor.generator.presets() == sample.settings
        assert editor.thermal_settings == sample.thermal
        assert app.projects.list_versions(editor.session.project) == revisions
        assert all(b.instate(["!disabled"]) for b in editor.history_buttons.values())
        panel = editor.history_panel
        panel.open()
        assert panel.tree.selection() == ("3",)
        assert "Sense" in panel.tree.set("3", "edit") and "future" in panel.tree.item("4", "tags")
        states = editor.timeline.states(editor.snapshot())
        assert len(states) == 7 and states[1].board.route is None
        assert states[0].board.route == states[2].board.route == editor.copper_route == load_project(SAMPLE).copper
        assert not states[4].board.route and len(states[6].sheet.wires) == len(states[5].sheet.wires) - 1
        for target in (2, 1, 0, 1, 2, 3, 4, 5, 6, 5, 4, 3):
            editor.history_buttons["undo" if target < len(editor.undo) else "redo"].invoke()
            assert editor.snapshot() == states[target] and panel.tree.selection() == (str(target),)
            assert editor.timeline.states(editor.snapshot()) == states
        # The new branch must discard its redo steps and preserve the older revision.
        editor.change(editor.sheet.edit, "R1", value="5k")
        assert not editor.redo
        saved = editor.snapshot()
        store = ProjectStore(folder)
        assert store.load_timeline(editor.session.last, saved).states == (*states[:4], saved)
        assert store.load_timeline(int(number), states[3]).states == states


if __name__ == "__main__":
    fresh = Path(sys.argv[1])
    fresh.mkdir(exist_ok=False)
    _crash(fresh, int(sys.argv[2]) == 74)
