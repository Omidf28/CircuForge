import csv
import json
import os
from pathlib import Path
import re
from types import SimpleNamespace
import tkinter as tk
from tkinter import ttk
from zipfile import ZipFile

import numpy as np
import pytest

from circuforge.desktop.app import DesktopApp
from circuforge.desktop.board_editor import BoardEditor, build_editor, filedialog, messagebox
from circuforge.desktop.model import RunEvent
from circuforge.desktop.placement_comparison import _draw_overlay
from circuforge.domain.board_placement import BoardLayout, Placement, load_layout, reference_layout, save_layout
from circuforge.domain.board_placement import Keepout
from circuforge.domain.manual_routing import snapshot
from circuforge.domain.rc_router import route_layout
from circuforge.evaluation.placement_comparison import compare_placements
from circuforge.evaluation.placement_report import export_placement_report
from circuforge.synthesis.kicad_board import export_reference_board
from circuforge.synthesis.kicad_project import export_reference_project, load_reference_rc_passives


def test_closing_windows_cancels_pending_draws_and_poll(tmp_path, monkeypatch):
    def pending():
        return set(root.tk.splitlist(root.tk.call("after", "info")))

    root = tk.Tk()
    root.withdraw()
    closed = False
    real_toplevel = tk.Toplevel

    def hidden(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", hidden)
    try:
        app = DesktopApp(root, output_root=tmp_path)
        root.update_idletasks()
        timers = {app._poll_id, app._backup_id}
        assert len(timers) == 2 and pending() == timers
        app.canvas.draw_idle()
        app_only = pending()
        assert timers < app_only and len(app_only - timers) == 1

        app.open_reference_board()
        board, = (child for child in root.winfo_children() if isinstance(child, real_toplevel))
        editor, = board.winfo_children()
        editor.open_preview()
        editor.rotate()  # Queue both an embedded-canvas draw and a preview redraw.
        assert len(pending() - app_only) == 2
        editor.preview.winfo_toplevel().destroy()
        after_preview_close = pending()

        monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
        app.close()
        closed = True
        assert not pending()
        assert after_preview_close == app_only
    finally:
        if not closed:
            root.destroy()


def test_export_routed_project_after_edit_and_reject_invalid_geometry(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        editor = build_editor(root)
        root.update_idletasks()
        export, = (button for button in editor.grid_selector.master.winfo_children()
                   if isinstance(button, ttk.Button) and button.cget("text") == "Export routed RC…")
        assert export.master.winfo_reqwidth() <= root.minsize()[0] - 24
        target = tmp_path / "routed RC.zip"
        dialogs = []

        def choose(**options):
            dialogs.append(options)
            return "" if len(dialogs) == 1 else str(target)

        monkeypatch.setattr(filedialog, "asksaveasfilename", choose)
        editor.x.set("0")
        editor.apply_position()
        export.invoke()
        assert "outside the board" in editor.notice.get()
        assert not dialogs and editor.active_part.x_mm == 0
        editor.undo()
        editor._nudge(SimpleNamespace(keysym="Right"))
        moved = editor.layout
        export.invoke()
        assert len(dialogs) == 1 and editor.layout == moved
        editor.undo()
        assert dialogs[0]["initialfile"] == "rc-lowpass-routed-project.zip"
        assert not target.exists()
        export.invoke()
        assert editor.notice.get() == f"Exported {target.name}"
        original = target.read_bytes()
        with ZipFile(target) as bundle:
            assert bundle.testzip() is None
            assert bundle.read("rc-lowpass.kicad_pcb").count(b"(segment ") == 7
        if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
            assert original == (Path(evidence) / "rc-lowpass-routed-project.zip").read_bytes()
        export.invoke()
        assert "output already exists" in editor.notice.get()
        assert target.read_bytes() == original
        editor.redo()
        assert editor.layout == moved
        edited = tmp_path / "rerouted.zip"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(edited))
        export.invoke()
        with ZipFile(edited) as bundle:
            pcb = bundle.read("rc-lowpass.kicad_pcb")
            assert b"(segment " in pcb and b"(at 7.1 9 0)" in pcb
        assert edited.read_bytes() != original and editor.layout == moved
        assert root.state() == "withdrawn" and not root.winfo_ismapped()
    finally:
        root.destroy()


def test_export_linked_kicad_project_from_edited_board(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        editor = build_editor(root)
        root.update_idletasks()
        assert root.state() == "withdrawn" and not root.winfo_ismapped()
        export, = (button for row in editor.winfo_children() for button in row.winfo_children()
                   if isinstance(button, ttk.Button) and button.cget("text") == "Export KiCad project…")
        assert export.master.winfo_reqwidth() <= root.minsize()[0] - 24
        editor.grid_choice.set("0.25")
        scale, left, top = editor._transform()
        editor._start_drag(SimpleNamespace(x=left + 7 * scale, y=top + 9 * scale))
        editor._drag(SimpleNamespace(x=left + 12.12 * scale, y=top + 11.62 * scale))
        editor._end_drag()
        assert editor._nudge(SimpleNamespace(keysym="Right")) == "break"
        assert (editor.active_part.x_mm, editor.active_part.y_mm) == (12.25, 11.5)
        editor.rotate()
        editor.undo_button.invoke()
        assert editor.active_part.rotation_deg == 0
        editor.redo_button.invoke()
        assert editor.active_part.rotation_deg == 90
        target = tmp_path / "edited RC project.zip"
        dialogs = []

        def save_dialog(**options):
            dialogs.append(options)
            return str(target)

        monkeypatch.setattr(filedialog, "asksaveasfilename", save_dialog)
        export.invoke()
        assert editor.notice.get() == f"Exported {target.name}"
        assert dialogs[0]["defaultextension"] == ".zip"
        original = target.read_bytes()
        with ZipFile(target) as bundle:
            assert bundle.testzip() is None
            assert set(bundle.namelist()) == {"rc-lowpass.kicad_pro", "rc-lowpass.kicad_pcb", "rc-lowpass.kicad_sch"}
            assert b"(at 12.25 11.5 -90)" in bundle.read("rc-lowpass.kicad_pcb")
        if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
            report_path = Path(evidence) / "desktop-placement-report.json"
            with monkeypatch.context() as dialogs_override:
                dialogs_override.setattr(filedialog, "asksaveasfilename", lambda **_: str(report_path))
                editor.export_report()
            assert editor.notice.get() == f"Exported {report_path.name}"
        export.invoke()
        assert "output already exists" in editor.notice.get()
        assert target.read_bytes() == original

        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: "")
        export.invoke()
        assert target.read_bytes() == original
        editor.x.set("0")
        editor.apply_position()
        monkeypatch.setattr(filedialog, "asksaveasfilename", save_dialog)
        export.invoke()
        assert len(dialogs) == 2 and "outside" in editor.notice.get()
        assert target.read_bytes() == original
        if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
            (Path(evidence) / "desktop-edited-rc-project.zip").write_bytes(original)
    finally:
        root.destroy()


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
    monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
    try:
        app = DesktopApp(root, output_root=tmp_path)
        root.update_idletasks()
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


@pytest.fixture
def board_scene(monkeypatch):
    from matplotlib.backend_bases import MouseEvent
    from mpl_toolkits.mplot3d import proj3d

    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def hidden(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", hidden)
    try:
        editor = build_editor(root)
        editor.open_preview()
        view = editor.preview
        root.update_idletasks()
        assert not root.winfo_ismapped() and not view.winfo_ismapped()

        def mouse(name, point, button=1):
            axes = view.axes
            x, y, _ = proj3d.proj_transform(*point, axes.get_proj())
            px, py = axes.transData.transform((x, y))
            event = MouseEvent(name, view.canvas, round(px), round(py), button=button)
            view.canvas.callbacks.process(name, event)
            root.update_idletasks()

        yield editor, view, mouse
    finally:
        root.destroy()


def _route_mouse(editor, monkeypatch):
    monkeypatch.setattr(editor, "_transform", lambda: (14, 20, 20))
    editor.router.toggle.invoke()

    def event(x, y):
        return SimpleNamespace(x=x*14+20, y=y*14+20)

    def click(x, y):
        editor._start_drag(event(x, y))
        editor._end_drag(event(x, y))
    return event, click


def test_manual_copper_live_clearance_undo_reopen_and_export(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    initial = editor.layout
    event, click = _route_mouse(editor, monkeypatch)
    view.update_idletasks()
    assert editor.router.bar.winfo_reqwidth() <= editor.winfo_toplevel().minsize()[0] - 24
    assert editor.router.toggle.master.winfo_reqwidth() <= editor.winfo_toplevel().minsize()[0] - 24
    click(7, 9)
    editor.router.motion(event(12, 11.4))
    assert editor.canvas.find_withtag("conflict") and "clearance" in editor.notice.get()
    click(12, 11.4)
    assert len(editor.router.path) == 1 and not editor.has_changes
    click(7, 11.54)
    assert "VOUT" in editor.notice.get() and not editor.has_changes
    editor.export_routed_project()
    assert "cancel" in editor.notice.get()
    editor.router.motion(event(9, 7))
    assert editor.canvas.find_withtag("clear") and "Clearance OK" in editor.notice.get()
    click(9, 7)
    click(16.0875, 7)
    # Off-grid routing uses the same 0.01 mm pointer precision as placement.
    assert editor.router.path[-1] == (16.09, 7)
    click(18.0875, 9)
    view.update_idletasks()
    edited = editor.layout
    assert view.layout == edited and editor.has_changes and "All pads" in editor.geometry_notice.get()
    assert len(edited.copper.tracks) == len(editor.canvas.find_withtag("trace")) == 9
    assert sum(c.get_label() == "F.Cu VIN" for c in view.axes.collections) == 3
    archive = tmp_path / "manual.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    with ZipFile(archive) as bundle:
        assert b"(start 9 7) (end 16.09 7)" in bundle.read("rc-lowpass.kicad_pcb")
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        assert archive.read_bytes() == (Path(evidence) / "rerouted-manual.zip").read_bytes()
    editor.undo()
    assert editor.layout == initial and not editor.has_changes
    editor.redo()
    assert editor.layout == edited
    path = tmp_path / "manual.json"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(path))
    assert editor.save_layout()
    editor.router.reset()
    assert editor.layout == initial
    monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
    monkeypatch.setattr(filedialog, "askopenfilename", lambda **kwargs: str(path))
    editor.open_layout()
    assert editor.layout == view.layout == edited and not editor.has_changes


@pytest.mark.parametrize("example", ["detour", "vias"])
def test_smart_copper_preview_back_and_export(board_scene, tmp_path, monkeypatch, example):
    editor, view, _ = board_scene
    if example == "detour":
        base = snapshot(route_layout(editor.layout)).without("VIN")
        area = Keepout(left=12, top=7, right=14, bottom=10)
        editor._set_layout(editor.layout.with_keepouts((area,)).with_copper(base))
    initial = editor.layout
    event, click = _route_mouse(editor, monkeypatch)
    router = editor.router
    router.smart.set(True)
    if example == "detour":
        click(7, 9)
        router.motion(event(13, 9))
        assert editor.canvas.find_withtag("conflict")
        click(13, 9)
        assert router.path == [(7, 9)]
        router.motion(event(18.0875, 9))
        assert len(editor.canvas.find_withtag("clear")) >= 3
        assert editor.layout == initial
        click(18.0875, 9)
    else:
        click(26, 15.95)
        click(23, 18)
        assert len(router.path) == 3
        router.back()
        assert router.path == [(26, 15.95)]
        click(23, 18)
        router.via()
        router.via()
        assert router.layer == "B.Cu"
        click(11, 18)
        router.via()
        assert router.layer == "F.Cu"
        router.back()
        assert router.layer == "B.Cu"
        router.via()
        click(7, 14.08)
        assert editor.layout.copper.vias == (("GND", (23, 18)), ("GND", (11, 18)))
    view.update_idletasks()
    edited = editor.layout
    assert edited != initial and view.layout == edited and not route_layout(edited).error
    editor.undo()
    assert editor.layout == initial
    editor.redo()
    assert editor.layout == edited
    archive = tmp_path / f"rerouted-smart-{example}.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    with ZipFile(archive) as bundle:
        pcb = bundle.read("rc-lowpass.kicad_pcb")
        assert pcb.count(b"(via (at ") == len(edited.copper.vias)
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        assert archive.read_bytes() == (Path(evidence) / archive.name).read_bytes()


def test_gerber_viewer_and_live_dfm(board_scene, tmp_path, monkeypatch):
    editor, preview, _ = board_scene
    _route_mouse(editor, monkeypatch)
    editor.router.viewer.invoke()
    viewer = editor.gerber
    viewer.update_idletasks()
    assert not viewer.winfo_toplevel().winfo_ismapped()
    assert len(viewer.films) == 7 and "passed" in viewer.status.get()
    assert viewer.canvas.find_withtag("rc-F.Cu.gbr")
    assert not viewer.canvas.find_withtag("rc-B.Cu.gbr")
    viewer.visible["rc-B.Cu.gbr"].set(True)
    viewer.draw()
    assert len(viewer.canvas.find_withtag("rc-B.Cu.gbr")) == 3
    viewer.zoom(2)
    assert viewer.factor == 2
    viewer.fit()
    assert viewer.factor == 1
    editor.router.plane_toggle.invoke()
    assert len(viewer.films["rc-B.Cu.gbr"]) == 7
    before = viewer.films
    path = tmp_path / "board.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(path))
    editor.export_fabrication()
    editor.router.blank()
    assert not viewer.films and "blocked" in viewer.status.get()
    assert viewer.report.item(viewer.report.get_children()[0], "values")[0] == "FAIL"
    monkeypatch.setattr(filedialog, "askopenfilename", lambda **kwargs: str(path))
    viewer.open()
    assert viewer.films == before and not viewer.live and not viewer.report.get_children()
    editor.undo()
    editor.undo()
    assert viewer.films == before
    viewer.current()
    assert viewer.live and len(viewer.films["rc-B.Cu.gbr"]) == 3
    viewer.winfo_toplevel().destroy()
    editor.router.plane_toggle.invoke()
    for net in ("VIN", "VOUT", "GND"):
        editor.selected_net.set(net)
        editor.router.toggle_lock()
    editor.update_idletasks()
    assert len(editor.layout.copper.locked_nets) == 3
    assert editor.router.bar.winfo_reqwidth() <= editor.winfo_toplevel().minsize()[0] - 24


def test_fabrication_export(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    _, click = _route_mouse(editor, monkeypatch)
    editor.router.plane_toggle.invoke()
    archive = tmp_path / "rc-fabrication.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    click(7, 9)
    editor.router.fabrication.invoke()
    assert not archive.exists() and "cancel" in editor.notice.get()
    editor.router.cancel()
    editor.router.fabrication.invoke()
    with ZipFile(archive) as bundle:
        assert b"R1,1,1k" in bundle.read("BOM.csv")
        assert b"26.000000,-15.000000,270,Top,SMD" in bundle.read("PickPlace.csv")
        assert b"GND plane,PASS" in bundle.read("DFM.csv")
        assert b"X7.000000Y-14.080000" in bundle.read("rc-PTH.drl")
        assert b"39.000000X7.250000" in bundle.read("rc-B.Cu.gbr")
    editor.router.fabrication.invoke()
    assert "already exists" in editor.notice.get()
    editor.router.blank()
    assert not editor.layout.copper.tracks
    incomplete = tmp_path / "invalid.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(incomplete))
    editor.router.fabrication.invoke()
    assert "Could not export" in editor.notice.get() and not incomplete.exists()


def test_ground_plane_views_history_and_export(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    _route_mouse(editor, monkeypatch)
    editor.router.plane_toggle.invoke()
    view.update_idletasks()
    assert editor.layout.ground_plane and view.layout == editor.layout
    assert editor.canvas.find_withtag("ground-plane")
    assert "923.50" in editor.net_notice.get()
    assert any(c.get_label() == "B.Cu GND plane" for c in view.axes.collections)
    editor.selected_net.set("VIN")
    view.update_idletasks()
    assert not editor.canvas.find_withtag("ground-plane")
    assert not any(c.get_label() == "B.Cu GND plane" for c in view.axes.collections)
    editor.selected_net.set("All nets")
    editor.undo()
    assert not editor.router.plane.get() and not editor.canvas.find_withtag("ground-plane")
    editor.redo()
    assert editor.router.plane.get()
    archive = tmp_path / "rerouted-plane-default.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    with ZipFile(archive) as bundle:
        assert b'CircuForge GND' in bundle.read("rc-lowpass.kicad_pcb")
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        assert archive.read_bytes() == (Path(evidence) / archive.name).read_bytes()


def test_chain_lock_and_optimize(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    event, click = _route_mouse(editor, monkeypatch)
    router = editor.router
    router.push.set(True)
    click(7, 9)
    router.motion(event(12, 15.1))
    assert "GND, VOUT" in editor.notice.get()
    click(12, 15.1)
    click(18.0875, 9)
    editor.selected_net.set("VOUT")
    router.toggle_lock()
    locked = editor.layout
    assert locked == load_layout(Path(__file__).resolve().parents[2] / "examples/rc-chain.json")
    assert "VOUT" in router.lock_status.get()
    click(7, 11.54)
    assert not router.path
    router.clear_net()
    router.reset()
    router.blank()
    assert editor.layout == locked
    editor.selected_net.set("All nets")
    for name in ("chain", "optimized"):
        if name == "optimized":
            router.optimize_routes()
            assert "57.562" in editor.notice.get()
            assert editor.layout == view.layout
            editor.undo()
            assert editor.layout == locked
            editor.redo()
        archive = tmp_path / f"rerouted-{name}.zip"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
        editor.export_routed_project()
        assert archive.is_file()
        if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
            assert archive.read_bytes() == (Path(evidence) / archive.name).read_bytes()
    editor.selected_net.set("VOUT")
    router.toggle_lock()
    assert not editor.layout.copper.locked_nets


def test_shove_preview_rollback_and_export(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    event, click = _route_mouse(editor, monkeypatch)
    router = editor.router
    initial = editor.layout
    router.push.set(True)
    click(7, 9)
    base = router.base
    router.motion(event(12, 11.4))
    assert "Shove VOUT" in editor.notice.get()
    assert router.base == base and editor.layout == initial
    click(12, 11.4)
    assert router.base != base
    router.back()
    assert router.base == base and router.path == [(7, 9)]
    click(12, 11.4)
    router.cancel()
    assert editor.layout == initial and not editor.has_changes
    click(7, 9)
    click(7, 11.54)
    assert router.base == base and editor.canvas.find_withtag("conflict")
    click(12, 11.4)
    click(18.0875, 9)
    view.update_idletasks()
    edited = editor.layout
    assert view.layout == edited and edited != initial and not route_layout(edited).error
    assert any(t.net == "VOUT" and t.end[1] == 12.04 for t in edited.copper.tracks)
    editor.undo()
    assert editor.layout == initial
    editor.redo()
    assert editor.layout == edited
    archive = tmp_path / "rerouted-shove.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    assert archive.is_file()
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        assert archive.read_bytes() == (Path(evidence) / archive.name).read_bytes()


def test_manual_copper_draw_rear_via_and_edit(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    event, click = _route_mouse(editor, monkeypatch)
    click(26, 15.95)
    click(23, 18)
    editor.router.via()
    assert editor.router.via_point == (23, 18)
    original = editor.layout
    editor.undo_button.invoke()
    assert not editor.router.via_point and editor.router.layer == "F.Cu"
    editor.undo_button.invoke()
    assert len(editor.router.path) == 1
    editor.redo_button.invoke()
    editor.redo_button.invoke()
    assert editor.router.layer == "B.Cu" and editor.router.via_point == (23, 18)
    assert editor.layout == original
    click(7, 14.08)
    view.update_idletasks()
    assert editor.layout.copper.via == ("GND", (23, 18))
    assert editor.canvas.find_withtag("B.Cu") and "B.Cu" in view.net_notice.get()
    archive = tmp_path / "manual-via.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    with ZipFile(archive) as bundle:
        assert b"(via (at 23 18)" in bundle.read("rc-lowpass.kicad_pcb")
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        assert archive.read_bytes() == (Path(evidence) / "rerouted-manual-via.zip").read_bytes()
    editor._start_drag(event(15, 16.04))
    editor._drag(event(15, 20))
    editor._end_drag(event(15, 20))
    rear = [t for t in editor.layout.copper.tracks if t.layer == "B.Cu"]
    assert len(rear) == 2 and rear[0].end == rear[1].start == (15, 20)
    reshaped = editor.layout
    editor.undo()
    assert editor.layout.copper.via == ("GND", (23, 18))
    assert len([t for t in editor.layout.copper.tracks if t.layer == "B.Cu"]) == 1
    editor.undo()
    assert editor.layout == original
    editor.redo()
    editor.redo()
    assert editor.layout == reshaped


def test_manual_copper_drag_bend_delete_and_cancel(board_scene, monkeypatch):
    editor, view, _ = board_scene
    event, click = _route_mouse(editor, monkeypatch)
    before = editor.layout
    editor._start_drag(event(12, 9))
    editor._drag(event(12, 12))
    assert editor.canvas.find_withtag("conflict")
    editor._end_drag(event(12, 12))
    assert editor.layout == before and not editor.has_changes
    for a, b in [((12, 9), (12, 7)), ((12, 7), (13, 6))]:
        editor._start_drag(event(*a))
        editor._drag(event(*b))
        editor._end_drag(event(*b))
        assert editor.layout == view.layout and len(editor.layout.copper.tracks) == 8
        assert editor.layout.copper.tracks[0].end == b == editor.layout.copper.tracks[1].start
    editor._remove_corner(event(13, 6))
    assert len(editor.layout.copper.tracks) == 7
    editor.router.blank()
    assert "incomplete" in editor.geometry_notice.get()
    click(7, 9)
    click(9, 7)
    editor.router.back()
    assert editor.router.path == [(7, 9)]
    editor._escape()
    assert not editor.router.path and not editor.layout.copper.tracks
    click(7, 9)
    click(18.0875, 9)
    editor.export_routed_project()
    assert "incomplete" in editor.notice.get()
    editor.auto_place()
    assert "Manual copper" in editor.notice.get()
    editor.selected_net.set("VIN")
    editor.router.clear_net()
    assert not editor.layout.copper.tracks
    editor.router.toggle.invoke()
    assert not editor.router.enabled.get()


@pytest.mark.parametrize("mode,name", [("Rounded", "rounded"), ("L · Bottom right", "l")])
def test_outline_preview_export_and_undo(board_scene, tmp_path, monkeypatch, mode, name):
    editor, view, _ = board_scene
    original = editor.layout
    editor.size_button.invoke()
    panel = editor.outline
    panel.mode.set(mode)
    panel.changed()
    panel.first.set("4" if mode == "Rounded" else "10")
    panel.second.set("8")
    view.update_idletasks()
    assert editor.size_panel.winfo_reqwidth() <= editor.winfo_toplevel().minsize()[0] - 24
    editor.apply_size()
    editor.copper_toggle.invoke()
    view.update_idletasks()
    shaped = editor.layout
    assert shaped == view.layout and shaped.size.vertices
    assert len(editor.canvas.coords("board-outline")) == 2 * len(shaped.size.vertices)
    assert any(c.get_label() == "Board outline" for c in view.axes.collections)
    archive = tmp_path / "shape.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    with ZipFile(archive) as bundle:
        assert bundle.read("rc-lowpass.kicad_pcb").count(b"(gr_line ") == len(shaped.size.vertices)
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        assert archive.read_bytes() == (Path(evidence) / f"rerouted-outline-{name}.zip").read_bytes()
    editor.undo()
    assert editor.layout == view.layout == original
    editor.redo()
    assert editor.layout == view.layout == shaped


def test_outline_drag_insert_move_remove_and_reject_crossing(board_scene, monkeypatch):
    editor, view, _ = board_scene
    monkeypatch.setattr(editor, "_transform", lambda: (10, 20, 20))
    editor.open_size(edit=True)

    def event(x, y):
        return SimpleNamespace(x=x*10+20, y=y*10+20)

    def drag(a, b):
        editor._start_drag(event(*a))
        editor._drag(event(*b))
        assert editor.canvas.find_withtag("outline-draft")
        editor._end_drag(event(*b))

    drag((20, 0), (20, 4))
    assert len(editor.layout.size.vertices) == 5
    drag((20, 4), (18, 5))
    assert (18, 5) in editor.layout.size.vertices
    before = editor.layout
    drag((18, 5), (18, 26))
    assert editor.layout == view.layout == before
    editor._remove_corner(event(18, 5))
    assert len(editor.layout.size.perimeter) == 4
    editor.undo()
    assert editor.layout == before


def test_mounting_holes_preview_history_export(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    original = editor.layout
    for x, y, diameter in ((13, 10, 3.2), (36, 21, 2.2)):
        editor.hole_button.invoke()
        for field, value in zip(editor.hole_fields.values(), (x, y, diameter)):
            field.set(str(value))
        view.update_idletasks()
        assert editor.hole_panel.winfo_reqwidth() <= editor.winfo_toplevel().minsize()[0] - 24
        editor.apply_hole()
    editor.copper_toggle.invoke()
    view.update_idletasks()
    layout = editor.layout
    assert view.layout == layout and len(editor.canvas.find_withtag("mounting-hole")) == 2
    assert any(c.get_label() == "Drilled board" for c in view.axes.collections)
    assert len(editor.canvas.find_withtag("trace")) == 10
    archive = tmp_path / "holes.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    with ZipFile(archive) as bundle:
        assert bundle.read("rc-lowpass.kicad_pcb").count(b"np_thru_hole") == 2
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        assert archive.read_bytes() == (Path(evidence) / "rerouted-holes.zip").read_bytes()
    path = tmp_path / "holes.json"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(path))
    assert editor.save_layout() and load_layout(path) == layout
    editor.open_holes()
    editor.hole_choice.current(1)
    editor._select_hole()
    assert editor.hole_fields["diameter_mm"].get() == "3.2"
    editor.hole_fields["x_mm"].set("1")
    editor.apply_hole()
    assert "inside" in editor.notice.get() and editor.layout == layout
    editor.hole_fields["x_mm"].set("19")
    editor.apply_hole()
    assert "R1 overlaps mounting hole H1" in editor.geometry_notice.get()
    editor.open_holes()
    editor.hole_choice.current(1)
    editor.delete_hole()
    assert editor.layout.holes == layout.holes[1:]
    for _ in range(4):
        editor.undo()
    assert view.layout == editor.layout == original
    editor.redo()
    editor.redo()
    assert view.layout == editor.layout == layout and not editor.has_changes


def test_keepout_history_preview_and_export(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    original = editor.layout
    editor.keepout_button.invoke()
    view.update_idletasks()
    assert editor.keepout_panel.winfo_reqwidth() <= editor.winfo_toplevel().minsize()[0] - 24
    editor.apply_keepout()
    assert editor.layout == original and not editor.has_changes
    for value, coordinate in zip(editor.area_fields.values(), (12, 7, 14, 13)):
        value.set(str(coordinate))
    editor.apply_keepout()
    view.update_idletasks()
    saved = editor.layout
    assert len(saved.keepouts) == 1 and view.layout == saved and editor.has_changes
    assert len(editor.canvas.find_withtag("keepout")) == 1
    assert sum(c.get_label() == "Keep-out 1" for c in view.axes.collections) == 2
    archive = tmp_path / "keepout.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    with ZipFile(archive) as bundle:
        assert b"(keepout " in bundle.read("rc-lowpass.kicad_pcb")
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        assert archive.read_bytes() == (Path(evidence) / "rerouted-keepout.zip").read_bytes()
    editor.open_size()
    editor.width_mm.set("11")
    editor.apply_size()
    assert "cut off" in editor.notice.get() and editor.layout == saved
    editor.open_keepouts()
    editor.area_choice.current(1)
    editor._select_area()
    assert editor.area_fields["right"].get() == "14"
    editor.area_fields["right"].set("20")
    editor.apply_keepout()
    assert "R1 overlaps keep-out 1" in editor.geometry_notice.get()
    editor.open_keepouts()
    editor.area_choice.current(1)
    editor.delete_keepout()
    assert editor.layout == original and not editor.canvas.find_withtag("keepout")
    editor.undo()
    editor.undo()
    assert editor.layout == view.layout == saved
    editor.redo()
    assert editor.layout.keepouts[0].right == 20


def test_placement_lock_history_save_and_reopen(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    original = editor.layout
    for ref in ("R1", "C1"):
        editor.lock_buttons[ref].invoke()
    locked = editor.layout
    assert locked.locked == ("C1", "R1") and editor.has_changes
    path = tmp_path / "locked.json"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(path))
    assert editor.save_layout() and not editor.has_changes
    editor.lock_buttons["J1"].invoke()
    all_locked = editor.layout
    editor.auto_button.invoke()
    assert editor.layout == all_locked and "All parts are locked" in editor.notice.get()
    editor.undo()
    assert editor.layout == locked and not editor.lock_vars["J1"].get()
    editor.auto_button.invoke()
    view.update_idletasks()
    placed = editor.layout
    assert placed == view.layout and placed.placements[0] != original.placements[0]
    assert placed.placements[1:] == original.placements[1:]
    assert "No 3D body contact" in view.collision_notice.get()
    editor.undo()
    assert editor.layout == locked and not editor.has_changes
    editor.redo()
    assert editor.layout == placed
    editor.lock_buttons["R1"].invoke()
    monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
    monkeypatch.setattr(filedialog, "askopenfilename", lambda **kwargs: str(path))
    editor.open_layout()
    assert editor.layout == view.layout == locked
    assert {r for r, v in editor.lock_vars.items() if v.get()} == {"R1", "C1"}
    assert not editor.has_changes


def test_auto_place_updates_preview_export_and_single_undo(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    original = editor.layout
    editor.auto_button.invoke()
    view.update_idletasks()
    assert editor.auto_button.master.winfo_reqwidth() <= editor.winfo_toplevel().minsize()[0] - 24
    placed = editor.layout
    assert placed == view.layout and placed != original and editor.has_changes
    assert view.collision_notice.get() == "No 3D body contact" and not view.geometry_notice.get()
    assert "F.Cu" in view.net_notice.get() and editor.canvas.find_withtag("trace")
    assert "53.01 mm" in editor.notice.get() and "11.27 mm" in editor.notice.get()
    archive = tmp_path / "auto.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    with ZipFile(archive) as bundle:
        assert b"(segment " in bundle.read("rc-lowpass.kicad_pcb")
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        assert archive.read_bytes() == (Path(evidence) / "rerouted-auto-40x25.zip").read_bytes()
    editor.auto_button.invoke()
    assert "No shorter route" in editor.notice.get()
    editor.undo()
    assert editor.layout == view.layout == original and not editor.has_changes
    editor.redo()
    assert editor.layout == view.layout == placed


def test_board_resize_preview_route_and_undo(board_scene, tmp_path, monkeypatch):
    editor, view, _ = board_scene
    original = editor.layout
    editor.copper_toggle.invoke()
    view.dimension_button.invoke()
    editor.size_button.invoke()
    editor.width_mm.set("nan")
    editor.apply_size()
    assert not editor.has_changes and "10–100" in editor.notice.get()
    editor.width_mm.set("70")
    editor.height_mm.set("45")
    editor.scale_centres.set(True)
    editor.apply_size()
    view.update_idletasks()
    resized = editor.layout
    assert editor.has_changes and resized == view.layout
    assert "70 × 45 mm" in editor.winfo_toplevel().title()
    assert editor.size_panel.winfo_reqwidth() <= editor.winfo_toplevel().minsize()[0] - 24
    assert "70 × 45" in view.dimension_button.cget("text")
    assert "70 mm" in {line.get_label() for line in view.axes.lines}
    assert view.axes.get_xlim()[1] > 70 and "F.Cu" in view.net_notice.get()
    assert resized.placements[2].x_mm == 45.5
    editor.undo()
    view.update_idletasks()
    assert not editor.has_changes and view.layout == original
    editor.redo()
    assert view.layout == resized
    archive = tmp_path / "resized.zip"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(archive))
    editor.export_routed_project()
    with ZipFile(archive) as bundle:
        pcb = bundle.read("rc-lowpass.kicad_pcb")
        assert b"(end 70 45)" in pcb and b"(segment " in pcb
    editor.open_size()
    editor.width_mm.set("20")
    editor.apply_size()
    view.update_idletasks()
    assert editor.layout.placements == resized.placements and "Copper hidden" in view.net_notice.get()
    assert "outside" in view.geometry_notice.get()


def test_3d_ruler_dimensions_contact_and_history(board_scene):
    editor, view, mouse = board_scene
    view.set_view("Top")
    view.pair_selector.set("J1 – R1")
    view.pair_selector.event_generate("<<ComboboxSelected>>")
    view.dimension_button.invoke()
    view.update_idletasks()
    assert "40 × 25 × 1.6 mm" in view.dimension_button.cget("text")
    assert "12.266 mm" in view.distance_notice.get() and "9.730 mm" in view.distance_notice.get()
    lines = {line.get_label(): line.get_data_3d() for line in view.axes.lines}
    assert tuple(lines["40 mm"][0]) == (0, 40)
    assert tuple(lines["25 mm"][1]) == (0, 25)
    assert tuple(lines["XY centre spacing"][1]) == pytest.approx((11.54, 9))
    assert not editor.has_changes and not editor._undo
    editor.selected.set("R1")
    for x, state in ((9.5, "No 3D body contact"), (9.27, "Touching"), (9.26, "3D collision")):
        editor._move(x, 9, 0)
        view.update_idletasks()
        assert view.geometry_notice.get() and state in view.collision_notice.get()
    assert "0.000 mm" in view.distance_notice.get()
    editor.undo()
    view.update_idletasks()
    assert "Touching" in view.collision_notice.get()
    view.pair_selector.set("Off")
    view.dimension_button.invoke()
    editor.redo()
    view.update_idletasks()
    assert "3D collision" in view.collision_notice.get()
    assert not view.axes.lines and not view.distance_notice.get()
    assert view.axes.elev == 90


def test_3d_measures_provisional_drag_and_cancels(board_scene):
    editor, view, mouse = board_scene
    view.set_view("Top")
    view.pair_selector.set("R1 – C1")
    view.pair_selector.event_generate("<<ComboboxSelected>>")
    view.update_idletasks()
    before = view.distance_notice.get()
    assert "6.988 mm" in before
    view.edit_button.invoke()
    mouse("button_press_event", (19, 9, .64))
    mouse("motion_notify_event", (26, 15, .64))
    assert "3D collision" in view.collision_notice.get() and "0.000 mm" in view.distance_notice.get()
    view._escape()
    view.update_idletasks()
    assert view.distance_notice.get() == before and not editor.has_changes
    assert "No 3D body contact" in view.collision_notice.get()


def test_3d_standard_views_project_board_and_preserve_edit_history(board_scene):
    from mpl_toolkits.mplot3d import proj3d

    editor, view, mouse = board_scene
    axes = view.axes
    original = editor.layout
    toolbar = view.fullscreen_button.master
    buttons = {button.cget("text"): button for button in toolbar.winfo_children()}

    def projected(x, y, z):
        return np.array(proj3d.proj_transform(x, y, z, axes.get_proj())[:2])

    view.edit_button.invoke()
    mouse("button_press_event", (7, 9, 2.5))
    mouse("motion_notify_event", (14, 9, 2.5))
    assert view._draft is not None
    for name, direction in (("Bottom", -1), ("Top", 1)):
        buttons[name].invoke()
        view.update_idletasks()
        assert view._draft is None and not view.editing.get()
        origin = projected(0, 0, 0)
        assert (projected(1, 0, 0) - origin)[0] * direction > 0
        assert (projected(0, 1, 0) - origin)[1] < 0
        assert projected(0, 0, 8) == pytest.approx(origin)
    buttons["Isometric"].invoke()
    origin = projected(0, 0, 0)
    lengths = [np.linalg.norm(projected(*point) - origin) for point in np.eye(3)]
    assert lengths == pytest.approx([lengths[0]] * 3)
    assert editor.layout == original and not editor.has_changes and not editor._undo


def test_3d_focus_tracks_part_selection_and_rotation(board_scene):
    editor, view, mouse = board_scene
    axes = view.axes
    focus, = (b for b in view.part_selector.master.winfo_children()
              if isinstance(b, ttk.Button) and b.cget("text") == "Focus")
    view.set_view("Top")
    view.edit_button.invoke()
    mouse("button_press_event", (19, 9, .64))
    mouse("button_release_event", (19, 9, .64))
    assert editor.active_part.ref == view.part_selector.get() == "R1"
    focus.invoke()
    assert np.mean(axes.get_xlim()) == pytest.approx(19)
    assert np.mean(axes.get_ylim()) == pytest.approx(9)
    assert not editor.has_changes
    view.part_selector.set("C1")
    view.part_selector.event_generate("<<ComboboxSelected>>")
    view.update_idletasks()
    assert editor.x.get() == "26" and editor.y.get() == "15"
    view.set_view("Bottom")
    focus.invoke()
    assert axes.elev == 90 and np.mean(axes.get_ylim()) == pytest.approx(15)
    editor.selected.set("J1")
    editor.rotate()
    view.set_view("Isometric")
    focus.invoke()
    view.update_idletasks()
    limits = axes.get_xlim(), axes.get_ylim(), axes.get_zlim()
    assert np.mean(limits[0]) == pytest.approx((.15 + 8.8) / 2)
    assert np.mean(limits[1]) == pytest.approx(9)
    assert limits[2][0] < -3.2 and limits[2][1] > 8.5
    view.set_view("Bottom")
    assert limits == (axes.get_xlim(), axes.get_ylim(), axes.get_zlim())
    view.reset_view()
    assert axes.get_xlim()[1] >= 40 and axes.get_ylim()[0] >= 25
    editor.undo()
    assert not editor.has_changes


def test_3d_fullscreen_is_local_and_escape_cancels_drag_first(board_scene, monkeypatch):
    editor, view, mouse = board_scene
    window = view.winfo_toplevel()
    assert window.bind("<F11>") and window.bind("<Escape>")
    changes = []

    def attributes(name, *args):
        assert name == "-fullscreen"
        if args:
            changes.append(args[0])
        return int(changes[-1]) if changes else 0

    # Exercise window-manager requests without ever mapping the test window.
    monkeypatch.setattr(window, "attributes", attributes)
    view.fullscreen_button.invoke()
    assert changes == [True] and "Exit" in view.fullscreen_button.cget("text")
    view.edit_button.invoke()
    mouse("button_press_event", (7, 9, 2.5))
    mouse("motion_notify_event", (12, 9, 2.5))
    assert view._draft is not None
    view._escape()
    assert view._draft is None and changes == [True]
    view._escape()
    assert changes == [True, False] and not editor.has_changes
    view.toggle_fullscreen()
    view.toggle_fullscreen()
    assert changes == [True, False, True, False]
    assert window.state() == "withdrawn" and not view.winfo_ismapped()


def test_3d_packages_do_not_autoscale_padded_faces(monkeypatch):
    from matplotlib.figure import Figure
    from circuforge.desktop.board_preview import _draw_package

    axes = Figure().add_subplot(projection="3d", proj_type="ortho")
    monkeypatch.setattr(axes, "auto_scale_xyz", lambda *a, **kw: pytest.fail("Unexpected autoscaling"))
    for part in reference_layout().placements:
        _draw_package(axes, part, False)
    assert len(axes.collections) == 4


def test_3d_drag_rotate_and_restore_copper(board_scene, tmp_path):
    editor, view, mouse = board_scene
    original = editor.layout
    editor.grid_choice.set("1")
    editor.show_copper.set(True)
    editor._refresh_net()
    view.axes.view_init(elev=53, azim=117, roll=21)
    view._zoom(.8)
    view.update_idletasks()
    camera = view.axes.get_xlim()
    original_bounds = view.parts[1].bounds
    grab = (19.6, 9, .65)
    mouse("button_press_event", grab, 3)
    mouse("button_release_event", grab, 3)
    assert not editor.has_changes
    view.edit_button.invoke()
    mouse("button_press_event", grab)
    mouse("motion_notify_event", (20.6, 10, .65))
    mouse("motion_notify_event", (21.6, 11, .65))
    assert editor.layout == original and "F.Cu" not in view.net_notice.get()
    assert view.parts[1].bounds != original_bounds and "R1" in view.hint.get()
    mouse("button_release_event", (21.6, 11, .65))
    moved = editor.layout
    assert editor.active_part == Placement(ref="R1", x_mm=21, y_mm=11)
    assert editor.has_changes and "F.Cu" in view.net_notice.get()
    mouse("button_press_event", (21, 11, .65), 3)
    mouse("button_release_event", (21, 11, .65), 3)
    assert editor.active_part.rotation_deg == 90
    assert (view.axes.elev, view.axes.azim, view.axes.roll, view.axes.get_xlim()) == (53, 117, 21, camera)
    path = tmp_path / "edited.json"
    save_layout(editor.layout, path)
    assert load_layout(path) == view.layout
    editor.undo()
    assert editor.layout == moved
    editor.undo()
    assert not editor.has_changes and editor.layout == original
    editor.redo()
    assert view.layout == moved


def test_3d_pick_side_and_nearest_body_and_interrupt_drag(board_scene):
    editor, view, mouse = board_scene
    view.edit_button.invoke()
    view.axes.view_init(elev=20, azim=0)
    view.canvas.draw()
    # The point is on J1's +X wall, below the projected top face.
    mouse("button_press_event", (8.27, 11, 1))
    assert view._drag.part.ref == "J1"
    mouse("motion_notify_event", (11.27, 11, 1))
    editor._move(19, 9, 0)
    mouse("button_release_event", (11.27, 11, 1))
    assert editor.active_part == Placement(ref="J1", x_mm=19, y_mm=9)
    view.axes.view_init(elev=90, azim=-90)
    view.canvas.draw()
    mouse("button_press_event", (19, 9, 2.5), 3)
    mouse("button_release_event", (19, 9, 2.5), 3)
    assert editor.active_part == Placement(ref="J1", x_mm=19, y_mm=9, rotation_deg=90)
    assert editor.layout.placements[1].rotation_deg == 0


def test_3d_cancel_and_recover_from_under_board(board_scene):
    editor, view, mouse = board_scene
    view.axes.view_init(elev=-30, azim=90)
    view.edit_button.invoke()
    assert view.axes.elev == 31
    original = view.parts
    mouse("button_press_event", (35, 20, 0))
    assert view._drag is None
    for cancel in ("escape", "outside", "mode"):
        mouse("button_press_event", (7, 9, 2.5))
        mouse("motion_notify_event", (19, 9, 2.5))
        assert view.geometry_notice.get() and view.parts != original
        if cancel == "escape":
            view._cancel()
        elif cancel == "mode":
            view.edit_button.invoke()
        mouse("button_release_event", (500 if cancel == "outside" else 19, 9, 2.5))
        assert not editor.has_changes and view.parts == original and not view.geometry_notice.get()
    assert editor.undo_button.instate(["disabled"])
    angle = view.axes.azim
    mouse("button_press_event", (19, 9, .65))
    mouse("motion_notify_event", (24, 9, .65))
    mouse("button_release_event", (24, 9, .65))
    assert view.axes.azim != angle and not editor.has_changes


def test_preview_tracks_placement_and_reopened_layout(tmp_path, monkeypatch):
    from circuforge.desktop import board_preview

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
    monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
    monkeypatch.setattr(board_preview, "_prism", record)
    try:
        editor = build_editor(root)
        editor.open_preview()
        preview = editor.preview
        root.update_idletasks()
        assert preview.winfo_toplevel().state() == "withdrawn" and not preview.winfo_ismapped()
        assert drawn[0] == ((0, 0, 40, 25), -1.6, 0)
        assert {"R1 package", "C1 package", "J1 package", "J1 tails"} <= {
            artist.get_label() for artist in preview.axes.collections
        }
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


def test_board_history_groups_drag_and_restores_preview(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def hidden(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", hidden)
    monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
    try:
        editor = build_editor(root)
        editor.open_preview()
        preview = editor.preview
        root.update_idletasks()
        assert root.state() == preview.winfo_toplevel().state() == "withdrawn"
        undo, redo = editor.undo_button, editor.redo_button
        assert undo.instate(["disabled"]) and redo.instate(["disabled"])
        baseline = editor.layout
        original_scene = preview.parts
        scale, left, top = editor._transform()

        def point(x, y):
            return SimpleNamespace(x=left + x * scale, y=top + y * scale)

        editor._start_drag(point(7, 9))
        editor._drag(point(10, 10))
        editor._drag(point(12.25, 11.5))
        assert editor.layout != baseline and undo.instate(["disabled"])
        editor._end_drag(None)
        moved = editor.layout
        root.update_idletasks()
        moved_scene = preview.parts
        editor.rotate()
        rotated = editor.layout
        root.update_idletasks()
        rotated_scene = preview.parts
        assert rotated_scene != moved_scene

        undo.invoke()
        root.update_idletasks()
        assert editor.layout == moved and preview.parts == moved_scene
        undo.invoke()
        root.update_idletasks()
        assert editor.layout == baseline and preview.parts == original_scene
        assert undo.instate(["disabled"])
        editor.apply_position()  # A no-op preserves the redo chain.
        editor._start_drag(point(7, 9))
        editor._drag(point(0, 9))
        assert "outside" in editor.geometry_notice.get()
        editor._drag(point(7, 9))
        editor._end_drag(None)
        root.update_idletasks()
        assert undo.instate(["disabled"])
        assert editor.layout == baseline and preview.parts == original_scene

        path = tmp_path / "saved layout.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(path))
        editor.save_layout()
        redo.invoke()
        root.update_idletasks()
        assert editor.layout == moved and preview.parts == moved_scene
        redo.invoke()
        root.update_idletasks()
        assert editor.layout == rotated and preview.parts == rotated_scene
        assert redo.instate(["disabled"])

        undo.invoke()
        editor.x.set("NaN")
        editor.apply_position()
        assert editor.layout == moved and redo.instate(["!disabled"])
        broken = tmp_path / "broken layout.json"
        broken.write_text("invalid", encoding="utf-8")
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(broken))
        editor.open_layout()
        assert undo.instate(["!disabled"]) and redo.instate(["!disabled"])
        editor.x.set("0")
        editor.apply_position()
        assert "outside" in editor.geometry_notice.get() and redo.instate(["disabled"])
        undo.invoke()
        assert editor.layout == moved and "outside" not in editor.geometry_notice.get()
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(path))
        editor.open_layout()
        root.update_idletasks()
        assert editor.layout == baseline and preview.parts == original_scene
        assert undo.instate(["disabled"]) and redo.instate(["disabled"])
    finally:
        root.destroy()


def test_unsaved_layout_survives_cancel_and_failed_save(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        editor = build_editor(root)
        root.update_idletasks()
        clean_title = root.title()
        editor.rotate()
        modified = editor.layout
        dirty_title = root.title()
        assert "Unsaved changes" in dirty_title
        editor.undo_button.invoke()
        assert root.title() == clean_title
        editor.redo_button.invoke()
        assert root.title() == dirty_title

        prior = tmp_path / "prior.json"
        save_layout(reference_layout(), prior)
        original_bytes = prior.read_bytes()
        broken = tmp_path / "broken.json"
        broken.write_text("invalid", encoding="utf-8")
        choices = iter([None, True, True, True])
        prompts = []

        def ask(*args, **options):
            prompts.append(options)
            return next(choices)

        monkeypatch.setattr(messagebox, "askyesnocancel", ask)
        for source in ("", str(broken)):
            monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: source)
            editor.open_layout()
        assert not prompts and editor.layout == modified

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(prior))
        editor.open_layout()  # Cancel the open.
        assert editor.layout == modified and root.title() == dirty_title
        assert prompts[-1] == {"parent": root, "default": messagebox.CANCEL}
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: "")
        editor.open_layout()  # Choose Save, then cancel its file dialog.
        assert editor.layout == modified and root.title() == dirty_title
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(prior))
        editor.open_layout()  # Existing layouts are protected.
        assert editor.layout == modified and prior.read_bytes() == original_bytes
        assert "output already exists" in editor.notice.get()

        new_path = tmp_path / "saved edits.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(new_path))
        editor.open_layout()
        assert load_layout(new_path) == modified and prior.read_bytes() == original_bytes
        assert editor.layout == reference_layout() and root.title() == clean_title
        assert editor.undo_button.instate(["disabled"])

        editor.rotate()
        target = tmp_path / "second save.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(target))
        assert editor.save_layout() and root.title() == clean_title
        editor.undo_button.invoke()
        assert root.title() == dirty_title and load_layout(target) == modified
        editor.redo_button.invoke()
        assert root.title() == clean_title
    finally:
        root.destroy()


def test_close_guards_board_windows_and_deferred_desktop_shutdown(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    closed = False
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
        first, = windows[0].winfo_children()
        first.rotate()
        replies = iter([None, False, None, None, True, False])
        parents = []

        def ask(*args, **options):
            parents.append(options["parent"])
            return next(replies)

        monkeypatch.setattr(messagebox, "askyesnocancel", ask)
        root.tk.call(windows[0].protocol("WM_DELETE_WINDOW"))
        assert windows[0].winfo_exists()
        app.open_reference_board()
        second, = windows[1].winfo_children()
        second.rotate()
        root.update_idletasks()
        app.close()
        assert all(window.winfo_exists() for window in windows)
        assert all("Unsaved changes" in window.title() for window in windows)

        app.controller.busy = True
        app.close()
        assert app.closing and len(parents) == 3
        preserved = tmp_path / "desktop-close.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(preserved))
        expected = first.layout

        def completed():
            app.controller.busy = False
            return RunEvent(tmp_path, error="simulated completion")

        monkeypatch.setattr(app.controller, "poll", completed)
        root.after_cancel(app._poll_id)
        app._poll()
        assert not app.closing and not app.controller.busy
        assert app.details.get() == "simulated completion"
        assert all(window.winfo_exists() for window in windows)
        assert not preserved.exists()

        app.controller.busy = True
        app.close()
        root.after_cancel(app._poll_id)
        app._poll()
        closed = True
        assert load_layout(preserved) == expected
        assert parents == [windows[0], windows[0], windows[1], windows[0], windows[0], windows[1]]
        assert not root.tk.call("after", "info")
    finally:
        if not closed:
            root.destroy()


@pytest.mark.parametrize("extension", [".kicad_pcb", ".zip"])
def test_import_kicad_button_preserves_draft_and_opens_an_unsaved_layout(tmp_path, monkeypatch, extension):
    root = tk.Tk()
    root.withdraw()
    try:
        editor = build_editor(root)
        root.update_idletasks()
        button, = (widget for widget in editor.file_actions.winfo_children()
                   if isinstance(widget, ttk.Button) and widget.cget("text") == "Import KiCad…")
        assert editor.file_actions.winfo_reqwidth() <= root.minsize()[0] - 24
        clean_title = root.title()
        pcb = tmp_path / f"Reference board{extension}"
        expected = editor.layout
        if extension == ".zip":
            export_reference_project(load_reference_rc_passives(), expected, pcb)
        else:
            export_reference_board(expected, pcb)
        editor.rotate()
        draft = editor.layout
        invalid = tmp_path / f"Invalid board{extension}"
        invalid.write_text("(kicad_pcb", encoding="utf-8")

        def unexpected_prompt(*args, **kwargs):
            pytest.fail("An unreadable or cancelled import asked to discard the draft")

        monkeypatch.setattr(messagebox, "askyesnocancel", unexpected_prompt)
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: "")
        button.invoke()
        assert editor.layout == draft
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(invalid))
        button.invoke()
        assert "Could not import KiCad file" in editor.notice.get()
        assert editor.layout == draft and editor.undo_button.instate(["!disabled"])

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(pcb))
        monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: None)
        button.invoke()
        assert editor.layout == draft and editor.undo_button.instate(["!disabled"])
        original = pcb.read_bytes()
        monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
        button.invoke()
        assert editor.layout == expected and pcb.read_bytes() == original
        assert editor.notice.get().startswith(f"Imported {pcb.name}.")
        assert "Unsaved changes" in root.title() and editor.undo_button.instate(["disabled"])
        saved = tmp_path / "Imported layout.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(saved))
        assert editor.save_layout() and root.title() == clean_title
        assert load_layout(saved) == expected
    finally:
        root.destroy()


def test_net_inspector_highlights_pins_and_tracks_restored_placement(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        editor = build_editor(root)
        root.update_idletasks()
        assert editor.net_selector.master.winfo_reqwidth() <= root.minsize()[0] - 24
        canvas = editor.canvas
        baseline = editor.layout
        baseline_title = root.title()
        mapping = {
            "VIN": ("J1.1", "R1.1"),
            "VOUT": ("J1.2", "R1.2", "C1.1"),
            "GND": ("J1.3", "C1.2"),
        }

        def select(net):
            editor.net_selector.current(editor.net_selector["values"].index(net))

        def check_visible(net):
            root.update_idletasks()
            assert editor.net_selector.master.winfo_reqwidth() <= root.minsize()[0] - 24
            expected = mapping[net]
            assert editor.net_notice.get() == ", ".join(expected)
            assert set(canvas.find_withtag("highlighted-pad")) == {
                item for pin in expected for item in canvas.find_withtag(f"pad:{pin}")
            }
            guides = canvas.find_withtag(f"net-guide:{net}")
            assert guides == canvas.find_withtag("net-guide") and len(guides) == len(expected) - 1

        assert len(canvas.find_withtag("net-guide")) == 4
        editor.x.set("12.25")  # Inspecting a net leaves unsubmitted coordinates intact.
        for net in mapping:
            select(net)
            check_visible(net)
        assert editor.layout == baseline and root.title() == baseline_title
        assert editor.undo_button.instate(["disabled"]) and editor.x.get() == "12.25"
        select("VOUT")
        guide = canvas.coords(canvas.find_withtag("net-guide:VOUT")[0])
        editor.y.set("11.5")
        editor.apply_position()
        editor.rotate()
        moved_layout = editor.layout
        check_visible("VOUT")
        moved_guide = canvas.coords(canvas.find_withtag("net-guide:VOUT")[0])
        assert moved_guide != guide
        scale, left, top = editor._transform()
        assert moved_guide[:2] == pytest.approx((left + 9.71 * scale, top + 11.5 * scale))
        editor.undo()
        editor.undo()
        check_visible("VOUT")
        assert canvas.coords(canvas.find_withtag("net-guide:VOUT")[0]) == guide
        editor.redo()
        editor.redo()
        assert canvas.coords(canvas.find_withtag("net-guide:VOUT")[0]) == moved_guide
        path = tmp_path / "Saved net placement.json"
        save_layout(moved_layout, path)
        editor.undo()
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(path))
        monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kw: False)
        editor.open_layout()
        assert editor.layout == moved_layout
        check_visible("VOUT")
        assert canvas.coords(canvas.find_withtag("net-guide:VOUT")[0]) == moved_guide
        select("All nets")
        assert len(canvas.find_withtag("net-guide")) == 4 and not canvas.find_withtag("highlighted-pad")
    finally:
        root.destroy()


def test_copper_matches_kicad_in_both_views_and_follows_edits(tmp_path, monkeypatch):
    from circuforge.desktop import board_preview

    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel
    faces = []
    make_face = board_preview._trace_face

    def withdrawn(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    def capture(trace):
        points = make_face(trace)
        faces.append(points)
        return points

    monkeypatch.setattr(tk, "Toplevel", withdrawn)
    monkeypatch.setattr(board_preview, "_trace_face", capture)
    try:
        editor = build_editor(root)
        canvas = editor.canvas
        monkeypatch.setattr(editor, "_transform", lambda: (12, 5, 8))
        board = tmp_path / "reference.kicad_pcb"
        export_reference_board(editor.layout, board, routed=True)
        segments = re.findall(
            r'\(segment \(start ([\d.]+) ([\d.]+)\) \(end ([\d.]+) ([\d.]+)\)'
            r' \(width ([\d.]+)\) \(layer "F.Cu"\) \(net (\d+)\)', board.read_text(encoding="utf-8"),
        )
        assert len(segments) == 7
        editor.copper_toggle.invoke()
        editor.open_preview()
        preview = editor.preview
        root.update_idletasks()
        assert not root.winfo_ismapped() and not preview.winfo_ismapped()
        assert not canvas.find_withtag("net-guide")
        assert editor.net_selector.master.winfo_reqwidth() <= root.minsize()[0] - 24
        for item, face, segment in zip(canvas.find_withtag("trace"), faces, segments, strict=True):
            x1, y1, x2, y2, width = map(float, segment[:5])
            net = {"1": "VIN", "2": "VOUT", "3": "GND"}[segment[5]]
            assert f"trace:{net}" in canvas.gettags(item)
            assert canvas.coords(item) == pytest.approx((5 + 12*x1, 8 + 12*y1, 5 + 12*x2, 8 + 12*y2))
            assert float(canvas.itemcget(item, "width")) == pytest.approx(12 * width)
            for arc, x, y in ((face[:9], x1, y1), (face[9:], x2, y2)):
                assert len(arc) == 9
                for px, py, pz in arc:
                    assert (px - x)**2 + (py - y)**2 == pytest.approx((width / 2)**2)
                    assert pz == .04

        def copper_labels():
            root.update_idletasks()
            return [artist.get_label() for artist in preview.axes.collections
                    if artist.get_label().startswith("F.Cu ")]

        preview.axes.view_init(elev=37, azim=75)
        for net, count in (("VIN", 1), ("GND", 2), ("VOUT", 4)):
            editor.selected_net.set(net)
            assert copper_labels() == [f"F.Cu {net}"] * count
            assert len(canvas.find_withtag("trace")) == count
            assert canvas.find_withtag("trace") == canvas.find_withtag(f"trace:{net}")
        baseline = [canvas.coords(item) for item in canvas.find_withtag("trace")]
        for edit in (editor.rotate, lambda: editor._nudge(SimpleNamespace(keysym="Left"))):
            edit()
            labels = copper_labels()
            assert labels and set(labels) == {"F.Cu VOUT"}
            assert len(canvas.find_withtag("trace")) == len(labels)
            assert [canvas.coords(item) for item in canvas.find_withtag("trace")] != baseline
            assert not canvas.find_withtag("net-guide")
            editor.undo()
            assert copper_labels() == ["F.Cu VOUT"] * 4
            assert len(canvas.find_withtag("trace")) == 4
        editor._start_drag(SimpleNamespace(x=89, y=116))
        editor._drag(SimpleNamespace(x=101, y=128))
        assert not copper_labels() and not canvas.find_withtag("trace")
        editor._end_drag()
        assert copper_labels() and canvas.find_withtag("trace")
        editor.x.set("0")
        editor.apply_position()
        assert not copper_labels() and not canvas.find_withtag("trace")
        assert "Copper hidden" in preview.net_notice.get()
        assert len(canvas.find_withtag("net-guide:VOUT")) == 2
        editor.undo()
        editor.undo()
        editor.copper_toggle.invoke()
        assert not copper_labels() and not canvas.find_withtag("trace")
        assert (preview.axes.elev, preview.axes.azim) == (37, 75)
        assert editor.layout == reference_layout()
    finally:
        root.destroy()


def test_routing_settings_cancel_apply_block_and_reset(tmp_path, monkeypatch):
    from circuforge.domain.board_routing import DEFAULT_RULES, RoutingRules

    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def withdrawn(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", withdrawn)
    try:
        editor = build_editor(root)
        editor.open_preview()
        preview = editor.preview
        button, = (child for child in editor.file_actions.winfo_children() if child.cget("text") == "Routing…")

        def settings():
            button.invoke()
            root.update_idletasks()
            panel = editor.routing_settings
            assert not panel.winfo_ismapped()
            return panel

        def click(panel, text):
            action, = (b for row in panel.winfo_children() for b in row.winfo_children()
                       if isinstance(b, ttk.Button) and b.cget("text") == text)
            action.invoke()
            root.update_idletasks()

        panel = settings()
        panel.width_mm.set("0.50")
        click(panel, "Cancel")
        assert editor.rules == DEFAULT_RULES and not editor.show_copper.get()
        layout = BoardLayout(placements=(
            Placement(ref="J1", x_mm=2, y_mm=2),
            Placement(ref="R1", x_mm=4, y_mm=10),
            Placement(ref="C1", x_mm=7, y_mm=1.5, rotation_deg=180),
        ))
        editor._set_layout(layout)
        panel = settings()
        panel.allow_via.set(False)
        assert panel.via_selector.instate(["disabled"])
        click(panel, "Apply")
        assert "Allow one via" in editor.geometry_notice.get()
        assert not editor.canvas.find_withtag("trace") and "Copper hidden" in preview.net_notice.get()
        target = tmp_path / "settings.zip"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(target))
        editor.export_routed_project()
        assert not target.exists()
        panel = settings()
        assert not panel.allow_via.get()
        panel.allow_via.set(True)
        panel.width_mm.set("0.20")
        panel.via_mm.set("1.20")
        click(panel, "Apply")
        assert preview.rules == editor.rules == RoutingRules(.2, .25, 1.2)
        assert editor.canvas.find_withtag("via:GND") and "B.Cu" in preview.net_notice.get()
        editor.export_routed_project()
        with ZipFile(target) as bundle:
            pcb = bundle.read("rc-lowpass.kicad_pcb")
            assert b"(width 0.2)" in pcb and b"(size 1.2) (drill 0.4)" in pcb
        if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
            assert target.read_bytes() == (Path(evidence) / "rerouted-settings-via.zip").read_bytes()
        panel = settings()
        click(panel, "Defaults")
        assert editor.rules != DEFAULT_RULES
        click(panel, "Apply")
        assert editor.rules == preview.rules == DEFAULT_RULES
        assert editor.layout == layout and not root.winfo_ismapped()
    finally:
        root.destroy()


def test_saved_profiles_restore_rules_preview_and_unsaved_guard(tmp_path, monkeypatch):
    from circuforge.domain.routing_rules import DEFAULT_RULES, PROFILES

    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def withdrawn(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", withdrawn)
    try:
        editor = build_editor(root)
        editor.open_preview()
        editor.open_routing_settings()
        root.update_idletasks()
        panel = editor.routing_settings
        assert panel.profile.get() == "Default"
        panel.profile.set("Wide front only")
        panel.profile.event_generate("<<ComboboxSelected>>")
        assert panel.via_selector.instate(["disabled"])
        panel.width_mm.set("0.30")
        assert panel.profile.get() == "Custom"
        panel.width_mm.set("0.50")
        assert panel.profile.get() == "Wide front only"
        panel.apply()
        assert editor.has_changes and "Unsaved changes" in root.title()
        assert editor.rules == PROFILES["Wide front only"]
        legacy, saved = tmp_path / "old.json", tmp_path / "new.json"
        save_layout(editor.layout, legacy)
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(saved))
        assert editor.save_layout() and not editor.has_changes
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(legacy))
        editor.open_layout()
        assert editor.rules == DEFAULT_RULES and not editor.has_changes
        editor.apply_routing_settings(PROFILES["Narrow with via"])
        editor.open_routing_settings()
        pending = editor.routing_settings
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(saved))
        monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: None)
        editor.open_layout()
        assert editor.has_changes and pending.winfo_exists() and editor.rules == PROFILES["Narrow with via"]
        monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
        editor.open_layout()
        root.update_idletasks()
        assert not editor.has_changes and not pending.winfo_exists()
        assert editor.preview.rules == editor.rules == PROFILES["Wide front only"]
        assert editor.net_notice.get() == "F.Cu · 0.50 mm"
        assert not root.winfo_ismapped() and not editor.preview.winfo_ismapped()
    finally:
        root.destroy()


def test_two_layer_preview_follows_filter_and_undo(monkeypatch):
    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def withdrawn(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", withdrawn)
    try:
        editor = build_editor(root)
        editor._set_layout(BoardLayout(placements=(
            Placement(ref="J1", x_mm=2, y_mm=2),
            Placement(ref="R1", x_mm=4, y_mm=10),
            Placement(ref="C1", x_mm=7, y_mm=1.5, rotation_deg=180),
        )))
        editor.copper_toggle.invoke()
        editor.open_preview()
        preview = editor.preview

        def labels():
            root.update_idletasks()
            return {artist.get_label() for artist in preview.axes.collections}

        assert {"Via F.Cu GND", "Via B.Cu GND", "B.Cu GND"} <= labels()
        assert editor.canvas.find_withtag("B.Cu") and editor.canvas.find_withtag("via:GND")
        assert editor.net_selector.master.winfo_reqwidth() <= root.minsize()[0] - 24
        for elevation in (35, -35):
            preview.axes.view_init(elev=elevation, azim=60)
            preview.canvas.draw()
            substrate = preview.axes.collections[0]
            back = next(a for a in preview.axes.collections if a.get_label() == "B.Cu GND")
            assert (back.zorder < substrate.zorder) == (elevation > 0)
            tails = next(a for a in preview.axes.collections if a.get_label() == "J1 tails")
            assert (tails.zorder < substrate.zorder) == (elevation > 0)
        editor.selected_net.set("VIN")
        assert "B.Cu GND" not in labels() and not editor.canvas.find_withtag("via")
        editor.selected_net.set("GND")
        editor.x.set("20")
        editor.apply_position()
        assert "B.Cu GND" not in labels() and not editor.canvas.find_withtag("via")
        editor.undo()
        assert "B.Cu GND" in labels() and editor.canvas.find_withtag("via")
        assert not preview.winfo_ismapped() and not root.winfo_ismapped()
    finally:
        root.destroy()


def test_preview_uses_current_net_and_tracks_pin_centres(monkeypatch):
    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def withdrawn(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", withdrawn)
    try:
        editor = build_editor(root)
        editor.selected_net.set("VOUT")
        editor.open_preview()
        preview = editor.preview
        root.update_idletasks()
        assert not preview.winfo_toplevel().winfo_ismapped()

        def check_markers(label, horizontal, vertical):
            root.update_idletasks()
            assert preview.net_notice.get() == label
            markers, = (artist for artist in preview.axes.collections if artist.get_label() == "Highlighted net pads")
            x, y, _ = markers._offsets3d
            assert tuple(x) == pytest.approx(horizontal)
            assert tuple(y) == pytest.approx(vertical)

        check_markers("VOUT · J1.2, R1.2, C1.1", (7, 19.9125, 26), (11.54, 9, 14.05))
        preview.axes.view_init(elev=26, azim=127, roll=18)
        preview._zoom(.72)

        def camera():
            axes = preview.axes
            return axes.elev, axes.azim, axes.roll, axes.get_xlim(), axes.get_ylim(), axes.get_zlim()

        view = camera()
        editor.selected_net.set("VIN")
        editor.selected_net.set("GND")
        check_markers("GND · J1.3, C1.2", (7, 26), (14.08, 15.95))
        assert camera() == view
        assert editor.layout == reference_layout() and editor.undo_button.instate(["disabled"])

        editor.x.set("12.25")
        editor.y.set("11.5")
        editor.apply_position()
        editor.rotate()
        check_markers("GND · J1.3, C1.2", (7.17, 26), (11.5, 15.95))
        editor.undo()
        check_markers("GND · J1.3, C1.2", (12.25, 26), (16.58, 15.95))
        assert camera() == view

        editor.selected_net.set("All nets")
        root.update_idletasks()
        assert not preview.net_notice.get()
        assert all(a.get_label() != "Highlighted net pads" for a in preview.axes.collections)
        editor.selected_net.set("VIN")
        assert preview.redraw_id is not None
        preview.winfo_toplevel().destroy()
        assert preview.redraw_id is None
        editor.open_preview()
        preview = editor.preview
        check_markers("VIN · J1.1, R1.1", (12.25, 18.0875), (11.5, 9))
    finally:
        root.destroy()


def test_placement_grid_snaps_drag_and_preserves_exact_moves():
    root = tk.Tk()
    root.withdraw()
    try:
        editor = build_editor(root)
        root.update_idletasks()
        assert editor.grid_selector.master.winfo_reqwidth() <= root.minsize()[0] - 24
        baseline = editor.layout
        clean_title = root.title()
        scale, left, top = editor._transform()

        def point(x, y):
            return SimpleNamespace(x=left + x * scale, y=top + y * scale)

        choices = editor.grid_selector["values"]
        for grid, expected in (("0.25", (12.25, 11.5)), ("0.5", (12.5, 11.5)), ("1", (12, 12))):
            editor.x.set("12.3456789")
            editor.grid_selector.current(choices.index(grid))
            assert editor.x.get() == "12.3456789" and editor.layout == baseline
            assert root.title() == clean_title and editor.undo_button.instate(["disabled"])
            assert editor.canvas.find_withtag("placement-grid")

            # The mouse starts off centre. The footprint origin is what snaps.
            editor._start_drag(point(7.3, 9.4))
            editor._drag(point(10.3, 9.4))
            editor._drag(point(12.67, 12.02))
            editor._end_drag()
            assert (editor.active_part.x_mm, editor.active_part.y_mm) == expected
            editor.undo()
            assert editor.layout == baseline
            editor.redo()
            assert (editor.active_part.x_mm, editor.active_part.y_mm) == expected
            editor.undo()

        editor.x.set("12.3456789")
        editor.y.set("11.2345678")
        editor.apply_position()
        assert (editor.active_part.x_mm, editor.active_part.y_mm) == (12.3456789, 11.2345678)
        editor.y.set("11")
        editor.apply_position()
        assert editor.active_part.x_mm == 12.3456789
        editor.undo()
        editor.undo()
        assert editor.layout == baseline

        editor._start_drag(point(7, 9))
        editor._drag(point(.14, 9))
        editor._end_drag()
        assert editor.active_part.x_mm == 0 and "outside" in editor.geometry_notice.get()
        editor.undo()
        editor.grid_selector.current(choices.index("Off"))
        assert not editor.canvas.find_withtag("placement-grid")
        editor._start_drag(point(7, 9))
        editor._drag(point(12.37, 11.62))
        editor._end_drag()
        assert (editor.active_part.x_mm, editor.active_part.y_mm) == (12.37, 11.62)
    finally:
        root.destroy()


def test_geometry_warnings_follow_overlap_outside_and_restored_layout(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def withdrawn(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", withdrawn)
    monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
    try:
        editor = build_editor(root)
        editor.open_preview()
        preview = editor.preview
        preview.axes.view_init(elev=23, azim=120)
        camera = preview.axes.elev, preview.axes.azim, preview.axes.get_xlim()
        editor.selected_net.set("VOUT")
        canvas = editor.canvas

        def assert_warnings(refs, text, overlaps):
            root.update_idletasks()
            assert preview.geometry_notice.get() == text
            assert editor.geometry_notice.get() == (text or "Placement geometry fits the board.")
            assert set(canvas.find_withtag("geometry-warning")) == {
                element for ref in refs for element in canvas.find_withtag(f"courtyard:{ref}")
            }
            assert len(canvas.find_withtag("geometry-overlap")) == overlaps
            assert {artist.get_text() for artist in preview.axes.texts if artist.get_text().endswith(" !")} == {
                f"{ref} !" for ref in refs
            }
            assert len(canvas.find_withtag("highlighted-pad")) == 3
            assert (preview.axes.elev, preview.axes.azim, preview.axes.get_xlim()) == camera

        assert_warnings((), "", 0)
        editor.selected.set("R1")
        editor.x.set("26")
        editor.y.set("15")
        editor.apply_position()
        assert_warnings(("R1", "C1"), "R1 overlaps C1", 1)
        scale, left, top = editor._transform()
        rectangle, = canvas.find_withtag("geometry-overlap")
        assert canvas.coords(rectangle) == pytest.approx(
            (left + 25.02 * scale, top + 14.05 * scale, left + 26.98 * scale, top + 15.95 * scale)
        )

        editor.selected.set("J1")
        editor.x.set("-100")
        editor.y.set("9")
        editor.apply_position()
        warning = "J1 extends outside the board · R1 overlaps C1"
        assert_warnings(("J1", "R1", "C1"), warning, 1)
        label, = canvas.find_withtag("part-label:J1")
        assert canvas.itemcget(label, "text") == "J1 !"
        assert canvas.coords(label)[0] == pytest.approx(left + 2 * scale)

        path = tmp_path / "geometry draft.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(path))
        assert editor.save_layout()
        editor.undo()
        assert_warnings(("R1", "C1"), "R1 overlaps C1", 1)
        editor.undo()
        assert_warnings((), "", 0)
        editor.redo()
        assert_warnings(("R1", "C1"), "R1 overlaps C1", 1)

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(path))
        editor.open_layout()
        assert_warnings(("J1", "R1", "C1"), warning, 1)
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: pytest.fail("Invalid layout reached export"))
        editor.export_project()
        assert "Resolve placement geometry before export" in editor.notice.get()
    finally:
        root.destroy()


def test_board_arrow_moves_preserve_grid_offsets_and_undo():
    root = tk.Tk()
    root.withdraw()
    try:
        editor = build_editor(root)
        root.update_idletasks()
        assert editor.canvas.cget("takefocus") == "1"
        for key in ("Left", "Right", "Up", "Down"):
            assert editor.canvas.bind(f"<{key}>") and not root.bind(f"<{key}>")

        def press(key):
            assert editor._nudge(SimpleNamespace(keysym=key)) == "break"

        baseline = editor.layout
        clean_title = root.title()
        press("Left")
        assert (editor.active_part.x_mm, editor.active_part.y_mm) == (6.9, 9)
        press("Up")
        assert (editor.active_part.x_mm, editor.active_part.y_mm) == (6.9, 8.9)
        press("Right")
        press("Down")
        assert editor.layout == baseline and root.title() == clean_title
        editor.undo()
        assert editor.active_part.y_mm == 8.9 and "Unsaved changes" in root.title()
        editor.redo()
        assert editor.layout == baseline

        editor.selected.set("R1")
        editor.x.set("12.3456789")
        editor.y.set("10.1234567")
        editor.apply_position()
        off_grid = editor.layout
        for step, expected in (("0.25", 12.5956789), ("0.5", 12.8456789), ("1", 13.3456789)):
            editor.grid_choice.set(step)
            press("Right")
            assert (editor.active_part.x_mm, editor.active_part.y_mm) == (expected, 10.1234567)
            editor.undo()
            assert editor.layout == off_grid
        assert editor.layout.placements[0] == baseline.placements[0]

        editor.x.set("1.68")
        editor.apply_position()
        assert "outside" not in editor.geometry_notice.get()
        press("Left")
        assert editor.active_part.x_mm == .68
        assert "R1 extends outside the board" in editor.geometry_notice.get()
        assert editor.canvas.find_withtag("geometry-warning") == editor.canvas.find_withtag("courtyard:R1")
        editor.undo()
        assert not editor.canvas.find_withtag("geometry-warning")
    finally:
        root.destroy()


def test_export_placement_report_preserves_unsaved_draft(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        editor = build_editor(root)
        root.update_idletasks()
        button, = (widget for row in editor.winfo_children() for widget in row.winfo_children()
                   if isinstance(widget, ttk.Button) and widget.cget("text") == "Placement report…")
        assert button.master.winfo_reqwidth() <= root.minsize()[0] - 24
        editor.x.set("0")
        editor.apply_position()
        dirty_title = root.title()
        assert "Unsaved changes" in dirty_title
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: "")
        button.invoke()
        assert not list(tmp_path.iterdir())
        target = tmp_path / "geometry report.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(target))
        button.invoke()
        original = target.read_bytes()
        report = json.loads(original)
        assert report["layout"] == editor.layout.model_dump(mode="json")
        assert report["geometry"] == {
            "status": "issues_found",
            "findings": [{"refs": ["J1"], "message": "J1 extends outside the board", "overlap_bounds_mm": None}],
        }
        assert editor.notice.get() == f"Exported {target.name}"
        assert editor.undo_button.instate(["!disabled"]) and root.title() == dirty_title
        editor.undo()
        button.invoke()
        assert "output already exists" in editor.notice.get() and target.read_bytes() == original
    finally:
        root.destroy()


def test_open_report_verifies_before_replacing_draft(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        editor = build_editor(root)
        root.update_idletasks()
        button, = (widget for row in editor.winfo_children() for widget in row.winfo_children()
                   if isinstance(widget, ttk.Button) and widget.cget("text") == "Open report…")
        assert button.master.winfo_reqwidth() <= root.minsize()[0] - 24
        editor.rotate()
        draft = editor.layout
        expected = reference_layout().place(Placement(ref="J1", x_mm=0, y_mm=11.5, rotation_deg=90))
        source = tmp_path / "Board report.json"
        export_placement_report(expected, source)
        original = source.read_bytes()
        modified = tmp_path / "Altered report.json"
        tampered = json.loads(original)
        tampered["geometry"]["findings"] = []
        modified.write_text(json.dumps(tampered), encoding="utf-8")

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(modified))
        monkeypatch.setattr(messagebox, "askyesnocancel",
                            lambda *args, **kwargs: pytest.fail("Invalid report asked to discard edits"))
        button.invoke()
        assert "geometry does not match" in editor.notice.get()
        assert editor.layout == draft and editor.undo_button.instate(["!disabled"])

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(source))
        monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: None)
        button.invoke()
        assert editor.layout == draft and editor.undo_button.instate(["!disabled"])
        monkeypatch.setattr(messagebox, "askyesnocancel", lambda *args, **kwargs: False)
        button.invoke()
        assert editor.layout == expected and source.read_bytes() == original
        assert editor.notice.get().startswith(f"Imported {source.name}.")
        assert "J1 extends outside" in editor.geometry_notice.get()
        assert "Unsaved changes" in root.title() and editor.undo_button.instate(["disabled"])
        destination = tmp_path / "Restored layout.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(destination))
        assert editor.save_layout() and load_layout(destination) == expected
    finally:
        root.destroy()


def test_compare_saved_layout_and_report_preserves_current_draft(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    windows = []
    real_toplevel = tk.Toplevel

    def withdrawn(parent):
        window = real_toplevel(parent)
        window.withdraw()
        windows.append(window)
        return window

    monkeypatch.setattr(tk, "Toplevel", withdrawn)
    monkeypatch.setattr(messagebox, "askyesnocancel",
                        lambda *args, **kwargs: pytest.fail("A comparison requested to replace the draft"))
    try:
        editor = build_editor(root)
        editor.x.set("12.25")
        editor.y.set("11.5")
        editor.apply_position()
        editor.rotate()
        current = editor.layout
        dirty_title = root.title()
        files = (tmp_path / "Baseline layout.json", tmp_path / "Baseline report.json")
        save_layout(reference_layout(), files[0])
        export_placement_report(reference_layout(), files[1])
        for index, source in enumerate(files):
            original = source.read_bytes()
            monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(source))
            editor.comparison_menu.invoke(index)
            root.update_idletasks()
            window = windows[index]
            assert not window.winfo_ismapped()
            frame, = window.winfo_children()
            table, = (widget for widget in frame.winfo_children() if isinstance(widget, ttk.Treeview))
            assert table.item("J1", "values") == ("J1", "7, 9, 0°", "12.25, 11.5, 90°", "+5.25, +2.5, +90°")
            assert not table.tag_has("changed", "R1") and not table.tag_has("changed", "C1")
            assert table.tag_has("changed", "J1")
            assert editor.layout == current and root.title() == dirty_title
            assert source.read_bytes() == original and editor.undo_button.instate(["!disabled"])

        altered = json.loads(files[1].read_bytes())
        altered["pads"]["J1.2"]["net"] = "VIN"
        damaged = tmp_path / "Altered report.json"
        damaged.write_text(json.dumps(altered), encoding="utf-8")
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(damaged))
        editor.comparison_menu.invoke(1)
        assert len(windows) == 2 and "pads does not match" in editor.notice.get()
        assert editor.layout == current
        editor.undo()
        assert table.item("J1", "values")[2] == "12.25, 11.5, 90°"
        overlay, = (widget for widget in frame.winfo_children() if isinstance(widget, tk.Canvas))
        left, top, right, bottom = overlay.coords("board")
        scale = (right - left) / 40
        assert bottom - top == pytest.approx(25 * scale)
        assert overlay.coords("movement:J1") == pytest.approx(
            (left + 7 * scale, top + 9 * scale, left + 12.25 * scale, top + 11.5 * scale),
        )
        assert overlay.coords("current:J1") == pytest.approx(
            (left + 5.4 * scale, top + 9.7 * scale, left + 14.05 * scale, top + 13.3 * scale),
        )
        assert overlay.itemcget("baseline:J1", "dash") and not overlay.itemcget("current:J1", "dash")
        assert not overlay.find_withtag("baseline:C1") and not overlay.find_withtag("movement:C1")
        snapshot = editor.layout
        path = tmp_path / "Placement comparison.csv"
        save, = (widget for widget in frame.winfo_children() if isinstance(widget, ttk.Button))
        notice = frame.winfo_children()[-1]
        assert save.cget("text") == "Save CSV…"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: "")
        save.invoke()
        assert not path.exists() and not notice.getvar(notice.cget("textvariable"))

        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(path))
        save.invoke()
        assert notice.getvar(notice.cget("textvariable")) == f"Saved {path.name}"
        original = path.read_bytes()
        rows = list(csv.DictReader(original.decode("utf-8").splitlines()))
        assert {row["ref"] for row in rows} == {"J1", "R1", "C1"}
        header = next(row for row in rows if row["ref"] == "J1")
        assert header == {
            "ref": "J1", "baseline_x_mm": "7.0", "baseline_y_mm": "9.0", "baseline_rotation_deg": "0",
            "current_x_mm": "12.25", "current_y_mm": "11.5", "current_rotation_deg": "90",
            "dx_mm": "5.25", "dy_mm": "2.5", "delta_rotation_deg": "90",
        }
        save.invoke()
        assert "already exists" in notice.getvar(notice.cget("textvariable"))
        assert path.read_bytes() == original and editor.layout == snapshot
        if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
            (Path(evidence) / "desktop-placement-comparison.csv").write_bytes(original)
    finally:
        root.destroy()


def test_comparison_overlay_shows_rotation_and_off_board_footprints(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def withdrawn(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", withdrawn)
    try:
        editor = build_editor(root)
        # Deliver Tk's initial theme notification while the root is live.
        root.update_idletasks()
        source = tmp_path / "Layout outside the board.json"
        baseline = reference_layout().place(Placement(ref="J1", x_mm=-5, y_mm=9))
        baseline = baseline.place(Placement(ref="R1", x_mm=19, y_mm=9, rotation_deg=180))
        save_layout(baseline, source)
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(source))
        before = set(editor.winfo_children())
        editor.comparison_menu.invoke(0)
        window, = set(editor.winfo_children()) - before
        frame, = window.winfo_children()
        overlay, = (widget for widget in frame.winfo_children() if isinstance(widget, tk.Canvas))
        assert not window.winfo_ismapped() and editor.layout == reference_layout()
        geometry, = frame.nametowidget("geometry").winfo_children()
        assert geometry.cget("text") == "Resolved — J1 extends outside the board"
        editor.x.set("0")
        editor.apply_position()
        assert editor.geometry_notice.get() == "J1 extends outside the board"
        assert geometry.cget("text") == "Resolved — J1 extends outside the board"
        assert overlay.find_withtag("baseline:J1")
        changes = compare_placements(baseline, reference_layout())
        for width, height in ((600, 236), (250, 160)):
            _draw_overlay(overlay, changes, width, height)
            left, top, right, bottom = overlay.coords("board")
            scale = (right - left) / 40
            assert bottom - top == pytest.approx(25 * scale)
            outside = overlay.coords("baseline:J1")[0]
            assert 0 < outside < left < right < width
            assert not overlay.find_withtag("movement:R1")
            assert overlay.coords("baseline:R1") == pytest.approx(overlay.coords("current:R1"))
            bx1, _, bx2, _ = overlay.coords("baseline-pin1:R1")
            cx1, _, cx2, _ = overlay.coords("current-pin1:R1")
            assert ((bx1 + bx2) - (cx1 + cx2)) / 2 == pytest.approx(1.825 * scale)
            assert bottom < height
    finally:
        root.destroy()


def test_compare_kicad_pcb_and_project_without_replacing_draft(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    real_toplevel = tk.Toplevel

    def withdrawn(parent):
        window = real_toplevel(parent)
        window.withdraw()
        return window

    monkeypatch.setattr(tk, "Toplevel", withdrawn)
    monkeypatch.setattr(messagebox, "askyesnocancel",
                        lambda *args, **kwargs: pytest.fail("Comparing KiCad asked to replace the draft"))
    try:
        editor = build_editor(root)
        root.update_idletasks()
        editor.x.set("12.25")
        editor.y.set("11.5")
        editor.apply_position()
        editor.rotate()
        draft = editor.layout
        editor.undo()
        editor.redo()
        title = root.title()
        comparison = editor.comparison_menu
        command = comparison.index("With KiCad file…")
        evidence = os.environ.get("CIRCUFORGE_KICAD_EVIDENCE")
        if evidence:
            pcb = Path(evidence) / "placement-return-native.kicad_pcb"
            project = Path(evidence) / "placement-return-project.zip"
        else:
            baseline = reference_layout()
            for ref, x, y, angle in (("J1", 9.125, 8.75, 90), ("R1", 14.5, 7.25, 180), ("C1", 25.125, 18.375, 270)):
                baseline = baseline.place(Placement(ref=ref, x_mm=x, y_mm=y, rotation_deg=angle))
            pcb = tmp_path / "Returned board.kicad_pcb"
            project = tmp_path / "Returned project.zip"
            export_reference_board(baseline, pcb)
            export_reference_project(load_reference_rc_passives(), baseline, project)
        invalid = tmp_path / "Invalid board.kicad_pcb"
        invalid.write_bytes(b"(kicad_pcb")
        before = set(editor.winfo_children())
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: "")
        comparison.invoke(command)
        assert set(editor.winfo_children()) == before
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(invalid))
        comparison.invoke(command)
        assert set(editor.winfo_children()) == before
        assert editor.notice.get().startswith("Could not compare placement.")

        exports = []
        for source in (pcb, project):
            source_data = source.read_bytes()
            monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(source))
            comparison.invoke(command)
            window, = set(editor.winfo_children()) - before
            assert not window.winfo_ismapped()
            frame, = window.winfo_children()
            table, = (widget for widget in frame.winfo_children() if isinstance(widget, ttk.Treeview))
            assert table.item("J1", "values") == ("J1", "9.125, 8.75, 90°", "12.25, 11.5, 90°", "+3.125, +2.75, 0°")
            assert table.item("R1", "values")[-1] == "+4.5, +1.75, +180°"
            assert table.item("C1", "values")[-1] == "+0.875, -3.375, +180°"
            save, = (widget for widget in frame.winfo_children() if isinstance(widget, ttk.Button))
            output = tmp_path / f"Compared {source.name}.csv"
            monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: str(output))
            save.invoke()
            exports.append(output.read_bytes())
            assert source.read_bytes() == source_data and editor.layout == draft and root.title() == title
            window.destroy()

        assert exports[0] == exports[1]
        editor.undo()
        assert editor.layout != draft
        editor.redo()
        assert editor.layout == draft
        if evidence:
            (Path(evidence) / "desktop-kicad-placement-comparison.csv").write_bytes(exports[0])
    finally:
        root.destroy()
