"""Exercise editor callbacks on withdrawn Tk widgets without OS input."""
from types import SimpleNamespace
import tkinter as tk
import time
from pathlib import Path

import pytest

from circuforge.desktop import schematic_editor as ui
from circuforge.domain.schematic import Pose, Schematic, two_stage


@pytest.fixture
def editor():
    root = tk.Tk()
    root.withdraw()
    try:
        frame = ui.build_schematic_editor(root)
        root.update_idletasks()
        assert not root.winfo_ismapped()
        yield frame
    finally:
        root.destroy()


def point(x, y):
    return SimpleNamespace(x=x, y=y)


def pin(editor, name):
    x, y, u, v = editor.canvas.coords("pin:" + name)
    return point(int((x + u) / 2), int((y + v) / 2))


def test_draw_from_blank_export_and_reopen(editor, monkeypatch, tmp_path):
    editor.replace(Schematic())
    for i, kind in enumerate(("J", "C", "R")):
        editor.arm(kind)
        editor.press(point(ui.W * i + 72, 56))
    for a, b in (("J1.1", "C1.1"), ("C1.2", "R1.1"), ("R1.1", "J1.2"), ("R1.2", "J1.3")):
        editor.press(pin(editor, a))
        assert editor.pending == a
        editor.press(pin(editor, b))
    assert editor.sheet.nets()["C1.2"] == "VOUT"
    assert editor.sheet.nets()["R1.2"] == "GND"
    editor.press(point(216, 56))
    editor.motion(point(216, 170))
    editor.release(point(216, 170))
    assert editor.sheet.parts[1].cell == (1, 1)
    editor.value.set("47n")
    editor.apply_value()
    pcb = tmp_path / "highpass.kicad_pcb"
    draft = tmp_path / "highpass.json"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: str(pcb))
    editor.export()
    assert '(property "Value" "47n"' in pcb.read_text()
    assert '(at 21 21 0)' in pcb.read_text()
    assert editor.saved != editor.sheet
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: str(draft))
    editor.save()
    assert editor.confirm_leave()
    editor.replace(Schematic())
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **kw: str(draft))
    editor.open()
    assert editor.sheet == Schematic.load(draft)


def test_edit_guards_and_history(editor, monkeypatch):
    editor.select("R2")
    editor.value.set("2.2u")
    editor.apply_value()
    assert editor.sheet == two_stage()
    editor.remove()
    assert len(editor.sheet.parts) == 4
    editor.history(editor.undo, editor.redo)
    assert editor.sheet == two_stage()
    editor.history(editor.redo, editor.undo)
    assert len(editor.sheet.parts) == 4
    monkeypatch.setattr(ui.messagebox, "askyesno", lambda *args, **kw: False)
    editor.close()
    assert editor.winfo_exists()
    editor.replace(Schematic())
    assert len(editor.sheet.parts) == 4


def test_delete_wire_and_block_incomplete_export(editor, monkeypatch):
    editor.listing.selection_set(0)
    editor.pick_wire(None)
    editor.remove()
    assert len(editor.sheet.wires) == 6
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: pytest.fail("invalid export"))
    editor.export()
    assert "Connect" in editor.notice.get()


def test_preview_uses_real_pin_offsets(editor):
    canvas = ui.tk.Canvas(editor)
    ui.draw_board(canvas, editor.sheet, editor.sheet.nets())
    tracks = canvas.find_withtag("airwire")
    assert len(tracks) == 7
    assert canvas.coords(tracks[0]) == pytest.approx([78, 15+18.46*9, 15+20.0875*9, 78])


def test_linked_board_drag_rotate_and_render(editor, monkeypatch, tmp_path):
    original = tk.Toplevel

    def hidden(*args, **kwargs):
        window = original(*args, **kwargs)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", hidden)
    editor.preview()
    board = editor.board
    board.press(point(456, 78))
    assert board.ref.get() == "R2"
    board.motion(point(411, 168))
    board.release(point(411, 168))
    assert board.part.position_mm == (44, 17)
    board.rotate()
    assert board.part.footprint.rotation_deg == 90
    assert board.canvas.coords(board.canvas.find_withtag("airwire")[1])[-2:] == pytest.approx(
        [411, 168 - .9125*9])
    board.x.set("21")
    board.y.set("7")
    board.apply()
    assert "overlaps" in board.status.get() and board.part.position_mm == (44, 17)
    board.tabs.select(board.solid)
    board.update_idletasks()
    board.render()
    board.figure_canvas.draw()
    assert not board.window.winfo_ismapped()
    labels = {c.get_label() for c in board.axes.collections}
    assert {"J1 package", "J1 tails", "R1 package", "R2 package", "C1 package", "C2 package"} <= labels
    board.view((90, -90))
    editor.history(editor.undo, editor.redo)
    assert board.part.footprint.rotation_deg == 0
    assert board.axes.elev == 90
    editor.history(editor.redo, editor.undo)
    assert board.part.footprint.rotation_deg == 90
    path = tmp_path / "rotated.kicad_pcb"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: str(path))
    editor.export()
    assert "(at 44 17 -90)" in path.read_text()
    board.window.destroy()
    editor.refresh()


def test_route_preview_export_and_edit(editor, monkeypatch, tmp_path):
    editor.replace(Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json"))
    window = tk.Toplevel(editor.window)
    window.withdraw()
    board = editor.board = ui.SheetBoard(window, editor)

    def run():
        board.auto.invoke()
        deadline = time.monotonic()+8
        while board.job is not None and time.monotonic() < deadline:
            window.update()
            time.sleep(.01)
        assert editor.routed_sheet == editor.sheet, board.status.get()

    run()
    assert not board.canvas.find_withtag("airwire")
    assert len(board.canvas.find_withtag("track")) == 14
    assert not board.canvas.find_withtag("via")
    assert "82.18 mm" in board.status.get() and "86.00 mm" in board.status.get()
    assert "8 of 14 segments at 45°" in board.status.get()
    path = tmp_path / "compact.kicad_pcb"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: str(path))
    editor.export()
    assert "(via " not in path.read_text()
    editor.replace(two_stage().place("R2", Pose(x_mm=42.125, y_mm=21.25, rotation_deg=90)))
    run()
    assert len(board.canvas.find_withtag("via")) == 1
    board.tabs.select(board.solid)
    board.render()
    board.view((-90, 90))
    board.figure_canvas.draw()
    assert not window.winfo_ismapped()
    labels = {c.get_label() for c in board.axes.collections}
    assert {"F.Cu N1", "B.Cu VOUT", "Via F.Cu VOUT", "Via B.Cu VOUT"} <= labels
    path = tmp_path / "routed.kicad_pcb"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: str(path))
    editor.export()
    assert "(via " in path.read_text()
    board.clear.invoke()
    assert len(board.canvas.find_withtag("airwire")) == 7
    run()
    board.rotate()
    assert editor.routed_sheet is None
    assert not board.canvas.find_withtag("track")
    path = tmp_path / "edited.kicad_pcb"
    editor.export()
    assert "(segment " not in path.read_text()


def test_close_cancels_pending_route_callback(editor):
    window = tk.Toplevel(editor.window)
    window.withdraw()
    board = editor.board = ui.SheetBoard(window, editor)
    board.auto.invoke()
    timer = board.route_timer
    assert timer in editor.tk.call("after", "info")
    window.destroy()
    assert timer not in editor.tk.call("after", "info")
    board.job.result(timeout=8)
    assert editor.routed_sheet is None
