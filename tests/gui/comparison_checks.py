"""Exercise comparison export with the app's own withdrawn Tk widgets."""
from contextlib import contextmanager
import json
from pathlib import Path
from shutil import copytree
from threading import Event
import time
import tkinter as tk
from zipfile import ZipFile

from circuforge import artifacts
from circuforge.cli import main
from circuforge.desktop import app as desktop, model
from circuforge.desktop.app import DesktopApp, filedialog
from circuforge.desktop.model import FormValues, build_request, execute_run
from circuforge.domain.specs import DesignSpec
from circuforge.evaluation import comparison_report, response_bundle, response_comparison
from circuforge.optimization.baselines import compare
from circuforge.simulation.ngspice import Ngspice


def wait_until_idle(root, app):
    deadline = time.monotonic() + 20
    while app.controller.busy and time.monotonic() < deadline:
        root.update()
        assert root.state() == "withdrawn" and not root.winfo_ismapped()
        time.sleep(.01)
    assert not app.controller.busy


def test_compare_response_menu_keeps_displayed_design_and_last_good_export(tmp_path, monkeypatch):
    source_a = tmp_path / "design A"
    source_b = tmp_path / "design B"
    saved = execute_run(build_request(FormValues()), source_a, None)
    other = execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), source_b, None)
    assert saved.status == "passed" and other.status == "target_missed"
    expected = tmp_path / "CLI reference.png"
    archive_a = source_a / "bundle.zip"
    archive_b = source_b / "bundle.zip"
    assert main(["--ngspice", str(tmp_path / "missing simulator"), "response-compare",
                 "--design-a", str(archive_a), "--design-b", str(source_b), "--output", str(expected)]) == 0
    expected_csv = tmp_path / "CLI reference.csv"
    assert main(["--ngspice", str(tmp_path / "missing simulator"), "response-compare",
                 "--design-a", str(archive_a), "--design-b", str(archive_b), "--format", "csv",
                 "--output", str(expected_csv)]) == 0
    expected_plot = tmp_path / "CLI differences.png"
    assert main(["--ngspice", str(tmp_path / "missing simulator"), "response-compare",
                 "--design-a", str(archive_a), "--design-b", str(archive_b), "--format", "difference-png",
                 "--output", str(expected_plot)]) == 0

    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        assert app.response_compare_button.instate(["!disabled"])
        assert app.response_compare_menu.entrycget("Verify comparison bundle…", "state") == "normal"
        assert app.response_compare_menu.entrycget(0, "state") == "disabled"
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(archive_a))
        app.saved_zip_button.invoke()
        wait_until_idle(root, app)
        assert app.result == saved and app.response_compare_button.instate(["!disabled"])
        assert app.response_compare_menu.entrycget("end", "state") == "disabled"
        app.axes[0].set_xlim(55, 7500)
        axes = [axis.lines[0] for axis in app.axes]
        displayed_result = app.result
        design_state = (app.result, app.output, app.status.get(), app.saved.get())

        def forbidden_simulator(*args):
            raise AssertionError("Offline desktop comparison attempted to start ngspice")

        monkeypatch.setattr(model, "Ngspice", forbidden_simulator)
        archive_a.rename(source_a / "moved after loading.zip")
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(source_b))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: "")
        menu = app.response_compare_menu
        menu.invoke(0)
        assert not app.controller.busy and app.response_comparison_output is None

        output = tmp_path / "desktop comparison.png"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(output))
        entered, release = Event(), Event()
        actual_writer = response_comparison.write_response_comparison

        def hold_export(displayed, comparison, destination, *, output_format, **limits):
            entered.set()
            assert release.wait(8)
            assert displayed is displayed_result
            assert output_format == "png"
            assert all(value is None for value in limits.values())
            return actual_writer(displayed, comparison, destination, output_format=output_format, **limits)

        with monkeypatch.context() as fixture:
            fixture.setattr(response_comparison, "write_response_comparison", hold_export)
            try:
                menu.invoke(0)
                assert entered.wait(5) and app.controller.busy
                assert app.response_compare_button.instate(["disabled"]) and app.run_button.instate(["disabled"])
                assert all(menu.entrycget(index, "state") == "disabled" for index in (*range(9), "end"))
                assert all(entry.instate(["disabled"]) for entry in app.difference_limit_entries)
                assert all(entry.instate(["disabled"]) for entry in app.frequency_band_entries)
            finally:
                release.set()
            wait_until_idle(root, app)
        assert app.response_comparison_output == output
        assert app.response_save_label.cget("text") == f"Saved comparison to {output.name}"
        assert output.read_bytes() == expected.read_bytes()

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(archive_b))
        menu.invoke(1)
        wait_until_idle(root, app)
        assert "already exists" in app.response_save_label.cget("text")
        assert app.response_comparison_output == output and output.read_bytes() == expected.read_bytes()

        damaged = tmp_path / "damaged.zip"
        damaged.write_bytes(b"invalid archive")
        candidate = tmp_path / "second comparison.png"
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(damaged))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(candidate))
        menu.invoke(1)
        wait_until_idle(root, app)
        assert not candidate.exists() and "Design B:" in app.response_save_label.cget("text")
        assert app.response_comparison_output == output

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(archive_b))
        menu.invoke(1)
        wait_until_idle(root, app)
        assert app.response_comparison_output == candidate and candidate.read_bytes() == expected.read_bytes()
        opened = []
        monkeypatch.setattr(desktop, "_open_path", opened.append)
        menu.invoke("end")
        assert opened == [candidate]

        difference = tmp_path / "desktop comparison.CSV"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(difference))
        menu.invoke(1)
        wait_until_idle(root, app)
        assert app.response_comparison_output == difference and difference.read_bytes() == expected_csv.read_bytes()
        menu.invoke("end")
        assert opened == [candidate, difference]
        menu.invoke(1)
        wait_until_idle(root, app)
        assert "already exists" in app.response_save_label.cget("text")
        assert app.response_comparison_output == difference and difference.read_bytes() == expected_csv.read_bytes()
        unsupported = tmp_path / "bad format.txt"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(unsupported))
        menu.invoke(1)
        assert not app.controller.busy and not unsupported.exists()
        assert "Use a .png, .csv or .json filename" in app.response_save_label.cget("text")
        assert app.response_comparison_output == difference

        difference_chart = tmp_path / "desktop differences.PNG"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(difference_chart))
        menu.invoke(2)
        wait_until_idle(root, app)
        assert app.response_comparison_output == difference_chart
        assert difference_chart.read_bytes() == expected_plot.read_bytes()
        menu.invoke("end")
        assert opened == [candidate, difference, difference_chart]

        rejected = tmp_path / "not a chart.csv"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(rejected))
        menu.invoke(3)
        assert not app.controller.busy and not rejected.exists()
        assert "Use a .png filename for the difference chart" in app.response_save_label.cget("text")
        assert app.response_comparison_output == difference_chart

        archive_plot = tmp_path / "ZIP differences.png"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(archive_plot))
        menu.invoke(3)
        wait_until_idle(root, app)
        assert app.response_comparison_output == archive_plot and archive_plot.read_bytes() == expected_plot.read_bytes()
        archive_plot.rename(tmp_path / "moved differences.png")
        menu.invoke("end")
        assert app.response_comparison_output is None and menu.entrycget("end", "state") == "disabled"
        assert "no longer available" in app.response_save_label.cget("text")
        assert (app.result, app.output, app.status.get(), app.saved.get()) == design_state
        assert [axis.lines[0] for axis in app.axes] == axes and app.axes[0].get_xlim() == (55, 7500)
        assert not (tmp_path / "unused").exists() and not list(tmp_path.glob(".circuforge-response-compare-*.tmp"))
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_difference_limits_match_cli_and_preserve_the_display(tmp_path, monkeypatch, capsys):
    a, b, far = (tmp_path / name for name in ("Design A", "Design B", "Far band"))
    saved = execute_run(build_request(FormValues()), a, None)
    execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    far_request = build_request(FormValues(mode="Simulate R/C", target_hz="1e9",
                                           resistance_ohm="100", capacitance_nf="0.0015915494309"))
    assert execute_run(far_request, far, None).status == "passed"

    def forbidden_simulator(*args, **kwargs):
        raise AssertionError("Offline comparison tried to start ngspice")

    monkeypatch.setattr(model, "Ngspice", forbidden_simulator)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        menu = app.response_compare_menu
        assert menu.entrycget(4, "state") == "disabled"
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(a))
        app.saved_design_button.invoke()
        wait_until_idle(root, app)
        assert app.result == saved and menu.entrycget(4, "state") == "normal"
        state = (app.result, app.output, app.status.get(), app.saved.get())
        axes = [axis.lines[0] for axis in app.axes]
        app.axes[0].set_xlim(45, 6000)

        menu.invoke(4)
        assert app.apply_difference_limits.get() and app.difference_limits_panel.winfo_manager() == "grid"

        def unexpected_dialog(**options):
            raise AssertionError("Invalid limits should be rejected before choosing an input or destination")

        with monkeypatch.context() as patch:
            patch.setattr(filedialog, "askdirectory", unexpected_dialog)
            patch.setattr(filedialog, "asksaveasfilename", unexpected_dialog)
            for value in ("-1", "nan", "inf", "word"):
                app.gain_difference_limit.set(value)
                menu.invoke(0)
                assert not app.controller.busy and app.response_comparison_output is None
                assert "finite, nonnegative" in app.response_save_label.cget("text")

        def compare_limits(name, source, index, fmt, gain, phase, expected_status):
            suffix = ".png" if fmt == "difference-png" else f".{fmt}"
            expected = tmp_path / f"cli-{name}{suffix}"
            output = tmp_path / f"desktop-{name}{suffix}"
            args = ["--ngspice", str(tmp_path / "absent-ngspice"), "response-compare",
                    "--design-a", str(a), "--design-b", str(source), "--output", str(expected), "--format", fmt]
            for flag, limit in (("--max-gain-difference-db", gain), ("--max-phase-difference-deg", phase)):
                if limit:
                    args.extend((flag, limit))
            assert main(args) == 0
            captured = capsys.readouterr()
            receipt = json.loads(captured.out)
            assert not captured.err and receipt["new_simulator_calls"] == 0
            assert receipt["difference_assessment"]["status"] == expected_status
            with monkeypatch.context() as patch:
                dialog = "askopenfilename" if source.suffix == ".zip" else "askdirectory"
                patch.setattr(filedialog, dialog, lambda **options: str(source))
                patch.setattr(filedialog, "asksaveasfilename", lambda **options: str(output))
                app.gain_difference_limit.set(gain)
                app.phase_difference_limit.set(phase)
                menu.invoke(index)
                wait_until_idle(root, app)
            assert app.response_comparison_output == output
            if fmt == "json":
                assert json.loads(output.read_bytes()) == {**receipt, "output": str(output)}
                assert json.loads(expected.read_bytes()) == receipt
            else:
                assert output.read_bytes() == expected.read_bytes()
            return app.response_save_label.cget("text")

        text = compare_limits("same", a, 0, "csv", "0", "0", "within_limits")
        assert "Within limits" in text and "Gain +0 dB" in text and "Phase +0 °" in text
        text = compare_limits("different", b / "bundle.zip", 3, "difference-png", "0", "180", "outside_limits")
        assert "Outside limits" in text and "exceeds 0 dB limit" in text and "within 180 ° limit" in text
        text = compare_limits("gain-only", a / "bundle.zip", 1, "png", "0", "", "within_limits")
        assert "Within limits" in text and "Gain +0 dB" in text and "Phase" not in text
        text = compare_limits("disjoint", far, 0, "csv", "", "90", "no_overlap")
        assert "No shared frequency range" in text and "Within limits" not in text
        text = compare_limits("disjoint-report", far, 0, "json", "", "90", "no_overlap")
        assert "No shared frequency range" in text
        report = json.loads(app.response_comparison_output.read_bytes())
        assert report["difference_peaks"] == {"gain_db": None, "phase_deg": None}

        last_output = app.response_comparison_output
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(a))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(last_output))
        menu.invoke(0)
        wait_until_idle(root, app)
        assert "already exists" in app.response_save_label.cget("text")
        assert app.response_comparison_output == last_output

        menu.invoke(4)
        assert not app.apply_difference_limits.get() and not app.difference_limits_panel.winfo_manager()
        assert app.phase_difference_limit.get() == "90"
        app.phase_difference_limit.set("inf")
        unchecked = tmp_path / "unchecked.csv"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(unchecked))
        menu.invoke(0)
        wait_until_idle(root, app)
        assert app.response_save_label.cget("text") == f"Saved comparison to {unchecked.name}"
        assert app.response_comparison_output == unchecked and unchecked.is_file()
        assert (app.result, app.output, app.status.get(), app.saved.get()) == state
        assert [axis.lines[0] for axis in app.axes] == axes and app.axes[0].get_xlim() == (45, 6000)
        assert not (tmp_path / "unused").exists()
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_frequency_band_matches_cli_and_recovers_from_uncovered_bounds(tmp_path, monkeypatch, capsys):
    a, b = tmp_path / "Design A", tmp_path / "Design B"
    saved = execute_run(build_request(FormValues()), a, None)
    execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    archive = b / "bundle.zip"

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected simulator or native dialog")

    monkeypatch.setattr(model, "Ngspice", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        menu = app.response_compare_menu
        assert menu.entrycget(5, "state") == "disabled"
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(a))
        app.saved_design_button.invoke()
        wait_until_idle(root, app)
        assert app.result == saved and menu.entrycget(5, "state") == "normal"
        state = (app.result, app.output, app.status.get(), app.saved.get())
        traces = [axis.lines[0] for axis in app.axes]
        app.axes[0].set_xlim(45, 6000)

        menu.invoke(5)
        assert app.limit_to_frequency_band.get() and app.frequency_band_panel.winfo_manager() == "grid"
        assert all(entry.instate(["!disabled"]) for entry in app.frequency_band_entries)
        with monkeypatch.context() as patch:
            patch.setattr(filedialog, "askdirectory", forbidden)
            patch.setattr(filedialog, "askopenfilename", forbidden)
            patch.setattr(filedialog, "asksaveasfilename", forbidden)
            for lower, upper in (("", "2000"), ("1000", ""), ("0", "2000"),
                                 ("2000", "1000"), ("nan", "2000"), ("1000", "inf")):
                app.band_min_hz.set(lower)
                app.band_max_hz.set(upper)
                menu.invoke(0)
                assert not app.controller.busy and app.response_comparison_output is None
                assert "0 < start < end" in app.response_save_label.cget("text")

        menu.invoke(4)
        app.phase_difference_limit.set("180")
        app.band_min_hz.set("1000.1")
        app.band_max_hz.set("1000.2")
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(b))
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(archive))
        cli = ["--ngspice", str(tmp_path / "absent-ngspice"), "response-compare", "--design-a", str(a),
               "--max-phase-difference-deg", "180"]
        formats = ((0, "csv", b), (1, "png", archive), (3, "difference-png", archive), (1, "json", archive))
        for index, fmt, source in formats:
            suffix = ".png" if fmt == "difference-png" else f".{fmt}"
            expected = tmp_path / f"cli-{fmt}{suffix}"
            output = tmp_path / f"desktop-{fmt}{suffix.upper()}"
            assert main([*cli, "--design-b", str(source), "--format", fmt, "--output", str(expected),
                         "--frequency-band-hz", "1000.1", "1000.2"]) == 0
            captured = capsys.readouterr()
            receipt = json.loads(captured.out)
            assert not captured.err and receipt["new_simulator_calls"] == 0 and receipt["difference_samples"] == 2
            def choose_output(**options):
                assert (("JSON report", "*.json") in options["filetypes"]) == (fmt != "difference-png")
                return str(output)

            monkeypatch.setattr(filedialog, "asksaveasfilename", choose_output)
            menu.invoke(index)
            wait_until_idle(root, app)
            assert app.response_comparison_output == output
            if fmt == "json":
                assert json.loads(output.read_bytes()) == {**receipt, "output": str(output)}
                assert all(1000.1 <= peak["frequency_hz"] <= 1000.2 for peak in receipt["difference_peaks"].values())
            else:
                assert output.read_bytes() == expected.read_bytes()
            text = app.response_save_label.cget("text")
            assert "Frequency band 1000.1–1000.2 Hz" in text
            assert "Within limits in the selected frequency band" in text

        last_output = app.response_comparison_output
        original = last_output.read_bytes()
        menu.invoke(1)
        wait_until_idle(root, app)
        assert "already exists" in app.response_save_label.cget("text")
        assert app.response_comparison_output == last_output and last_output.read_bytes() == original
        opened = []
        monkeypatch.setattr(desktop, "_open_path", opened.append)
        menu.invoke("end")
        assert opened == [last_output]

        rejected = tmp_path / "uncovered.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(rejected))
        app.band_min_hz.set("1")
        menu.invoke(0)
        wait_until_idle(root, app)
        assert "entire requested frequency band" in app.response_save_label.cget("text")
        assert not rejected.exists() and app.response_comparison_output == last_output

        menu.invoke(5)
        assert not app.limit_to_frequency_band.get() and not app.frequency_band_panel.winfo_manager()
        assert (app.band_min_hz.get(), app.band_max_hz.get()) == ("1", "1000.2")
        recovered = tmp_path / "full sweep.csv"
        expected = tmp_path / "cli-full.csv"
        assert main([*cli, "--design-b", str(b), "--format", "csv", "--output", str(expected)]) == 0
        captured = capsys.readouterr()
        assert "comparison_band_hz" not in json.loads(captured.out) and not captured.err
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(recovered))
        menu.invoke(0)
        wait_until_idle(root, app)
        assert app.response_comparison_output == recovered and recovered.read_bytes() == expected.read_bytes()
        assert "Within limits in the shared frequency range" in app.response_save_label.cget("text")
        assert (app.result, app.output, app.status.get(), app.saved.get()) == state
        assert [axis.lines[0] for axis in app.axes] == traces and app.axes[0].get_xlim() == (45, 6000)
        assert not (tmp_path / "unused").exists()
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_verifies_report_inputs_without_replacing_the_display_or_export(tmp_path, monkeypatch):
    a, b = tmp_path / "Design A", tmp_path / "Design B"
    saved = execute_run(build_request(FormValues()), a, None)
    execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    source_a = a / "bundle.zip"
    source_b = b / "bundle.zip"
    report = tmp_path / "comparison report.json"
    legacy = tmp_path / "legacy report.json"
    legacy.write_text('{"status":"comparison_written"}', encoding="utf-8")

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected simulator or native dialog")

    monkeypatch.setattr(model, "Ngspice", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        menu = app.response_compare_menu
        recompute_index = menu.index("Recompute report results")
        recompute_menu = app.response_recompute_menu
        assert all(menu.entrycget(index, "state") == "disabled" for index in (6, 7, recompute_index))
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(source_a))
        app.saved_zip_button.invoke()
        wait_until_idle(root, app)
        assert app.result == saved
        assert all(menu.entrycget(index, "state") == "normal" for index in (6, 7, recompute_index))

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(source_b))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(report))
        menu.invoke(1)
        wait_until_idle(root, app)
        assert app.response_comparison_output == report
        state = (app.result, app.output, app.status.get(), app.saved.get())
        traces = [axis.lines[0] for axis in app.axes]
        app.axes[0].set_xlim(45, 6000)
        edited = tmp_path / "edited comparison.json"
        changed = json.loads(report.read_bytes())
        changed["difference_samples"] += 1
        changed["difference_peaks"]["gain_db"]["delta"] += 1
        edited.write_text(json.dumps(changed), encoding="utf-8")
        originals = {path: path.read_bytes() for path in (source_a, source_b, report, legacy, edited)}

        def choose_files(report_path, zip_b):
            def select(**options):
                if options["title"] == "Choose the comparison report":
                    return str(report_path)
                assert options["title"] == "Choose design B ZIP"
                return str(zip_b)
            return select

        monkeypatch.setattr(filedialog, "asksaveasfilename", forbidden)
        monkeypatch.setattr(filedialog, "askdirectory", forbidden)
        monkeypatch.setattr(filedialog, "askopenfilename", choose_files("", source_b))
        recompute_menu.invoke(0)
        assert not app.controller.busy
        monkeypatch.setattr(filedialog, "askopenfilename", choose_files(report, ""))
        recompute_menu.invoke(1)
        assert not app.controller.busy

        entered, release = Event(), Event()
        verifier = response_comparison.verify_response_fingerprints

        def hold_verify(path, displayed, other, *, recompute, recomputed_output):
            assert displayed is state[0]
            assert recompute is True
            assert recomputed_output is None
            entered.set()
            assert release.wait(8)
            return verifier(path, displayed, other, recompute=recompute)

        monkeypatch.setattr(filedialog, "askopenfilename", choose_files(report, source_b))
        app.limit_to_frequency_band.set(True)
        app.band_min_hz.set("not a frequency")
        with monkeypatch.context() as fixture:
            fixture.setattr(response_comparison, "verify_response_fingerprints", hold_verify)
            try:
                recompute_menu.invoke(1)
                assert entered.wait(5) and app.controller.busy
                assert "Recalculating" in app.response_save_label.cget("text")
                assert all(menu.entrycget(index, "state") == "disabled" for index in (*range(9), "end"))
                assert app.run_button.instate(["disabled"])
                fixture.setattr(filedialog, "askopenfilename", forbidden)
                recompute_menu.invoke(0)
            finally:
                release.set()
            wait_until_idle(root, app)
        assert app.response_save_label.cget("text") == (
            f"{report.name}\nDesign A (displayed) matches · Design B matches\n"
            "The recalculated results match the report."
        )

        monkeypatch.setattr(filedialog, "askopenfilename", choose_files(edited, source_b))
        menu.invoke(7)
        wait_until_idle(root, app)
        assert app.response_save_label.cget("text") == f"{edited.name}\nDesign A (displayed) matches · Design B matches"
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(b))
        recompute_menu.invoke(0)
        wait_until_idle(root, app)
        original = json.loads(report.read_bytes())
        recorded_peak = changed["difference_peaks"]["gain_db"]["delta"]
        recomputed_peak = original["difference_peaks"]["gain_db"]["delta"]
        assert app.response_save_label.cget("text") == (
            f"{edited.name}\nDesign A (displayed) matches · Design B matches\n"
            "Differences in sample count, gain and phase peaks.\n"
            f"difference_samples · Recorded {changed['difference_samples']} · Recomputed {original['difference_samples']}\n"
            f"difference_peaks.gain_db.delta · Recorded {recorded_peak} · Recomputed {recomputed_peak}"
        )

        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(a))
        monkeypatch.setattr(filedialog, "askopenfilename", choose_files(report, source_b))
        menu.invoke(6)
        wait_until_idle(root, app)
        assert "Design A (displayed) matches · Design B differs" in app.response_save_label.cget("text")
        monkeypatch.setattr(filedialog, "askopenfilename", choose_files(legacy, source_b))
        recompute_menu.invoke(1)
        wait_until_idle(root, app)
        assert "no supported response fingerprints" in app.response_save_label.cget("text")

        opened = []
        monkeypatch.setattr(desktop, "_open_path", opened.append)
        menu.invoke("end")
        assert opened == [report] and app.response_comparison_output == report
        assert (app.result, app.output, app.status.get(), app.saved.get()) == state
        assert [axis.lines[0] for axis in app.axes] == traces and app.axes[0].get_xlim() == (45, 6000)
        assert originals == {path: path.read_bytes() for path in originals}
        assert not (tmp_path / "unused").exists()
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_saves_recomputed_report_and_keeps_the_last_successful_copy(tmp_path, monkeypatch, capsys):
    a, b = tmp_path / "Design A", tmp_path / "Design B"
    execute_run(build_request(FormValues()), a, None)
    execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    source_a, source_b = a / "bundle.zip", b / "bundle.zip"
    report = tmp_path / "saved comparison.json"
    expected = response_comparison.write_response_comparison(source_a, b, report, output_format="json")
    edited = tmp_path / "edited comparison.json"
    edited.write_text(json.dumps({**expected, "difference_samples": expected["difference_samples"] + 1}),
                      encoding="utf-8")
    originals = {path: path.read_bytes() for path in (source_a, source_b, report, edited)}

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected simulator or native dialog")

    monkeypatch.setattr(model, "Ngspice", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(source_a))
        app.saved_zip_button.invoke()
        wait_until_idle(root, app)
        state = (app.result, app.output, app.status.get(), app.saved.get())
        traces = [axis.lines[0] for axis in app.axes]
        app.axes[0].set_xlim(45, 6000)
        menu = app.response_recompute_menu
        from_folder = "Save copy with design folder…"
        from_zip = "Save copy with design ZIP…"

        def select(report_path, zip_b=source_b):
            monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(
                report_path if options["title"] == "Choose the comparison report" else zip_b))

        select(edited)
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(b))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: "")
        menu.invoke(from_folder)
        assert not app.controller.busy and app.response_comparison_output is None
        unsupported = tmp_path / "recomputed.csv"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(unsupported))
        menu.invoke(from_folder)
        assert not app.controller.busy and not unsupported.exists()
        assert "Choose a .json filename" in app.response_save_label.cget("text")

        copied = tmp_path / "recomputed copy.JSON"

        def choose_output(**options):
            assert options["title"] == "Save recomputed comparison"
            assert options["defaultextension"] == ".json" and options["confirmoverwrite"] is False
            return str(copied)

        monkeypatch.setattr(filedialog, "asksaveasfilename", choose_output)
        menu.invoke(from_folder)
        assert app.controller.busy
        assert app.response_compare_menu.entrycget("Recompute report results", "state") == "disabled"
        with monkeypatch.context() as fixture:
            fixture.setattr(filedialog, "askopenfilename", forbidden)
            menu.invoke(from_zip)
        wait_until_idle(root, app)
        assert app.response_comparison_output == copied
        assert "Saved recomputed report to recomputed copy.JSON" in app.response_save_label.cget("text")
        assert "Differences in sample count." in app.response_save_label.cget("text")
        assert json.loads(copied.read_bytes()) == {**expected, "output": str(copied)}

        cli_copy = tmp_path / "CLI reference.json"
        assert main(["--ngspice", str(tmp_path / "absent"), "response-verify", "--recompute", "--report", str(edited),
                     "--design-a", str(source_a), "--design-b", str(b), "--write-recomputed-report", str(cli_copy)]) == 1
        receipt = json.loads(capsys.readouterr().out)
        assert receipt["status"] == "comparison_mismatch" and receipt["new_simulator_calls"] == 0
        assert json.loads(copied.read_bytes()) == {**json.loads(cli_copy.read_bytes()), "output": str(copied)}

        approved = tmp_path / "matching copy.json"
        select(report)
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(approved))
        menu.invoke(from_zip)
        wait_until_idle(root, app)
        assert app.response_comparison_output == approved
        assert "The recalculated results match the report." in app.response_save_label.cget("text")
        assert json.loads(approved.read_bytes()) == {**expected, "output": str(approved)}

        failed = tmp_path / "wrong input.json"
        select(report, source_a)
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(failed))
        menu.invoke(from_zip)
        wait_until_idle(root, app)
        assert "Design B differs" in app.response_save_label.cget("text")
        assert not failed.exists() and app.response_comparison_output == approved

        select(edited)
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(edited))
        menu.invoke(from_zip)
        wait_until_idle(root, app)
        assert "already exists" in app.response_save_label.cget("text")
        assert app.response_comparison_output == approved
        opened = []
        monkeypatch.setattr(desktop, "_open_path", opened.append)
        app.response_compare_menu.invoke("end")
        assert opened == [approved]
        assert (app.result, app.output, app.status.get(), app.saved.get()) == state
        assert [axis.lines[0] for axis in app.axes] == traces and app.axes[0].get_xlim() == (45, 6000)
        assert {path: path.read_bytes() for path in originals} == originals
        assert not (tmp_path / "unused").exists()
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_verifies_a_standalone_comparison_bundle(tmp_path, monkeypatch):
    a, b = tmp_path / "Design A", tmp_path / "Design B"
    execute_run(build_request(FormValues()), a, None)
    execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    source_a, source_b = a / "bundle.zip", b / "bundle.zip"
    report, bundle = tmp_path / "comparison.json", tmp_path / "portable comparison.zip"
    response_comparison.write_response_comparison(source_a, source_b, report, output_format="json")
    receipt = response_bundle.write_response_bundle(report, source_a, source_b, bundle)
    assert receipt["status"] == "comparison_matches"
    edited = tmp_path / "edited comparison.zip"
    changed = json.loads(report.read_bytes())
    changed["difference_samples"] += 1
    with ZipFile(bundle) as original, ZipFile(edited, "w") as archive:
        for name in original.namelist():
            archive.writestr(name, json.dumps(changed) if name == "comparison.json" else original.read(name))
    invalid = tmp_path / "invalid comparison.zip"
    invalid.write_bytes(b"not a bundle")
    originals = {path: path.read_bytes() for path in (source_a, source_b, report, bundle, edited, invalid)}

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected simulator or native dialog")

    monkeypatch.setattr(model, "Ngspice", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        menu = app.response_compare_menu
        label = "Verify comparison bundle…"
        assert app.result is None and menu.entrycget(label, "state") == "normal"
        assert menu.entrycget(0, "state") == menu.entrycget("end", "state") == "disabled"
        monkeypatch.setattr(filedialog, "asksaveasfilename", forbidden)
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: "")
        menu.invoke(label)
        assert not app.controller.busy and not app.response_save_label.winfo_manager()

        entered, release = Event(), Event()
        verify = response_bundle.verify_response_bundle

        def hold(path, *, include_comparison=False):
            assert path == bundle
            assert not include_comparison
            entered.set()
            assert release.wait(8)
            return verify(path)

        def select_bundle(**options):
            assert options["title"] == "Choose a comparison bundle"
            return str(bundle)

        monkeypatch.setattr(filedialog, "askopenfilename", select_bundle)
        with monkeypatch.context() as fixture:
            fixture.setattr(response_bundle, "verify_response_bundle", hold)
            try:
                menu.invoke(label)
                assert entered.wait(5) and app.controller.busy
                assert app.run_button.instate(["disabled"])
                assert app.response_compare_button.instate(["disabled"])
                assert menu.entrycget(label, "state") == "disabled"
                fixture.setattr(filedialog, "askopenfilename", forbidden)
                app.verify_response_bundle()
            finally:
                release.set()
            wait_until_idle(root, app)
        assert app.response_save_label.cget("text") == (
            f"{bundle.name}\nDesign A matches · Design B matches\nThe recalculated results match the report."
        )
        assert app.result is None and app.response_comparison_output is None
        assert menu.entrycget(label, "state") == "normal" and menu.entrycget("end", "state") == "disabled"

        shown = []
        toplevel = tk.Toplevel

        def withdrawn_window(parent):
            window = toplevel(parent)
            window.withdraw()
            window.deiconify = lambda: shown.append(window)
            return window

        monkeypatch.setattr(tk, "Toplevel", withdrawn_window)
        inspect = "Inspect comparison bundle…"
        menu.invoke(inspect)
        assert menu.entrycget(inspect, "state") == "disabled"
        wait_until_idle(root, app)
        window, = shown
        assert window.state() == "withdrawn" and not window.winfo_ismapped()
        assert window.title() == f"Verified comparison · {bundle.name}"
        text, = (child for panel in window.winfo_children() for child in panel.winfo_children()
                 if isinstance(child, tk.Text))
        summary = text.get("1.0", "end-1c")
        assert text.cget("state") == "disabled"
        assert "Design A · Low-pass" in summary and "Design B · High-pass" in summary
        assert "Cutoff difference (B − A)" in summary and "Aligned samples " in summary
        assert "Gain peak (B − A)" in summary and "Phase peak (B − A)" in summary
        assert app.result is None and app.response_comparison_output is None

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(source_a))
        app.saved_zip_button.invoke()
        wait_until_idle(root, app)
        state = (app.result, app.output, app.status.get(), app.saved.get())
        traces = [axis.lines[0] for axis in app.axes]
        app.axes[0].set_xlim(45, 6000)
        saved = tmp_path / "last export.json"
        with monkeypatch.context() as fixture:
            fixture.setattr(filedialog, "askopenfilename", lambda **options: str(source_b))
            fixture.setattr(filedialog, "asksaveasfilename", lambda **options: str(saved))
            menu.invoke(1)
            wait_until_idle(root, app)
        assert app.response_comparison_output == saved
        saved_bytes = saved.read_bytes()

        for path, message in ((edited, "Differences in sample count."), (invalid, "Invalid response comparison ZIP")):
            monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(path))
            menu.invoke(inspect)
            wait_until_idle(root, app)
            assert message in app.response_save_label.cget("text")
            assert app.response_comparison_output == saved and saved.read_bytes() == saved_bytes
            assert shown == [window] and text.get("1.0", "end-1c") == summary
        assert (app.result, app.output, app.status.get(), app.saved.get()) == state
        assert [axis.lines[0] for axis in app.axes] == traces and app.axes[0].get_xlim() == (45, 6000)
        assert {path: path.read_bytes() for path in originals} == originals
        assert not (tmp_path / "unused").exists()
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_plots_a_verified_comparison_bundle(tmp_path, monkeypatch):
    import csv
    from tkinter import ttk

    from matplotlib.backend_bases import MouseEvent

    from circuforge.desktop.comparison_plot import _ComparisonToolbar, _FrequencyInspector, _FrequencyRange

    a, b = tmp_path / "Design A", tmp_path / "Design B"
    first = execute_run(build_request(FormValues()), a, None)
    execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    source_a, source_b = a / "bundle.zip", b / "bundle.zip"
    report, bundle = tmp_path / "comparison.json", tmp_path / "received comparison.zip"
    settings = {"frequency_band_hz": (1000.1, 1000.2), "max_phase_difference_deg": 0}
    summary = response_comparison.write_response_comparison(source_a, source_b, report, output_format="json", **settings)
    assert response_bundle.write_response_bundle(report, source_a, source_b, bundle)["status"] == "comparison_matches"
    table = tmp_path / "reference.csv"
    response_comparison.write_response_comparison(source_a, source_b, table, output_format="csv", **settings)
    rows = list(csv.DictReader(table.read_text(encoding="utf-8").splitlines()))
    damaged = tmp_path / "edited comparison.zip"
    with ZipFile(bundle) as original, ZipFile(damaged, "w") as archive:
        archive.writestr("comparison.json", json.dumps({**summary, "difference_samples": 3}))
        for name in ("design-a.zip", "design-b.zip"):
            archive.writestr(name, original.read(name))
    originals = {path: path.read_bytes() for path in (source_a, source_b, bundle, damaged)}

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected native action or simulator")

    shown = []
    toplevel = tk.Toplevel

    def withdrawn_window(parent):
        window = toplevel(parent)
        window.withdraw()
        window.deiconify = lambda: shown.append(window)
        return window

    monkeypatch.setattr(model, "Ngspice", forbidden)
    monkeypatch.setattr(tk, "Toplevel", withdrawn_window)
    monkeypatch.setattr(filedialog, "asksaveasfilename", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        menu = app.response_compare_menu
        label = "Plot comparison bundle…"
        assert app.result is None and menu.entrycget(label, "state") == "normal"
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: "")
        menu.invoke(label)
        assert not app.controller.busy and not shown

        def plot(source):
            monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(source))
            menu.invoke(label)
            assert app.controller.busy and menu.entrycget(label, "state") == "disabled"
            wait_until_idle(root, app)
            assert menu.entrycget(label, "state") == "normal"

        plot(bundle)
        window, = shown
        assert window.state() == "withdrawn" and not window.winfo_ismapped()
        assert window.title() == f"Comparison plots · {bundle.name}"
        book, = (child for child in window.winfo_children() if isinstance(child, ttk.Notebook))
        assert [book.tab(tab, "text") for tab in book.tabs()] == ["Responses", "Differences (B − A)"]
        overlay, differences = [
            next(child for child in book.nametowidget(tab).winfo_children() if isinstance(child, _ComparisonToolbar))
            for tab in book.tabs()
        ]
        for toolbar in (overlay, differences):
            assert {item[3] for item in toolbar.toolitems} == {"home", "back", "forward", "pan", "zoom"}
        frequency = tuple(float(row["frequency_hz"]) for row in rows)
        for axis, columns in zip(overlay.canvas.figure.axes, (("gain_a_db", "gain_b_db"),
                                                             ("phase_a_deg", "phase_b_deg")), strict=True):
            traces = [line for line in axis.lines if line.get_gid() != "comparison-frequency-cursor"]
            for line, column in zip(traces, columns, strict=True):
                assert tuple(line.get_xdata()) == frequency
                assert tuple(line.get_ydata()) == tuple(float(row[column]) for row in rows)
        for axis, column in zip(differences.canvas.figure.axes, ("gain_delta_db_b_minus_a",
                                                                 "phase_delta_deg_b_minus_a"), strict=True):
            trace = axis.lines[1]
            assert tuple(trace.get_xdata()) == frequency
            assert tuple(trace.get_ydata()) == tuple(float(row[column]) for row in rows)

        axis = overlay.canvas.figure.axes[0]
        initial = axis.get_xlim()
        zoom = (1000.12, 1000.18)
        overlay.push_current()
        axis.set_xlim(*zoom)
        overlay.push_current()
        book.select(1)
        assert axis.get_xlim() == zoom
        overlay.back()
        assert axis.get_xlim() == initial
        overlay.forward()
        assert axis.get_xlim() == zoom
        overlay.home()
        assert axis.get_xlim() == initial

        panel, = (child for child in window.winfo_children() if isinstance(child, _FrequencyInspector))
        inspect, = (child for child in panel.winfo_children() if isinstance(child, ttk.Button))

        def check_selection(index):
            selected = frequency[index]
            assert panel.notice.get() == f"Selected sample {selected:.12g} Hz"
            gains = [float(rows[index][name]) for name in ("gain_a_db", "gain_b_db", "gain_delta_db_b_minus_a")]
            phases = [float(rows[index][name]) for name in
                      ("phase_a_deg", "phase_b_deg", "phase_delta_deg_b_minus_a")]
            expected = [[f"{a:.8g}", f"{b:.8g}", f"{delta:+.8g}"] for a, b, delta in (gains, phases)]
            assert [[value.get() for value in row] for row in panel.values] == expected
            for toolbar in (overlay, differences):
                for axes in toolbar.canvas.figure.axes:
                    marker, = (line for line in axes.lines if line.get_gid() == "comparison-frequency-cursor")
                    assert tuple(marker.get_xdata()) == (selected, selected)

        panel.frequency.set("1000.12")
        inspect.invoke()
        check_selection(0)
        assert axis.get_xlim() == initial
        previous_values = [[value.get() for value in row] for row in panel.values]
        for invalid in ("0", "nan", "no frequency"):
            panel.frequency.set(invalid)
            inspect.invoke()
            assert not panel.notice.get().startswith("Selected sample")
            assert [[value.get() for value in row] for row in panel.values] == previous_values

        zoom_axis = differences.canvas.figure.axes[0]
        differences.canvas.draw()
        position = zoom_axis.transData.transform((1000.187, sum(zoom_axis.get_ylim()) / 2))
        click = MouseEvent("button_press_event", differences.canvas, *position, button=1)
        assert click.inaxes is zoom_axis
        differences.zoom()
        differences.canvas.callbacks.process("button_press_event", click)
        differences.zoom()
        assert [[value.get() for value in row] for row in panel.values] == previous_values
        differences.canvas.callbacks.process("button_press_event", click)
        check_selection(1)
        assert axis.get_xlim() == initial

        range_panel, = (child for child in window.winfo_children() if isinstance(child, _FrequencyRange))
        set_range, = (child for child in range_panel.winfo_children() if isinstance(child, ttk.Button))
        book.select(0)
        root.update()
        assert (float(range_panel.minimum.get()), float(range_panel.maximum.get())) == initial

        def enter_range(minimum, maximum):
            range_panel.minimum.set(str(minimum))
            range_panel.maximum.set(str(maximum))
            set_range.invoke()

        exact = (1000.123456789012, 1000.187654321098)
        enter_range(*exact)
        assert all(chart.get_xlim() == exact for chart in overlay.canvas.figure.axes)
        assert zoom_axis.get_xlim() == initial
        check_selection(1)
        for invalid in (("bad", 1000.166), (1000.144, "inf"), (0, 1000.166),
                        (1000.166, 1000.144), (1000, 1000.166), (1000.16, 1000.16)):
            enter_range(*invalid)
            assert range_panel.notice.get() and axis.get_xlim() == exact
        overlay.back()
        assert axis.get_xlim() == initial and not range_panel.notice.get()
        assert (float(range_panel.minimum.get()), float(range_panel.maximum.get())) == initial
        overlay.forward()
        assert axis.get_xlim() == exact
        assert (float(range_panel.minimum.get()), float(range_panel.maximum.get())) == exact
        enter_range(*exact)
        overlay.back()
        assert axis.get_xlim() == initial  # Identical submissions add no history entry.
        overlay.forward()

        book.select(1)
        root.update()
        assert (float(range_panel.minimum.get()), float(range_panel.maximum.get())) == initial
        other = (1000.131, 1000.193)
        enter_range(*other)
        assert all(chart.get_xlim() == other for chart in differences.canvas.figure.axes)
        assert axis.get_xlim() == exact
        book.select(0)
        root.update()
        assert (float(range_panel.minimum.get()), float(range_panel.maximum.get())) == exact
        overlay.home()
        assert axis.get_xlim() == initial and zoom_axis.get_xlim() == other
        differences.home()
        assert zoom_axis.get_xlim() == initial
        check_selection(1)

        actions = {button.cget("text"): button
                   for frame in window.winfo_children() if isinstance(frame, ttk.Frame)
                   for button in frame.winfo_children() if isinstance(button, ttk.Button)}
        inspect_band, save = actions["Inspect visible band"], actions["Save visible band CSV…"]
        notice, = (child for child in window.winfo_children() if isinstance(child, ttk.Label))
        book.select(1)
        root.update()
        zoom_axis.set_xlim(1000, 1000.18)
        saved = tmp_path / "visible coordinates.csv"
        reference = tmp_path / "visible reference.csv"
        comparison = response_comparison.write_response_comparison(
            source_a, source_b, reference, output_format="csv", frequency_band_hz=(1000.1, 1000.18),
            max_phase_difference_deg=0,
        )
        inspect_band.invoke()
        text = notice.cget("text").splitlines()
        assert text[:2] == [
            f"Visible band 1000.1–1000.18 Hz · {comparison['difference_samples']} aligned samples",
            "Outside recorded limits",
        ]
        peak = comparison["difference_assessment"]["metrics"]["phase_deg"]["peak"]
        assert text[2].startswith("Gain peak (B − A) ")
        assert text[3] == (f"Phase peak (B − A) {peak['delta']:+.8g} ° at {peak['frequency_hz']:.8g} Hz"
                           " · exceeds 0 ° limit")
        assert zoom_axis.get_xlim() == (1000, 1000.18) and axis.get_xlim() == initial
        book.select(0)
        root.update()
        assert not notice.cget("text")
        inspect_band.invoke()
        assert "Visible band 1000.1–1000.2 Hz" in notice.cget("text")
        book.select(1)
        root.update()
        assert not notice.cget("text")

        def choose_output(**options):
            assert options["title"] == "Save visible comparison band"
            assert options["parent"] == window and options["confirmoverwrite"] is False
            return str(saved)

        with monkeypatch.context() as fixture:
            fixture.setattr(filedialog, "asksaveasfilename", choose_output)
            save.invoke()
            assert saved.read_bytes() == reference.read_bytes()
            assert f"Saved {comparison['difference_samples']} samples to {saved.name} · 1000.1–1000.18 Hz" in notice.cget("text")
            save.invoke()
            assert "already exists" in notice.cget("text") and saved.read_bytes() == reference.read_bytes()
        json_output = tmp_path / "visible coordinates.json"
        expected = response_comparison.write_response_comparison(
            source_a, source_b, tmp_path / "visible reference.json", output_format="json",
            frequency_band_hz=(1000.1, 1000.18), max_phase_difference_deg=0,
        )
        save_json = actions["Save band JSON…"]

        def choose_json(**options):
            assert options["defaultextension"] == ".json" and options["confirmoverwrite"] is False
            return str(json_output)

        with monkeypatch.context() as fixture:
            fixture.setattr(filedialog, "asksaveasfilename", choose_json)
            save_json.invoke()
            assert json.loads(json_output.read_bytes()) == {**expected, "output": str(json_output)}
            save_json.invoke()
            assert "already exists" in notice.cget("text")
        assert zoom_axis.get_xlim() == (1000, 1000.18) and axis.get_xlim() == initial
        check_selection(1)
        zoom_axis.set_xlim(800, 900)
        assert not notice.cget("text")
        inspect_band.invoke()
        assert "verified comparison" in notice.cget("text")
        save.invoke()
        assert "verified comparison" in notice.cget("text")
        save_json.invoke()
        assert "verified comparison" in notice.cget("text")

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(source_a))
        app.saved_zip_button.invoke()
        wait_until_idle(root, app)
        assert app.result == first
        app.axes[0].set_xlim(45, 6000)
        state = (app.result, app.output, app.status.get(), app.saved.get(), app.response_comparison_output)
        plot(damaged)
        assert "Differences in sample count." in app.response_save_label.cget("text")
        assert shown == [window] and window.winfo_exists()
        plot(bundle)
        assert len(shown) == 2 and not window.winfo_exists()
        assert shown[-1].state() == "withdrawn" and not shown[-1].winfo_ismapped()
        assert app.axes[0].get_xlim() == (45, 6000)
        assert state == (app.result, app.output, app.status.get(), app.saved.get(), app.response_comparison_output)
        assert originals == {path: path.read_bytes() for path in originals}
        assert not (tmp_path / "unused").exists()
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_creates_a_portable_comparison_bundle(tmp_path, monkeypatch, capsys):
    a, b = tmp_path / "Design A", tmp_path / "Design B"
    execute_run(build_request(FormValues()), a, None)
    execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    source_a, source_b = a / "bundle.zip", b / "bundle.zip"
    report, edited = tmp_path / "comparison.json", tmp_path / "edited comparison.json"
    recorded = response_comparison.write_response_comparison(source_a, source_b, report, output_format="json")
    edited.write_text(json.dumps({**recorded, "difference_samples": recorded["difference_samples"] + 1}),
                      encoding="utf-8")
    originals = {path: path.read_bytes() for path in (source_a, source_b, report, edited)}

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected simulator or native dialog")

    monkeypatch.setattr(model, "Ngspice", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        menu = app.response_compare_menu
        create = "Create comparison bundle…"
        verify = "Verify comparison bundle…"
        assert app.result is None and menu.entrycget(create, "state") == "normal"
        assert menu.entrycget("end", "state") == "disabled"

        def select(report_path=report, left=source_a, right=source_b):
            paths = {"Choose the comparison report": report_path, "Choose design A ZIP": left,
                     "Choose design B ZIP": right}
            monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(paths[options["title"]]))

        monkeypatch.setattr(filedialog, "asksaveasfilename", forbidden)
        select(right="")
        menu.invoke(create)
        assert not app.controller.busy and app.response_comparison_output is None
        select()
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: "")
        menu.invoke(create)
        assert not app.controller.busy and app.response_comparison_output is None

        unsupported = tmp_path / "bundle.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(unsupported))
        menu.invoke(create)
        assert not app.controller.busy and not unsupported.exists()
        assert "Choose a .zip filename" in app.response_save_label.cget("text")

        bundle = tmp_path / "portable comparison.ZIP"

        def save(**options):
            assert options["title"] == "Save comparison bundle"
            assert options["defaultextension"] == ".zip" and options["confirmoverwrite"] is False
            return str(bundle)

        monkeypatch.setattr(filedialog, "asksaveasfilename", save)
        menu.invoke(create)
        assert app.controller.busy
        assert menu.entrycget(create, "state") == menu.entrycget(verify, "state") == "disabled"
        with monkeypatch.context() as fixture:
            fixture.setattr(filedialog, "askopenfilename", forbidden)
            app.create_response_bundle()
        wait_until_idle(root, app)
        assert app.result is None and app.response_comparison_output == bundle
        assert f"Saved comparison bundle to {bundle.name}" in app.response_save_label.cget("text")

        reference = tmp_path / "CLI reference.zip"
        assert main(["--ngspice", str(tmp_path / "missing-ngspice"), "response-bundle", "--report", str(report),
                     "--design-a", str(source_a), "--design-b", str(source_b), "--output", str(reference)]) == 0
        assert json.loads(capsys.readouterr().out)["new_simulator_calls"] == 0
        saved = bundle.read_bytes()
        assert saved == reference.read_bytes()
        for report_path, left, right, message in (
            (report, source_b, source_a, "Design A differs · Design B differs"),
            (edited, source_a, source_b, "Differences in sample count."),
        ):
            refused = tmp_path / "must not exist.zip"
            select(report_path, left, right)
            monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(refused))
            menu.invoke(create)
            wait_until_idle(root, app)
            assert message in app.response_save_label.cget("text")
            assert not refused.exists() and app.response_comparison_output == bundle

        select()
        monkeypatch.setattr(filedialog, "asksaveasfilename", save)
        menu.invoke(create)
        wait_until_idle(root, app)
        assert "already exists" in app.response_save_label.cget("text") and bundle.read_bytes() == saved

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(bundle))
        menu.invoke(verify)
        wait_until_idle(root, app)
        assert "The recalculated results match the report." in app.response_save_label.cget("text")
        opened = []
        monkeypatch.setattr(desktop, "_open_path", opened.append)
        menu.invoke("end")
        assert opened == [bundle] and app.result is None
        assert {path: path.read_bytes() for path in originals} == originals
        assert not (tmp_path / "unused").exists()
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_opens_a_design_from_a_verified_comparison_bundle(tmp_path, monkeypatch):
    a, b = tmp_path / "Design A", tmp_path / "Design B"
    first = execute_run(build_request(FormValues()), a, None)
    second = execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    source_a, source_b = a / "bundle.zip", b / "bundle.zip"
    report, bundle = tmp_path / "comparison.json", tmp_path / "portable comparison.zip"
    response_comparison.write_response_comparison(source_a, source_b, report, output_format="json")
    assert response_bundle.write_response_bundle(report, source_a, source_b, bundle)["status"] == "comparison_matches"
    altered = tmp_path / "swapped bundle.zip"
    with ZipFile(bundle) as original, ZipFile(altered, "w") as archive:
        archive.writestr("comparison.json", original.read("comparison.json"))
        archive.writestr("design-a.zip", original.read("design-b.zip"))
        archive.writestr("design-b.zip", original.read("design-a.zip"))
    originals = {path: path.read_bytes() for path in (source_a, source_b, report, bundle, altered)}

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected simulator or native dialog")

    monkeypatch.setattr(model, "Ngspice", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        submenu = app.response_bundle_design_menu
        label = "Open design from comparison bundle"
        assert app.result is None and app.response_compare_menu.entrycget(label, "state") == "normal"
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: "")
        submenu.invoke(0)
        assert not app.controller.busy and app.result is None

        def choose_bundle(**options):
            assert options["title"] == "Choose a comparison bundle"
            return str(bundle)

        monkeypatch.setattr(filedialog, "askopenfilename", choose_bundle)
        submenu.invoke(0)
        assert app.controller.busy and app.response_compare_menu.entrycget(label, "state") == "disabled"
        with monkeypatch.context() as fixture:
            fixture.setattr(filedialog, "askopenfilename", forbidden)
            app.open_response_bundle_design("B")
        wait_until_idle(root, app)
        assert app.result == first and app.output == bundle
        assert app.saved.get() == f"Opened design A from comparison ZIP\n{bundle}"

        export = tmp_path / "last export.json"
        with monkeypatch.context() as fixture:
            fixture.setattr(filedialog, "askopenfilename", lambda **options: str(source_b))
            fixture.setattr(filedialog, "asksaveasfilename", lambda **options: str(export))
            app.response_compare_menu.invoke(1)
            wait_until_idle(root, app)
        saved = export.read_bytes()
        submenu.invoke(1)
        wait_until_idle(root, app)
        assert app.result == second and app.output == bundle
        assert app.saved.get() == f"Opened design B from comparison ZIP\n{bundle}"
        assert "No new simulator calls." in app.details.get()
        assert tuple(app.axes[0].lines[0].get_ydata()) == second.waveform.gain_db
        assert tuple(app.axes[1].lines[0].get_ydata()) == second.waveform.phase_deg
        state = (app.result, app.output, app.status.get(), app.saved.get())
        traces = [axis.lines[0] for axis in app.axes]
        app.axes[0].set_xlim(45, 6000)

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(altered))
        submenu.invoke(0)
        wait_until_idle(root, app)
        assert "differ from the report fingerprints" in app.details.get()
        assert (app.result, app.output, app.status.get(), app.saved.get()) == state
        assert [axis.lines[0] for axis in app.axes] == traces and app.axes[0].get_xlim() == (45, 6000)
        assert app.response_comparison_output == export and export.read_bytes() == saved
        opened = []
        monkeypatch.setattr(desktop, "_open_path", opened.append)
        app.open_button.invoke()
        assert opened == [bundle.parent]
        assert {path: path.read_bytes() for path in originals} == originals
        assert not (tmp_path / "unused").exists()
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_saves_original_designs_from_a_verified_comparison_bundle(tmp_path, monkeypatch):
    a, b = tmp_path / "Design A", tmp_path / "Design B"
    first = execute_run(build_request(FormValues()), a, None)
    second = execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    source_a, source_b = a / "bundle.zip", b / "bundle.zip"
    report, bundle = tmp_path / "comparison.json", tmp_path / "portable comparison.zip"
    response_comparison.write_response_comparison(source_a, source_b, report, output_format="json")
    assert response_bundle.write_response_bundle(report, source_a, source_b, bundle)["status"] == "comparison_matches"
    swapped, invalid = tmp_path / "swapped.zip", tmp_path / "invalid.zip"
    with ZipFile(swapped, "w") as archive:
        archive.writestr("comparison.json", report.read_bytes())
        archive.writestr("design-a.zip", source_b.read_bytes())
        archive.writestr("design-b.zip", source_a.read_bytes())
    invalid.write_bytes(b"invalid ZIP")
    originals = {path: path.read_bytes() for path in (source_a, source_b, report, bundle, swapped, invalid)}

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected simulator or native dialog")

    monkeypatch.setattr(model, "Ngspice", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        menu, submenu = app.response_compare_menu, app.response_bundle_save_menu
        label = "Save design from comparison bundle"
        assert menu.entrycget(label, "state") == "normal" and app.result is None

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: "")
        monkeypatch.setattr(filedialog, "asksaveasfilename", forbidden)
        submenu.invoke("Design A…")
        assert not app.controller.busy
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(bundle))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: "")
        submenu.invoke("Design B…")
        assert not app.controller.busy

        wrong = tmp_path / "wrong.txt"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(wrong))
        submenu.invoke("Design A…")
        assert "Choose a .zip filename" in app.response_save_label.cget("text")
        assert not app.controller.busy and not wrong.exists()

        def save(role, path, output):
            def choose(**options):
                assert options["title"] == "Choose a comparison bundle"
                return str(path)

            def destination(**options):
                assert options["initialfile"] == f"design-{role.lower()}.zip"
                assert options["initialdir"] == str(path.parent)
                assert options["confirmoverwrite"] is False
                return str(output)

            with monkeypatch.context() as fixture:
                fixture.setattr(filedialog, "askopenfilename", choose)
                fixture.setattr(filedialog, "asksaveasfilename", destination)
                submenu.invoke(f"Design {role}…")
                assert app.controller.busy and menu.entrycget(label, "state") == "disabled"
                fixture.setattr(filedialog, "askopenfilename", forbidden)
                app.save_response_bundle_design(role)
                wait_until_idle(root, app)
            assert menu.entrycget(label, "state") == "normal"
            return app.response_save_label.cget("text")

        copied_a, copied_b = tmp_path / "copied A.zip", tmp_path / "copied B.ZIP"
        assert f"Saved design A to {copied_a}" in save("A", bundle, copied_a)
        assert app.result is None and app.response_comparison_output is None
        assert copied_a.read_bytes() == originals[source_a]
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(copied_a))
        app.saved_zip_button.invoke()
        wait_until_idle(root, app)
        assert app.result == first

        last = tmp_path / "last export.json"
        with monkeypatch.context() as fixture:
            fixture.setattr(filedialog, "askopenfilename", lambda **options: str(source_b))
            fixture.setattr(filedialog, "asksaveasfilename", lambda **options: str(last))
            menu.invoke("Compare with design ZIP…")
            wait_until_idle(root, app)
        state = (app.result, app.output, app.status.get(), app.saved.get())
        last_bytes = last.read_bytes()
        traces = [axis.lines[0] for axis in app.axes]
        app.axes[0].set_xlim(45, 6000)

        assert f"Saved design B to {copied_b}" in save("B", bundle, copied_b)
        assert copied_b.read_bytes() == originals[source_b]
        missing = tmp_path / "rejected.zip"
        assert "Design A differs · Design B differs" in save("B", swapped, missing)
        assert "Invalid response comparison ZIP" in save("B", invalid, missing)
        assert "already exists" in save("B", bundle, copied_a)
        assert not missing.exists() and copied_a.read_bytes() == originals[source_a]
        assert (app.result, app.output, app.status.get(), app.saved.get()) == state
        assert [axis.lines[0] for axis in app.axes] == traces and app.axes[0].get_xlim() == (45, 6000)
        assert app.response_comparison_output == last and last.read_bytes() == last_bytes
        assert {path: path.read_bytes() for path in originals} == originals
        assert not (tmp_path / "unused").exists()

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(copied_b))
        app.saved_zip_button.invoke()
        wait_until_idle(root, app)
        assert app.result == second
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_desktop_exports_comparison_from_a_verified_bundle(tmp_path, monkeypatch):
    a, b = tmp_path / "Design A", tmp_path / "Design B"
    first = execute_run(build_request(FormValues()), a, None)
    execute_run(build_request(FormValues(topology="High-pass", mode="Simulate R/C")), b, None)
    source_a, source_b = a / "bundle.zip", b / "bundle.zip"
    report, bundle = tmp_path / "comparison.json", tmp_path / "portable comparison.zip"
    settings = {"frequency_band_hz": (1000.1, 1000.2), "max_phase_difference_deg": 0}
    recorded = response_comparison.write_response_comparison(source_a, source_b, report, output_format="json", **settings)
    assert recorded["difference_assessment"]["status"] == "outside_limits"
    assert response_bundle.write_response_bundle(report, source_a, source_b, bundle)["status"] == "comparison_matches"
    edited = tmp_path / "edited.zip"
    with ZipFile(bundle) as source, ZipFile(edited, "w") as damaged:
        damaged.writestr("comparison.json",
                         json.dumps({**recorded, "difference_samples": recorded["difference_samples"] + 1}))
        for entry in ("design-a.zip", "design-b.zip"):
            damaged.writestr(entry, source.read(entry))
    before = {path: path.read_bytes() for path in (source_a, source_b, bundle, edited, report)}

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected simulator or native dialog")

    monkeypatch.setattr(model, "Ngspice", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "unused")
        menu, submenu = app.response_compare_menu, app.response_bundle_comparison_menu
        label = "Export comparison from bundle"
        assert app.result is None and menu.entrycget(label, "state") == "normal"
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: "")
        monkeypatch.setattr(filedialog, "asksaveasfilename", forbidden)
        submenu.invoke("Difference table (CSV)…")
        assert not app.controller.busy
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(bundle))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: "")
        submenu.invoke("Response overlay (PNG)…")
        assert not app.controller.busy
        wrong = tmp_path / "wrong extension.txt"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(wrong))
        submenu.invoke("Difference chart (PNG)…")
        assert ".png filename" in app.response_save_label.cget("text") and not wrong.exists()

        def export(option, source, output):
            def choose(**options):
                assert options["title"] == "Choose a comparison bundle"
                return str(source)

            def destination(**options):
                suffix = output.suffix.lower()
                assert options["defaultextension"] == suffix and options["confirmoverwrite"] is False
                assert options["filetypes"][0][1] == f"*{suffix}"
                return str(output)

            with monkeypatch.context() as fixture:
                fixture.setattr(filedialog, "askopenfilename", choose)
                fixture.setattr(filedialog, "asksaveasfilename", destination)
                submenu.invoke(option)
                assert app.controller.busy and menu.entrycget(label, "state") == "disabled"
                fixture.setattr(filedialog, "askopenfilename", forbidden)
                app.export_response_from_bundle("csv")
                wait_until_idle(root, app)
            assert menu.entrycget(label, "state") == "normal"
            return app.response_save_label.cget("text")

        formats = (("Difference table (CSV)…", "csv", ".csv"),
                   ("Response overlay (PNG)…", "png", ".png"),
                   ("Difference chart (PNG)…", "difference-png", ".png"),
                   ("Original report (JSON)…", "json", ".json"),
                   ("Shareable report (HTML)…", "html", ".html"))
        for index, (option, output_format, suffix) in enumerate(formats):
            if index == 1:
                monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(source_a))
                app.saved_zip_button.invoke()
                wait_until_idle(root, app)
                assert app.result == first
                app.axes[0].set_xlim(45, 6000)
            state = (app.result, app.output, app.status.get(), app.saved.get())
            traces = [tuple(axis.lines) for axis in app.axes]
            limits = [axis.get_xlim() for axis in app.axes]
            saved = tmp_path / f"saved-{output_format}{suffix}"
            expected = report
            if output_format == "html":
                expected = tmp_path / "expected.html"
                command = ["response-bundle-export", "--bundle", str(bundle), "--format", "html", "--output", str(expected)]
                assert main(command) == 0
            elif output_format != "json":
                expected = tmp_path / f"expected-{output_format}{suffix}"
                response_comparison.write_response_comparison(source_a, source_b, expected, output_format=output_format,
                                                              **settings)
            message = export(option, bundle, saved)
            assert f"Saved comparison to {saved.name}" in message and "Frequency band 1000.1–1000.2 Hz" in message
            assert "Outside limits" in message and "The recalculated results match the report." in message
            assert saved.read_bytes() == expected.read_bytes()
            assert app.response_comparison_output == saved
            assert (app.result, app.output, app.status.get(), app.saved.get()) == state
            assert [tuple(axis.lines) for axis in app.axes] == traces and [axis.get_xlim() for axis in app.axes] == limits
        rejected = tmp_path / "rejected.html"
        assert "Differences in sample count." in export(formats[-1][0], edited, rejected)
        assert not rejected.exists() and app.response_comparison_output == saved
        assert "already exists" in export(formats[-1][0], bundle, saved)
        assert saved.read_bytes() == expected.read_bytes()
        assert [tuple(axis.lines) for axis in app.axes] == traces and [axis.get_xlim() for axis in app.axes] == limits
        opened = []
        monkeypatch.setattr(desktop, "_open_path", opened.append)
        menu.invoke("Open last response comparison")
        assert opened == [saved]
        assert before == {path: path.read_bytes() for path in before}
        assert not (tmp_path / "unused").exists()
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()


def test_export_uses_the_same_worker_and_preserves_the_previous_design(tmp_path, monkeypatch):
    simulator = Ngspice()
    repo = Path(__file__).resolve().parents[2]
    spec = DesignSpec.model_validate_json((repo / "examples/fixed-target.json").read_bytes())
    source = tmp_path / "مقایسه ذخیره شده"
    compare(spec, simulator, seed=42, output=source)
    output = tmp_path / "گزارش مقایسه.html"
    expected = tmp_path / "offline.html"
    comparison_report.write_comparison_report(source, expected)

    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "desktop run", executable=simulator.info.executable)
        opened = []
        monkeypatch.setattr(desktop, "_open_path", opened.append, raising=False)
        assert str(app.open_report_button.cget("state")) == "disabled"
        app.run_button.invoke()
        wait_until_idle(root, app)
        assert app.result.status == "passed" and app.result.simulator_calls == 1
        app.open_button.invoke()
        assert opened == [app.output]
        opened.clear()
        design_state = (app.result, app.output, app.status.get(), app.saved.get())
        metrics = {key: var.get() for key, var in app.metrics.items()}

        def forbidden_simulator(*args):
            raise AssertionError("An offline comparison export does not start ngspice")

        monkeypatch.setattr(model, "Ngspice", forbidden_simulator)
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(source))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: "")
        app.comparison_button.invoke()
        assert not app.controller.busy and not app.comparison_notice.get() and not output.exists()

        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(output))
        entered, release = Event(), Event()
        actual_writer = comparison_report.write_comparison_report

        def hold_export(comparison, destination):
            entered.set()
            assert release.wait(8)
            actual_writer(comparison, destination)

        with monkeypatch.context() as fixture:
            fixture.setattr(comparison_report, "write_comparison_report", hold_export)
            try:
                app.comparison_button.invoke()
                assert entered.wait(5) and app.controller.busy
                assert str(app.comparison_button.cget("state")) == "disabled"
                assert str(app.open_report_button.cget("state")) == "disabled"
                assert str(app.run_button.cget("state")) == "disabled"
                app.run_button.invoke()
                app.comparison_button.invoke()
            finally:
                release.set()
            wait_until_idle(root, app)

        assert output.read_bytes() == expected.read_bytes()
        assert app.comparison_notice.get() == f"Comparison saved to {output}"
        assert not opened
        app.open_report_button.invoke()
        assert opened == [output]
        assert (app.result, app.output, app.status.get(), app.saved.get()) == design_state
        assert {key: var.get() for key, var in app.metrics.items()} == metrics

        app.comparison_button.invoke()
        wait_until_idle(root, app)
        assert "output already exists" in app.comparison_notice.get()
        app.open_report_button.invoke()
        assert opened == [output, output]
        assert output.read_bytes() == expected.read_bytes()
        assert (app.result, app.output, app.status.get(), app.saved.get()) == design_state
        assert str(app.run_button.cget("state")) == str(app.comparison_button.cget("state")) == "normal"

        damaged = tmp_path / "damaged comparison"
        copytree(source, damaged)
        raw = Path("grid/evaluations/call-0001/stdout.log")
        (damaged / raw).write_text("no AC data", encoding="utf-8")
        retry_output = tmp_path / "retry.html"
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(damaged))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(retry_output))
        app.comparison_button.invoke()
        wait_until_idle(root, app)
        assert raw.as_posix() in app.comparison_notice.get()
        assert not retry_output.exists()

        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(source))
        app.comparison_button.invoke()
        wait_until_idle(root, app)
        assert retry_output.read_bytes() == expected.read_bytes()
        assert (app.result, app.output, app.status.get(), app.saved.get()) == design_state

        recovered_output = tmp_path / "recovered.html"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(recovered_output))
        temporary_file = artifacts.NamedTemporaryFile

        @contextmanager
        def failed_close(*args, **kwargs):
            with temporary_file(*args, **kwargs) as stream:
                yield stream
            raise OSError("controlled storage failure")

        with monkeypatch.context() as fault:
            fault.setattr(artifacts, "NamedTemporaryFile", failed_close)
            app.comparison_button.invoke()
            wait_until_idle(root, app)
        assert "controlled storage failure" in app.comparison_notice.get()
        assert not recovered_output.exists()
        assert not list(tmp_path.glob(".circuforge-report-*.tmp"))

        app.comparison_button.invoke()
        wait_until_idle(root, app)
        assert recovered_output.read_bytes() == expected.read_bytes()
        assert (app.result, app.output, app.status.get(), app.saved.get()) == design_state

        def unavailable_handler(path):
            assert path == recovered_output
            raise OSError("controlled handler failure")

        with monkeypatch.context() as fault:
            fault.setattr(desktop, "_open_path", unavailable_handler)
            app.open_report_button.invoke()
        assert "controlled handler failure" in app.comparison_notice.get()
        assert str(app.open_report_button.cget("state")) == "normal"
        app.open_report_button.invoke()
        assert opened == [output, output, recovered_output]

        recovered_output.unlink()
        app.open_report_button.invoke()
        assert opened == [output, output, recovered_output]
        assert "no longer available" in app.comparison_notice.get()
        assert str(app.open_report_button.cget("state")) == "disabled"
        assert (app.result, app.output, app.status.get(), app.saved.get()) == design_state
    finally:
        root.destroy()
