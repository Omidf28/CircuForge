"""Exercise the production timer and recovery controls with withdrawn windows."""
from tkinter import messagebox

import pytest

from tests.gui.autosave_checks import SAMPLE, _app, _fingerprint


def test_scheduled_snapshot_and_restore(tmp_path, monkeypatch):
    folder = tmp_path / "آزمایش"
    with _app(folder) as app:
        assert app.open_portable(SAMPLE, pytest.fail)
        editor = app._board_editors[-1]
        copper = editor.copper_route
        editor.commit_board(None)
        editor.commit_board(copper)
        digest = _fingerprint(editor)
        app.root.after_cancel(app._backup_id)
        app._backup_tick()
        app.backups.worker.join(10)
        assert len(app.backups.snapshots()) == 1
        panel = app.open_projects().show_backups()
        panel.restore_button.invoke()
        assert "Close circuit" in panel.status.cget("text")
        path = app.projects.path

    path.write_bytes(b"damaged SQLite header")
    with _app(folder) as app:
        browser = app.open_projects()
        assert "unavailable" in browser.status.cget("text")
        panel = browser.show_backups()
        assert not panel.winfo_ismapped()
        monkeypatch.setattr(messagebox, "askyesno", lambda *a, **kw: False)
        panel.restore_button.invoke()
        assert path.read_bytes() == b"damaged SQLite header"
        monkeypatch.setattr(messagebox, "askyesno", lambda *a, **kw: True)
        panel.restore_button.invoke()
        assert browser.revision is not None
        browser.open_button.invoke()
        recovered = app._board_editors[-1]
        assert _fingerprint(recovered) == digest
        assert recovered.copper_route == copper
        assert set(recovered.measurements) == {"AC", "Transient", "Meter"}


def test_manual_copy_and_close_while_waiting(tmp_path):
    with _app(tmp_path) as app:
        assert app.open_portable(SAMPLE, pytest.fail)
        panel = app.open_projects().show_backups()
        panel.save()
        panel.winfo_toplevel().destroy()
        app.backups.worker.join(10)
        assert not panel.pending
        assert len(app.backups.snapshots()) == 1
        assert "verified" in app.backups.notice
