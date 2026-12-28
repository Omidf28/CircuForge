"""Cross-view regressions using the existing withdrawn editor fixtures."""
from pathlib import Path

import pytest

from circuforge.domain.rc_router import route_layout
from circuforge.synthesis.kicad_board import export_schematic_board
from tests.gui.board_placement_checks import _route_mouse, board_scene
from tests.gui.schematic_ac_checks import desktop, interpreter


def test_history_panel_direct_jump_and_branch(desktop, monkeypatch):
    app, _, _ = desktop
    path = Path(__file__).parents[2] / "examples/compare-pcb.cforge"
    assert app.open_portable(path, pytest.fail)
    editor = app._board_editors[-1]
    panel = editor.history_panel
    panel.open()
    first = editor.snapshot()
    editor.preview(0)
    board = editor.board
    board.ref.set("R2")
    board.refresh()
    board.rotate()
    board.back.invoke()
    editor.change(editor.sheet.edit, "R1", value="3k")
    editor.change(editor.sheet.remove, editor.sheet.wires[0])
    latest = editor.snapshot()
    tree = panel.tree
    assert tree.get_children() == ("0", "1", "2", "3")
    assert "Rotate footprint" in tree.set("1", "edit")
    assert "Set R1" in tree.set("2", "edit")
    assert "Disconnect" in tree.set("3", "edit")
    count = len(editor.session.versions())
    monkeypatch.setattr(tree, "identify_row", lambda y: "0")
    from types import SimpleNamespace
    assert panel.click(SimpleNamespace(y=15)) == "break"
    assert editor.snapshot() == first and len(editor.redo) == 3
    assert len(editor.session.versions()) == count + 1
    assert tree.selection() == ("0",) and "future" in tree.item("3", "tags")
    panel.choose("3")
    assert editor.snapshot() == latest
    editor.select("R1")
    editor.value.set("4k")
    panel.choose("0")
    assert "Apply" in panel.hint.cget("text") and editor.snapshot() == latest
    editor.cancel()
    panel.choose("1")
    editor.change(editor.sheet.edit, "R1", value="5k")
    assert not editor.redo and tree.get_children() == ("0", "1", "2")
    assert "5k" in tree.set("2", "edit")
    panel.window.destroy()
    editor.history_buttons["undo"].invoke()
    panel.open()
    assert panel.tree.selection() == ("1",)


def test_reference_panel_preserves_draft(board_scene, monkeypatch):
    editor, view, _ = board_scene
    import tkinter as tk
    original = tk.Toplevel
    def hidden(parent):
        window = original(parent)
        window.withdraw()
        return window
    monkeypatch.setattr(tk, "Toplevel", hidden)
    panel = editor.history_panel
    panel.open()
    first = editor.layout
    _, click = _route_mouse(editor, monkeypatch)
    click(26, 15.95)
    click(23, 18)
    editor.router.via()
    click(7, 14.08)
    routed = editor.layout
    assert "vias" in panel.tree.set("1", "edit")
    click(26, 15.95)
    panel.choose("0")
    assert editor.router.path and editor.layout == routed
    editor.router.cancel()
    panel.choose("0")
    assert editor.layout == view.layout == first
    panel.choose("1")
    assert editor.layout == view.layout == routed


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
