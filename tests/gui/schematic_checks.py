"""Exercise editor callbacks on withdrawn Tk widgets without OS input."""
from types import SimpleNamespace
import tkinter as tk
import time
from pathlib import Path

import pytest

from circuforge.desktop import schematic_editor as ui
from circuforge.domain.schematic import Pose, Schematic, two_stage


@pytest.fixture(scope="module")
def interpreter():
    root = tk.Tk()
    root.withdraw()
    try:
        yield root
    finally:
        root.destroy()


@pytest.fixture
def editor(interpreter):
    root = tk.Toplevel(interpreter)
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
    assert not board.winfo_toplevel().winfo_ismapped()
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
    editor.close_board()
    editor.refresh()


def hidden_board(editor):
    editor.preview()
    assert editor.board.winfo_toplevel() is editor.window
    return editor.board


def wait_for_route(board):
    deadline = time.monotonic()+8
    while board.job is not None and time.monotonic() < deadline:
        board.update()
        time.sleep(.01)
    assert board.job is None, board.status.get()
    assert not board.winfo_toplevel().winfo_ismapped()


def test_route_preview_export_and_edit(editor, monkeypatch, tmp_path):
    editor.replace(Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json"))
    board = hidden_board(editor)

    def run():
        board.auto.invoke()
        wait_for_route(board)
        assert editor.routed_sheet == editor.sheet, board.status.get()

    run()
    assert not board.canvas.find_withtag("airwire")
    snapshot = editor.copper_route
    board.back.invoke()
    editor.select("R1")
    editor.view.rotate()
    assert editor.routed_sheet == editor.sheet and editor.copper_route is snapshot
    editor.history(editor.undo, editor.redo)
    assert editor.copper_route is snapshot
    editor.preview(0)
    assert len(board.canvas.find_withtag("track")) == 14
    assert not board.canvas.find_withtag("via")
    assert "82.18 mm" in board.status.get() and "86.00 mm" in board.status.get()
    assert "8 of 14 segments at 45°" in board.status.get()
    path = tmp_path / "compact.kicad_pcb"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: str(path))
    editor.export()
    assert "(via " not in path.read_text()
    editor.replace(two_stage().place("R2", Pose(x_mm=42.125, y_mm=21.25, rotation_deg=90)))
    board = hidden_board(editor)
    run()
    assert len(board.canvas.find_withtag("via")) == 1
    board.tabs.select(board.solid)
    board.render()
    board.view((-90, 90))
    board.figure_canvas.draw()
    assert not board.winfo_toplevel().winfo_ismapped()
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
    board = hidden_board(editor)
    board.auto.invoke()
    timer = board.route_timer
    assert timer in editor.tk.call("after", "info")
    editor.close_board()
    assert timer not in editor.tk.call("after", "info")
    board.job.result(timeout=8)
    assert editor.routed_sheet is None


def test_plane_stitches_and_width_survive_pcb_reopen(editor, monkeypatch, tmp_path):
    editor.replace(Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json"))
    board = hidden_board(editor)
    assert board.stitch_toggle.instate(["disabled"])
    assert "0.25 mm" in board.width_hint.cget("text")
    board.ground_plane.set(True)
    board.stitch_toggle.invoke()
    board.current_ma.set("500")
    assert "0.40 mm" in board.width_hint.cget("text")
    board.auto.invoke()
    wait_for_route(board)
    route = board.active_route()
    assert route is not None, board.status.get()
    assert route.stitches > 0 and route.plane
    assert len(board.canvas.find_withtag("plane")) == len(route.plane)
    assert len(board.canvas.find_withtag("via")) == len(route.vias)
    assert f"GND plane + {route.stitches} stitches" in board.status.get()
    board.tabs.select(board.solid)
    board.render()
    board.view((-90, 90))
    board.figure_canvas.draw()
    labels = {c.get_label() for c in board.axes.collections}
    assert {"B.Cu GND plane", "Via F.Cu GND", "Via B.Cu GND"} <= labels
    editor.close_board()
    path = tmp_path / "stitched.kicad_pcb"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: str(path))
    editor.export()
    data = path.read_text()
    assert '(net_name "GND") (layer "B.Cu")' in data
    assert data.count("(via ") == len(route.vias)
    assert "(width 0.4)" in data and "(width 0.25)" in data
    board = hidden_board(editor)
    assert board.active_route() == route
    assert board.ground_plane.get() and board.stitch.get() and board.current_ma.get() == "500"
    board.ground_plane.set(False)
    assert not board.stitch.get() and board.stitch_toggle.instate(["disabled"])
    assert editor.routed_sheet is None and not board.canvas.find_withtag("plane")
    path = tmp_path / "cleared.kicad_pcb"
    editor.export()
    assert "(zone " not in path.read_text() and "(via " not in path.read_text()


def test_invalid_and_inflight_preset_changes(editor, monkeypatch):
    editor.replace(Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json"))
    board = hidden_board(editor)
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: pytest.fail("invalid or pending export"))
    for bad in ("", "1.2", "-1", "1001", "5mA", "1e2"):
        board.current_ma.set(bad)
        assert board.auto.instate(["disabled"])
        assert "1000" in board.width_hint.cget("text")
        board.auto.invoke()
        editor.export()
        assert "1000 mA" in editor.notice.get()
    board.current_ma.set("250")
    assert board.auto.instate(["!disabled"])
    assert "0.30 mm" in board.width_hint.cget("text")
    board.auto.invoke()
    editor.export()
    assert "Wait for routing" in editor.notice.get()
    board.current_ma.set("1000")
    assert "0.50 mm" in board.width_hint.cget("text")
    wait_for_route(board)
    assert editor.routed_sheet is None and not board.canvas.find_withtag("track")
    assert board.auto.instate(["!disabled"])


def test_live_gerber_export_and_stale_drawing(editor, tmp_path, monkeypatch):
    from circuforge.domain.gerber import open_artwork

    editor.replace(Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json"))
    board = hidden_board(editor)
    board.tabs.select(board.artwork)
    board.refresh()
    viewer = board.gerber
    assert viewer.export_button.instate(["disabled"]) and not viewer.films
    board.ground_plane.set(True)
    board.stitch.set(True)
    board.current_ma.set("500")
    board.auto.invoke()
    wait_for_route(board)
    assert not board.winfo_toplevel().winfo_ismapped()
    assert len(viewer.films) == 7 and len(viewer.report.get_children()) == 11
    target = tmp_path / "ladder.zip"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **kw: str(target))
    viewer.export_button.invoke()
    assert open_artwork(target) == viewer.films
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **kw: str(target))
    viewer.open()
    assert not viewer.live and viewer.export_button.instate(["disabled"])
    viewer.current()
    assert viewer.export_button.instate(["!disabled"])
    stale = tmp_path / "stale.zip"

    def change_while_saving(**kwargs):
        board.current_ma.set("250")
        return str(stale)

    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", change_while_saving)
    viewer.export_button.invoke()
    assert not stale.exists()
    assert not viewer.films and viewer.export_button.instate(["disabled"])


def test_pending_part_edit_survives_background_route(editor):
    board = hidden_board(editor)
    board.auto.invoke()
    board.back.invoke()
    assert not editor.on_board
    editor.select("R1")
    editor.value.set("2k")
    wait_for_route(board)
    assert editor.value.get() == "2k"
    assert editor.selected == "R1"
    assert editor.copper_route is not None
    editor.preview()
    assert "Apply the edited" in editor.notice.get()
    assert not editor.on_board
    editor.apply_value()
    assert editor.copper_route is None
    editor.quick_board.invoke()
    assert editor.on_board and editor.board is board
    assert not board.canvas.find_withtag("track")


def test_magnetic_guard_and_unwired_pin(editor):
    editor.replace(two_stage().remove(("J1.1", "R1.1")))
    editor.view.overview()
    assert editor.view.factor == .5
    source = pin(editor, "J1.1")
    editor.press(source)
    invalid = pin(editor, "J1.3")
    editor.motion(invalid)
    assert "Short between" in editor.notice.get()
    editor.release(invalid)
    assert not editor.undo and editor.pending == "J1.1"
    target = pin(editor, "R1.1")
    near = point(target.x+11, target.y)
    editor.view.hover(near)
    assert "Connect J1.1" in editor.notice.get()
    editor.press(near)
    assert editor.sheet.nets() == two_stage().nets()
    assert len(editor.undo) == 1
    editor.history(editor.undo, editor.redo)
    assert float(editor.canvas.itemcget("pin:R1.1", "width")) == 2
    editor.cancel()
    editor.arm("C")
    editor.press(point(684, 420))
    assert editor.current_part.cell == (9, 7)
    assert editor.sheet.placement_errors() == ()


@pytest.mark.parametrize("example", ["parallel-32", "named-parallel-32"])
def test_parallel_branches_have_separate_tracks(editor, example):
    """At base cell size, distinct nets may cross but never share a centreline."""
    from circuforge.desktop.schematic_canvas import draw_schematic

    sheet = Schematic.load(Path(__file__).parents[2] / f"examples/{example}.json")
    nets = sheet.nets()
    canvas = editor.canvas
    pins = draw_schematic(canvas, sheet, editing=True)
    tracks = {}
    for i, (a, b) in enumerate(sheet.wires):
        xy = canvas.coords(f"wire:{i}")
        assert all(n.is_integer() for n in xy)
        points = [(int(x), int(y)) for x, y in zip(xy[::2], xy[1::2])]
        assert points[0] == pins[a] and points[-1] == pins[b]
        for (x, y), (u, v) in zip(points, points[1:]):
            assert x == u or y == v
            for col in range(min(x, u), max(x, u)):
                assert tracks.setdefault(("h", col, y), nets[a]) == nets[a]
            for row in range(min(y, v), max(y, v)):
                assert tracks.setdefault(("v", x, row), nets[a]) == nets[a]


def test_parallel_wire_layout(editor, monkeypatch, tmp_path):
    from circuforge.desktop import drawing_tools
    from circuforge.desktop.wire_layout import junctions

    assert not list(junctions([[(0, 4), (8, 4)], [(4, 0), (4, 8)]]))
    assert list(junctions([[(0, 4), (8, 4)], [(4, 0), (4, 4)]])) == [(4, 4)]
    source = Schematic.load(Path(__file__).parents[2] / "examples/parallel-32.json")
    editor.replace(source)
    canvas = editor.canvas
    assert canvas.find_withtag("junction")
    before = [canvas.coords(f"wire:{i}") for i in range(62)]
    for coords in before:
        assert all(x == u or y == v for x, y, u, v in
                   zip(coords[::2], coords[1::2], coords[2::2], coords[3::2]))
    editor.select(source.wires[-1])
    monkeypatch.setattr(drawing_tools.simpledialog, "askstring", lambda *a, **kw: "Return")
    editor.view.rename()
    assert canvas.find_withtag("netlabel")
    coords = before[-1]
    x, y = (coords[4]+coords[6])/2, coords[5]
    editor.press(point(x, y))
    assert editor.selected == source.wires[-1]
    editor.motion(point(x, 220))
    assert editor.wire_preview and canvas.coords("wire:61") != coords
    editor.release(point(x, 220))
    assert editor.sheet.nets() == source.nets()
    assert editor.sheet.wires == source.wires
    saved = tmp_path / "styled.json"
    editor.sheet.save(saved)
    assert Schematic.load(saved) == editor.sheet
    editor.view.arrange()
    assert [canvas.coords(f"wire:{i}") for i in range(62)] == before
    assert canvas.find_withtag("netlabel")
    editor.history(editor.undo, editor.redo)
    assert canvas.coords("wire:61") != coords


def test_view_and_wire_guide(editor):
    editor.replace(two_stage().remove(("J1.1", "R1.1")))
    view = editor.view
    anchor = pin(editor, "R1.1")
    view.zoom(2, anchor.x, anchor.y)
    assert pin(editor, "R1.1") == anchor
    view.start_pan(point(4, 5))
    view.pan(point(27, 42))
    view.end_pan(None)
    moved = pin(editor, "R1.1")
    assert moved == point(anchor.x+23, anchor.y+37)
    assert editor.cell(moved) == (1, 0)
    editor.press(moved)
    dest = pin(editor, "J1.1")
    editor.motion(dest)
    assert len(editor.canvas.find_withtag("guide")) == 2
    editor.release(dest)
    assert editor.sheet.wires[-1] == ("R1.1", "J1.1")
    assert not editor.canvas.find_withtag("guide")
    view.fit()
    assert pin(editor, "R1.1") == anchor
    assert len(editor.undo) == 1


def test_group_selection_rotation_and_paste(editor):
    view = editor.view
    editor.press(point(216, 56))
    editor.release(point(216, 56))
    editor.press(SimpleNamespace(x=504, y=56, state=1))
    assert view.group == {"R1", "R2"}
    view.rotate()
    assert pin(editor, "R1.1") == point(216, 5)
    assert editor.sheet.nets() == two_stage().nets()
    view.copy()
    view.begin_paste()
    view.hover(point(72, 392))
    assert editor.canvas.find_withtag("guide")
    editor.press(point(72, 280))
    assert view.pasting and len(editor.undo) == 1
    editor.press(point(72, 392))
    assert view.group == {"R3", "R4"} and len(editor.undo) == 2
    assert editor.sheet.wires[-1] == ("R3.2", "R4.1")
    editor.press(point(72, 392))
    editor.motion(point(216, 392))
    editor.release(point(216, 392))
    assert [p.cell for p in editor.sheet.parts[-2:]] == [(1, 3), (3, 3)]
    editor.remove()
    assert len(editor.sheet.parts) == 5
    editor.history(editor.undo, editor.redo)
    assert len(editor.sheet.parts) == 7


def test_all_rotated_terminal_tags(editor):
    sheet = Schematic()
    for i, kind in enumerate("JRCLDQUPM"):
        sheet = sheet.add(kind, (i % 5, i // 5))
    editor.replace(sheet)
    editor.view.select_all()
    for _ in range(4):
        editor.view.rotate()
        for part in editor.sheet.parts:
            for name in part.pins:
                location = pin(editor, name)
                assert editor.cell(location) == part.cell
    assert editor.sheet == sheet


def test_unified_history_across_schematic_placement_and_copper(editor, monkeypatch):
    from circuforge.desktop import schematic_board

    board = hidden_board(editor)
    assert board.history_buttons["undo"].instate(["disabled"])
    states = [editor.snapshot()]
    for var, value in ((board.ground_plane, True), (board.stitch, True), (board.current_ma, "500")):
        var.set(value)
        states.append(editor.snapshot())
    board.auto.invoke()
    wait_for_route(board)
    route = editor.copper_route
    assert route and route.vias and route.plane
    monkeypatch.setattr(schematic_board, "route_schematic", lambda *_: pytest.fail("unexpected reroute"))
    states.append(editor.snapshot())
    board.ref.set("R2")
    board.refresh()
    board.rotate()
    assert not editor.copper_route
    states.append(editor.snapshot())
    board.back.invoke()
    editor.change(editor.sheet.edit, "R1", value="3k")
    states.append(editor.snapshot())
    editor.change(editor.sheet.remove, editor.sheet.wires[0])
    states.append(editor.snapshot())
    assert len(editor.undo) == len(states)-1
    for expected in reversed(states[:-1]):
        editor.history_buttons["undo"].invoke()
        assert editor.snapshot() == expected
        assert board.ground_plane.get() == expected.board.options.ground_plane
        assert board.stitch.get() == expected.board.options.stitch
        assert board.current_ma.get() == str(expected.board.options.current_ma)
    editor.preview(0)
    for expected in states[1:]:
        board.history_buttons["redo"].invoke()
        assert editor.snapshot() == expected
        copper = expected.board.route
        assert len(board.canvas.find_withtag("via")) == (len(copper.vias) if copper else 0)
    assert not editor.redo


def test_unified_history_current_typing_and_stale_route(editor):
    board = hidden_board(editor)
    original = editor.snapshot()
    board.start_current_edit()
    for text in ("", "5", "50", "500"):
        board.current_ma.set(text)
    board.end_current_edit()
    assert len(editor.undo) == 1
    board.auto.invoke()
    board.history_buttons["undo"].invoke()
    board.history_buttons["redo"].invoke()
    wait_for_route(board)
    assert board.current_ma.get() == "500" and not editor.copper_route
    assert not board.auto.instate(["disabled"])
    board.history_buttons["undo"].invoke()
    assert editor.snapshot() == original and not editor.undo
    assert editor.redo
    editor.replace(two_stage())
    assert not editor.redo and not editor.undo


def test_unified_history_preset_and_branch(editor):
    board = hidden_board(editor)
    board.ground_plane.set(True)
    board.stitch.set(True)
    board.auto.invoke()
    wait_for_route(board)
    previous = editor.snapshot()
    board.ground_plane.set(False)
    assert not board.stitch.get() and not board.active_route()
    board.history_buttons["undo"].invoke()
    assert editor.snapshot() == previous
    assert board.stitch.get() and board.active_route() is previous.board.route
    board.current_ma.set("bad")
    assert not board.options_valid and editor.snapshot() == previous
    board.current_ma.set(str(previous.board.options.current_ma))
    assert editor.redo
    board.clear.invoke()
    assert not editor.redo and not board.active_route()
    board.back.invoke()
    editor.select("R2")
    editor.value.set("7k")
    editor.history_buttons["undo"].invoke()
    assert editor.value.get() == "7k" and not editor.copper_route
    editor.cancel()
    editor.history_buttons["undo"].invoke()
    assert editor.snapshot() == previous


def test_changed_sheet_rejects_pending_route_even_after_undo(editor):
    board = hidden_board(editor)
    board.auto.invoke()
    board.back.invoke()
    before = editor.sheet
    editor.change(editor.sheet.edit, "R2", value="3k")
    editor.history(editor.undo, editor.redo)
    assert editor.sheet is before
    wait_for_route(board)
    assert editor.copper_route is None and editor.routed_sheet is None
