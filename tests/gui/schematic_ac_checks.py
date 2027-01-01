"""Exercise the actual desktop worker and response plot with all windows withdrawn."""
import gc
import json
import time
import tkinter as tk

import pytest

from circuforge.desktop.app import DesktopApp
from circuforge.simulation.ngspice import executable_path, SimulationError


@pytest.fixture(scope="module")
def interpreter():
    # Keep one Tcl interpreter alive across jobs. Collect old Tk callbacks on
    # the UI thread before any worker can trigger cyclic garbage collection.
    gc.collect()
    master = tk.Tk()
    master.withdraw()
    try:
        yield master
    finally:
        master.destroy()
        gc.collect()


@pytest.fixture
def desktop(tmp_path, monkeypatch, interpreter, request, tmp_path_factory):
    gc.collect()
    root = tk.Toplevel(interpreter)
    root.withdraw()
    original = tk.Toplevel
    windows = []

    def hidden(*args, **kwargs):
        window = original(*args, **kwargs)
        window.withdraw()
        if not windows and hasattr(request, "param"):
            window.geometry(request.param)
            window.update_idletasks()
        windows.append(window)
        return window

    monkeypatch.setattr(tk, "Toplevel", hidden)
    app = DesktopApp(root, output_root=tmp_path, projects_root=tmp_path_factory.mktemp("projects"))
    try:
        app.open_schematic()
        yield app, app._board_editors[0], windows
        assert not root.winfo_ismapped()
        assert not any(w.winfo_ismapped() for w in windows if w.winfo_exists())
    finally:
        root.update_idletasks()
        root.destroy()


def wait_for_run(app):
    limit = time.monotonic() + 22
    while app.controller.busy:
        app.root.update()
        if time.monotonic() > limit:
            pytest.fail("AC worker timeout")
        time.sleep(.01)


def test_project_recovery_preview_and_history(desktop, monkeypatch):
    from tkinter import simpledialog
    from circuforge.desktop.project_store import ProjectStore

    app, editor, windows = desktop
    original = editor.sheet
    editor.select("R1")
    editor.value.set("470")
    editor.apply.invoke()
    changed = editor.sheet
    assert not editor.save_error and editor.confirm_leave()
    # Reconnect from disk after a committed change without invoking Save or Close.
    app.projects = ProjectStore(app.projects.path.parent)
    view = app.open_projects()
    app.root.update()
    assert view.sheet == changed and view.canvas.find_withtag("part:R1")
    assert view.open_button.cget("text") == "Recover draft"
    view.open_button.invoke()
    recovered = app._board_editors[-1]
    assert recovered.sheet == changed
    monkeypatch.setattr(simpledialog, "askstring", lambda *a, **kw: "فیلتر")
    recovered.checkpoint()
    assert recovered.session.name == "فیلتر"
    assert recovered.saved == changed
    view = app.open_projects()
    assert view.recent.get(0) == "فیلتر"
    view.history.selection_clear(0, "end")
    view.history.selection_set(2)
    view.preview()
    assert view.sheet == original
    view.open()
    restored = app._board_editors[-1]
    restored.change(restored.sheet.edit, "C2", value="22n")
    assert restored.session.project != recovered.session.project
    assert len(app.projects.list_versions()) == 2
    assert app.projects.load(recovered.session.last) == changed
    restored.history(restored.undo, restored.redo)
    assert app.projects.load(restored.session.last) == original


def test_project_preview_named_parallel_and_invalid_revision(desktop):
    from pathlib import Path
    from circuforge.domain.schematic import Schematic

    app, editor, _ = desktop
    sheet = Schematic.load(Path(__file__).parents[2] / "examples/named-parallel-32.json")
    editor.replace(sheet, "Parallel")
    editor.view.arrange()
    view = app.open_projects()
    app.root.update()
    assert view.sheet == editor.sheet
    assert view.canvas.find_withtag("netlabel") and view.canvas.find_withtag("junction")
    with app.projects.connection() as db:
        db.execute("UPDATE versions SET drawing=? WHERE id=?", ("invalid", editor.session.last))
    view.reload()
    assert view.open_button.instate(["disabled"]) and view.sheet is None
    view.history.selection_clear(0, "end")
    view.history.selection_set(1)
    view.preview()
    assert view.sheet == sheet
    view.open()
    assert app._board_editors[-1].sheet == sheet


def test_compare_pcb_network_inspection_and_navigation(desktop):
    from pathlib import Path

    app, _, _ = desktop
    assert app.open_portable(Path(__file__).parents[2] / "examples/compare-pcb.cforge", pytest.fail)
    view = app.open_projects().compare(True)
    view.pickers[1].current(2)
    view.load()
    assert tuple(view.review["values"]) == ("All nets", "N1", "VOUT")
    assert "+30.24 mm" in view.impact.cget("text")
    view.select_all(True)
    draft = view.draft
    view.layer.set("F.Cu")
    view.review.current(2)
    view.review.event_generate("<<ComboboxSelected>>")
    app.root.update()
    assert view.layer.get() == "Both"
    assert "1/15 edits" in view.impact.cget("text")
    assert "+16.99 mm" in view.impact.cget("text")
    for canvas, count, length in zip(view.canvases, (7, 6), ("60.80", "77.79")):
        assert f"VOUT · {count} tracks · {length} mm" in canvas.itemcget("summary", "text")
        assert not canvas.find_withtag("plane")
        for tag, expected in (("track", count), ("via", 1)):
            assert sum(canvas.itemcget(obj, "state") != "hidden"
                       for obj in canvas.find_withtag(tag)) == expected
    first = view.table.selection()
    view.previous.invoke()
    assert "15/15 edits" in view.impact.cget("text")
    assert view.changes[int(view.table.selection()[0])].net == "VOUT"
    view.next_change.invoke()
    assert view.table.selection() == first
    view.layer.set("B.Cu")
    view.render()
    assert "+16.99 mm" in view.impact.cget("text")
    assert view.selection == set(range(25)) and view.draft is draft
    view.pickers[1].current(0)
    view.load()
    assert view.net.get() == "All nets"
    assert all(w.instate(["disabled"]) for w in (view.next_change, view.previous, view.review))


def test_compare_pcb_completion_preview_cancel_undo_save(desktop):
    from pathlib import Path
    from circuforge.domain.schematic_router import length_mm

    app, _, _ = desktop
    assert app.open_portable(Path(__file__).parents[2] / "examples/compare-pcb.cforge", pytest.fail)
    original = app._board_editors[-1].session
    history = original.versions()
    browser = app.open_projects()
    view = browser.compare(True)
    view.pickers[0].current(1)
    view.pickers[1].current(0)
    view.load()
    view.layer.set("B.Cu")
    assert view.related.instate(["disabled"])
    row = next(i for i, c in enumerate(view.changes) if c.field == "Via")
    view.table.selection_set(str(row))
    view.toggle()
    assert view.save.instate(["disabled"])
    view.related.invoke()
    assert view.related.cget("text") == "Cancel search"
    view.related.invoke()
    assert view._timer is None and view.selection == {row}

    def suggest():
        view.related.invoke()
        deadline = time.monotonic() + 12
        while view._timer is not None and time.monotonic() < deadline:
            app.root.update()
            time.sleep(.005)
        assert view.preview.get() and view.layer.get() == "Both"
        assert view.related.cget("text") == "Undo additions"
        assert len(view.selection) == 5 and view.table.set(str(row), "Use") == "[x]"
        assert all(view.table.set(str(i), "Use") == "[+]" for i in view.selection - {row})
        right = view.canvases[1]
        assert len(right.find_withtag("via")) == 2
        assert f"{length_mm(view.draft.board.route):.2f} mm" in right.itemcget("summary", "text")
        assert not view.save.instate(["disabled"])

    suggest()
    view.related.invoke()
    assert view.selection == {row} and view.layer.get() == "B.Cu"
    assert view.draft is None and not view.preview.get()
    suggest()
    assert original.versions() == history
    draft = view.draft
    view.net.set("GND")
    view.jump(0)
    assert "1/4 edits" in view.impact.cget("text")
    assert "Preview" in view.impact.cget("text") and "+1 via" in view.impact.cget("text")
    assert view.save.cget("text") == "Save all 5 edits as copy"
    assert len(view.selection) == 5 and view.draft is draft
    view.preview_button.invoke()
    assert "+2 vias" in view.impact.cget("text")
    view.preview_button.invoke()
    assert "+1 via" in view.impact.cget("text")
    view.save.invoke()
    copy = app._board_editors[-1]
    assert copy.session.project != original.project and original.versions() == history
    assert copy.copper_route == draft.board.route and copy.copper_route.stitches == 1
    assert app.projects.load_board(copy.session.last) == draft


def test_compare_pcb_completion_cancels_on_change_and_close(desktop):
    from pathlib import Path

    app, _, _ = desktop
    assert app.open_portable(Path(__file__).parents[2] / "examples/compare-pcb.cforge", pytest.fail)
    view = app.open_projects().compare(True)
    view.pickers[1].current(2)
    view.load()
    row = next(i for i, c in enumerate(view.changes) if c.field == "Rotation")
    view.table.selection_set(str(row))
    view.toggle()
    view.related.invoke()
    assert view._timer
    view.select_all(False)
    assert view._timer is None and view.related.instate(["disabled"])
    view.toggle()
    view.related.invoke()
    assert view._timer
    view.load()
    assert view._timer is None and not view.selection
    view.table.selection_set(str(row))
    view.toggle()
    view.related.invoke()
    assert view._timer
    view.winfo_toplevel().destroy()
    assert view._timer is None
    app.root.update()


def test_compare_pcb_via_preview_and_reopen(desktop, tmp_path):
    from pathlib import Path
    from types import SimpleNamespace
    from circuforge.desktop.portable_files import snapshot
    from circuforge.domain.schematic_router import RoutingOptions, route_schematic
    from circuforge.portable import save_project, load_project

    app, _, _ = desktop
    assert app.open_portable(Path(__file__).parents[2] / "examples/portable-history.cforge", pytest.fail)
    editor = app._board_editors[-1]
    original = editor.copper_route
    editor.routing_options = RoutingOptions(True, False, 500)
    editor.copper_route = route_schematic(editor.sheet, editor.routing_options)
    editor.record("Checkpoint")
    browser = app.open_projects()
    assert not browser.pcb_button.instate(["disabled"])
    view = browser.compare(True)
    view.pickers[0].current(1)
    view.pickers[1].current(0)
    view.load()
    app.root.update()
    left, right = view.canvases
    assert len(left.find_withtag("via")) == 3 and len(right.find_withtag("via")) == 1
    assert left.find_withtag("diff-Remove") and right.find_withtag("diff-Add")
    view.layer.set("F.Cu")
    view.render()
    assert all(left.itemcget(obj, "state") == "hidden" for obj in left.find_withtag("B.Cu"))
    view.layer.set("Both")
    view.render()
    via = next(item for item in left.find_withtag("via") if "diff-Remove" in left.gettags(item))
    a, b, x, y = left.bbox(via)
    view.locate(SimpleNamespace(x=(a+x)/2, y=(b+y)/2), 0)
    assert view.changes[int(view.table.selection()[0])].field == "Via"
    view.select_net()
    assert len(view.selection) == 8 and view.draft.board.route.stitches == 0
    view.select_all(False)
    view.toggle()
    view.preview_button.invoke()
    assert len(right.find_withtag("via")) == 2
    view.save.invoke()
    restored = app._board_editors[-1]
    assert restored.session.project != editor.session.project
    assert restored.copper_route.stitches == 1
    assert app.projects.load_board(view.start.number).board.route == original
    restored.preview(0)
    assert len(restored.board.canvas.find_withtag("via")) == 2
    restored.board.back.invoke()
    path = tmp_path / "edited.cforge"
    save_project(snapshot(restored), path)
    assert load_project(path).copper == restored.copper_route
    assert app.open_portable(path, pytest.fail)
    browser = app.open_projects()
    browser.open()
    current = app._board_editors[-1]
    assert current.copper_route == restored.copper_route
    assert current.routing_options == restored.routing_options
    # This two-via hybrid cannot be recovered by running the autorouter.
    hybrid = current.snapshot()
    assert not current.undo and not current.redo
    current.preview(0)
    current.board.ref.set("R2")
    current.board.refresh()
    current.board.rotate()
    moved = current.snapshot()
    assert moved.sheet != hybrid.sheet and not moved.board.route
    current.board.back.invoke()
    current.history_buttons["undo"].invoke()
    assert current.snapshot() == hybrid
    assert app.projects.load_board(current.session.last) == hybrid
    copy = tmp_path / "undo-hybrid.cforge"
    save_project(snapshot(current), copy)
    assert load_project(copy).copper == hybrid.board.route
    assert app.open_portable(copy, pytest.fail)
    reopened = app._board_editors[-1]
    assert reopened.snapshot() == hybrid
    reopened.history_buttons["redo"].invoke()
    assert reopened.snapshot() == moved
    reopened.history_buttons["undo"].invoke()
    assert reopened.snapshot() == hybrid
    current.history_buttons["redo"].invoke()
    assert current.snapshot() == moved


def test_inductor_assembly_and_ac_transfer(desktop, tmp_path):
    from circuforge.desktop.portable_files import snapshot
    from circuforge.desktop.package_mesh import package_surfaces
    from circuforge.portable import load_project, save_project

    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.examples.invoke("RL low-pass")
    editor.simulate_button.invoke()
    wait_for_run(app)
    windows[-1].destroy()
    editor.preview(0)
    board = editor.board
    board.ref.set("L1")
    board.refresh()
    board.x.set("31.25")
    board.y.set("20")
    board.rotate()
    assert board.part.position_mm == (31.25, 20)
    assert board.part.footprint.rotation_deg == 90
    board.auto.invoke()
    deadline = time.monotonic() + 30
    while board.job is not None and time.monotonic() < deadline:
        app.root.update()
        time.sleep(.01)
    assert board.active_route(), board.status.get()
    editor.preview(1)
    app.root.update()
    assert "L1" in board.packages
    assert {"copper winding", "ferrite"} <= {s.name for s in package_surfaces(board.part.footprint)}
    for angle in ((32, -55), (-90, 90)):
        board.view(angle)
        board.figure_canvas.draw()
    dest = tmp_path / "RL.cforge"
    save_project(snapshot(editor), dest)
    restored = load_project(dest)
    assert restored.copper == board.active_route() and restored.sheet == editor.sheet
    assert restored.results["AC"].crossings == pytest.approx((15915.4943,), rel=3e-5)
    board.rotate()
    assert board.active_route() is None


def test_compare_pcb_records_real_route_and_clear(desktop):
    from circuforge.domain.schematic import two_stage

    app, editor, _ = desktop
    editor.replace(two_stage(), "Two stages")
    editor.preview(0)
    board = editor.board
    board.auto.invoke()
    deadline = time.monotonic() + 30
    while board.job is not None and time.monotonic() < deadline:
        app.root.update()
        time.sleep(.01)
    routed = editor.session.last
    assert editor.copper_route and app.projects.load_board(routed).board.route == editor.copper_route
    board.clear_route()
    assert editor.session.last != routed
    assert app.projects.load_board(editor.session.last).board.route is None
    view = app.open_projects().compare(True)
    view.select_all(True)
    assert view.draft.board.route == app.projects.load_board(routed).board.route
    route = view.draft.board.route
    for key, expected in (("undo", route), ("undo", None), ("redo", route), ("redo", None)):
        board.history_buttons[key].invoke()
        assert editor.copper_route == expected
        assert app.projects.load_board(editor.session.last).board.route == expected
    assert board.history_buttons["redo"].instate(["disabled"])


def test_compare_restore_into_independent_checkpoint(desktop, monkeypatch):
    from circuforge.desktop.project_store import ProjectSession
    from circuforge.desktop.portable_files import snapshot
    from circuforge.portable import save_project, load_project
    from circuforge.domain.schematic import two_stage

    app, editor, _ = desktop
    original = two_stage()
    editor.replace(original, "Filter")
    first = original.edit("R1", value="330").layout(wire=original.wires[0], label="Input")
    editor.change(lambda: first)
    latest = first.edit("C2", value="22n").remove(first.wires[-1])
    editor.change(lambda: latest)
    previous = editor.session.versions()
    browser = app.open_projects()
    view = browser.compare()
    app.root.update()
    assert view.base == latest and view.source == first
    assert view.save.instate(["disabled"])
    assert view.canvases[1].find_withtag("diff-Add")
    view.pickers[1].current(2)
    view.load()
    assert len(view.changes) == 4
    assert view.canvases[0].find_withtag("diff-Change")
    index = next(i for i, change in enumerate(view.changes) if change.key == "R1")
    view.table.selection_set(str(index))
    view.toggle()
    assert view.draft == latest.edit("R1", value="1k")
    view.preview_button.invoke()
    assert view.sheets()[1] == view.draft
    assert not view.canvases[1].find_withtag("diff-Add")
    view.select_all(True)
    assert view.draft == original
    view.select_all(False)
    assert view.draft is None and not view.preview.get()
    assert view.save.instate(["disabled"])
    wire = next(i for i, change in enumerate(view.changes) if change.field == "Wire")
    view.table.selection_set(str(wire))
    view.toggle()
    assert view.draft.nets() == first.nets()
    assert view.draft.parts == latest.parts
    with monkeypatch.context() as patch:
        def fail(*args):
            raise OSError("no space")
        patch.setattr(ProjectSession, "record", fail)
        view.save.invoke()
        assert "Could not save" in view.status.cget("text")
        assert len(app.projects.list_versions()) == 1
    view.save.invoke()
    copy = app._board_editors[-1]
    assert copy.sheet == view.draft and copy.session.project != editor.session.project
    assert editor.sheet == latest and editor.session.versions() == previous
    assert [v.drawing for v in copy.session.versions()] == [latest, view.draft]
    target = app.projects.path.parent / "restored.cforge"
    save_project(snapshot(copy), target)
    assert load_project(target).history == copy.session.versions()


def test_compare_parallel_drawing_canvas_and_selection(desktop):
    from pathlib import Path
    from types import SimpleNamespace
    from circuforge.domain.schematic import Schematic

    app, editor, _ = desktop
    sheet = Schematic.load(Path(__file__).parents[2] / "examples/named-parallel-32.json")
    editor.replace(sheet, "Parallel")
    editor.change(sheet.edit, "C15", value="220n")
    editor.change(editor.sheet.layout, wire=sheet.wires[0], lane=5)
    browser = app.open_projects()
    view = browser.compare()
    view.pickers[1].current(2)
    view.load()
    app.root.update()
    canvas = view.canvases[0]
    assert canvas.find_withtag("netlabel") and canvas.find_withtag("junction")
    box = canvas.bbox("part:C15")
    view.locate(SimpleNamespace(x=(box[0]+box[2])/2, y=(box[1]+box[3])/2), 0)
    app.root.update()
    assert canvas.find_withtag("focused")
    view.toggle()
    assert view.draft == sheet.layout(wire=sheet.wires[0], lane=5)
    view.preview_button.invoke()
    assert view.canvases[1].find_withtag("diff-Change")
    view.pickers[0].current(2)
    view.load()
    assert not view.changes and not view.preview.get() and not view.selection
    assert view.save.instate(["disabled"])


def test_compare_short_and_unreadable_history(desktop):
    from circuforge.domain.schematic import Schematic

    app, editor, _ = desktop
    empty = Schematic().add("J", (0, 0)).add("R", (1, 0))
    editor.replace(empty.connect("J1.1", "R1.1"), "Partial")
    browser = app.open_projects()
    assert browser.compare_button.instate(["disabled"])
    editor.change(lambda: empty.connect("J1.2", "R1.1"))
    browser.reload()
    view = browser.compare()
    add = next(i for i, row in enumerate(view.changes) if row.action == "Add")
    view.table.selection_set(str(add))
    view.toggle()
    assert view.save.instate(["disabled"]) and "Short" in view.status.cget("text")
    view.select_all(True)
    assert view.draft == view.source
    with app.projects.connection() as db:
        db.execute("UPDATE versions SET drawing='invalid' WHERE id=?", (view.versions[1].number,))
    view.load()
    assert view.save.instate(["disabled"]) and not view.canvases[0].find_all()
    assert not view.table.get_children()


def test_project_write_failure_preserves_edit(desktop, monkeypatch):
    app, editor, _ = desktop
    def fail(*args, bench=None):
        assert bench is None
        raise OSError("full")
    monkeypatch.setattr(editor.session, "record", fail)
    editor.change(editor.sheet.edit, "R1", value="220", select="R1")
    assert editor.current_part.value == "220"
    assert editor.save_error and "save failed" in editor.notice.get()
    assert "Autosave failed" in editor.window.title()


def test_portable_project_views(desktop, tmp_path, monkeypatch):
    from pathlib import Path
    from circuforge.desktop import portable_files
    from circuforge.portable import load_project

    app, original, windows = desktop
    source = Path(__file__).parents[2] / "examples/portable-history.cforge"
    assert app.open_portable(source, pytest.fail)
    editor = app._board_editors[-1]
    assert editor is not original and editor.generator.snapshot().duty_percent == 35
    assert editor.copper_route and editor.routed_sheet == editor.sheet
    assert len(editor.session.versions()) == 3
    assert editor.thermal_settings.ambient_c == 41.5
    for mode in ("AC", "Transient", "Meter"):
        portable_files.show(editor, app, mode)
        assert "No new simulation" in editor.notice.get()
        assert not app.controller.busy
    from circuforge.desktop.meter import MeterView
    meter = next(child for win in windows if win.winfo_exists()
                 for child in win.winfo_children() if isinstance(child, MeterView))
    meter.open_thermal()
    panel = meter.thermal
    panel.choose("R2")
    panel.settings["ambient"].set("39.5")
    panel.settings["rated"].set("45")
    panel.open_cycle()
    heat = panel.history
    assert heat.stack.get() == "All copper" and heat.coupled.get()
    assert float(heat.on.get()) == 75
    heat.cool.set("123")
    heat.options["convection"].set("17")
    heat.refresh()
    assert editor.thermal_settings.material.convection == 17
    assert editor.thermal_settings.timing.cool_s == 123
    assert editor.thermal_settings.overrides["R2"].rated_w == .045
    assert editor.thermal_settings.ambient_c == 39.5
    editor.preview(0)
    assert editor.board.canvas.find_withtag("track")
    editor.board.back.invoke()
    destination = tmp_path / "repacked.cforge"
    monkeypatch.setattr(portable_files.filedialog, "asksaveasfilename", lambda **kw: str(destination))
    portable_files.export(editor)
    assert load_project(destination).history == editor.session.versions()
    assert load_project(destination).thermal == editor.thermal_settings
    assert load_project(destination).copper == editor.copper_route
    assert len(load_project(destination).results) == 3
    editor.select("R1")
    editor.view.rotate()
    assert len(portable_files.snapshot(editor).results) == 3
    editor.change(editor.sheet.edit, "R2", value="2k")
    assert portable_files.snapshot(editor).results == {}
    assert portable_files.snapshot(editor).copper is None


def test_schematic_button_and_snapshot(desktop, tmp_path):
    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.simulate_button.invoke()
    assert app.controller.busy
    with pytest.raises(RuntimeError, match="already running"):
        app.controller.start_schematic(editor.sheet, tmp_path)
    wait_for_run(app)
    assert "AC verified" in editor.notice.get()
    assert "AC snapshot" in windows[-1].title()
    report, = tmp_path.glob("*/measurement.json")
    assert json.loads(report.read_text())["crossings_hz"] == pytest.approx([595.6201], rel=1e-5)
    windows[-1].destroy()
    editor.simulate_button.invoke()
    editor.change(editor.sheet.edit, "R2", value="2k")
    wait_for_run(app)
    assert "changed during" in editor.notice.get()
    assert not windows[-1].winfo_exists()


def test_invalid_sheet_and_missing_executable(desktop, tmp_path):
    app, editor, _ = desktop
    editor.select("R1")
    editor.value.set("3k")
    editor.simulate_button.invoke()
    assert "Apply" in editor.notice.get()
    editor.remove()
    editor.simulate_button.invoke()
    assert "Connect" in editor.notice.get()
    assert not app.controller.busy and not list(tmp_path.iterdir())
    editor.history(editor.undo, editor.redo)
    app.executable.set(str(tmp_path / "missing.exe"))
    editor.simulate_button.invoke()
    wait_for_run(app)
    assert "unavailable" in editor.notice.get()
    assert not editor.simulate_button.instate(["disabled"])
    assert not list(tmp_path.glob("*/measurement.json"))


@pytest.mark.parametrize("name,ref,labels", [
    ("Diode clamp", "D1", {"A", "K"}), ("RL low-pass", "L1", {"10m"}),
    ("NPN follower", "Q1", {"C", "B", "E"}), ("Op amp ×10", "U1", {"+", "−", "OUT"}),
])
def test_component_examples_and_ac_worker(desktop, tmp_path, name, ref, labels):
    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.examples.invoke(name)
    editor.select(ref)
    assert not editor.entry.instate(["disabled"])
    canvas = editor.canvas
    texts = {canvas.itemcget(i, "text") for i in canvas.find_withtag("part:" + ref)
             if canvas.type(i) == "text"}
    assert labels <= texts
    for button in (editor.board_button, editor.export_button):
        assert button.instate(["disabled"]) == (ref == "U1")
    if ref == "U1":
        editor.preview()
        assert "Simulation only" in editor.notice.get()
    editor.simulate_button.invoke()
    wait_for_run(app)
    assert "AC verified" in editor.notice.get()
    assert "AC snapshot" in windows[-1].title()
    report, = tmp_path.glob("*/measurement.json")
    assert json.loads(report.read_text())["samples"] == 1201
    editor.examples.invoke("Two-stage RC")
    assert not editor.export_button.instate(["disabled"])


def test_legacy_amp_select_package_and_undo(desktop):
    _, editor, _ = desktop
    editor.examples.invoke("Op amp ×10")
    editor.select("U1")
    original = editor.sheet
    assert editor.entry.instate(["readonly", "!disabled"])
    assert tuple(editor.entry.cget("values")) == ("Op amp", "Op amp DIP-8", "Op amp SOIC-8")
    assert "Sim only" in editor.detail.cget("text")
    editor.entry.current(1)
    assert "3/5 wired" in editor.detail.cget("text")
    editor.apply.invoke()
    assert editor.sheet.wires == original.wires
    for pin in ("U1.4", "U1.5"):
        assert editor.canvas.find_withtag("pin:" + pin)
    editor.history(editor.undo, editor.redo)
    assert editor.sheet == original and not editor.canvas.find_withtag("pin:U1.5")


def test_breadboard_from_scratch(desktop, tmp_path, monkeypatch):
    from pathlib import Path
    import numpy as np
    from matplotlib.backend_bases import MouseEvent
    from mpl_toolkits.mplot3d import proj3d
    from circuforge.desktop.breadboard_parts import LIBRARY
    from circuforge.domain.breadboard_file import socket
    from circuforge.domain.schematic import Schematic
    from circuforge.domain.schematic_examples import led_flasher
    from circuforge.portable import load_project

    app, editor, _ = desktop
    app.executable.set(executable_path())
    editor.replace(Schematic())
    editor.breadboard_button.invoke()
    view = editor.breadboard
    bar = view.part_bar
    assert not view.board.pins
    view.view(90)
    view.canvas.draw()

    def click(name):
        point = proj3d.proj_transform(*socket(name).xy, 0, view.axes.get_proj())
        xy = view.axes.transData.transform(point[:2])
        event = MouseEvent("button_press_event", view.canvas, *xy, button=1)
        view.canvas.callbacks.process(event.name, event)

    recipe = json.loads((Path(__file__).parents[2] / "examples/breadboard-flasher.json").read_text())
    for ref, hole, value in recipe["parts"]:
        bar.part.set(next(name for name, kind in LIBRARY.items() if kind == ref[0]))
        bar.choose()
        bar.value.set(value)
        bar.action.invoke()
        click(hole)
        assert view.values.get(ref) == value, view.status.get()
    bar.value.set("10M")
    bar.action.invoke()
    assert view.values["R6"] == "10M"
    bar.remove.invoke()
    assert "R6" not in view.values
    view.undo()
    view.undo()
    assert view.values["R6"] == "100M"
    for a, b, color in recipe["jumpers"]:
        view.color.set(color)
        click(a)
        click(b)
        assert view.board.links[-1] == (socket(a), socket(b)), view.status.get()
    assert view.board.drawing().nets() == led_flasher().nets()
    assert editor.sheet == Schematic()
    view.mode.set("Current")
    view.change_mode()
    click("A20")
    wait_for_run(app)
    assert "1.310 Hz" in view.reading.get(), view.reading.get()
    signal = view.probe.signal.copy()
    draft = view.snapshot()
    path = tmp_path / "draft.cforge"
    monkeypatch.setattr("tkinter.filedialog.asksaveasfilename", lambda **kw: str(path))
    view.save()
    assert path.exists(), view.status.get()
    assert load_project(path).breadboard == draft
    view.window.destroy()
    editor.breadboard_button.invoke()
    assert editor.breadboard.snapshot() == draft
    assert app.open_portable(path, pytest.fail)
    other = app._board_editors[-1]
    other.breadboard_button.invoke()
    view = other.breadboard
    assert view.snapshot() == draft
    np.testing.assert_array_equal(view.probe.signal, signal)
    assert not app.controller.busy
    view.apply.invoke()
    assert other.sheet.nets() == led_flasher().nets()
    view.window.destroy()
    path = tmp_path / "applied.cforge"
    from circuforge.desktop.portable_files import export
    assert export(other), other.notice.get()
    loaded = load_project(path)
    assert loaded.sheet == loaded.breadboard.restore().drawing() == other.sheet
    assert loaded.breadboard_capture.sheet == other.sheet
    np.testing.assert_array_equal(loaded.breadboard_capture.current("D1.1")*1000, signal)


def test_breadboard_tools(desktop, tmp_path):
    import numpy as np
    from matplotlib.backend_bases import MouseEvent
    from mpl_toolkits.mplot3d import proj3d
    from circuforge.domain.breadboard import Hole, Rail
    from circuforge.simulation.transient import measure_transient

    app, editor, _ = desktop
    app.executable.set(executable_path())
    editor.examples.invoke("NE555 LED flasher")
    editor.breadboard_button.invoke()
    view = editor.breadboard
    board = view.board
    view.view(90)
    view.canvas.draw()

    def send(hole, name="button_press_event", button=1):
        point = proj3d.proj_transform(*hole.xy, 0, view.axes.get_proj())
        event = MouseEvent(name, view.canvas, *view.axes.transData.transform(point[:2]), button=button)
        view.canvas.callbacks.process(name, event)

    def mode(name):
        view.mode.set(name)
        view.change_mode()

    mode("Move")
    send(Hole(22, 6))
    assert view.moving.ref == "R1"
    send(Hole(25, 6), "motion_notify_event")
    screen = view.canvas.get_tk_widget()
    assert len(screen.find_withtag("drop-preview")) == 1
    send(Hole(22, 7), "motion_notify_event")
    assert len(screen.find_withtag("drop-preview")) == 2
    send(Hole(22, 7), "button_release_event")
    assert not screen.find_withtag("drop-preview")
    assert board.pins["R1.1"] == Hole(22, 7)
    assert board.drawing() == editor.sheet
    view.undo()
    assert board.pins["R1.1"] == Hole(22, 6)
    view.redo()
    mode("Wire")
    lead, timer = board.links[0]
    send(lead, button=3)
    send(Rail(6, True))
    send(timer)
    assert board.drawing() == editor.sheet and board.links[-1][0] == Rail(6, True)
    send(timer)
    view.color.set("Purple")
    view.recolor()
    assert board.colors[-1] == "Purple"
    mode("V+")
    send(Hole(16, 9))
    end = time.monotonic() + 20
    while view.capture is None and time.monotonic() < end:
        app.root.update()
        time.sleep(.01)
    probe, data = view.probe, view.capture
    assert data and "RMS" in probe.summary.get(), view.reading.get()
    assert probe.plot.find_all()
    # Withdrawn Tk canvases do not receive native motion events.
    cursor = tk.Event()
    cursor.x = 110
    probe.inspect(cursor)
    assert probe.plot.find_withtag("cursor")
    assert not list(tmp_path.glob("schematic-*"))
    reference = measure_transient(editor.sheet, tmp_path / "reference",
                                  executable_path(), drive=data.generator)
    assert probe.stats["max"] == pytest.approx(max(reference.vout), abs=.002)
    assert probe.stats["min"] == pytest.approx(min(reference.vout), abs=.002)
    send(Rail(8, True))
    np.testing.assert_allclose(probe.signal, 5., atol=1e-6)
    send(Hole(20, 0))
    mode("V−")
    send(Hole(21, 0))
    np.testing.assert_allclose(probe.signal, data.voltage("D1.1", "D1.2"))
    mode("Current")
    send(Hole(20, 0))
    assert probe.stats["max"] == pytest.approx(max(reference.led_amps["D1"])*1000, abs=.002)
    assert probe.unit == "mA" and view.capture is data
    view.clear_probes()
    assert probe.signal is None and view.mode.get() == "Wire"
    view.window.destroy()


def test_breadboard_unplug_and_reconnect(desktop, tmp_path):
    from matplotlib.backend_bases import MouseEvent
    from mpl_toolkits.mplot3d import proj3d
    from circuforge.desktop.breadboard_scene import SOCKETS, socket_at

    app, editor, _ = desktop
    app.executable.set(executable_path())
    editor.examples.invoke("NE555 LED flasher")
    original = editor.sheet
    editor.breadboard_button.invoke()
    view = editor.breadboard
    board = view.board
    assert len(board.links) == 26

    def xy(hole):
        point = proj3d.proj_transform(*hole.xy, 0, view.axes.get_proj())
        return view.axes.transData.transform(point[:2])

    def click(hole, button=1):
        event = MouseEvent("button_press_event", view.canvas, *xy(hole), button=button)
        view.canvas.callbacks.process(event.name, event)

    def wait(predicate):
        end = time.monotonic() + 20
        while not predicate() and time.monotonic() < end:
            app.root.update()
            time.sleep(.01)
        assert predicate(), (view.status.get(), view.reading.get())

    def measure():
        view.run.invoke()
        wait(lambda: view.capture is not None)
        assert "1.310 Hz" in view.reading.get()
        wait(lambda: view.lamps["D1"].lit)
        wait(lambda: not view.lamps["D1"].lit)

    for angle in (90, 58):
        view.view(angle)
        view.canvas.draw()
        assert all(socket_at(view.axes, *xy(h)) == h for h in SOCKETS)
        assert all(not artist.get_clip_on() for artist in view.axes.collections)
        assert all(view.canvas.figure.bbox.contains(*xy(h)) for h in SOCKETS)
    measure()
    link = next(w for w in board.links if board.pin(w[1]) == "D1.1")
    click(link[1], 3)
    assert len(board.links) == 25
    assert view.run.instate(["disabled"]) and view.apply.instate(["disabled"])
    assert view.capture is None and view.timer is None
    assert not view.lamps["D1"].lit and editor.sheet == original
    click(link[1])
    click(link[0])
    assert board.drawing() == original and view.run.instate(["!disabled"])
    measure()
    view.clear()
    view.undo()
    assert board.drawing() == original
    view.redo()
    assert not board.links
    view.undo()
    click(link[1], 3)
    click(link[0])
    release = MouseEvent("button_release_event", view.canvas, *xy(link[1]), button=1)
    view.canvas.callbacks.process(release.name, release)
    assert board.drawing() == original
    # Move the LED return to another socket in the same net.
    ground = next(w for w in board.links if board.pin(w[1]) == "D1.2")
    click(ground[1], 3)
    click(ground[1])
    click(board.sockets("J1.3")[1])
    assert board.drawing().nets() == original.nets()
    assert editor.sheet == original and view.apply.instate(["!disabled"])
    view.apply.invoke()
    assert editor.sheet == board.drawing() != original
    assert editor.jump_history(len(editor.undo)-1) is None
    assert editor.sheet == original
    view.commit()
    assert "changed" in view.status.get()
    view.window.destroy()
    assert editor.breadboard is None and not list(tmp_path.glob("schematic-*"))


def test_led_summary_uses_elapsed_time_and_complete_pulses():
    import numpy as np
    from circuforge.desktop.led_playback import ON_AMPS
    from circuforge.desktop.live_controls import led_summary

    # Interpolated rising edges at 0.1, 1 and 3 s. First pulse is startup.
    t = np.array([0., .2, .6, .7, .9, 1.1, 1.4, 1.6, 2.9, 3.1, 3.2])
    amps = np.array([0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1]) * 2 * ON_AMPS
    assert led_summary(t, amps).startswith("On 500.0 ms   ·   Duty 25.0%")
    assert "Duty" not in led_summary(t[:-2], amps[:-2])
    assert led_summary(t, amps * 0) == "Peak 0.00 mA"


def test_3d_flasher_controls(desktop, tmp_path, monkeypatch):
    from threading import Event
    from matplotlib.backend_bases import MouseEvent
    from mpl_toolkits.mplot3d import proj3d
    from circuforge.domain.schematic_router import route_schematic
    from circuforge.desktop.portable_files import snapshot
    from circuforge.portable import load_project, save_project

    app, editor, _ = desktop
    app.executable.set(executable_path())
    editor.examples.invoke("NE555 LED flasher")
    route = route_schematic(editor.sheet)
    editor.commit_board(route)
    editor.preview(1)
    app.root.update()
    board = editor.board
    panel = board.controls3d
    canvas = board.figure_canvas
    axes = board.axes

    def send(name, xy):
        event = MouseEvent(name, canvas, *xy, button=1)
        canvas.callbacks.process(name, event)

    def press(ref, z):
        canvas.draw()
        part = next(p for p in editor.sheet.parts if p.ref == ref)
        point = proj3d.proj_transform(*part.position_mm, z, axes.get_proj())
        xy = axes.transData.transform(point[:2])
        send("button_press_event", xy)
        return xy

    def settle(expected):
        end = time.monotonic() + 20
        while panel.data is None and time.monotonic() < end:
            app.root.update()
            time.sleep(.01)
        label = panel.rate.cget("text")
        assert panel.data is not None, (label, panel.status.cget("text"))
        assert board.active_route() == route
        if expected:
            assert float(label.split()[-2]) == pytest.approx(expected, rel=.01)
        else:
            assert "OFF" in label
            assert not panel.levels["D1"]

    angle = axes.azim, axes.elev
    original = editor.sheet
    history_size = len(editor.undo)
    xy = press("W1", 7.1)
    for dx in (10, 20, 40, 80, 120):
        send("motion_notify_event", xy + [dx, 0])
    settle(.627)
    summary = panel.metrics.cget("text")
    # Ideal astable with RA=10k, RB=110k. Check measured LED crossings.
    duty = float(summary.split("Duty ")[1].split("%")[0]) / 100
    assert duty == pytest.approx(120/230, abs=.002)
    assert float(summary.split()[1]) == pytest.approx(831.78, rel=.005)
    assert "3.14 mA" in summary
    assert editor.sheet == original and panel.data.sheet != original
    assert not list(tmp_path.glob("schematic-*"))
    assert len(editor.undo) == history_size
    editor.cancel()
    send("button_release_event", xy)
    assert panel.drag is None and panel.data is None and editor.sheet == original
    assert not panel.metrics.cget("text")

    for dx, hz in [(-90, 4.803), (210, .627)]:
        xy = press("W1", 7.1)
        assert panel.drag.ref == "W1"
        send("motion_notify_event", xy + [dx, 0])
        settle(hz)
        capture = panel.data
        send("button_release_event", xy + [dx, 0])
        settle(hz)
        assert panel.data is capture is editor.measurements["Transient"]
        assert panel.pending is None and panel.running is None
        history_size += 1
        assert len(editor.undo) == history_size
        assert (axes.azim, axes.elev) == angle
    assert not list(tmp_path.glob("schematic-*"))
    previous = panel.data
    xy = press("W1", 7.1)
    send("motion_notify_event", xy + [-120, 0])
    settle(1.31)
    editor.cancel()
    send("button_release_event", xy)
    settle(.627)
    assert panel.data is previous
    assert editor.measurements["Transient"] is previous
    assert len(editor.undo) == history_size
    xy = press("B1", 6.2)
    settle(None)
    assert next(p.value for p in editor.sheet.parts if p.ref == "B1") == "Released"
    send("button_release_event", xy)
    settle(.627)
    board.view((90, -90))
    for expected in (None, .627):
        xy = press("S1", 4)
        send("button_release_event", xy)
        settle(expected)
    path = tmp_path / "3d.cforge"
    save_project(snapshot(editor), path)
    project = load_project(path)
    assert project.sheet == editor.sheet and project.copper == route
    assert project.results["Transient"].sheet == project.sheet

    # Hold a real worker so cancellation and release are deterministic even
    # when ngspice finishes faster than Tk processes the next mouse event.
    from circuforge.simulation import transient
    original_measure = transient.measure_transient
    started, resume = Event(), Event()
    paths = []

    def delayed(sheet, output, *args, **kwargs):
        paths.append(output)
        started.set()
        assert resume.wait(15)
        return original_measure(sheet, output, *args, **kwargs)

    def wait_for(condition):
        deadline = time.monotonic() + 15
        while not condition() and time.monotonic() < deadline:
            app.root.update()
            time.sleep(.01)
        assert condition()

    monkeypatch.setattr(transient, "measure_transient", delayed)
    saved = panel.data
    for action in ("cancel", "supersede", "release"):
        started.clear()
        resume.clear()
        xy = press("W1", 7.1)
        send("motion_notify_event", xy + [-40, 0])
        try:
            wait_for(started.is_set)
            if action == "cancel":
                editor.cancel()
            elif action == "supersede":
                send("motion_notify_event", xy + [-120, 0])
            else:
                send("button_release_event", xy + [-40, 0])
        finally:
            resume.set()
        wait_for(lambda: not app.controller.busy)
        if action == "cancel":
            assert panel.data is saved
        elif action == "supersede":
            settle(1.31)
            send("button_release_event", xy + [-120, 0])
        else:
            settle(2.059)
        assert panel.data is editor.measurements["Transient"]
        assert panel.data.sheet == editor.sheet
    assert len(paths) == 4 and all(not p.parent.exists() for p in paths)
    editor.show_mode("Draw")
    assert panel.timer is None and board.controls3d is None


def test_live_flasher_controls(desktop):
    from circuforge.desktop.portable_files import snapshot

    app, editor, windows = desktop
    app.executable.set(executable_path())
    editor.examples.invoke("NE555 LED flasher")
    editor.show_mode("Test")
    editor.live_button.invoke()
    panel = editor.live

    def settle():
        end = time.monotonic() + 20
        while (panel.pending or panel.busy) and time.monotonic() < end:
            app.root.update()
            time.sleep(.01)
        assert not panel.busy and panel.data and panel.timer, panel.status.cget("text")
        return panel.rate.cget("text")

    def check_rate(expected):
        label = settle()
        assert label.endswith(" Hz")
        assert float(label.split()[-2]) == pytest.approx(expected, rel=.01)
        assert 0 < panel.loop_start < panel.loop_end <= panel.data.time_s[-1]

    check_rate(1.31)
    panel.controls["W1"].set(10)
    panel.controls["W1"].set(0)
    check_rate(4.80)
    panel.controls["S1"].invoke()
    assert "OFF" in settle()
    panel.controls["S1"].invoke()
    check_rate(4.80)
    panel.controls["B1"].event_generate("<ButtonPress-1>")
    assert "OFF" in settle()
    assert next(p.value for p in snapshot(editor).sheet.parts if p.ref == "B1") == "Released"
    panel.controls["B1"].event_generate("<ButtonRelease-1>")
    check_rate(4.80)
    panel.controls["W1"].set(100)
    check_rate(.627)
    panel.window.destroy()
    assert editor.live is None and panel.timer is None


def test_powered_amp_terminals_and_rotation(desktop):
    app, editor, _ = desktop
    editor.examples.invoke("5 V buffer")
    editor.select("U1")
    assert "AC uses linear gain" in editor.notice.get()
    assert "2 −  3 +  4 V−  6 OUT  7 V+" in editor.detail.cget("text")
    assert "5/5 wired" in editor.detail.cget("text")
    initial = editor.sheet
    editor.entry.current(0)
    assert editor.apply.instate(["disabled"]) and "Disconnect" in editor.detail.cget("text")
    editor.apply.invoke()
    assert editor.sheet == initial
    editor.entry.current(1)
    canvas = editor.canvas
    locations = set()
    for _ in range(4):
        app.root.update_idletasks()
        positions = {}
        for name in editor.current_part.pins:
            x, y, u, v = canvas.coords("pin:" + name)
            positions[name] = ((x+u)/2, (y+v)/2)
        assert len(set(positions.values())) == 5
        locations.add(positions["U1.5"])
        labels = {canvas.itemcget(i, "text") for i in canvas.find_withtag("part:U1")
                  if canvas.type(i) == "text"}
        assert {"U1", "+", "−", "OUT", "V+", "V−", "DIP-8"} <= labels
        for i, (a, b) in enumerate(editor.sheet.wires):
            line = canvas.coords(f"wire:{i}")
            for pin, tip in ((a, line[:2]), (b, line[-2:])):
                if pin in positions:
                    assert positions[pin] == pytest.approx(tip)
        editor.view.rotate()
    assert len(locations) == 4 and editor.sheet == initial


def test_powered_amp_package_switch_and_route(desktop):
    app, editor, _ = desktop
    editor.examples.invoke("5 V buffer")
    wires = editor.sheet.wires
    for package in ("Op amp DIP-8", "Op amp SOIC-8"):
        editor.select("U1")
        if editor.value.get() != package:
            editor.entry.current(2)
            editor.apply.invoke()
            assert editor.copper_route is None
        assert not editor.board_button.instate(["disabled"])
        assert editor.current_part.value == package and editor.sheet.wires == wires
        editor.preview(0)
        board = editor.board
        board.auto.invoke()
        deadline = time.monotonic() + 30
        while board.job is not None and time.monotonic() < deadline:
            app.root.update()
            time.sleep(.01)
        assert board.active_route(), board.status.get()
        editor.preview(1)
        app.root.update()
        board.figure_canvas.draw()
        assert "U1" in board.packages
        editor.show_mode("Draw")
    editor.select("U1")
    editor.preview(0)
    board.rotate()
    editor.show_mode("Draw")
    editor.select("U1")
    assert editor.current_part.pcb is not None
    editor.entry.current(0)
    assert editor.apply.instate(["disabled"])
    assert "Follow schematic" in editor.detail.cget("text")


def test_place_and_wire_models_then_undo(desktop):
    from types import SimpleNamespace
    from circuforge.domain.schematic import Schematic

    _, editor, _ = desktop
    editor.preview()
    board = editor.board
    editor.examples.invoke("NPN follower")
    assert not board.winfo_exists()
    editor.replace(Schematic())
    for i, kind in enumerate("DLQU"):
        editor.components[kind].invoke()
        editor.press(SimpleNamespace(x=72 + 144*i, y=56))
    for pin in ("Q1.3", "U1.2"):
        x, y, u, v = editor.canvas.coords("pin:" + pin)
        editor.press(SimpleNamespace(x=(x+u)//2, y=(y+v)//2))
    assert editor.sheet.wires == (("Q1.3", "U1.2"),)
    editor.select("L1")
    editor.value.set("4.7u")
    editor.apply.invoke()
    assert editor.sheet.parts[1].value == "4.7u"
    editor.history(editor.undo, editor.redo)
    assert editor.sheet.parts[1].value == "10m"


def test_diode_search_model_history_and_portable_project(desktop, tmp_path):
    from circuforge.desktop.part_library import matches
    from circuforge.desktop.portable_files import snapshot
    from circuforge.portable import load_project, save_project

    app, editor, _ = desktop
    for query in ("شاتکی", "LED", "Schottky", "ال‌ای‌دی"):
        assert matches("D", query)
    editor.examples.invoke("Half-wave rectifier")
    original = editor.sheet
    editor.select("D1")
    assert editor.entry.instate(["readonly", "!disabled"])
    assert tuple(editor.entry.cget("values"))[:3] == ("Silicon", "Schottky", "Red LED")
    editor.entry.current(2)
    editor.apply.invoke()
    led = original.edit("D1", value="Red LED")
    assert editor.sheet == led
    assert app.projects.load(editor.session.last) == led
    path = tmp_path / "led.cforge"
    save_project(snapshot(editor), path)
    assert load_project(path).sheet == led
    editor.history(editor.undo, editor.redo)
    assert editor.sheet == original
    editor.history(editor.redo, editor.undo)
    assert editor.sheet == led
    editor.select("D1")
    editor.entry.current(1)
    editor.apply.invoke()
    assert editor.sheet == original.edit("D1", value="Schottky")
    editor.select("R1")
    assert editor.entry.instate(["!readonly", "!disabled"])


def test_dc_bias_selection_and_undo(desktop):
    _, editor, _ = desktop
    assert editor.bias.instate(["disabled"])
    editor.examples.invoke("Diode clamp")
    assert editor.bias.instate(["readonly", "!disabled"])
    editor.bias.current(6)
    editor.bias.event_generate("<<ComboboxSelected>>")
    assert editor.sheet.bias_v == .6
    editor.history(editor.undo, editor.redo)
    assert editor.sheet.bias_v == 1 and editor.bias.current() == 10


@pytest.mark.parametrize("example,drive", [("Half-wave rectifier", "Sine"), ("NPN switch", "Pulse")])
def test_transient_scope(desktop, tmp_path, example, drive):
    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.examples.invoke(example)
    assert editor.drive.get() == drive
    editor.transient.invoke()
    assert editor.simulate_button.instate(["disabled"])
    wait_for_run(app)
    assert "Transient captured" in editor.notice.get()
    assert "Oscilloscope" in windows[-1].title()
    assert not editor.transient.instate(["disabled"])
    assert len(list(tmp_path.glob("*/waveform.csv"))) == 1


@pytest.mark.parametrize("example,ref,model", [
    ("Zener clamp", "D1", "Zener 3.3V"), ("PNP switch", "Q1", "PNP"),
    ("NMOS switch", "M1", "NMOS"), ("PMOS switch", "M1", "PMOS"),
])
def test_semiconductor_model_controls(desktop, example, ref, model):
    _, editor, _ = desktop
    editor.examples.invoke(example)
    editor.select(ref)
    assert editor.entry.instate(["readonly", "!disabled"])
    assert editor.value.get() == model
    assert model in editor.entry.cget("values")
    assert editor.drive.get() == ("Sine" if ref == "D1" else "Pulse")
    if ref == "M1":
        c = editor.canvas
        labels = {c.itemcget(i, "text") for i in c.find_withtag("part:M1") if c.type(i) == "text"}
        assert {"D", "G", "S", model} <= labels
    original = editor.sheet
    editor.entry.current(0 if editor.entry.current() else 1)
    editor.apply.invoke()
    assert editor.sheet != original and editor.sheet.wires == original.wires
    editor.history(editor.undo, editor.redo)
    assert editor.sheet == original


def test_led_board_tracks_scope_then_replays_without_scope(desktop):
    app, editor, windows = desktop
    app.executable.set(executable_path())
    editor.examples.invoke("Alternating LEDs")
    editor.preview(1)
    board = editor.board
    assert board.player is None
    editor.show_mode("Test")
    editor.transient.invoke()
    wait_for_run(app)
    scope = editor.led_player
    editor.preview(1)
    app.root.update_idletasks()
    assert board.player is scope
    for seconds, ref in ((.00025, "D1"), (.00075, "D2"), (.001, None)):
        scope.seek(seconds)
        board.figure_canvas.draw()
        for name in ("D1", "D2"):
            assert board.packages[name][0].lit == (name == ref)
    windows[-1].destroy()
    app.root.update_idletasks()
    replay = board.player
    assert replay is not scope and replay.pending is None and replay.seconds == scope.seconds
    replay.seek(.00075)
    assert board.packages["D2"][0].lit
    board.refresh()
    assert board.player is replay and board.packages["D2"][0].lit
    replay.toggle_play()
    editor.show_mode("Draw")
    assert replay.pending is None and board.player is None
    editor.sheet = editor.sheet.edit("D1", value="White LED")
    editor.preview(1)
    assert board.player is None and not board.packages["D1"][0].lit


def test_led_scope_live_seek_pause_close_and_recover(desktop):
    from circuforge.desktop import portable_files
    from circuforge.desktop.led_playback import LedPlayback
    from circuforge.portable import encode_samples

    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.examples.invoke("Alternating LEDs")
    editor.transient.invoke()
    wait_for_run(app)
    window = windows[-1]
    panel, = [child for child in window.winfo_children() if isinstance(child, LedPlayback)]
    assert panel.pending and panel.toggle.cget("text") == "Pause"
    app.root.update_idletasks()
    # Drive the real Tk timer without a visible window.
    app.root.after(180, app.root.quit)
    app.root.mainloop()
    assert panel.seconds > 0
    for seconds, active in ((.00025, "D1"), (.00075, "D2"), (.001, None)):
        panel.slider.set(seconds)
        assert not panel.pending and panel.toggle.cget("text") == "Play"
        for ref, (lamp, label) in panel.lamps.items():
            assert (" ON " in label.cget("text")) == (ref == active)
            assert lamp.itemcget("dot", "fill") == editor.canvas.itemcget("led:" + ref, "fill")
            assert (lamp.itemcget("dot", "fill") == panel.colors[ref]) == (ref == active)
    panel.toggle.invoke()
    assert panel.pending
    window.destroy()
    assert panel.pending is None and editor.led_player is None
    stored, damaged = app.projects.load_instruments(editor.session.last, editor.sheet)
    assert not damaged
    saved = stored.results["Transient"]
    assert encode_samples("Transient", saved) == encode_samples("Transient", panel.data)
    editor.measurements["Transient"] = saved
    app.executable.set("not-available")
    portable_files.show(editor, app, "Transient")
    assert editor.led_player.pending and not app.controller.busy
    editor.led_player.seek(.00075)
    assert " ON " in editor.led_player.lamps["D2"][1].cget("text")
    windows[-1].destroy()


def test_custom_generator_and_snapshot(desktop, tmp_path):
    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    bar = editor.generator
    assert bar.entries["duty_percent"].instate(["disabled"])
    bar.settings["Sine"]["amplitude_v"].set("bad")
    editor.transient.invoke()
    assert "Amplitude" in editor.notice.get() and not app.controller.busy
    bar.drive.set("Pulse")
    bar.drive.event_generate("<<ComboboxSelected>>")
    assert not bar.entries["duty_percent"].instate(["disabled"])
    values = bar.settings["Pulse"]
    values["frequency_hz"].set("2500")
    values["offset_v"].set("1")
    values["amplitude_v"].set("2")
    values["duty_percent"].set("25")
    editor.transient.invoke()
    assert app.controller.busy
    bar.reset()
    wait_for_run(app)
    assert "Transient captured" in editor.notice.get()
    assert "2500 Hz" in windows[-1].title() and "25%" in windows[-1].title()
    report, = tmp_path.glob("*/measurement.json")
    saved = json.loads(report.read_text())
    assert saved["generator"] == dict(waveform="Pulse", frequency_hz=2500, cycles=4,
                                      offset_v=1, amplitude_v=2, duty_percent=25)
    assert saved["channels"]["vin"]["vpp_v"] == 4
    assert bar.snapshot().frequency_hz == 1000
    assert bar.snapshot().duty_percent == 50


@pytest.mark.parametrize("shape", ["Triangle", "Sawtooth"])
def test_scope_fft_button_and_readout(desktop, tmp_path, shape, monkeypatch):
    from tkinter import ttk
    from matplotlib.backend_bases import MouseEvent
    from circuforge.desktop import spectrum

    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    canvases = []

    class Canvas(spectrum.EmbeddedFigureCanvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            canvases.append(self)

    monkeypatch.setattr(spectrum, "EmbeddedFigureCanvas", Canvas)
    editor.examples.invoke("Half-wave rectifier")
    bar = editor.generator
    assert shape in bar.drive.cget("values")
    bar.select(shape)
    assert bar.entries["duty_percent"].instate(["disabled"])
    bar.settings[shape]["frequency_hz"].set("2500")
    editor.transient.invoke()
    wait_for_run(app)
    assert "Transient captured" in editor.notice.get()
    controls = windows[-1].winfo_children()[0]
    buttons = {b.cget("text"): b for b in controls.winfo_children() if isinstance(b, ttk.Button)}
    buttons["FFT…"].invoke()
    assert "FFT spectrum" in windows[-1].title()
    canvas, = canvases
    first, second = canvas.figure.axes
    assert "THD" in first.get_title(loc="left")
    assert "VOUT" in second.get_title(loc="left")
    event = MouseEvent("motion_notify_event", canvas, *first.transData.transform((7.5, -20)))
    canvas.callbacks.process(event.name, event)
    hint = windows[-1].winfo_children()[1].cget("text")
    assert "H3" in hint and "7500 Hz" in hint and "VIN" in hint and "VOUT" in hint


def test_cycle_setting_and_measured_phase(desktop, tmp_path):
    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    bar = editor.generator
    bar.select("Triangle")
    bar.settings["Triangle"]["cycles"].set("4.5")
    bar.run.invoke()
    assert not app.controller.busy and "cycles" in editor.notice.get()
    bar.settings["Triangle"]["cycles"].set("8")
    bar.run.invoke()
    wait_for_run(app)
    assert "Transient captured" in editor.notice.get()
    labels = [w.cget("text") for w in windows[-1].winfo_children() if w.winfo_class() == "TLabel"]
    assert any("-72.200°" in line and "8 ms capture" in line for line in labels)
    bar.reset()
    assert bar.snapshot().cycles == 4


def test_meter_pin_and_wire_picks_and_power(desktop, tmp_path):
    from types import SimpleNamespace
    from circuforge.desktop.meter import MeterView, quantity

    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    sheet = editor.sheet
    editor.meter.invoke()
    assert app.controller.busy
    assert all(b.instate(["disabled"]) for b in (editor.transient, editor.meter, editor.simulate_button))
    wait_for_run(app)
    assert "Meter captured" in editor.notice.get(), editor.notice.get()
    view, = windows[-1].winfo_children()
    assert isinstance(view, MeterView)
    assert list(view.table.get_children()) == ["C1", "C2", "J1", "R1", "R2"]
    assert view.table.set("R1", "power") == quantity(view.capture.power["R1"], "W")
    assert view.location("V+") == "J1.2" and view.location("V−") == "J1.3"

    def click_pin(key, pin):
        view.active.set(key)
        x, y, u, v = view.canvas.coords("pin:" + pin)
        view.pick(SimpleNamespace(x=(x+u)/2, y=(y+v)/2))
        assert view.location(key) == pin

    click_pin("V+", "R1.1")
    click_pin("V−", "R1.2")
    click_pin("I", "R1.1")
    assert view.values["A", "rms"].get().endswith("mA")
    before = view.values["V", "dc"].get()
    view.swap()
    assert view.location("V−") == "R1.1" and view.values["V", "dc"].get() != before
    view.active.set("I")
    line = view.canvas.coords("wire:1")
    view.pick(SimpleNamespace(x=(line[2]+line[6])/2, y=line[5]))
    assert view.location("I") == sheet.wires[1]
    view.active.set("V+")
    view.pick(SimpleNamespace(x=(line[2]+line[6])/2, y=line[5]))
    assert view.location("V+") == sheet.wires[1][0]
    assert editor.sheet == sheet and not editor.pending
    assert len(list(tmp_path.glob("*/probes.csv"))) == 1
    editor.change(editor.sheet.edit, "R1", value="2k")
    assert view.capture.sheet == sheet and editor.sheet != sheet
    assert not editor.meter.instate(["disabled"])


def test_meter_invalid_and_stale_runs(desktop, tmp_path):
    app, editor, windows = desktop
    editor.generator.settings["Sine"]["cycles"].set("17")
    editor.meter.invoke()
    assert not app.controller.busy and not list(tmp_path.iterdir())
    editor.generator.reset()
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.meter.invoke()
    editor.change(editor.sheet.edit, "R1", value="3k")
    wait_for_run(app)
    assert "changed" in editor.notice.get() and len(windows) == 1
    assert not editor.meter.instate(["disabled"])


def test_parallel_wire_clears_current_only_and_recovers(desktop):
    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.change(editor.sheet.connect, "C1.1", "R2.1")
    editor.meter.invoke()
    wait_for_run(app)
    view, = windows[-1].winfo_children()
    voltage = view.values["V", "rms"].get()
    view.pickers["I"].current(view.locations["I"].index(("C1.1", "R2.1")))
    view.select("I")
    assert "no unique current" in view.status.get()
    assert view.values["V", "rms"].get() == voltage
    assert all(field.get() == "—" for (unit, _), field in view.values.items() if unit == "A")
    view.pickers["I"].current(view.locations["I"].index("R2.1"))
    view.select("I")
    assert "no unique current" not in view.status.get()
    assert view.values["A", "rms"].get().endswith("mA")


def test_ohms_and_series_loss_settings_remain_bound_to_capture(desktop, tmp_path):
    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.meter.invoke()
    wait_for_run(app)
    meter, = windows[-1].winfo_children()
    assert "open circuit" in meter.ohms.get()
    meter.pickers["V−"].current(meter.locations["V−"].index("J1.1"))
    meter.select("V−")
    assert meter.ohms.get() == "2 kΩ"
    meter.swap()
    assert meter.ohms.get() == "2 kΩ"
    meter.pickers["V−"].current(meter.locations["V−"].index("R1.1"))
    meter.select("V−")
    assert meter.ohms.get() == "0 Ω"
    assert meter.table.set("C1", "temp") == "—"
    meter.table.selection_set("C1")
    meter.thermal_button.invoke()
    app.root.update_idletasks()
    t = meter.thermal
    assert t.title.get() == "C1" and t.entries["series"].instate(["!disabled"])
    t.settings["series"].set("0.5")
    t.settings["ambient"].set("45")
    t.apply.invoke()
    assert meter.report.parts["C1"].temperature_c > 45
    assert meter.table.set("C1", "temp") == t.table.set("C1", "temp")
    assert meter.report.parts["C2"].temperature_c is None
    t.save()
    t.save()
    files = list(tmp_path.glob("*/thermal-*.json"))
    assert len(files) == 2
    saved = json.loads(files[0].read_text(encoding="utf-8"))
    assert saved["edited_parts"] == ["C1"]
    assert saved["parts"]["C1"]["limits"]["series_ohm"] == .5
    assert saved["ambient_c"] == 45
    assert json.loads((meter.output / "measurement.json").read_text())["thermal"]["ambient_c"] == 25
    t.reset()
    assert meter.report.parts["C1"].temperature_c is None
    assert meter.report.ambient_c == 45 and not meter.overrides


def test_meter_thermal_overload_edit_and_invalid_input(desktop):
    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    divider = editor.sheet.remove("C1").remove("C2").remove(("J1.2", "R2.2"))
    divider = divider.connect("J1.2", "R2.1").connect("J1.3", "R2.2")
    editor.replace(divider.edit("R1", value="10").edit("R2", value="10"))
    editor.meter.invoke()
    wait_for_run(app)
    view, = windows[-1].winfo_children()
    assert "2 at/over" in view.alert.get() and "limit" in view.table.item("R1", "tags")
    view.thermal_button.invoke()
    app.root.update_idletasks()
    t = view.thermal
    assert t.title.get() == "R1" and t.entries["series"].instate(["disabled"])
    original = view.report
    for invalid in ("nan", "-1", "inf", "", "bad"):
        t.settings["rated"].set(invalid)
        t.apply.invoke()
        assert "No change" in t.message.get() and view.report is original
    t.settings["rated"].set("500")
    t.settings["ambient"].set("50")
    t.apply.invoke()
    assert t.table.set("R1", "status") == "Hot"
    assert t.table.set("R2", "status") == "Power limit + Hot"
    t.settings["max"].set("125")
    t.apply.invoke()
    assert view.table.set("R1", "status") == "Below limits"
    assert "1 at/over" in view.alert.get()
    t.choose("J1")
    assert t.entries["rated"].instate(["disabled"])
    t.winfo_toplevel().destroy()
    view.thermal_button.invoke()
    assert view.report.parts["R1"].limits.rated_w == .5
    assert view.thermal.table.set("R2", "status") == "Power limit + Hot"


def test_thermal_cycle_and_3d_colors(desktop):
    from pathlib import Path
    from circuforge.domain.schematic import Schematic

    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.replace(Schematic.load(Path(__file__).resolve().parents[2] / "examples/meter-overload.json"))
    editor.meter.invoke()
    wait_for_run(app)
    meter, = windows[-1].winfo_children()
    meter.open_thermal()
    app.root.update_idletasks()
    panel = meter.thermal
    panel.settings["ambient"].set("50")
    panel.simulate.invoke()
    view = panel.history
    app.root.update_idletasks()
    assert "HOT" in view.readout.get()
    assert "32.2" in view.info.get()
    assert set(view.plot.packages) == {"R1", "R2", "J1"}
    mesh, label = view.plot.packages["R1"]
    assert "109.4" in label.get_text()
    color = mesh.get_facecolor().copy()
    view.slider.set(120)
    view.canvas.draw()
    assert "52.96" in view.readout.get() and "HOT" not in view.readout.get()
    assert (mesh.get_facecolor() != color).any()
    view.save()
    assert len(list(meter.output.glob("temperatures-*.csv"))) == 1
    view.on.set("-1")
    view.refresh()
    assert "retained" in view.info.get()
    view.on.set("10")
    view.refresh()
    assert not view.cycle.crossings()
    view.toggle()
    assert view.timer is not None
    panel.settings["tau"].set("5")
    panel.apply.invoke()
    assert not view.winfo_exists() and view.timer is None
    assert meter.report.parts["R1"].limits.tau_s == 5


def test_board_spreading_view_controls_and_export(desktop):
    from pathlib import Path
    from zipfile import ZipFile
    import numpy as np
    from circuforge.domain.schematic import Schematic

    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.replace(Schematic.load(Path(__file__).resolve().parents[2] / "examples/meter-overload.json"))
    editor.meter.invoke()
    wait_for_run(app)
    meter, = windows[-1].winfo_children()
    meter.open_thermal()
    app.root.update_idletasks()
    panel = meter.thermal
    panel.settings["ambient"].set("50")
    panel.simulate.invoke()
    view = panel.history
    assert view.plot.tiles is None
    view.switch.invoke()
    view.canvas.draw()
    assert "PCB max 62.60" in view.readout.get()
    assert "116.54" in view.readout.get()
    assert view.export.cget("text") == "Save ZIP"
    hot = view.plot.tiles.get_facecolor().copy()
    assert hot.shape == (180, 4)
    assert np.unique(hot, axis=0).shape[0] > 12
    view.slider.set(0)
    view.canvas.draw()
    assert np.unique(view.plot.tiles.get_facecolor(), axis=0).shape[0] == 1
    previous = view.cycle
    view.options["conductivity"].set("inf")
    view.refresh()
    assert view.cycle is previous and "retained" in view.info.get()
    view.options["conductivity"].set("12")
    view.refresh()
    assert view.cycle.material.conductivity == 12
    assert view.plot.hotspot[0] < 62
    view.export.invoke()
    archive, = meter.output.glob("temperatures-*.zip")
    with ZipFile(archive) as data:
        assert json.loads(data.read("board-model.json"))["material"]["conductivity"] == 12
    view.switch.invoke()
    view.canvas.draw()
    assert view.plot.tiles is None and "109.39" in view.readout.get()
    assert view.export.cget("text") == "Save CSV"


def test_routed_meter_captures_copper_and_preserves_both_faces(desktop):
    from pathlib import Path
    from zipfile import ZipFile
    from circuforge.domain.schematic import Schematic

    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.replace(Schematic.load(Path(__file__).resolve().parents[2] / "examples/meter-overload.json"))
    editor.preview()
    board = editor.board
    board.ground_plane.set(True)
    board.stitch_toggle.invoke()
    board.current_ma.set("500")
    board.auto.invoke()
    deadline = time.monotonic()+15
    while board.job is not None and time.monotonic() < deadline:
        app.root.update()
        time.sleep(.01)
    assert editor.copper_route is not None, board.status.get()
    editor.meter.invoke()
    board.clear_route()
    assert editor.copper_route is None
    wait_for_run(app)
    meter, = windows[-1].winfo_children()
    assert meter.route.stitches == 1
    meter.open_thermal()
    app.root.update_idletasks()
    panel = meter.thermal
    panel.settings["ambient"].set("50")
    panel.simulate.invoke()
    view = panel.history
    view.switch.invoke()
    view.stack.set("All copper")
    view.refresh()
    view.canvas.draw()
    assert "Front max 61.86" in view.readout.get()
    view.side.current(1)
    view.seek(60)
    view.canvas.draw()
    assert "Back max 54.97" in view.readout.get()
    assert "Back slab" in view.plot.board.get_title()
    view.export.invoke()
    path, = meter.output.glob("temperatures-*.zip")
    with ZipFile(path) as data:
        assert json.loads(data.read("board-model.json"))["route"]["stitches"] == 1
    view.stack.current(0)
    view.refresh()
    assert view.side.instate(["disabled"])
    assert "PCB max 62.60" in view.readout.get()


def test_thermal_placement_preview_apply_undo_and_stale_guard(desktop):
    from pathlib import Path
    from circuforge.domain.schematic import Schematic

    app, editor, windows = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    original = Schematic.load(Path(__file__).resolve().parents[2] / "examples/meter-overload.json")
    editor.replace(original)
    editor.preview()
    board = editor.board

    def wait_for(view):
        deadline = time.monotonic()+55
        while view.job is not None and time.monotonic() < deadline:
            app.root.update()
            time.sleep(.01)
        assert view.job is None

    board.ground_plane.set(True)
    board.stitch_toggle.invoke()
    board.current_ma.set("500")
    board.auto.invoke()
    wait_for(board)
    editor.meter.invoke()
    wait_for_run(app)
    meter, = windows[-1].winfo_children()
    meter.open_thermal()
    panel = meter.thermal
    panel.settings["ambient"].set("50")
    panel.simulate.invoke()
    view = panel.history
    view.switch.invoke()
    assert view.placement.instate(["disabled"])
    view.stack.set("All copper")
    view.refresh()
    view.placement.invoke()
    preview = editor.placement_view
    preview.search.invoke()
    preview.stop.invoke()
    wait_for(preview)
    assert "cancelled" in preview.message.get()
    preview.search.invoke()
    wait_for(preview)
    assert preview.apply.instate(["!disabled"]), preview.message.get()
    assert editor.sheet == original and "R1" in preview.warning.get()
    assert "39.67" in preview.summary.get()
    preview.toggle.invoke()
    assert not preview.preview.get()
    assert preview.apply.instate(["disabled"])
    preview.toggle.invoke()
    preview.apply.invoke()
    assert editor.sheet != original and editor.copper_route == preview.result.cycle.route
    assert editor.routed_sheet == editor.sheet and meter.capture.sheet == original
    assert "39.67" in board.status.get()
    editor.history(editor.undo, editor.redo)
    assert editor.sheet == original and editor.copper_route == meter.route
    assert editor.copper_route.stitches and board.active_route() == meter.route
    editor.history(editor.redo, editor.undo)
    assert editor.copper_route == preview.result.cycle.route
    editor.history(editor.undo, editor.redo)
    preview.commit()
    assert editor.sheet == original and "No edits" in preview.message.get()
    preview.winfo_toplevel().destroy()
    assert editor.placement_view is None


def test_guided_home_preserves_filter_and_opens_real_examples(desktop):
    from pathlib import Path
    from circuforge.domain.schematic import Schematic

    app, _, windows = desktop
    app.root.update_idletasks()
    assert app.home.winfo_manager() == "pack" and not app.filter_page.winfo_manager()
    assert app.home.winfo_reqwidth()+40 <= 1040
    assert app.home.winfo_reqheight()+app.guide_button.master.winfo_reqheight()+32 <= 620
    app.home.buttons["Filter"].invoke()
    app.variables["target_hz"].set("8172")
    app.home_button.invoke()
    app.filter_button.invoke()
    assert app.variables["target_hz"].get() == "8172"
    assert app.filter_page.winfo_manager() and not app.home.winfo_manager()
    app.home_button.invoke()
    app.guide_button.invoke()
    assert "شروع" in app.home.title.cget("text")
    for example, mode in (("Two-stage RC", "Test"), ("Half-wave rectifier", "Test"),
                          ("Resistor overload", "PCB")):
        app.home.buttons[example].invoke()
        editor = app._board_editors[-1]
        app.root.update()
        assert editor.window is windows[-1]
        assert editor.tabs.select() == str(editor.panels[mode])
        assert editor.persian.get() and str(editor.tip.cget("anchor")) == "e"
        assert editor.sheet == editor.saved
        assert not app.controller.busy
    assert editor.sheet == Schematic.load(Path(__file__).resolve().parents[2]/"examples/meter-overload.json")
    assert editor.board_button.instate(["!disabled"])
    assert "مسیرکشی" in editor.tip.cget("text")


def test_editor_search_and_mode_changes_preserve_drawings(desktop):
    app, editor, _ = desktop
    app.root.update()
    original = editor.sheet
    editor.query.set("خازن")
    assert [k for k, b in editor.components.items() if b.winfo_manager()] == ["C"]
    editor.pick_match(None)
    assert editor.tool == "C"
    editor.show_mode("Test")
    app.root.update()
    assert editor.tool is None and editor.sheet == original
    editor.generator.settings["Sine"]["frequency_hz"].set("3500")
    editor.focus_search(None)
    app.root.update()
    editor.query.set("unavailable")
    assert editor.library.empty.winfo_manager()
    editor.query.set("r")
    editor.pick_match(None)
    assert editor.tool == "R"
    editor.cancel()
    editor.select("R1")
    assert "Resistance" in editor.value_title.cget("text")
    editor.show_mode("Test")
    assert editor.generator.snapshot().frequency_hz == 3500
    editor.examples.invoke("Half-wave rectifier")
    editor.show_mode("PCB")
    assert not editor.board_button.instate(["disabled"])
    editor.examples.invoke("Op amp ×10")
    editor.show_mode("PCB")
    assert editor.board_button.instate(["disabled"])
    assert "op-amps" in editor.tip.cget("text")
    assert editor.query.get() == ""
    assert editor.winfo_reqwidth() <= 1020


def test_switch_views_without_windows_or_recomputing_copper(desktop, monkeypatch):
    from circuforge.desktop import schematic_board

    app, editor, windows = desktop
    count = len(windows)
    editor.select("R2")
    editor.generator.settings["Sine"]["frequency_hz"].set("1720")
    editor.fold.invoke()
    assert not editor.tabs.winfo_manager()
    editor.quick_board.invoke()
    board = editor.board
    assert editor.on_board and board.ref.get() == "R2"
    assert not editor.canvas.winfo_manager()
    board.current_ma.set("500")
    board.ground_plane.set(True)
    board.stitch_toggle.invoke()
    board.auto.invoke()
    deadline = time.monotonic()+20
    while board.job is not None and time.monotonic() < deadline:
        app.root.update()
        time.sleep(.01)
    copper = editor.copper_route
    assert copper and copper.stitches > 0
    monkeypatch.setattr(schematic_board, "route_schematic", lambda *_: pytest.fail("extra routing"))
    editor.preview(1)
    app.root.update()
    board.view((90, -90))
    board.fold.invoke()
    assert not board.side.winfo_manager() and not board.routing_bar.winfo_manager()
    board.back.invoke()
    assert not editor.tabs.winfo_manager() and editor.canvas.winfo_manager()
    assert editor.selected == "R2"
    editor.quick_board.invoke()
    app.root.update()
    assert board is editor.board and board.active_route() is copper
    assert board.axes.elev == 90 and board.tabs.select() == str(board.solid)
    assert not board.side.winfo_manager()
    board.test.invoke()
    assert editor.tabs.select() == str(editor.panels["Test"])
    assert editor.generator.snapshot().frequency_hz == 1720
    editor.show_mode("PCB")
    editor.board_button.invoke()
    assert editor.on_board and board.tabs.index("current") == 0
    assert board.current_ma.get() == "500" and board.stitch.get()
    editor.focus_search(None)
    assert not editor.on_board and editor.tabs.select() == str(editor.panels["Draw"])
    assert len(windows) == count


@pytest.mark.parametrize("desktop", ["1020x620"], indirect=True)
def test_library_categories_search_and_icons(desktop):
    app, editor, _ = desktop
    app.root.update()
    picker = editor.library
    width = editor.canvas.winfo_width()
    assert width >= 720
    for index, expected in enumerate(("RCLDQMUJPTWSB", "RCL", "DQMU", "JP", "TWSB")):
        picker.group.current(index)
        picker.group.event_generate("<<ComboboxSelected>>")
        app.root.update()
        assert "".join(k for k, b in picker.buttons.items() if b.winfo_manager()) == expected
        assert editor.canvas.winfo_width() == width
    editor.query.set("coil")
    assert picker.empty.winfo_manager()
    editor.clear_search()
    for query, key in (("coil", "L"), ("op-amp", "U"), ("آپ‌امپ", "U"), ("ترانزيستور", "Q"),
                       ("DIP-8", "U"), ("SOIC8", "U"),
                       ("100n", "C"), ("connector", "J"), ("power", "P"),
                       ("زنر", "D"), ("blue LED", "D"), ("PNP", "Q"), ("ماسفت", "M"), ("PMOS", "M")):
        editor.query.set(query)
        assert [k for k, b in picker.buttons.items() if b.winfo_manager()] == [key]
    editor.clear_search()
    first = {str(b.cget("image")) for b in picker.buttons.values()}
    assert len(first) == 13
    app.theme_button.invoke()
    assert first.isdisjoint(str(b.cget("image")) for b in picker.buttons.values())


@pytest.mark.parametrize("desktop", ["1020x620", "1260x900"], indirect=True)
def test_library_pointer_gestures_and_history(desktop):
    from types import SimpleNamespace
    from circuforge.domain.schematic import Schematic

    app, editor, _ = desktop
    editor.replace(Schematic())
    app.root.update()
    picker, canvas = editor.library, editor.canvas
    button = picker.buttons["R"]
    start = SimpleNamespace(x_root=button.winfo_rootx()+3, y_root=button.winfo_rooty()+3, x=3, y=3)
    w, h = editor.scale()
    target = SimpleNamespace(x_root=canvas.winfo_rootx()+2*w+5, y_root=canvas.winfo_rooty()+h+5)
    outside = SimpleNamespace(x_root=canvas.winfo_rootx()-1, y_root=target.y_root)
    picker.begin("R", start)
    picker.finish(start)
    assert editor.tool == "R" and not editor.sheet.parts
    editor.cancel()
    picker.begin("R", start)
    picker.move(target)
    assert canvas.find_withtag("drop")
    editor.cancel()
    picker.finish(target)
    assert not canvas.find_withtag("drop") and not editor.sheet.parts
    picker.begin("R", start)
    picker.finish(outside)
    assert not editor.undo
    picker.begin("R", start)
    picker.finish(target)
    assert editor.selected == "R1" and editor.current_part.cell == (2, 1)
    assert editor.entry.get() == "1k" and "0/2 wired" in editor.detail.cget("text")
    picker.begin("C", start)
    picker.move(target)
    assert canvas.itemcget(canvas.find_withtag("drop")[-1], "text") == "Occupied"
    picker.finish(target)
    assert len(editor.undo) == 1 and editor.selected == "R1"
    editor.history(editor.undo, editor.redo)
    assert not editor.sheet.parts
    editor.history(editor.redo, editor.undo)
    assert editor.sheet.parts[0].cell == (2, 1)


@pytest.mark.parametrize("desktop", ["1020x620"], indirect=True)
def test_new_library_ladder_simulation(desktop, tmp_path):
    from types import SimpleNamespace
    from circuforge.domain.schematic import Schematic, two_stage

    app, editor, _ = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    editor.replace(Schematic())
    app.root.update()
    reference = two_stage()
    picker, canvas = editor.library, editor.canvas
    for part in reference.parts:
        key = part.ref[0]
        editor.query.set(key)
        app.root.update()
        button = picker.buttons[key]
        start = SimpleNamespace(x_root=button.winfo_rootx()+3, y_root=button.winfo_rooty()+3)
        w, h = editor.scale()
        end = SimpleNamespace(x_root=canvas.winfo_rootx()+part.col*w+w//2,
                              y_root=canvas.winfo_rooty()+part.row*h+h//2)
        picker.begin(key, start)
        picker.move(end)
        picker.finish(end)
        assert editor.current_part == part
    for wire in reference.wires:
        for pin in wire:
            x, y, u, v = canvas.coords("pin:"+pin)
            editor.press(SimpleNamespace(x=int((x+u)/2), y=int((y+v)/2)))
    assert editor.sheet == reference
    editor.simulate_button.invoke()
    wait_for_run(app)
    assert "AC verified" in editor.notice.get()
    report, = tmp_path.glob("*/measurement.json")
    assert json.loads(report.read_text())["crossings_hz"] == pytest.approx([595.6201], rel=1e-5)


@pytest.mark.parametrize("desktop", ["1020x620"], indirect=True)
def test_rotated_ladder_after_pan_zoom(desktop, tmp_path):
    from types import SimpleNamespace
    from circuforge.domain.schematic import Schematic, two_stage

    app, editor, _ = desktop
    try:
        app.executable.set(executable_path())
    except SimulationError:
        pytest.skip("ngspice is unavailable")
    app.root.update()
    view = editor.view
    view.select_all()
    view.rotate()
    rotated = editor.sheet
    draft = tmp_path / "rotated.json"
    rotated.save(draft)
    assert Schematic.load(draft).nets() == two_stage().nets()
    view.zoom(.75, 0, 0)
    view.start_pan(SimpleNamespace(x=0, y=0))
    view.pan(SimpleNamespace(x=31, y=17))
    view.end_pan(None)
    app.theme_button.invoke()
    x, y, w, h = view.box((3, 3))
    point = SimpleNamespace(x_root=editor.canvas.winfo_rootx()+int(x+w/2),
                            y_root=editor.canvas.winfo_rooty()+int(y+h/2))
    assert editor.drop_cell(point) == (3, 3)
    editor.place_part("C", editor.drop_cell(point))
    assert editor.current_part.cell == (3, 3)
    editor.history(editor.undo, editor.redo)
    assert editor.sheet == rotated
    editor.simulate_button.invoke()
    wait_for_run(app)
    assert "AC verified" in editor.notice.get()
    report, = tmp_path.glob("*/measurement.json")
    assert json.loads(report.read_text())["crossings_hz"] == pytest.approx([595.6201], rel=1e-5)


def test_properties_and_pending_library_edits(desktop):
    app, editor, _ = desktop
    editor.select("R1")
    assert "2/2 wired" in editor.detail.cget("text")
    assert "4.7k" in editor.entry.cget("values")
    original = editor.sheet
    editor.value.set("-10")
    assert editor.apply.instate(["disabled"]) and "Positive" in editor.detail.cget("text")
    editor.components["D"].invoke()
    editor.place_part("C", (4, 3))
    assert editor.value.get() == "-10" and editor.sheet is original
    editor.value.set("4.7k")
    editor.apply.invoke()
    assert editor.current_part.value == "4.7k"
    editor.select("J1")
    assert "VIN / VOUT / GND" in editor.detail.cget("text")
    assert editor.entry.instate(["disabled"]) and editor.apply.instate(["disabled"])
    assert "already exists" in editor.placement_error("J", (99, 99))
    editor.select(None)
    cell = next((x, y) for x in range(5) for y in range(4)
                if (x, y) not in {p.cell for p in editor.sheet.parts})
    editor.place_part("Q", cell)
    assert "C / B / E" in editor.detail.cget("text")
    assert "PCB" in editor.detail.cget("text")
    assert not editor.board_button.instate(["disabled"])


def test_session_theme_preserves_edit_and_copper(desktop):
    from circuforge.desktop.studio_theme import DARK, LIGHT

    app, editor, windows = desktop
    app.root.update()
    assert app.theme.colors is LIGHT
    editor.select("R1")
    editor.value.set("680")
    app.theme_button.invoke()
    app.root.update()
    assert app.theme.colors is DARK
    assert editor.value.get() == "680" and editor.selected == "R1"
    assert editor.canvas.cget("background") == DARK.field
    assert str(editor.value_title.cget("foreground")) == DARK.accent
    assert str(editor.quick_board.cget("image"))
    assert app.home.symbols["Filter"].cget("background") == DARK.panel
    editor.apply.invoke()
    editor.quick_board.invoke()
    board = editor.board
    board.current_ma.set("bad")
    assert str(board.width_hint.cget("foreground")) == DARK.warning
    app.toggle_theme()
    assert str(board.width_hint.cget("foreground")) == LIGHT.warning
    assert board.auto.instate(["disabled"])
    board.current_ma.set("500")
    board.auto.invoke()
    end = time.monotonic() + 20
    while board.job is not None and time.monotonic() < end:
        app.root.update()
        time.sleep(.01)
    copper = editor.copper_route
    assert copper
    editor.preview(1)
    app.root.update()
    board.view((90, -90))
    app.theme_button.invoke()
    app.root.update()
    assert editor.copper_route is copper and board.axes.elev == 90
    assert board.current_ma.get() == "500"
    editor.preview(2)
    app.root.update()
    assert board.gerber.films
    layers = {key: value.get() for key, value in board.gerber.visible.items()}
    for _ in range(4):
        app.theme_button.invoke()
        app.root.update()
        assert {k: v.get() for k, v in board.gerber.visible.items()} == layers
        assert editor.copper_route is copper
    app.home.buttons["Schematic"].invoke()
    new = app._board_editors[-1]
    assert new.canvas.cget("background") == DARK.field
    new.close()
    app.theme_button.invoke()
    assert app.theme.colors is LIGHT and editor.canvas.cget("background") == LIGHT.field
    assert not app.controller.busy


def test_theme_contrast_and_image_reuse(desktop):
    app, editor, _ = desktop

    def luminance(rgb):
        channels = [v / 65535 for v in app.root.winfo_rgb(rgb)]
        linear = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in channels]
        return sum(a*b for a, b in zip(linear, (.2126, .7152, .0722)))

    for _ in range(2):
        app.theme_button.invoke()
        p = app.theme.colors
        for ink in (p.text, p.muted, p.accent, p.warning):
            for paper in (p.panel, p.field):
                dark, light = sorted((luminance(ink), luminance(paper)))
                assert (light+.05)/(dark+.05) >= 4.5, (ink, paper)
        assert app.theme.icon("undo") is app.theme.icon("undo")
        assert app.theme.style.lookup("Studio.TEntry", "fieldbackground") == p.field
        assert app.theme.style.lookup("Studio.TButton", "foreground", ("disabled",)) == p.muted
