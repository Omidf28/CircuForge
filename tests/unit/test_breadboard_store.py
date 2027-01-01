"""The board draft must live and retire with the same SQLite revision."""
from pathlib import Path
import sqlite3
import zlib

import numpy as np
import pytest

from circuforge.desktop.backups import LibraryBackups
from circuforge.desktop.breadboard_store import Bench
from circuforge.desktop.project_store import ProjectSession, ProjectStore
from circuforge.domain.breadboard import Breadboard
from circuforge.domain.breadboard_file import BreadboardFile
from circuforge.domain.schematic import Schematic
from circuforge.portable import MAX_TIMELINE, load_project


@pytest.fixture
def lab(tmp_path):
    project = load_project(Path(__file__).parents[2] / "examples/portable-history.cforge")
    board = Breadboard(project.sheet)
    draft = BreadboardFile.capture(board, origin=project.sheet)
    session = ProjectSession(ProjectStore(tmp_path), project.sheet)
    return session, project, Bench(draft, project.results["Meter"])


def test_import_backup_and_independent_meter(lab):
    session, project, bench = lab
    store = session.store
    session.import_versions(project.history, bench=bench)
    number = session.last
    backup = LibraryBackups(store.path)
    path = backup.backup()
    with store.connection() as db:
        db.execute("UPDATE captures SET payload=x'00'")
    loaded, damaged = store.load_bench(number)
    assert damaged and loaded.draft == bench.draft and loaded.capture is None
    backup.restore(path)
    loaded, damaged = store.load_bench(number)
    assert not damaged and loaded.draft == bench.draft
    np.testing.assert_array_equal(loaded.capture.voltage("J1.2"), bench.capture.voltage("J1.2"))


def test_shared_traces_and_revision_pruning(lab):
    session, project, bench = lab
    store = session.store
    for _ in range(52):
        session.record(project.sheet, bench=bench)
    with store.connection() as db:
        assert db.execute("SELECT count(*) FROM breadboards").fetchone() == (50,)
        assert db.execute("SELECT count(*) FROM captures").fetchone() == (1,)
    for _ in range(50):
        session.record(project.sheet, bench=Bench(bench.draft))
    with store.connection() as db:
        assert db.execute("SELECT count(*) FROM captures").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM breadboards").fetchone() == (50,)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


def test_atomic_mismatch_and_legacy_revision(lab):
    session, project, bench = lab
    previous = session.record(project.sheet)
    assert session.store.load_bench(previous.number) == (None, False)
    changed = Bench(BreadboardFile.capture(Breadboard.blank()), bench.capture)
    with pytest.raises(ValueError, match="Outdated"):
        session.record(Schematic(), bench=changed)
    assert session.store.list_versions() == [previous]
    assert session.last == previous.number


@pytest.mark.parametrize("invalid", [b"broken", zlib.compress(b"xyz") + b"trailing",
                                      zlib.compress(b"0" * (MAX_TIMELINE + 1))])
def test_damaged_draft_keeps_schematic_and_previous_revision(lab, invalid):
    session, project, bench = lab
    first = session.record(project.sheet, bench=bench)
    last = session.record(project.sheet, bench=bench)
    with session.store.connection() as db:
        db.execute("UPDATE breadboards SET draft=? WHERE revision=?", (invalid, last.number))
    with pytest.raises(ValueError):
        session.store.load_bench(last.number)
    assert session.store.load(last.number) == project.sheet
    assert session.store.load_bench(first.number)[0].draft == bench.draft


def test_failed_write_does_not_poison_capture_cache(lab):
    session, project, bench = lab
    store = session.store
    with store.connection() as db:
        db.execute("""CREATE TRIGGER reject_draft AFTER INSERT ON breadboards
                      BEGIN SELECT RAISE(ABORT,'disk full'); END""")
    with pytest.raises(sqlite3.Error):
        session.record(project.sheet, bench=bench)
    assert session.last is None and not store.list_versions()
    with store.connection() as db:
        assert db.execute("SELECT count(*) FROM captures").fetchone() == (0,)
        db.execute("DROP TRIGGER reject_draft")
    saved = session.record(project.sheet, bench=bench)
    loaded, damaged = store.load_bench(saved.number)
    assert not damaged and loaded.capture is not None
