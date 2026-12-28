"""Select routed geometry, never a replacement autoroute."""
from dataclasses import replace
from itertools import combinations
from pathlib import Path
import sqlite3

import pytest

from circuforge.desktop.project_store import ProjectSession, ProjectStore
from circuforge.domain.pcb_completion import completion_trials
from circuforge.domain.pcb_revisions import (
    BoardState, BoardVersion, compare_boards, restore_board, validate_copper,
)
from circuforge.domain.schematic import two_stage
from circuforge.domain.schematic_router import RoutingOptions, route_schematic
from circuforge.portable import load_project, save_project
from circuforge.synthesis.fabrication import schematic_files
from circuforge.synthesis.kicad_board import export_schematic_board


@pytest.fixture(scope="module")
def boards():
    project = load_project(Path(__file__).parents[2] / "examples/portable-history.cforge")
    sheet = project.sheet
    def routed(sheet, opt):
        return BoardVersion(sheet, BoardState(options=opt, route=route_schematic(sheet, opt)))
    return (project, routed(sheet, project.options), routed(sheet, RoutingOptions(True, False, 500)),
            routed(two_stage(), project.options))


def test_completion_for_either_stitch_is_minimal(boards):
    _, source, base, _ = boards
    changes = compare_boards(base, source)
    for via in (c for c in changes if c.field == "Via"):
        trials = list(completion_trials(base, source, [via]))
        assert len(trials) <= 255 and not any(trials[:-1])
        extra = trials[-1]
        assert sorted(c.field for c in extra) == ["F.Cu"] * 3 + ["Stitching"]
        result = restore_board(base, source, [via, *extra])
        assert result.board.route.stitches == 1
        assert set(compare_boards(base, result)) == {via, *extra}
        for size in range(4):
            for subset in combinations([c for c in changes if c != via], size):
                with pytest.raises(ValueError):
                    restore_board(base, source, [via, *subset])


def test_completion_groups_routed_rotation_in_both_directions(boards):
    _, a, _, b = boards
    for base, source in ((a, b), (b, a)):
        changes = compare_boards(base, source)
        angle = next(c for c in changes if c.field == "Rotation")
        trials = list(completion_trials(base, source, [angle]))
        assert len(trials) <= 3
        assert set(trials[-1]) == set(changes) - {angle}
        result = restore_board(base, source, [angle, *trials[-1]])
        assert result.board == source.board
        assert result.sheet.wires == base.sheet.wires


def test_completion_rejects_stale_or_empty_and_leaves_valid_selection_alone(boards):
    _, base, source, _ = boards
    via = next(c for c in compare_boards(base, source) if c.field == "Via")
    assert list(completion_trials(base, source, [via])) == []
    for selection in ([], [via]):
        with pytest.raises(ValueError, match="current comparison"):
            list(completion_trials(source, base, selection))


def test_completion_never_suggests_erasing_all_routes(boards):
    _, base, _, other = boards
    blank = BoardVersion(other.sheet, BoardState())
    angle = next(c for c in compare_boards(base, blank) if c.field == "Rotation")
    with pytest.raises(ValueError):
        restore_board(base, blank, [angle])
    assert list(completion_trials(base, blank, [angle])) == []


def test_restore_pose_and_both_layers(boards):
    _, base, _, source = boards
    changes = compare_boards(base, source)
    assert {c.field for c in changes} == {"XY mm", "Rotation", "F.Cu", "B.Cu", "Via"}
    for field in ("Rotation", "XY mm"):
        one = [c for c in changes if c.field == field]
        with pytest.raises(ValueError):
            restore_board(base, source, one)
        result = restore_board(base, source, one, placement_only=True)
        assert not result.board.route
        assert [c.field for c in compare_boards(base, result) if not c.net] == [field]
    restored = restore_board(base, source, changes)
    assert not compare_boards(restored, source)
    assert restored.board == source.board and restored.sheet.wires == base.sheet.wires
    assert restored.sheet.parts[2].cell == base.sheet.parts[2].cell
    assert restored.sheet.parts[2].position_mm == source.sheet.parts[2].position_mm
    assert base.sheet.parts[2].pcb.rotation_deg == 90
    for link in (c for c in changes if c.field == "Via"):
        with pytest.raises(ValueError):
            restore_board(base, source, [link])


def test_mix_one_stitch_history_export_and_reopen(boards, tmp_path):
    project, base, source, _ = boards
    change = next(c for c in compare_boards(base, source) if c.field == "Via")
    mixed = restore_board(base, source, [change])
    assert compare_boards(base, mixed) == (change,)
    route = mixed.board.route
    assert route.stitches == 1 and len(route.vias) == 2
    store = ProjectStore(tmp_path)
    session = ProjectSession(store, base.sheet, board=base.board)
    session.record(mixed.sheet, "Checkpoint", board=mixed.board)
    old, new = session.versions()
    assert old.board == base.board and new.board == mixed.board
    assert store.load_board(session.last) == mixed
    archive = tmp_path / "hybrid.cforge"
    save_project(replace(project, copper=route, history=(old, new)), archive)
    reopened = load_project(archive)
    assert reopened.copper == route and reopened.history == (old, new)
    assert reopened.copper != route_schematic(mixed.sheet, mixed.board.options)
    board = tmp_path / "edited.kicad_pcb"
    export_schematic_board(mixed.sheet, board, options=mixed.board.options, route=route, routed=True)
    data = board.read_text("utf-8")
    assert data.count("(via ") == 2 and data.count("(segment ") == len(route.traces)
    assert "(via (at 37.25 35.5)" not in data
    files = schematic_files(mixed.sheet, mixed.board.options, route)
    original = schematic_files(mixed.sheet, mixed.board.options)
    drill, = [k for k in files if k.endswith(".drl")]
    assert files[drill] != original[drill]


def test_select_ground_tracks_without_changing_options(boards):
    _, base, source, _ = boards
    changes = [c for c in compare_boards(base, source) if c.net == "GND"]
    mixed = restore_board(base, source, changes)
    assert set(compare_boards(base, mixed)) == set(changes)
    assert mixed.board.options == base.board.options
    assert mixed.board.route.stitches == 0
    with pytest.raises(ValueError):
        restore_board(base, source, [next(c for c in changes if c.field == "F.Cu")])
    with pytest.raises(ValueError, match="again"):
        restore_board(source, base, changes)


def test_cannot_keep_unsplit_track_over_ground_stitch(boards):
    _, base, source, _ = boards
    addition = next(c for c in compare_boards(base, source) if c.action == "Add" and c.net == "GND")
    with pytest.raises(ValueError, match="Overlapping GND"):
        restore_board(base, source, [addition])
    with pytest.raises(ValueError, match="Overlapping GND"):
        restore_board(source, base, [c for c in compare_boards(source, base) if c.action == "Add"
                                     and c.field == "F.Cu"])


def test_route_identity_is_geometric_and_invalid_data_is_blocked(boards):
    _, base, _, _ = boards
    r = base.board.route
    t, *others = r.traces
    swapped = replace(r, traces=(*others, replace(t, key="reverse", start=t.end, end=t.start)))
    assert not compare_boards(base, BoardVersion(base.sheet, BoardState(options=base.board.options, route=swapped)))
    for route in (replace(r, plane=()), replace(r, stitches=99), replace(r, traces=tuple(others)),
                  replace(r, vias=(replace(r.vias[0], drill_mm=.7), *r.vias[1:])),
                  replace(r, traces=(replace(t, net="phantom"), *others)),
                  replace(r, traces=(replace(t, start=(2.111, 3.)), *others))):
        with pytest.raises(ValueError):
            validate_copper(base.sheet, base.board.options, route)


@pytest.mark.parametrize("reverse", [False, True])
def test_all_stitch_selections_preserve_exact_deltas(reverse):
    project = load_project(Path(__file__).parents[2] / "examples/compare-pcb.cforge")
    versions = [BoardVersion(v.drawing, v.board) for v in project.history[-2:]]
    start, source = versions[::-1] if reverse else versions
    changes = compare_boards(start, source)
    assert len(changes) == 9
    accepted = 0
    for count in range(len(changes)+1):
        for chosen in combinations(changes, count):
            try:
                result = restore_board(start, source, chosen)
            except ValueError as exc:
                assert str(exc).startswith(("Overlapping GND", "Select the stitching", "Ground stitch", "GND"))
                continue
            assert set(compare_boards(start, result)) == set(chosen)
            assert set(compare_boards(result, source)) == set(changes) - set(chosen)
            accepted += 1
    # Without stitching each of two runs may be split or unsplit. With
    # stitching each split run can also have a via attached.
    assert accepted == 2**2 + 3**2


def test_old_database_keeps_placements_without_inventing_copper(tmp_path):
    store = ProjectStore(tmp_path)
    with sqlite3.connect(store.path) as db:
        db.execute("CREATE TABLE versions(id INTEGER PRIMARY KEY, project TEXT, name TEXT, kind TEXT,"
                   "created TEXT DEFAULT CURRENT_TIMESTAMP, drawing TEXT)")
        db.execute("INSERT INTO versions(project,name,kind,drawing) VALUES('a','Filter','Opened',?)",
                   (two_stage().model_dump_json(),))
    assert store.load_board(1) == BoardVersion(two_stage(), BoardState())
    with store.connection() as db:
        db.execute("UPDATE versions SET board='{' WHERE id=1")
    with pytest.raises(ValueError):
        store.load_board(1)
