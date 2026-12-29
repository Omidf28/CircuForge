"""Independent storage, pruning and integrity checks for instrument recovery."""
from dataclasses import replace
from pathlib import Path
import sqlite3

import numpy as np
import pytest

from circuforge.desktop.measurement_store import InstrumentSettings, Instruments
from circuforge.desktop.project_store import ProjectSession, ProjectStore
from circuforge.portable import load_project, save_project


SAMPLE = Path(__file__).resolve().parents[2] / "examples/portable-history.cforge"


def instruments(project):
    return Instruments(InstrumentSettings(active=project.active, presets=project.settings,
                                           thermal=project.thermal), project.results)


def test_all_captures_round_trip_without_simulator(tmp_path, monkeypatch):
    monkeypatch.setenv("CIRCUFORGE_NGSPICE", "absent.exe")
    project = load_project(SAMPLE)
    store = ProjectStore(tmp_path)
    session = ProjectSession(store, project.sheet)
    data = instruments(project)
    session.import_versions(project.history, instruments=data)
    loaded, damaged = ProjectStore(tmp_path).load_instruments(session.last, project.sheet)
    assert not damaged and loaded.settings == data.settings
    assert set(loaded.results) == {"AC", "Meter", "Transient"}
    old = store.list_versions(session.project)[-1]
    old_sheet = store.load(old.number)
    assert store.load_instruments(old.number, old_sheet) == (None, ())
    assert old_sheet == project.history[0].drawing
    copy = tmp_path / "restored.cforge"
    save_project(replace(project, results=loaded.results, thermal=loaded.settings.thermal,
                         settings=loaded.settings.presets, active=loaded.settings.active), copy)
    assert copy.read_bytes().split() == SAMPLE.read_bytes().split()


def test_identical_results_shared_and_pruned_only_after_last_reference(tmp_path):
    project = load_project(SAMPLE)
    store = ProjectStore(tmp_path)
    session = ProjectSession(store, project.sheet)
    data = instruments(project)
    checkpoint = session.record(project.sheet, "Checkpoint", instruments=replace(
        data, results={"AC": project.results["AC"]}))
    for _ in range(10):
        session.record(project.sheet, instruments=data)
    with store.connection() as db:
        assert db.execute("SELECT count(*) FROM captures").fetchone() == (3,)
        assert db.execute("SELECT count(*) FROM revision_captures").fetchone() == (31,)
    for _ in range(50):
        session.record(project.sheet, instruments=replace(data, results={}))
    with store.connection() as db:
        assert db.execute("SELECT count(*) FROM instruments").fetchone() == (51,)
        assert db.execute("SELECT count(*) FROM captures").fetchone() == (1,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    saved, damaged = store.load_instruments(checkpoint.number, project.sheet)
    assert set(saved.results) == {"AC"} and not damaged
    # A cache hit cannot refer to pruned rows.
    session.record(project.sheet, instruments=data)
    restored, damaged = store.load_instruments(session.last, project.sheet)
    assert len(restored.results) == 3 and not damaged


def test_failed_write_rolls_back_samples_and_keeps_previous_version(tmp_path):
    project = load_project(SAMPLE)
    store = ProjectStore(tmp_path)
    session = ProjectSession(store, project.sheet)
    first = session.record(project.sheet, "Checkpoint")
    with store.connection() as db:
        db.execute("""CREATE TRIGGER fail_meter AFTER INSERT ON revision_captures
                   WHEN NEW.mode='Meter' BEGIN SELECT RAISE(ABORT,'full'); END""")
    with pytest.raises(sqlite3.Error, match="full"):
        session.record(project.sheet, instruments=instruments(project))
    assert session.last == first.number and store.list_versions() == [first]
    with store.connection() as db:
        for table in ("instruments", "revision_captures", "captures"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
        db.execute("DROP TRIGGER fail_meter")
    session.record(project.sheet, instruments=instruments(project))
    saved, damaged = store.load_instruments(session.last, project.sheet)
    assert not damaged and len(saved.results) == 3


@pytest.mark.parametrize("damage", ["wrong-mode", "truncated", "digest"])
def test_bad_sample_cannot_hide_other_instruments(tmp_path, damage):
    project = load_project(SAMPLE)
    store = ProjectStore(tmp_path)
    session = ProjectSession(store, project.sheet)
    session.record(project.sheet, instruments=instruments(project))
    with store.connection() as db:
        if damage == "wrong-mode":
            db.execute("""UPDATE revision_captures SET digest=(
                          SELECT digest FROM revision_captures WHERE mode='Transient') WHERE mode='Meter'""")
        else:
            key, = db.execute("SELECT digest FROM revision_captures WHERE mode='Meter'").fetchone()
            payload, = db.execute("SELECT payload FROM captures WHERE digest=?", (key,)).fetchone()
            data = payload[:-1] if damage == "truncated" else payload[:-1] + bytes([payload[-1] ^ 1])
            db.execute("UPDATE captures SET payload=? WHERE digest=?", (data, key))
    loaded, damaged = store.load_instruments(session.last, project.sheet)
    assert damaged == ("Meter",) and set(loaded.results) == {"AC", "Transient"}
    np.testing.assert_array_equal(loaded.results["Transient"].vout, project.results["Transient"].vout)
    assert store.load(session.last) == project.sheet
    fresh = load_project(SAMPLE)
    session.record(fresh.sheet, instruments=instruments(fresh))
    fixed, damaged = store.load_instruments(session.last, fresh.sheet)
    assert len(fixed.results) == 3 and not damaged


def test_unreadable_settings_leave_recordings_available(tmp_path):
    project = load_project(SAMPLE)
    store = ProjectStore(tmp_path)
    session = ProjectSession(store, project.sheet)
    session.record(project.sheet, instruments=instruments(project))
    with store.connection() as db:
        db.execute("UPDATE instruments SET settings=?", (b"invalid",))
    saved, damaged = store.load_instruments(session.last, project.sheet)
    assert damaged == ("settings",) and len(saved.results) == 3
    assert saved.settings.thermal.ambient_c == 25


def test_presets_are_validated():
    project = load_project(SAMPLE)
    with pytest.raises(ValueError, match="Incomplete"):
        InstrumentSettings(active="Pulse", presets=project.settings[::-1], thermal=project.thermal)
