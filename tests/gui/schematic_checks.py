"""Exercise editor callbacks on withdrawn Tk widgets without OS input."""
from types import SimpleNamespace
import tkinter as tk

import pytest

from circuforge.desktop import schematic_editor as ui
from circuforge.domain.schematic import Schematic, two_stage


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
