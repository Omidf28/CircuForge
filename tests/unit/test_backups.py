import sqlite3
from pathlib import Path

import pytest

from circuforge.desktop import backups
from circuforge.desktop.project_store import ProjectSession, ProjectStore
from circuforge.domain.schematic import two_stage


@pytest.fixture
def library(tmp_path):
    store = ProjectStore(tmp_path / "مدار")
    session = ProjectSession(store, two_stage())
    session.record(two_stage())
    return session, backups.LibraryBackups(store.path)


def test_schedule_restart_and_rotation(library, monkeypatch):
    session, service = library
    clock = 1780000000000000000
    monkeypatch.setattr(backups.time, "time_ns", lambda: clock)
    first = service.backup()
    service = backups.LibraryBackups(service.path)
    marker = service.folder / "unrelated.sqlite3"
    marker.write_bytes(b"mine")
    for i in range(7):
        session.record(two_stage(), name=f"board {i}")
        clock += 899 * 10**9
        assert service.backup() is None
        clock += 10**9
        service.schedule()
        service.worker.join(5)
        assert not service.worker.is_alive()
        assert "verified" in service.notice
    assert len(service.snapshots()) == 5
    assert not first.exists()
    assert marker.read_bytes() == b"mine"
    assert service.backup(force=True) == service.snapshots()[0]
    service.restore(service.snapshots()[-1])
    assert session.store.list_versions()[0].name == "board 2"


def test_corrupt_library_and_bad_newest_copy(library):
    session, service = library
    good = service.backup()
    session.record(two_stage(), name="New revision")
    bad = service.backup(force=True)
    bad.write_bytes(b"corrupt")
    service.path.write_bytes(b"broken database")
    with pytest.raises(sqlite3.DatabaseError):
        service.backup(force=True)
    with pytest.raises(ValueError, match="checksum"):
        service.restore(bad)
    assert service.path.read_bytes() == b"broken database"
    previous = service.restore(good)
    assert previous.read_bytes() == b"broken database"
    assert session.store.load(1) == two_stage()
    assert len(service.snapshots()) == 2


def test_uncommitted_changes_excluded(library):
    session, service = library
    with session.store.connection() as db:
        db.execute("DELETE FROM versions")
        snapshot = service.backup()
        db.rollback()
    service.path.unlink()
    assert service.restore(snapshot) is None
    assert session.store.load(1) == two_stage()


def test_failed_publish_preserves_old_library(library, monkeypatch):
    session, service = library
    good = service.backup()
    session.record(two_stage(), name="Later")
    before = service.path.read_bytes()

    def fail(*args):
        raise PermissionError("locked")

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(PermissionError):
        service.restore(good)
    with pytest.raises(PermissionError):
        service.backup(force=True)
    assert service.snapshots() == [good]
    assert service.path.read_bytes() == before


def test_no_empty_or_foreign_snapshot(library, tmp_path):
    session, service = library
    good = service.backup()
    with session.store.connection() as db:
        db.execute("DELETE FROM versions")
    assert service.backup(force=True) is None
    assert service.snapshots() == [good]
    with pytest.raises(ValueError):
        service.restore(tmp_path / good.name)
    with service.lock, pytest.raises(ValueError, match="progress"):
        service.restore(good)
    Path(str(service.path) + "-wal").touch()
    with pytest.raises(ValueError, match="in use"):
        service.restore(good)
    assert not list(service.folder.glob("before-restore-*"))


def test_writer_commits_during_restore(library, monkeypatch):
    session, service = library
    chosen = service.backup()
    copy = backups.shutil.copyfile

    def concurrent_copy(source, target):
        result = copy(source, target)
        if source == service.path:
            session.record(two_stage(), name="Concurrent edit")
        return result

    monkeypatch.setattr(backups.shutil, "copyfile", concurrent_copy)
    with pytest.raises(ValueError, match="in use"):
        service.restore(chosen)
    assert session.store.list_versions()[0].name == "Concurrent edit"


def test_wal_snapshot_contains_committed_frames(library):
    session, service = library
    with session.store.connection() as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        db.execute("UPDATE versions SET name='WAL revision'")
        db.commit()
        chosen = service.backup()
        assert Path(str(service.path) + "-wal").stat().st_size > 0
    session.record(two_stage(), name="Later")
    service.restore(chosen)
    assert session.store.list_versions()[0].name == "WAL revision"


def test_digest_alone_does_not_authorize_invalid_database(library):
    session, service = library
    source = service.backup()
    damaged = service.folder / "tmp"
    damaged.write_bytes(b"not a library")
    path = source.with_name(f"library-1780000000000000000-{backups._digest(damaged)}.sqlite3")
    damaged.rename(path)
    with pytest.raises(sqlite3.DatabaseError):
        service.restore(path)
    assert session.store.load(1) == two_stage()


def test_custom_interval_rotation_and_return_to_default(library, tmp_path, monkeypatch):
    session, service = library
    parent = tmp_path / "داده های من"
    parent.mkdir()
    clock = 1780000000000000000
    monkeypatch.setattr(backups.time, "time_ns", lambda: clock)
    local = service.backup()
    service.configure(str(parent), 2, 2)
    service = backups.LibraryBackups(service.path)
    assert service.folder.parent == parent
    assert (service.settings.minutes, service.settings.copies) == (2, 2)
    first = service.backup()
    for i in range(2):
        session.record(two_stage(), name=f"Custom {i}")
        clock += 119 * 10**9
        assert service.backup() is None
        clock += 10**9
        latest = service.backup()
    assert not first.exists()
    external = service.snapshots()
    assert len(external) == 2 and latest == external[0]
    service.configure("", 1440, 100)
    assert service.snapshots() == [local]
    assert all(path.exists() for path in external)
    service.configure(str(parent), 1, 1)
    assert service.snapshots() == external
    service.backup(force=True)
    assert service.snapshots() == [latest]
    service.path.write_bytes(b"damaged")
    recovered = backups.LibraryBackups(service.path)
    recovered.restore(latest)
    assert session.store.list_versions()[0].name == "Custom 1"


@pytest.mark.parametrize("minutes,copies", [(0, 3), (1441, 4), (10, 0), (1, 101), (True, 1), (2, 2.5)])
def test_invalid_settings_leave_preferences_intact(library, minutes, copies):
    _, service = library
    service.configure("", 30, 10)
    prior = service.settings
    with pytest.raises(ValueError):
        service.configure("", minutes, copies)
    assert backups.LibraryBackups(service.path).settings == prior == service.settings


def test_offline_drive_and_separate_libraries(library, tmp_path):
    session, service = library
    parent = tmp_path / "external"
    parent.mkdir()
    second = backups.LibraryBackups(tmp_path / "other" / service.path.name)
    for manager in (service, second):
        manager.configure(str(parent), 10, 5)
    assert service.folder != second.folder
    saved = service.backup()
    offline = parent.rename(tmp_path / "offline")
    service = backups.LibraryBackups(service.path)
    session.record(two_stage(), name="While offline")
    service._run(True)
    assert "unavailable" in service.notice
    assert not parent.exists() and not (service.path.parent / "Backups").exists()
    offline.rename(parent)
    assert service.backup(force=True) != saved
    assert saved.exists()


def test_failed_configuration_and_corrupt_settings(library, tmp_path, monkeypatch):
    _, service = library
    service.configure("", 25, 8)
    old = service.settings
    with service.lock, pytest.raises(ValueError, match="in progress"):
        service.configure("", 1, 1)
    with pytest.raises(ValueError):
        service.configure("relative", 1, 1)
    with pytest.raises(OSError):
        service.configure(str(tmp_path / "missing"), 1, 1)

    def deny(*args):
        raise PermissionError("denied")

    monkeypatch.setattr(Path, "replace", deny)
    with pytest.raises(PermissionError):
        service.configure("", 7, 7)
    assert service.settings == old == backups.LibraryBackups(service.path).settings
    service.preferences.write_text("{", encoding="utf8")
    paused = backups.LibraryBackups(service.path)
    paused.schedule()
    assert paused.worker is None and "paused" in paused.notice
    service.preferences.write_text('{"library":"' + old.library + '"}', encoding="utf8")
    assert backups.LibraryBackups(service.path).invalid_settings


def test_overview_follows_the_same_interval_as_scheduler(library, monkeypatch):
    session, service = library
    now = 1780000000000000000
    monkeypatch.setattr(backups.time, "time_ns", lambda: now)
    service.configure("", 15, 10)
    assert not service.overview().entries
    snap = service.backup()
    info = service.overview()
    assert info.state == "No new changes" and info.eligible_at is None
    assert info.entries == ((snap, snap.stat().st_size),)
    assert info.total_bytes == snap.stat().st_size and info.free_bytes > 0
    session.record(two_stage(), name="changed")
    now += 899 * 10**9
    assert service.overview().eligible_at == now / 1e9 + 1
    assert service.backup() is None
    now += 10**9
    assert service.overview().eligible_at is None
    assert service.backup() != snap
    assert len(service.overview().entries) == 2


def test_removed_snapshot_is_recreated_without_new_edits(library):
    _, service = library
    service.backup().unlink()
    assert service.overview().state != "No new changes"
    service.schedule()
    service.worker.join(10)
    assert not service.worker.is_alive()
    assert len(service.snapshots()) == 1
    assert service.overview().state == "No new changes"


def test_overview_before_first_save_and_after_restart(tmp_path):
    store = ProjectStore(tmp_path / "empty")
    service = backups.LibraryBackups(store.path)
    assert not store.path.exists()
    assert service.overview().state == "Waiting for a project"
    assert not store.path.exists()
    ProjectSession(store, two_stage()).record(two_stage())
    snap = service.backup()
    restarted = backups.LibraryBackups(store.path)
    assert restarted.overview().entries[0][0] == snap
    assert restarted.overview().eligible_at is not None
