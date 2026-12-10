from types import SimpleNamespace
import tkinter as tk

import pytest

from circuforge.desktop.app import DesktopApp
from circuforge.desktop.board_editor import BoardEditor, filedialog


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
