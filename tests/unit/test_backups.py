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
