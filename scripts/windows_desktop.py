"""Windowed entry point for the standalone Windows distribution."""
import json
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import traceback


def transfer_test(source: Path, destination: Path) -> dict:
    """Exercise the frozen reader, SQLite history and writer in a clean profile."""
    from circuforge.desktop.edit_history import EditHistory
    from circuforge.desktop.measurement_store import Instruments, InstrumentSettings
    from circuforge.desktop.project_store import ProjectSession, ProjectStore
    from circuforge.domain.revisions import compare, restore
    from circuforge.domain.pcb_completion import completion_trials
    from circuforge.domain.pcb_revisions import BoardState, BoardVersion, compare_boards, restore_board
    from circuforge.domain.schematic_router import RoutingOptions, route_schematic
    from circuforge.portable import EDIT_LIMIT, EditTimeline, encode_samples, load_project, save_project
    from circuforge.simulation.thermal import thermal_report

    project = load_project(source)
    with tempfile.TemporaryDirectory() as directory:
        session = ProjectSession(ProjectStore(Path(directory)), project.sheet)
        session.import_versions(project.history)
        project.history = session.versions()
        # Recover the missing connection and retain a later, unrelated edit.
        source = project.history[0].drawing
        base = project.sheet.remove(project.sheet.wires[-1])
        changes = compare(base, source)
        partial = restore(base, source, [c for c in changes if c.field == "Wire"])
        if partial != project.sheet or not any(c.field == "Value" for c in changes):
            raise RuntimeError("Selective restore changed an unrelated field")
        save_project(project, destination)
        board = BoardVersion(project.sheet, BoardState(options=project.options, route=project.copper))
        options = RoutingOptions(True, False, 500)
        other = BoardVersion(project.sheet, BoardState(options=options, route=route_schematic(project.sheet, options)))
        via = next(c for c in compare_boards(board, other) if c.field == "Via")
        edited = restore_board(board, other, [via])
        copy = ProjectSession(session.store, board.sheet, board=board.board)
        copy.record(edited.sheet, "Checkpoint", board=edited.board)
        if session.store.load_board(copy.last) != edited or compare_boards(board, edited) != (via,):
            raise RuntimeError("Incomplete PCB restore")
        stitch = next(c for c in compare_boards(other, board) if c.field == "Via")
        extra = next((a for a in completion_trials(other, board, [stitch]) if a), ())
        if len(extra) != 4 or restore_board(other, board, [stitch, *extra]).board.route.stitches != 1:
            raise RuntimeError("Could not restore a single ground stitch with its supporting tracks")
        # Preserve the legacy round trip above. Test the extended file separately
        # with a hybrid via layout that cannot be rebuilt by the autorouter.
        states = (BoardVersion(base, BoardState()), other, board, edited)
        project.timeline = EditTimeline(cursor=2, states=states)
        file = Path(directory) / "edits.cforge"
        save_project(project, file)
        loaded = load_project(file)
        if loaded.timeline != project.timeline or loaded.history != project.history:
            raise RuntimeError("Portable edit history changed")
        settings = InstrumentSettings(active=loaded.active, presets=loaded.settings, thermal=loaded.thermal)
        saved = session.record(board.sheet, board=board.board, timeline=loaded.timeline,
                               instruments=Instruments(settings, loaded.results))
        reopened = ProjectStore(Path(directory))
        current = reopened.load_board(saved.number)
        recovered = reopened.load_timeline(saved.number, current)
        if current != board or recovered != loaded.timeline:
            raise RuntimeError("Autosave lost the active board or edit history")
        restored, damaged = reopened.load_instruments(saved.number, current.sheet)
        if damaged or restored is None or restored.settings != settings or restored.results.keys() != loaded.results.keys():
            raise RuntimeError("Autosave lost instrument settings or results")
        for mode, item in restored.results.items():
            if encode_samples(mode, item) != encode_samples(mode, loaded.results[mode]):
                raise RuntimeError("Recovered instrument samples changed")
        edits = EditHistory(EDIT_LIMIT)
        edits.restore(recovered.states, recovered.cursor)
        undo, redo = len(edits.past), len(edits.future)
        for index in (3, 2, 1, 0, 2):
            current = edits.jump(current, index)
            if current != states[index] or edits.states(current) != states:
                raise RuntimeError("Undo or redo restored the wrong board")
    heat = thermal_report(project.results["Meter"], ambient_c=project.thermal.ambient_c,
                          overrides=project.thermal.overrides)
    return {"versions": len(project.history), "results": sorted(project.results),
            "undo": undo, "redo": redo, "autosave_states": len(recovered.states),
            "autosave_results": sorted(restored.results),
            "ambient_c": heat.ambient_c, "r2_rating_w": heat.parts["R2"].limits.rated_w,
            "stack": project.thermal.stack, "segments": len(project.copper.traces),
            "restored_wires": len(partial.wires), "remaining_vias": len(edited.board.route.vias)}


def smoke_test(archive: Path) -> dict:
    import tkinter as tk
    from circuforge import __version__
    from circuforge.desktop.app import DesktopApp
    from circuforge.desktop.board_editor import build_editor
    from circuforge.domain.board_placement import reference_layout
    from circuforge.domain.specs import CircuitCandidate, DesignSpec
    from circuforge.optimization.baselines import run_baseline
    from circuforge.synthesis.fabrication import export_fabrication, export_schematic_fabrication
    from circuforge.domain.gerber import open_artwork
    from circuforge.simulation.metrics import cutoff_hz
    from circuforge.simulation.ngspice import Ngspice
    from circuforge.domain.schematic import Pose, two_stage
    from circuforge.domain.schematic_examples import diode_clamp, emitter_follower, noninverting_amp, rl_lowpass
    from circuforge.domain.schematic_router import RoutingOptions, length_mm, route_schematic
    from circuforge.desktop.schematic_board import draw_assembly
    from circuforge.synthesis.kicad_board import export_schematic_board
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from circuforge.simulation.schematic import measure_sheet
    from circuforge.domain.schematic_examples import half_wave, npn_switch
    from circuforge.simulation.transient import measure_transient
    from circuforge.simulation.meter import measure_meter
    from circuforge.simulation.thermal import thermal_report
    from circuforge.domain.generator import Generator
    from circuforge.desktop.scope import scope_figure
    from circuforge.desktop.spectrum import spectrum_figure
    from circuforge.desktop.scope_controls import trigger_time
    import numpy as np

    with tempfile.TemporaryDirectory() as directory:
        sheet = two_stage().place("R2", Pose(x_mm=42.125, y_mm=21.25, rotation_deg=90))
        ladder = measure_sheet(sheet, Path(directory) / "ladder")
        ladder_hz, = ladder.crossings
        traces = {}
        for factory, drive in ((half_wave, "Sine"), (npn_switch, "Pulse")):
            capture = measure_transient(factory(), Path(directory) / drive, drive=drive)
            fig, _ = scope_figure(capture)
            FigureCanvasAgg(fig).draw()
            traces[drive] = np.interp([.00025, .00075], capture.time_s, capture.vout).tolist()
        divider = two_stage().remove("C1").remove("C2").remove(("J1.2", "R2.2"))
        divider = divider.connect("J1.2", "R2.1").connect("J1.3", "R2.2")
        meter = measure_meter(divider, Path(directory) / "meter",
                              drive=Generator(frequency_hz=2500, amplitude_v=2, offset_v=1))
        meter_check = {"drop_rms_v": meter.readings(meter.voltage("R1.1", "R1.2"))["rms"],
                       "current_dc_a": meter.readings(meter.current(("J1.1", "R1.1")))["dc"],
                       "power_w": meter.power}
        hot = divider.edit("R1", value="10").edit("R2", value="10")
        loaded = measure_meter(hot, Path(directory) / "hot", drive="Sine")
        thermal = thermal_report(loaded, ambient_c=50.)
        from circuforge.simulation.heat_cycle import HeatCycle, Timing
        from circuforge.desktop.heat_cycle import HeatPlot
        cycle = HeatCycle(thermal, Timing())
        plot = HeatPlot(hot, cycle)
        peak = plot.seek(60.)
        FigureCanvasAgg(plot.figure).draw()
        meter_check["cycle"] = {"peak": peak, "end": cycle.temperatures(120.),
                                "crossings": cycle.crossings(), "packages": sorted(plot.packages)}
        from circuforge.simulation.board_heat import BoardCycle, BoardMaterial
        spread = BoardCycle(thermal, Timing(), hot, BoardMaterial())
        board_plot = HeatPlot(hot, spread)
        board_plot.seek(60.)
        FigureCanvasAgg(board_plot.figure).draw()
        meter_check["board_heat"] = {
            "parts": spread.temperatures(60.), "crossings": spread.crossings(),
            "cells": len(board_plot.tiles.get_facecolor()), "max_c": board_plot.hotspot[0],
            "cooled_c": float(spread.field(120.).max())}
        meter_check["stress"] = {
            "ohms": loaded.resistance("J1.1", "J1.3").ohms,
            "loss_w": thermal.parts["R1"].loss_w, "temp_c": thermal.parts["R1"].temperature_c,
            "alerts": {ref: row.warnings for ref, row in thermal.parts.items() if row.warnings}}
        from circuforge.simulation.copper_heat import CopperCycle
        from circuforge.simulation.thermal_placement import optimize
        thermal_options = RoutingOptions(ground_plane=True, stitch=True, current_ma=500)
        layout = route_schematic(hot, thermal_options)
        metal = CopperCycle(thermal, Timing(), hot, BoardMaterial(), layout)
        metal_plot = HeatPlot(hot, metal)
        metal_plot.layer = 1
        metal_plot.seek(60.)
        FigureCanvasAgg(metal_plot.figure).draw()
        meter_check["copper_heat"] = {
            "front": float(metal.field(60.).max()), "back": metal_plot.hotspot[0],
            "parts": metal.temperatures(60.), "stitches": layout.stitches}
        placement = optimize(metal, thermal_options)
        meter_check["placement"] = {
            "tested": placement.evaluated, "length_mm": placement.after.length_mm,
            "vias": placement.after.vias, "stitches": placement.cycle.route.stitches,
            "part_c": placement.after.part_c, "board_c": placement.after.board_c,
            "hot": sorted(placement.cycle.crossings())}
        readings = {}
        for drive in (Generator(frequency_hz=2500, amplitude_v=2, offset_v=1),
                      Generator(waveform="Pulse", frequency_hz=400, amplitude_v=2.5,
                                offset_v=2.5, duty_percent=25)):
            capture = measure_transient(divider, Path(directory) / ("custom-" + drive.waveform), drive=drive)
            readings[drive.waveform] = capture.measurements
        spectra = {}
        settled = measure_transient(two_stage(), Path(directory) / "settled",
                                    drive=Generator(waveform="Triangle", cycles=8, amplitude_v=2, offset_v=1))
        scope_check = {"phase_deg": settled.spectrum.phase_difference_deg,
                       "stable_cycle": settled.spectrum.vout.stable_from_cycle,
                       "trigger_s": trigger_time(settled.time_s, settled.vin, 1., "Rising", .001)}
        for kind in ("Triangle", "Sawtooth"):
            drive = Generator(waveform=kind, frequency_hz=2500, amplitude_v=2, offset_v=1)
            capture = measure_transient(divider, Path(directory) / kind, drive=drive)
            spectra[kind] = capture.spectrum.summary()
            fig, _ = spectrum_figure(capture.spectrum)
            FigureCanvasAgg(fig).draw()
        models = {}
        for kind, factory in (("D", diode_clamp), ("Q", emitter_follower),
                              ("L", rl_lowpass), ("U", noninverting_amp)):
            response = measure_sheet(factory(), Path(directory) / ("model-" + kind)).response
            models[kind] = {"points": len(response.frequency_hz),
                            "gain_1khz": float(abs(response.transfer[600]))}
        pcb = Path(directory) / "edited.kicad_pcb"
        route = route_schematic(sheet)
        export_schematic_board(sheet, pcb, routed=True)
        data = pcb.read_text("utf-8")
        if data.count("(segment ") != len(route.traces) or data.count("(via ") != len(route.vias):
            raise RuntimeError("Routed PCB lost copper")
        if "(at 42.125 21.25 -90)" not in pcb.read_text("utf-8"):
            raise RuntimeError("Edited R2 placement lost")
        figure = Figure(figsize=(5, 4))
        axes = figure.add_subplot(projection="3d")
        draw_assembly(axes, sheet, "R2", route)
        FigureCanvasAgg(figure).draw()
        labels = [c.get_label() for c in axes.collections]
        for face in ("F.Cu", "B.Cu"):
            if not any(label.startswith(face+" ") for label in labels) or not any(
                    label.startswith("Via "+face+" ") for label in labels):
                raise RuntimeError("Missing 3D copper on "+face)
        packages = sorted(c.get_label() for c in axes.collections if c.get_label().endswith(" package"))
        options = RoutingOptions(ground_plane=True, stitch=True, current_ma=500)
        stitched = route_schematic(sheet, options)
        plane_path = Path(directory) / "stitched.kicad_pcb"
        export_schematic_board(sheet, plane_path, routed=True, options=options)
        copper = plane_path.read_text("utf-8")
        if ('(zone (net 1) (net_name "GND") (layer "B.Cu")' not in copper
                or '(filled_polygon (layer "B.Cu")' not in copper
                or copper.count("(via ") != len(stitched.vias)
                or copper.count("(segment ") != len(stitched.traces)):
            raise RuntimeError("Stitched ground export lost copper")
        draw_assembly(axes, sheet, "R2", stitched)
        axes.view_init(-90, 90)
        FigureCanvasAgg(figure).draw()
        labels = [c.get_label() for c in axes.collections]
        if "B.Cu GND plane" not in labels or labels.count("Via B.Cu GND") != stitched.stitches:
            raise RuntimeError("Missing ground plane or stitching vias in 3D")
        root = tk.Tk()
        root.withdraw()
        try:
            DesktopApp(root, output_root=Path(directory))
            board = tk.Toplevel(root)
            board.withdraw()
            build_editor(board)
            root.update_idletasks()
            if root.winfo_ismapped() or board.winfo_ismapped():
                raise RuntimeError("Test window must remain withdrawn")
        finally:
            root.destroy()
    simulator = Ngspice()
    result = simulator.simulate(DesignSpec(), CircuitCandidate())
    measured = cutoff_hz(result.response)
    if not 1590 < measured < 1593:
        raise RuntimeError(f"Unexpected RC cutoff {measured}")
    spec = DesignSpec(max_evaluations=4,
                      resistance_ohm={"minimum": 500., "maximum": 2000.},
                      capacitance_f={"minimum": 5e-8, "maximum": 2e-7})
    methods = {}
    for method in ("random", "grid", "scipy", "analytic_rc"):
        run = run_baseline(spec, simulator, method, seed=42)
        if run.failures or not run.best or not all(e.verified for e in run.history):
            raise RuntimeError(f"Unverified optimizer result: {method}")
        methods[method] = {"calls": run.simulator_calls, "passed": run.converged,
                           "hz": run.best.measured_cutoff_hz,
                           "r": run.best.candidate.resistance_ohm,
                           "c": run.best.candidate.capacitance_f,
                           "source": run.environment["source_sha256"]}
    export_fabrication(reference_layout(), archive)
    custom_zip = archive.with_suffix(".ladder.zip")
    export_schematic_fabrication(sheet, custom_zip, options=options)
    if len(open_artwork(custom_zip)) != 7:
        raise RuntimeError("Incomplete two-stage Gerber artwork")
    return {"version": __version__, "cutoff_hz": measured, "simulator": result.executable,
            "models": models,
            "transient": traces,
            "readings": readings,
            "spectra": spectra,
            "scope_check": scope_check,
            "meter": meter_check,
            "ladder_hz": ladder_hz, "ladder_points": len(ladder.response.frequency_hz),
            "assembly": packages, "ladder_zip": hashlib.sha256(custom_zip.read_bytes()).hexdigest(),
            "plane": {"area_mm2": sum((u-x)*(v-y) for x, y, u, v in stitched.plane),
                      "stitches": stitched.stitches, "vias": len(stitched.vias),
                      "widths_mm": {t.net: t.width_mm for t in stitched.traces}},
            "copper": {"segments": len(route.traces), "vias": len(route.vias),
                       "length_mm": round(length_mm(route), 6), "diagonals": route.diagonals,
                       "orthogonal_mm": route.original_mm, "orthogonal_vias": route.original_vias},
            "methods": methods, "fabrication": hashlib.sha256(archive.read_bytes()).hexdigest()}


def main():
    # Set before importing application modules. An explicit desktop selection
    # continues to take precedence over the environment and the bundled copy.
    simulator = Path(__file__).parent / "Spice64" / "bin" / "ngspice_con.exe"
    os.environ.setdefault("CIRCUFORGE_NGSPICE", str(simulator))
    if len(sys.argv) in (3, 4) and sys.argv[1] == "--self-test":
        path = Path(sys.argv[2])
        with path.open("x", encoding="utf-8") as report:
            try:
                result = smoke_test(path.with_suffix(".zip"))
                if len(sys.argv) == 4:
                    result["portable"] = transfer_test(Path(sys.argv[3]), path.with_suffix(".cforge"))
                json.dump(result, report)
            except Exception:
                json.dump({"error": traceback.format_exc()}, report)
                return 1
        return 0
    from circuforge.desktop.app import main as desktop
    return desktop()


if __name__ == "__main__":
    raise SystemExit(main())
