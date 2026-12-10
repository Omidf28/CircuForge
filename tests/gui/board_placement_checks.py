from types import SimpleNamespace
import tkinter as tk

import pytest

from circuforge.desktop.app import DesktopApp
from circuforge.desktop.board_editor import BoardEditor, filedialog
from circuforge.synthesis.kicad_board import export_reference_board


def test_placement_editor_move_rotate_save_and_open(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    windows = []
    real_toplevel = tk.Toplevel

    def hidden(parent):
        window = real_toplevel(parent)
        window.withdraw()
        windows.append(window)
        return window

    monkeypatch.setattr(tk, "Toplevel", hidden)
    try:
        app = DesktopApp(root, output_root=tmp_path)
        app.open_reference_board()
        window, = windows
        editor, = (child for child in window.winfo_children() if isinstance(child, BoardEditor))
        assert window.state() == "withdrawn" and not window.winfo_ismapped()
        before = editor.layout
        scale, left, top = editor._transform()
        editor._start_drag(SimpleNamespace(x=left + 7 * scale, y=top + 9 * scale))
        editor._drag(SimpleNamespace(x=left + 12.25 * scale, y=top + 11.5 * scale))
        editor._end_drag(None)
        editor.rotate()
        assert (editor.active_part.x_mm, editor.active_part.y_mm, editor.active_part.rotation_deg) == (12.25, 11.5, 90)
        saved = editor.layout
        assert saved != before
        path = tmp_path / "layout.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(path))
        editor.save_layout()
        editor.x.set("0")
        editor.apply_position()
        assert "outside" in editor.geometry_notice.get()
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(path))
        editor.open_layout()
        assert editor.layout == saved
        expected_pcb, actual_pcb = (tmp_path / name for name in ("expected.kicad_pcb", "edited.kicad_pcb"))
        export_reference_board(saved, expected_pcb)
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(actual_pcb))
        editor.export_pcb()
        assert editor.notice.get() == "Exported edited.kicad_pcb"
        assert actual_pcb.read_bytes() == expected_pcb.read_bytes()
        editor.export_pcb()
        assert "output already exists" in editor.notice.get()
        editor.x.set("0")
        editor.apply_position()
        editor.export_pcb()
        assert "outside" in editor.notice.get() and actual_pcb.read_bytes() == expected_pcb.read_bytes()
        editor.open_layout()
        editor.x.set("NaN")
        editor.apply_position()
        assert editor.layout == saved
        broken = tmp_path / "broken.json"
        broken.write_text("invalid", encoding="utf-8")
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(broken))
        editor.open_layout()
        assert "Could not open" in editor.notice.get() and editor.layout == saved
    finally:
        root.destroy()


def test_preview_tracks_placement_and_reopened_layout(tmp_path, monkeypatch):
    from circuforge.desktop import board_preview
    from circuforge.desktop.board_editor import build_editor

    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def hidden(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    drawn = []
    real_prism = board_preview._prism

    def record(axes, bounds, low, high, color, **options):
        drawn.append((bounds, low, high))
        return real_prism(axes, bounds, low, high, color, **options)

    monkeypatch.setattr(tk, "Toplevel", hidden)
    monkeypatch.setattr(board_preview, "_prism", record)
    try:
        editor = build_editor(root)
        editor.open_preview()
        preview = editor.preview
        root.update_idletasks()
        assert preview.winfo_toplevel().state() == "withdrawn" and not preview.winfo_ismapped()
        assert drawn[0] == ((0, 0, 40, 25), -1.6, 0)
        assert len(preview.axes.collections) == 11
        assert [part.ref for part in preview.parts] == ["J1", "R1", "C1"]

        preview.axes.view_init(elev=27, azim=112, roll=0)
        preview._zoom(.8)
        camera = (preview.axes.elev, preview.axes.azim, preview.axes.get_xlim(),
                  preview.axes.get_ylim(), preview.axes.get_zlim())
        editor.x.set("12")
        editor.y.set("14")
        editor.apply_position()
        editor.rotate()
        root.update_idletasks()
        header = preview.parts[0]
        assert header.bounds == pytest.approx((5.15, 12.2, 13.8, 15.8))
        assert [(pad.x_mm, pad.y_mm) for pad in header.pads] == [(12, 14), (9.46, 14), (6.92, 14)]
        assert camera == (preview.axes.elev, preview.axes.azim, preview.axes.get_xlim(),
                          preview.axes.get_ylim(), preview.axes.get_zlim())
        expected = preview.parts
        path = tmp_path / "verified scene.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(path))
        editor.save_layout()
        editor.rotate()
        root.update_idletasks()
        assert preview.parts != expected
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(path))
        editor.open_layout()
        root.update_idletasks()
        assert preview.parts == expected

        preview.winfo_toplevel().destroy()
        editor.rotate()
        root.update_idletasks()
        assert not preview.winfo_exists()
        editor.open_preview()
        assert editor.preview is not preview and not editor.preview.winfo_ismapped()
    finally:
        root.destroy()
