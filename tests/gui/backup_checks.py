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


def test_choose_persistent_backup_settings(tmp_path, monkeypatch):
    from tkinter import filedialog

    folder = tmp_path / "library"
    with _app(folder) as app:
        panel = app.open_projects().show_backups()
        assert (panel.minutes.get(), panel.copies.get()) == ("15", "5")
        monkeypatch.setattr(filedialog, "askdirectory", lambda **kw: str(tmp_path))
        panel.browse()
        panel.save()
        assert "Apply settings" in panel.status.cget("text")
        panel.minutes.set("1.5")
        panel.apply_button.invoke()
        assert "whole numbers" in panel.status.cget("text")
        panel.minutes.set("30")
        panel.copies.set("0")
        panel.apply_button.invoke()
        assert "unchanged" in panel.status.cget("text")
        panel.copies.set("3")
        panel.apply_button.invoke()
        assert app.backups.folder.parent == tmp_path
        assert str(app.backups.folder) in panel.location.cget("text")
    with _app(folder) as app:
        panel = app.open_projects().show_backups()
        assert (panel.minutes.get(), panel.copies.get()) == ("30", "3")
        assert panel.destination.get() == str(tmp_path)
        monkeypatch.setattr(filedialog, "askdirectory", lambda **kw: "")
        panel.browse()
        assert panel.destination.get() == str(tmp_path)
        panel.destination.set("")
        panel.apply_settings()
        assert app.backups.folder == folder / "Backups"


def test_status_tracks_storage_and_preserves_selection(tmp_path):
    from circuforge.desktop.project_store import ProjectSession
    from circuforge.domain.schematic import two_stage

    drive = tmp_path / "external"
    drive.mkdir()
    with _app(tmp_path / "local") as app:
        service = app.backups
        service.configure(str(drive), 15, 10)
        panel = app.open_projects().show_backups()
        assert "Next check" in panel.timing.cget("text")
        assert "No backups yet" in panel.summary.cget("text")
        session = ProjectSession(app.projects, two_stage())
        session.record(two_stage())
        first = service.backup()
        panel.refresh(automatic=True)
        assert "1 of 10" in panel.summary.cget("text")
        assert "No new changes" in panel.timing.cget("text")
        session.record(two_stage(), name="change")
        panel.minutes.set("25")
        panel.refresh(automatic=True)
        assert "Earliest copy" in panel.timing.cget("text")
        second = service.backup(force=True)
        panel.refresh(automatic=True)
        assert panel.files == [second, first]
        assert panel.listing.curselection() == (1,)
        assert panel.minutes.get() == "25"
        first.unlink()
        panel.refresh(automatic=True)
        assert not panel.listing.curselection()
        offline = drive.rename(tmp_path / "offline")
        panel.refresh(automatic=True)
        assert "unavailable" in panel.summary.cget("text")
        assert panel.restore_button.instate(["disabled"])
        offline.rename(drive)
        panel.refresh(automatic=True)
        assert panel.files == [second]
        assert panel.restore_button.instate(["!disabled"])
        monitor = panel.monitor
        panel.winfo_toplevel().destroy()
        assert monitor and monitor not in app.root.tk.call("after", "info")
