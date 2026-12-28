import sqlite3
import zlib

import pytest

from circuforge.desktop.project_store import ProjectSession, ProjectStore
from circuforge.domain.pcb_revisions import BoardState, BoardVersion
from circuforge.domain.schematic import two_stage
from circuforge.portable import EditTimeline, MAX_TIMELINE


def _edits(cursor=1):
    states = tuple(BoardVersion(two_stage().edit("R1", value=v), BoardState()) for v in ("2k", "3k", "4k"))
    return EditTimeline(cursor=cursor, states=states)


def test_original_schema_and_checkpoint_upgrade(tmp_path):
    store = ProjectStore(tmp_path)
    history = _edits()
    with sqlite3.connect(store.path) as db:
        db.execute("CREATE TABLE versions(id INTEGER PRIMARY KEY, project TEXT, name TEXT, kind TEXT,"
                   "created TEXT DEFAULT CURRENT_TIMESTAMP, drawing TEXT, board TEXT)")
        db.execute("INSERT INTO versions(project,name,kind,drawing) VALUES('old','RC','Opened',?)",
                   (history.states[0].sheet.model_dump_json(),))
    old, = store.list_versions()
    assert store.load_timeline(old.number, store.load_board(old.number)) is None
    session = ProjectSession(store, history.states[0].sheet, revision=old)
    saved = session.record(history.current.sheet, "Checkpoint", timeline=history)
    assert store.load_timeline(saved.number, store.load_board(saved.number)) == history
    assert store.load_board(old.number) == history.states[0]


def test_independent_history_after_simultaneous_edits(tmp_path):
    store = ProjectStore(tmp_path)
    start = _edits()
    session = ProjectSession(store, start.current.sheet)
    revision = session.record(start.current.sheet, timeline=start)
    other = ProjectSession(store, start.current.sheet, revision=revision)
    for window, cursor in ((session, 2), (other, 0)):
        edits = _edits(cursor)
        window.record(edits.current.sheet, timeline=edits)
    assert other.project != session.project
    for number, expected in ((revision.number, start), (session.last, _edits(2)), (other.last, _edits(0))):
        assert store.load_timeline(number, store.load_board(number)) == expected
    with pytest.raises(ValueError, match="does not match"):
        session.record(start.current.sheet, timeline=_edits(2))
    assert store.load_board(session.last) == start.states[2]


@pytest.mark.parametrize("corruption", [
    "empty", "truncated", "extra", "oversize", "mismatch", "wrong type", "bad cursor",
])
def test_recovery_rejects_damaged_history_without_losing_drawing(tmp_path, corruption):
    store = ProjectStore(tmp_path)
    edits = _edits()
    session = ProjectSession(store, edits.current.sheet)
    saved = session.record(edits.current.sheet, timeline=edits)
    with store.connection() as db:
        packed, = db.execute("SELECT timeline FROM versions WHERE id=?", (saved.number,)).fetchone()
        if corruption == "empty":
            packed = b""
        elif corruption == "truncated":
            packed = packed[:-1]
        elif corruption == "extra":
            packed += b"unexpected"
        elif corruption == "oversize":
            packed = zlib.compress(b"x" * (MAX_TIMELINE + 1))
        elif corruption == "mismatch":
            packed = zlib.compress(_edits(0).model_dump_json().encode())
        elif corruption == "wrong type":
            packed = "wrong type"
        else:
            packed = zlib.compress(edits.model_copy(update={"cursor": 3}).model_dump_json().encode())
        db.execute("UPDATE versions SET timeline=? WHERE id=?", (packed, saved.number))
    assert store.load_board(saved.number) == edits.current
    with pytest.raises(ValueError):
        store.load_timeline(saved.number, edits.current)


def test_history_write_failure_does_not_change_the_last_commit(tmp_path):
    store = ProjectStore(tmp_path)
    edits = _edits()
    session = ProjectSession(store, edits.current.sheet)
    saved = session.record(edits.current.sheet, timeline=edits)
    with store.connection() as db:
        db.execute("""CREATE TRIGGER no_space AFTER INSERT ON versions
                   WHEN NEW.timeline IS NOT NULL BEGIN SELECT RAISE(ABORT,'full'); END""")
    with pytest.raises(sqlite3.Error, match="full"):
        session.record(edits.states[2].sheet, timeline=_edits(2))
    assert store.list_versions() == [saved] and session.last == saved.number
    assert store.load_timeline(saved.number, store.load_board(saved.number)) == edits


def test_revisions_are_durable_and_auto_history_bounded(tmp_path):
    store = ProjectStore(tmp_path)
    original = two_stage()
    session = ProjectSession(store, original)
    session.record(original, "Checkpoint", "Filter 1")
    pinned = session.last
    for i in range(55):
        session.record(original.edit("R1", value=str(100+i)))
    versions = ProjectStore(tmp_path).list_versions(session.project)
    assert len(versions) == 51 and versions[-1].number == pinned
    assert store.load(pinned) == original
    assert store.load(versions[0].number) == original.edit("R1", value="154")
    assert store.load(versions[-2].number) == original.edit("R1", value="105")


def test_concurrent_editors_fork_from_their_own_snapshot(tmp_path):
    store = ProjectStore(tmp_path)
    sheet = two_stage()
    initial = ProjectSession(store, sheet)
    initial.record(sheet, "Checkpoint")
    latest, = store.list_versions()
    a = ProjectSession(store, sheet, revision=latest)
    b = ProjectSession(store, sheet, revision=latest)
    a.record(sheet.edit("R1", value="330"))
    b.record(sheet.edit("C1", value="47n"))
    assert a.project == initial.project != b.project
    assert store.load(a.last) == sheet.edit("R1", value="330")
    assert store.load(b.last) == sheet.edit("C1", value="47n")
    assert store.load(store.list_versions(b.project)[-1].number) == sheet


def test_invalid_version_does_not_hide_previous_work(tmp_path):
    store = ProjectStore(tmp_path)
    sheet = two_stage()
    session = ProjectSession(store, sheet)
    session.record(sheet, "Checkpoint")
    saved = session.last
    session.record(sheet.edit("R2", value="5k"))
    with store.connection() as db:
        db.execute("UPDATE versions SET drawing=? WHERE id=?", ("bad JSON", session.last))
    with pytest.raises(ValueError):
        store.load(session.last)
    assert store.load(saved) == sheet
    with pytest.raises(ValueError):
        session.record(sheet, name="  ")


def test_recovery_after_process_exit_without_cleanup(tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys

    from circuforge.domain.schematic import Schematic

    source = Path(__file__).resolve().parents[2] / "examples/named-parallel-32.json"
    code = """
import os, sys
from pathlib import Path
from circuforge.domain.schematic import Schematic
from circuforge.desktop.project_store import ProjectStore, ProjectSession

initial = Schematic.load(Path(sys.argv[1]))
session = ProjectSession(ProjectStore(Path(sys.argv[2])), initial)
session.record(initial.edit("C15", value="220n"))
os._exit(17)
"""
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[2] / "src"))
    result = subprocess.run([sys.executable, "-c", code, str(source), str(tmp_path)],
                            timeout=30, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert result.returncode == 17
    store = ProjectStore(tmp_path)
    latest, = store.list_versions()
    assert store.load(latest.number) == Schematic.load(source).edit("C15", value="220n")


def test_transaction_failure_rolls_back_original_and_new_revision(tmp_path):
    store = ProjectStore(tmp_path)
    with store.connection() as db:
        db.execute("""CREATE TRIGGER fail BEFORE INSERT ON versions
                   WHEN NEW.kind='Autosave' BEGIN SELECT RAISE(ABORT,'full'); END""")
    session = ProjectSession(store, two_stage())
    with pytest.raises(sqlite3.Error):
        session.record(two_stage().edit("R2", value="2k"))
    assert session.last is None
    assert not store.list_versions()
