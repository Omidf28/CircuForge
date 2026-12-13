"""Exercise the Windows handoff's installed board editor with withdrawn windows."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import messagebox, ttk
from types import SimpleNamespace
from unittest.mock import patch

import circuforge
from circuforge.desktop.app import DesktopApp
from circuforge.desktop.board_editor import BoardEditor, build_editor, filedialog
from circuforge.domain.board_placement import Placement, load_layout, reference_layout, save_layout


MOVED_HEADER = ("J1", 12.25, 11.5, 90)


def move_header(editor):
    editor.x.set("12.25")
    editor.y.set("11.5")
    editor.apply_position()
    editor.rotate()


def check_header(editor):
    part = editor.active_part
    assert (part.ref, part.x_mm, part.y_mm, part.rotation_deg) == MOVED_HEADER


def verify_grid(editor):
    scale, left, top = editor._transform()

    def point(x, y):
        return SimpleNamespace(x=left + x * scale, y=top + y * scale)

    editor.grid_choice.set("0.25")
    assert editor.canvas.find_withtag("placement-grid")
    editor._start_drag(point(12.25, 11.5))
    editor._drag(point(13.12, 11.63))
    editor._end_drag()
    assert (editor.active_part.x_mm, editor.active_part.y_mm) == (13, 11.75)
    editor.undo()
    assert editor._nudge(SimpleNamespace(keysym="Right")) == "break"
    assert editor.active_part.x_mm == 12.5
    editor.undo()
    editor.grid_choice.set("Off")
    assert not editor.canvas.find_withtag("placement-grid")
    assert editor.canvas.bind("<Up>")
    assert editor._nudge(SimpleNamespace(keysym="Up")) == "break"
    assert editor.active_part.y_mm == 11.4
    editor.undo()
    check_header(editor)


def save_upgrade_fixture(root, output):
    editor = build_editor(root)
    move_header(editor)
    check_header(editor)
    with patch.object(filedialog, "asksaveasfilename", return_value=str(output)):
        editor.save_layout()
    assert editor.notice.get() == f"Saved {output.name}"
    assert load_layout(output) == editor.layout
    root.update_idletasks()
    assert root.state() == "withdrawn" and not root.winfo_ismapped()


def export_and_compare(editor, output, reference, *, routed=False):
    export = editor.export_routed_project if routed else editor.export_project
    with patch.object(filedialog, "asksaveasfilename", return_value=str(output)):
        export()
        assert editor.notice.get() == f"Exported {output.name}"
        data = output.read_bytes()
        export()
        assert "output already exists" in editor.notice.get()
        assert output.read_bytes() == data
    assert data == reference.read_bytes(), f"KiCad export differs from {reference.name}"
    return sha256(data).hexdigest()


def verify_direct_import(editor, source, layout, reference, work):
    before = source.read_bytes()
    with (
        patch.object(filedialog, "askopenfilename", return_value=str(source)),
        patch.object(messagebox, "askyesnocancel", return_value=False),
    ):
        editor.import_pcb()
    assert editor.layout == layout and editor.notice.get().startswith(f"Imported {source.name}.")
    assert "Unsaved changes" in editor.winfo_toplevel().title()
    editor.net_selector.current(editor.net_selector["values"].index("VOUT"))
    assert editor.net_notice.get() == "J1.2, R1.2, C1.1"
    assert len(editor.canvas.find_withtag("highlighted-pad")) == 3
    assert editor.canvas.find_withtag("net-guide") == editor.canvas.find_withtag("net-guide:VOUT")
    reexport = work / f"imported {source.stem}.kicad_pcb"
    with patch.object(filedialog, "asksaveasfilename", return_value=str(reexport)):
        editor.export_pcb()
    data = reexport.read_bytes()
    assert data == reference.read_bytes()
    assert source.read_bytes() == before
    return sha256(data).hexdigest()


def verify_placement_report(editor, reference, work):
    report_path = work / "placement report.json"
    with patch.object(filedialog, "asksaveasfilename", return_value=str(report_path)):
        editor.export_report()
    report_data = report_path.read_bytes()
    assert report_data == reference.read_bytes()
    expected = editor.layout
    editor.rotate()
    assert editor.layout != expected
    with (
        patch.object(filedialog, "askopenfilename", return_value=str(reference)),
        patch.object(messagebox, "askyesnocancel", return_value=False),
    ):
        editor.open_report()
    assert editor.layout == expected and editor.notice.get().startswith(f"Imported {reference.name}.")
    assert "Unsaved changes" in editor.winfo_toplevel().title()
    assert reference.read_bytes() == report_data
    return sha256(report_data).hexdigest()


def verify_placement_comparison(editor, report_path, evidence, work):
    baseline = work / "reference layout.json"
    save_layout(reference_layout(), baseline)
    warning_layout = work / "outside layout.json"
    save_layout(reference_layout().place(Placement(ref="R1", x_mm=19, y_mm=0)), warning_layout)
    current = editor.layout
    reference_csv = (evidence / "desktop-placement-comparison.csv").read_bytes()
    kicad_csv = (evidence / "desktop-kicad-placement-comparison.csv").read_bytes()
    kicad_menu = editor.comparison_menu.index("With KiCad file…")
    for index, source, delta, expected, expected_bytes in (
        (0, baseline, "+5.25, +2.5, +90°", ("5.25", "2.5", "90"), reference_csv),
        (0, warning_layout, "+5.25, +2.5, +90°", ("5.25", "2.5", "90"), None),
        (1, report_path, "0, 0, 0°", ("0", "0", "0"), None),
        (kicad_menu, evidence / "placement-return-native.kicad_pcb", "+3.125, +2.75, 0°", ("3.125", "2.75", "0"), kicad_csv),
        (kicad_menu, evidence / "placement-return-project.zip", "+3.125, +2.75, 0°", ("3.125", "2.75", "0"), kicad_csv),
    ):
        original = source.read_bytes()
        existing = set(editor.winfo_children())
        with (
            patch.object(filedialog, "askopenfilename", return_value=str(source)),
            patch.object(messagebox, "askyesnocancel", side_effect=AssertionError("Comparing requested to alter the draft")),
        ):
            editor.comparison_menu.invoke(index)
        comparison, = set(editor.winfo_children()) - existing
        frame, = comparison.winfo_children()
        table, = (widget for widget in frame.winfo_children() if isinstance(widget, ttk.Treeview))
        assert table.item("J1", "values")[-1] == delta
        geometry, = frame.nametowidget("geometry").winfo_children()
        expected_geometry = ("Resolved — R1 extends outside the board" if source == warning_layout
                             else "Both placements fit without courtyard overlaps.")
        assert geometry.cget("text") == expected_geometry
        overlay, = (widget for widget in frame.winfo_children() if isinstance(widget, tk.Canvas))
        left, top, right, bottom = overlay.coords("board")
        scale = (right - left) / 40
        assert abs(bottom - top - 25 * scale) < 1e-6
        assert overlay.find_withtag("current:C1") and overlay.find_withtag("current-pin1:R1")
        moved = delta != "0, 0, 0°"
        assert bool(overlay.find_withtag("baseline:J1")) == moved
        assert bool(overlay.find_withtag("movement:J1")) == moved
        save, = (widget for widget in frame.winfo_children() if isinstance(widget, ttk.Button))
        destination = work / f"Comparison with {source.name}.csv"
        with patch.object(filedialog, "asksaveasfilename", return_value=str(destination)):
            save.invoke()
        with destination.open(encoding="utf-8", newline="") as stream:
            rows = {row["ref"]: row for row in csv.DictReader(stream)}
        assert rows.keys() == {"J1", "R1", "C1"}
        header = rows["J1"]
        assert (header["dx_mm"], header["dy_mm"], header["delta_rotation_deg"]) == expected
        if expected_bytes is not None:
            x1, y1, x2, y2 = overlay.coords("movement:J1")
            assert abs(x2 - x1 - float(header["dx_mm"]) * scale) < 1e-6
            assert abs(y2 - y1 - float(header["dy_mm"]) * scale) < 1e-6
            assert destination.read_bytes() == expected_bytes
        assert source.read_bytes() == original
        assert editor.layout == current and "Unsaved changes" in editor.winfo_toplevel().title()
    return sha256(reference_csv).hexdigest(), sha256(kicad_csv).hexdigest()


def verify_project(root, args, work):
    # The pre-upgrade save-layout command also runs this script under 0.4.51.
    from circuforge.domain.board_routing import DEFAULT_RULES, RoutingRules

    real_toplevel = tk.Toplevel
    windows = []

    def withdrawn_toplevel(parent):
        window = real_toplevel(parent)
        window.withdraw()
        windows.append(window)
        return window

    def pending():
        return set(root.tk.splitlist(root.tk.call("after", "info")))

    with patch.object(tk, "Toplevel", side_effect=withdrawn_toplevel):
        app = DesktopApp(root, output_root=work / "unused")
        app.open_reference_board()
        window, = windows
        editor, = (child for child in window.winfo_children() if isinstance(child, BoardEditor))
        sample_hash = export_and_compare(editor, work / "default project.zip", args.sample)
        editor.copper_toggle.invoke()
        assert len(editor.canvas.find_withtag("trace")) == 7
        assert not editor.canvas.find_withtag("net-guide")
        routed_hash = None
        if args.kicad_evidence:
            routed_hash = export_and_compare(
                editor, work / "routed project.zip", args.kicad_evidence / "rc-lowpass-routed-project.zip",
                routed=True,
            )
        prior_hash = None
        if args.layout is None:
            move_header(editor)
        else:
            prior_hash = sha256(args.layout.read_bytes()).hexdigest()
            with patch.object(filedialog, "askopenfilename", return_value=str(args.layout)):
                editor.open_layout()
            assert editor.notice.get() == f"Opened {args.layout.name}"
            assert editor.layout == load_layout(args.layout)
        check_header(editor)
        assert editor.canvas.find_withtag("trace")
        assert not editor.canvas.find_withtag("net-guide")
        rerouted_hash = None
        via_hash = None
        settings_hash = None
        saved_rules_hash = None
        if args.kicad_evidence:
            rerouted_hash = export_and_compare(
                editor, work / "rerouted project.zip", args.kicad_evidence / "rerouted-J1-12.25.zip",
                routed=True,
            )
            assert rerouted_hash != routed_hash
            edited_layout = editor.layout
            editor._set_layout(load_layout(args.kicad_evidence / "rerouted-via-4.json"))
            assert editor.canvas.find_withtag("B.Cu") and editor.canvas.find_withtag("via:GND")
            via_hash = export_and_compare(
                editor, work / "two-layer project.zip", args.kicad_evidence / "rerouted-via-4.zip",
                routed=True,
            )
            editor.apply_routing_settings(RoutingRules(.2, .25, 1.2))
            saved_rules = work / "saved routing.json"
            with patch.object(filedialog, "asksaveasfilename", return_value=str(saved_rules)):
                assert editor.save_layout()
            assert saved_rules.read_bytes() == (args.kicad_evidence / "rerouted-settings-via-layout.json").read_bytes()
            saved_rules_hash = sha256(saved_rules.read_bytes()).hexdigest()
            editor.apply_routing_settings(DEFAULT_RULES)
            assert editor.has_changes
            with (
                patch.object(filedialog, "askopenfilename", return_value=str(saved_rules)),
                patch.object(messagebox, "askyesnocancel", return_value=False),
            ):
                editor.open_layout()
            assert editor.rules == RoutingRules(.2, .25, 1.2) and not editor.has_changes
            settings_hash = export_and_compare(
                editor, work / "custom settings.zip", args.kicad_evidence / "rerouted-settings-via.zip",
                routed=True,
            )
            editor.apply_routing_settings(DEFAULT_RULES)
            editor._set_layout(edited_layout)
            assert not editor.canvas.find_withtag("via")
        editor.copper_toggle.invoke()
        assert not editor.show_copper.get()
        verify_grid(editor)
        edited_hash = export_and_compare(editor, work / "edited project.zip", args.edited_sample)
        report_hash = comparison_hash = kicad_comparison_hash = None
        import_hash = zip_import_hash = None
        if evidence := args.kicad_evidence:
            placement_report = evidence / "desktop-placement-report.json"
            report_hash = verify_placement_report(editor, placement_report, work)
            comparison_hash, kicad_comparison_hash = verify_placement_comparison(editor, placement_report, evidence, work)
            layout = load_layout(evidence / "placement-return.json")
            reference = evidence / "placement-return-reexport.kicad_pcb"
            import_hash = verify_direct_import(editor, evidence / "placement-return-native.kicad_pcb",
                                               layout, reference, work)
            zip_import_hash = verify_direct_import(editor, evidence / "placement-return-project.zip",
                                                   layout, reference, work)

        root.update_idletasks()
        editor.open_preview()
        root.update_idletasks()
        if args.kicad_evidence:
            assert editor.preview.net_notice.get() == "VOUT · J1.2, R1.2, C1.1"
            marker, = (artist for artist in editor.preview.axes.collections
                       if artist.get_label() == "Highlighted net pads")
            x, y, _ = marker._offsets3d
            pins = tuple((round(a, 6), round(b, 6)) for a, b in zip(x, y, strict=True))
            assert pins == ((6.585, 8.75), (13.5875, 7.25), (25.125, 19.325))
        editor.x.set("0")
        editor.apply_position()
        root.update_idletasks()
        assert editor.geometry_notice.get() == "J1 extends outside the board"
        assert editor.preview.geometry_notice.get() == editor.geometry_notice.get()
        assert editor.canvas.find_withtag("geometry-warning") == editor.canvas.find_withtag("courtyard:J1")
        assert "J1 !" in {label.get_text() for label in editor.preview.axes.texts}
        editor.undo()
        root.update_idletasks()
        assert not editor.canvas.find_withtag("geometry-warning") and not editor.preview.geometry_notice.get()
        app.canvas.draw_idle()
        without_preview = pending()
        editor.rotate()
        assert pending() > without_preview
        assert all(item.state() == "withdrawn" and not item.winfo_ismapped() for item in [root, *windows])
        editor.preview.winfo_toplevel().destroy()
        assert pending() == without_preview

    if args.layout is not None:
        assert sha256(args.layout.read_bytes()).hexdigest() == prior_hash
    return {
        "status": "passed",
        "mode": "fresh" if args.layout is None else "upgrade",
        "version": args.version,
        "prior_layout_sha256": prior_hash,
        "default_project_sha256": sample_hash,
        "routed_project_sha256": routed_hash,
        "rerouted_project_sha256": rerouted_hash,
        "via_project_sha256": via_hash,
        "settings_project_sha256": settings_hash,
        "saved_routing_sha256": saved_rules_hash,
        "copper_overlay_checked": True,
        "edited_project_sha256": edited_hash,
        "placement_report_sha256": report_hash,
        "placement_report_reopened": report_hash is not None,
        "placement_comparison_checked": args.kicad_evidence is not None,
        "placement_comparison_overlay_checked": args.kicad_evidence is not None,
        "placement_comparison_geometry_checked": args.kicad_evidence is not None,
        "placement_comparison_csv_sha256": comparison_hash,
        "kicad_placement_comparison_csv_sha256": kicad_comparison_hash,
        "direct_import_pcb_sha256": import_hash,
        "zip_import_pcb_sha256": zip_import_hash,
        "net_inspection_checked": args.kicad_evidence is not None,
        "preview_net_inspection_checked": args.kicad_evidence is not None,
        "placement_grid_checked": True,
        "placement_keyboard_checked": True,
        "geometry_warnings_checked": True,
        "existing_exports_preserved": True,
        "window_mapped": False,
        "callbacks_after_close": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("save-layout")
    verify = commands.add_parser("verify")
    verify.add_argument("--sample", type=Path, required=True)
    verify.add_argument("--edited-sample", type=Path, required=True)
    verify.add_argument("--layout", type=Path)
    verify.add_argument("--kicad-evidence", type=Path)
    args = parser.parse_args()

    if sys.flags.optimize:
        parser.error("Run this check with assertions enabled")
    assert sys.prefix != sys.base_prefix, "Run this check in an isolated wheel environment"
    assert Path(circuforge.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    assert version("circuforge") == circuforge.__version__ == args.version
    root = tk.Tk()
    root.withdraw()
    try:
        if args.command == "save-layout":
            save_upgrade_fixture(root, args.output)
            return
        with TemporaryDirectory(prefix="circuforge-board-") as work:
            report = verify_project(root, args, Path(work))
    finally:
        root.destroy()

    assert not root.tk.call("after", "info"), "Tk callbacks remained after closing the desktop"
    with args.output.open("x", encoding="utf-8") as receipt:
        json.dump(report, receipt, indent=2)
        receipt.write("\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
