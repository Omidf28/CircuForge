"""Explicit display-only component checks; default core pytest never requires Tk.

Run explicitly with pytest tests/gui/layout_checks.py on a Tk/display host.
These construct their own hidden window and inspect widget geometry; they never
control another application, synthesize OS input or run a simulation.
"""
from types import SimpleNamespace

import pytest
import tkinter as tk

from circuforge.desktop.app import DesktopApp


@pytest.fixture(scope="module")
def desktop(tmp_path_factory):
    root = tk.Tk()
    root.withdraw()
    root.attributes("-alpha", 0)
    app = DesktopApp(root, output_root=tmp_path_factory.mktemp("desktop-layout") / "unused")
    app.show_filter()
    root.deiconify()
    yield root, app
    root.destroy()


def contained(widget, parent):
    x = widget.winfo_rootx() - parent.winfo_rootx()
    y = widget.winfo_rooty() - parent.winfo_rooty()
    return (x >= 0 and y >= 0 and x + widget.winfo_width() <= parent.winfo_width() and
            y + widget.winfo_height() <= parent.winfo_height())


@pytest.mark.parametrize("width,height", [(1040, 620), (1040, 760), (1280, 900)])
def test_run_progress_and_saved_folder_remain_in_the_client_area(desktop, width, height):
    root, app = desktop
    root.geometry(f"{width}x{height}")
    root.update()
    assert (root.winfo_width(), root.winfo_height()) == (width, height)
    for widget in (app.run_button, app.progress, app.open_button, app.form_canvas):
        assert contained(widget, root), f"{widget} clipped at {width}x{height}"
    assert not app.controller.busy


def test_all_settings_scroll_into_view_without_hijacking_chart_wheel(desktop):
    root, app = desktop
    root.geometry("1040x620")
    root.update()
    app.form_canvas.yview_moveto(1)
    root.update()
    assert contained(app.output_entry, app.form_canvas)
    assert contained(app.executable_entry, app.form_canvas)
    before = app.form_canvas.yview()
    assert before[0] > 0
    x, y = app.form_canvas.winfo_rootx(), app.form_canvas.winfo_rooty()
    assert app._scroll_form(SimpleNamespace(x_root=x + 30, y_root=y + 30, delta=120)) == "break"
    root.update()
    assert app.form_canvas.yview()[0] < before[0]
    before = app.form_canvas.yview()
    assert app._scroll_form(SimpleNamespace(x_root=x + app.form_canvas.winfo_width() + 40,
                                           y_root=y + 30, delta=-120)) is None
    assert app.form_canvas.yview() == before


@pytest.mark.parametrize("width,height", [(1040, 620), (1280, 900)])
def test_guided_pages_withdrawn(tmp_path, width, height):
    """Check Tk allocations before mapping. No focus, capture or native input."""
    from circuforge.desktop.schematic_editor import build_schematic_editor

    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path)
        root.geometry(f"{width}x{height}")
        window = tk.Toplevel(root)
        window.withdraw()
        window.geometry(f"{width-20}x{height}")
        root.update_idletasks()
        editor = build_schematic_editor(window, lambda _: None)

        def fits(child, parent):
            # Screen coordinates can be stale before a window is mapped.
            assert child.master is parent
            return (0 <= child.winfo_x() <= parent.winfo_width() - child.winfo_width()
                    and 0 <= child.winfo_y() <= parent.winfo_height() - child.winfo_height())

        def check_bounds(parent):
            for child in parent.winfo_children():
                if not child.winfo_manager():
                    continue
                assert child.winfo_width() > 1 and child.winfo_height() > 1, str(child)
                assert fits(child, parent), str(child)
                check_bounds(child)

        for persian in (False, True):
            app.home.language(persian)
            editor.persian.set(persian)
            app.show_home()
            root.update_idletasks()
            assert root.winfo_width() == width and root.winfo_height() == height
            assert fits(app.home, root)
            check_bounds(app.home)
            for mode, page in editor.panels.items():
                editor.show_mode(mode)
                root.update_idletasks()
                assert not root.winfo_ismapped() and not window.winfo_ismapped()
                assert fits(editor, window)
                assert editor.canvas.winfo_width() >= 720 and editor.canvas.winfo_height() >= 448
                for child in (editor.tabs, editor.canvas, editor.tip):
                    assert fits(child, editor)
                assert fits(page, editor.tabs)
                check_bounds(page)
    finally:
        root.destroy()


@pytest.mark.parametrize("width,height", [(1020, 620), (1260, 900)])
def test_embedded_board_withdrawn(tmp_path, width, height):
    from circuforge.desktop.schematic_editor import build_schematic_editor
    from circuforge.desktop.schematic_board import SCALE

    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path)
        window = tk.Toplevel(root)
        window.withdraw()
        window.geometry(f"{width}x{height}")
        root.update_idletasks()
        editor = build_schematic_editor(window, lambda _: None, theme=app.theme)
        app._board_editors.append(editor)
        app.theme_button.invoke()
        root.update_idletasks()
        for tool in editor.tools.winfo_children():
            assert tool.winfo_width() >= tool.winfo_reqwidth()
        assert editor.tools.winfo_width() <= width
        editor.quick_board.invoke()
        board = editor.board
        root.update()
        assert not window.winfo_ismapped() and not root.winfo_ismapped()

        def visible_bounds(widget):
            parent = widget.master
            assert widget.winfo_manager()
            assert widget.winfo_width() > 1 and widget.winfo_height() > 1
            assert 0 <= widget.winfo_x() <= parent.winfo_width() - widget.winfo_width()
            assert 0 <= widget.winfo_y() <= parent.winfo_height() - widget.winfo_height()

        for widget in (board, board.nav, board.side, board.auto, board.clear, board.footer,
                       board.tabs, board.routing_bar, *board.nav.winfo_children()):
            visible_bounds(widget)
        canvas = board.canvas
        for dx in (-5, 5):
            root.update_idletasks()
            # Withdrawn windows do not deliver native Configure events.
            board.resize(SimpleNamespace(width=canvas.winfo_width(), height=canvas.winfo_height()))
            x, y, u, v = canvas.coords(canvas.find_all()[0])
            assert 0 < x < u < canvas.winfo_width() and 0 < y < v < canvas.winfo_height()
            assert (u-x)/(v-y) == pytest.approx(70/56)
            part = next(p for p in editor.sheet.parts if p.ref == "R2")
            a, b = part.position_mm
            start = SimpleNamespace(x=x+a*SCALE*board.zoom, y=y+b*SCALE*board.zoom)
            board.press(start)
            assert board.drag and board.ref.get() == "R2"
            board.release(SimpleNamespace(x=start.x+dx*SCALE*board.zoom, y=start.y))
            assert board.part.position_mm == (a+dx, b)
            board.fold.invoke()
        for idx in (1, 2, 0):
            editor.preview(idx)
            root.update()
            visible_bounds(board.tabs)
            if idx == 1:
                visible_bounds(board.figure_canvas.get_tk_widget())
            if idx == 2:
                assert not board.side.winfo_manager()
                visible_bounds(board.gerber.report)
                visible_bounds(board.gerber.canvas)
                visible_bounds(board.gerber.export_button)
        assert board.side.winfo_manager()
        board.back.invoke()
        root.update()
        visible_bounds(editor.canvas)
        visible_bounds(editor.tabs)
        assert not editor.on_board and not window.winfo_ismapped()
    finally:
        root.destroy()
