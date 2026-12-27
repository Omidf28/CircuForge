import sqlite3

import pytest

from circuforge.desktop.project_store import ProjectSession, ProjectStore
from circuforge.domain.schematic import two_stage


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
