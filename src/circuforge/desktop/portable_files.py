"""Portable file commands for a schematic editor."""
from dataclasses import replace
from pathlib import Path
import tempfile
import sqlite3
import tkinter as tk
from tkinter import filedialog

from circuforge.domain.generator import WAVEFORMS
from circuforge.desktop.measurement_store import Instruments, InstrumentSettings
from circuforge.portable import Project, save_project
from circuforge.evaluation.records import write_response_csv


def matching_results(editor):
    """Placement, symbol orientation and display labels do not alter the netlist."""
    def circuit(sheet):
        return sheet.bias_mv, sheet.wires, tuple((p.ref, p.value) for p in sheet.parts)

    return {key: replace(item, sheet=editor.sheet) for key, item in editor.measurements.items()
            if circuit(item.sheet) == circuit(editor.sheet)}


def setup(editor, app):
    menu = editor.view.menu
    menu.insert_command(2, label="Save portable project…", accelerator="Ctrl+Shift+S",
                        command=lambda: export(editor))
    editor.window.bind("<Control-Shift-S>", lambda _: export(editor))
    results = tk.Menu(menu, tearoff=False)
    menu.insert_cascade(3, label="Saved results", menu=results)

    def rebuild():
        results.delete(0, "end")
        for mode in matching_results(editor):
            results.add_command(label=mode, command=lambda m=mode: show(editor, app, m))
        if results.index("end") is None:
            results.add_command(label="No results for this drawing", state="disabled")

    results.configure(postcommand=rebuild)


def snapshot(editor):
    if editor.has_pending_value():
        raise ValueError("Apply the edited component value first.")
    if editor.board and (editor.board.job is not None or not editor.board.options_valid):
        raise ValueError("Finish routing and check the routing settings first.")
    if editor.simulate_button.instate(["disabled"]) and editor.on_run:
        raise ValueError("Wait for the measurement to finish.")
    bar = editor.generator
    data = matching_results(editor)
    current = editor.snapshot()
    draft = getattr(editor, "breadboard_file", None)
    capture = getattr(editor, "breadboard_capture", None)
    if getattr(editor, "breadboard", None):
        draft = editor.breadboard.snapshot()
        capture = editor.breadboard.capture
    return Project(current.sheet, current.board.options, current.board.route,
                   bar.drive.get(), tuple(bar.snapshot(k) for k in WAVEFORMS), data,
                   editor.session.versions() if editor.session else (),
                   editor.thermal_settings.for_sheet(editor.sheet), timeline=editor.edit_timeline(current),
                   breadboard=draft, breadboard_capture=capture)


def _counts(project):
    if project.timeline is None:
        return ""
    cursor = project.timeline.cursor
    return f"   ·   {cursor} Undo   ·   {len(project.timeline.states) - cursor - 1} Redo"


def export(editor):
    try:
        project = snapshot(editor)
        path = filedialog.asksaveasfilename(parent=editor.window, title="Save project" + _counts(project),
                                            defaultextension=".cforge",
                                            filetypes=[("CircuForge project", "*.cforge")])
        if path:
            save_project(project, Path(path))
            editor.breadboard_baseline = project.breadboard
            editor.notice.set(f"Saved {Path(path).name}   ·   {len(project.history)} versions"
                              f"   ·   {len(project.results)} measurements" + _counts(project))
            return True
    except (ValueError, OSError, sqlite3.Error) as exc:
        editor.notice.set("Cannot save project. " + str(exc).splitlines()[0][:100])
        return False


def restore(editor, project, name):
    from circuforge.domain.pcb_revisions import BoardState

    editor.replace(project.sheet)
    editor.breadboard_file = project.breadboard
    editor.breadboard_baseline = project.breadboard
    editor.breadboard_capture = project.breadboard_capture
    editor.breadboard_origin = project.breadboard.origin if project.breadboard else None
    data = Instruments(InstrumentSettings(active=project.active, presets=project.settings,
                                           thermal=project.thermal), project.results)
    if project.history:
        active = BoardState(options=project.options, route=project.copper)
        editor.session.import_versions(project.history, active, timeline=project.timeline,
                                       instruments=data, bench=editor.bench_state())
    editor.routing_options = project.options
    editor.copper_route = project.copper
    editor.routed_sheet = project.sheet if project.copper else None
    editor.restore_instruments(data)
    if project.timeline is not None:
        editor.timeline.restore(project.timeline.states, project.timeline.cursor)
    editor.refresh()
    if not project.history:
        editor.record("Opened", name[:80])
    editor.notice.set(f"Opened {name}" + _counts(project) + f"   ·   Edit → Saved results ({len(project.results)})")
    if project.breadboard:
        editor.notice.set(f"Opened {name}   ·   Test → 3D breadboard to resume your draft")


def show(editor, app, mode):
    from circuforge.desktop.app import _open_path
    from circuforge.desktop.meter import MeterView
    from circuforge.desktop.schematic_plot import show_measurement
    from circuforge.desktop.scope import show_scope

    item = matching_results(editor).get(mode)
    if item is None:
        editor.notice.set("Drawing changed. Run the measurement again.")
        return
    try:
        root = app.output_root.get().strip()
        if not root:
            raise ValueError("Choose a results directory first")
        Path(root).mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix="saved-" + mode + "-", dir=root))
        item.sheet.save(folder / "schematic.json")
        if mode == "AC":
            r = item.response
            with (folder / "response.csv").open("w", newline="", encoding="utf-8") as stream:
                write_response_csv(stream, zip(r.frequency_hz, r.transfer.real, r.transfer.imag,
                                               r.gain_db, r.phase_deg))
            show_measurement(editor.window, item, folder, _open_path)
        elif mode == "Transient":
            item.save_waveform(folder / "waveform.csv")
            item.spectrum.save(folder / "spectrum.csv")
            show_scope(editor.window, item, folder, _open_path, editor=editor)
        else:
            item.save(folder, "Saved project measurement")
            MeterView(tk.Toplevel(editor.window), item, folder, _open_path,
                      route=editor.copper_route, editor=editor, routing_options=editor.routing_options)
        editor.notice.set(f"Saved {mode} measurement   ·   No new simulation")
    except (OSError, ValueError, tk.TclError) as exc:
        editor.notice.set(str(exc).splitlines()[0][:120])
