"""Cross-view regressions using the existing withdrawn editor fixtures."""
from pathlib import Path

import pytest

from circuforge.domain.rc_router import route_layout
from circuforge.synthesis.kicad_board import export_schematic_board
from tests.gui.board_placement_checks import _route_mouse, board_scene
from tests.gui.schematic_ac_checks import desktop, interpreter


def test_two_via_stroke_steps_and_branch(board_scene, monkeypatch):
    editor, view, _ = board_scene
    router = editor.router
    original = editor.layout
    _, click = _route_mouse(editor, monkeypatch)
    router.smart.set(True)
    click(26, 15.95)

    def draft():
        return (tuple(router.path), tuple(router.via_indices), tuple(router.steps),
                router.layer, router.base)

    stages = [draft()]
    for action in (lambda: click(23, 18), router.via, lambda: click(11, 18), router.via):
        action()
        stages.append(draft())
    for _ in range(5):
        for expected in reversed(stages[:-1]):
            editor.undo_button.invoke()
            assert draft() == expected
        for expected in stages[1:]:
            editor.redo_button.invoke()
            assert draft() == expected
    assert editor.layout == original
    click(7, 14.08)
    saved = editor.layout
    assert not route_layout(saved).error
    assert saved.copper.vias == (("GND", (23, 18)), ("GND", (11, 18)))
    assert len(editor._undo) == 1
    editor.undo()
    assert editor.layout == view.layout == original
    editor.redo()
    assert editor.layout == view.layout == saved

    click(26, 15.95)
    click(23, 18)
    router.via()
    editor.undo()
    assert router.redo_steps
    click(21, 18)
    assert not router.redo_steps
    router.cancel()
    assert saved == editor.layout and not editor._redo


def test_unified_history_rebuilds_assembly_artwork_and_export(desktop, tmp_path):
    app, _, _ = desktop
    path = Path(__file__).parents[2] / "examples/compare-pcb.cforge"
    assert app.open_portable(path, pytest.fail)
    editor = app._board_editors[-1]
    before = editor.snapshot()
    assert len(before.board.route.vias) == 3 and len(before.board.route.traces) == 24
    editor.preview(0)
    board = editor.board
    board.ref.set("R2")
    board.refresh()
    board.rotate()
    rotated = editor.snapshot()
    assert rotated.sheet != before.sheet and not editor.copper_route
    board.back.invoke()
    editor.change(editor.sheet.edit, "R1", value="3k")
    assert len(editor.undo) == 2
    editor.history_buttons["undo"].invoke()
    assert editor.snapshot() == rotated
    editor.history_buttons["undo"].invoke()
    assert editor.snapshot() == before
    editor.preview(1)
    board.render()

    def materials():
        return {c.get_label() for c in board.axes.collections}

    copper = {"Via F.Cu VOUT", "B.Cu GND plane"}
    assert copper <= materials()
    board.history_buttons["redo"].invoke()
    assert editor.snapshot() == rotated and not copper & materials()
    board.history_buttons["undo"].invoke()
    assert copper <= materials()
    board.tabs.select(board.artwork)
    board.refresh()
    films = board.gerber.films
    assert len(films) == 7
    board.clear.invoke()
    assert not board.gerber.films and not editor.redo
    board.history_buttons["undo"].invoke()
    assert board.gerber.films == films and editor.snapshot() == before

    def export(version, filename):
        target = tmp_path / filename
        export_schematic_board(version.sheet, target, routed=True, options=version.board.options,
                               route=version.board.route)
        return target.read_bytes()

    assert export(before, "prior.kicad_pcb") == export(editor.snapshot(), "after.kicad_pcb")
    assert app.open_portable(path, pytest.fail)
    other = app._board_editors[-1]
    assert not other.undo and not other.redo
    editor.history_buttons["redo"].invoke()
    assert not editor.copper_route and other.snapshot() == before
    assert len(other.session.versions()) == 4
