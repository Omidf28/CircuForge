"""Exercise the tolerance panel with a real result and a withdrawn Tk root."""
import csv
import json
import time
import tkinter as tk

from matplotlib.backend_bases import MouseButton, MouseEvent
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from circuforge.desktop.app import DesktopApp, filedialog
from circuforge.domain.tolerance import ComponentTolerances
from circuforge.evaluation.design_acceptance import audit_design
from circuforge.evaluation.tolerance_report import tolerance_budget, tolerance_report


def test_tolerance_panel_uses_measured_request_and_preserves_saved_files(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "runs")
        assert app.response_save_button.instate(["disabled"])
        assert app.tolerance_button.instate(["disabled"])
        assert app.tolerance_save_button.instate(["disabled"])
        assert not app.tolerance_panel.winfo_manager()
        app.variables["mode"].set("Simulate R/C")
        app.variables["source_impedance_ohm"].set("1000")
        app.variables["load_ohm"].set("1000")
        app.variables["target_hz"].set("2387.32414637843")

        def settle():
            deadline = time.monotonic() + 20
            while app.controller.busy and time.monotonic() < deadline:
                root.update()
                assert root.state() == "withdrawn" and not root.winfo_ismapped()
                time.sleep(.01)
            assert not app.controller.busy

        app.run_button.invoke()
        assert app.controller.busy and app.tolerance_button.instate(["disabled"])
        assert app.response_save_button.instate(["disabled"])
        settle()
        original = audit_design(app.output, app.result.request)
        assert original.status == "passed" and original.simulator_calls == 1
        base_legend = [entry.get_text() for entry in app.axes[0].get_legend().get_texts()]
        base_limits = [(axis.get_xlim(), axis.get_ylim()) for axis in app.axes]
        assert not app._tolerance_bands
        original_output = app.output
        archive = original_output / "bundle.zip"
        saved_bytes = {path: path.read_bytes() for path in (archive, original_output / "report.json")}
        response_bytes = (original_output / "response.csv").read_bytes()
        response_file = tmp_path / "response copy.csv"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(response_file))
        assert app.response_save_button.instate(["!disabled"])
        app.response_save_button.invoke()
        assert response_file.read_bytes() == response_bytes
        assert app.response_save_label.cget("text") == f"Saved {len(original.waveform.frequency_hz)} samples to {response_file.name}"
        app.response_save_button.invoke()
        assert "already exists" in app.response_save_label.cget("text")
        assert response_file.read_bytes() == response_bytes
        chart_file = tmp_path / "response chart.PNG"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(chart_file))
        app.response_save_button.invoke()
        assert chart_file.read_bytes() == (original_output / "response.png").read_bytes()
        assert app.response_save_label.cget("text") == f"Saved response chart to {chart_file.name}"
        unsupported = tmp_path / "response.txt"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(unsupported))
        app.response_save_button.invoke()
        assert not unsupported.exists() and "Use a .csv or .png filename." in app.response_save_label.cget("text")
        expected = tolerance_report(archive, ComponentTolerances(resistance_fraction=.01, capacitance_fraction=.05))
        predicted = expected["predicted_cutoff_range_hz"]
        target = expected["target_range_hz"]
        expected_text = (
            f"Predicted cutoff: {predicted['minimum']:,.6g}–{predicted['maximum']:,.6g} Hz\n"
            f"Saved target: {target['minimum']:,.6g}–{target['maximum']:,.6g} Hz"
        )

        def unexpected_run(*args, **kwargs):
            raise AssertionError("The tolerance panel attempted to start a simulation")

        monkeypatch.setattr(app.controller, "start", unexpected_run)
        app.tolerance_button.invoke()

        def assert_bands(report):
            assert [(axis.get_xlim(), axis.get_ylim()) for axis in app.axes] == base_limits
            assert [entry.get_text() for entry in app.axes[0].get_legend().get_texts()] == (
                base_legend + ["Target interval", "Predicted cutoff range"]
            )
            assert len(app._tolerance_bands) == 4
            for axis, bands in zip(app.axes, (app._tolerance_bands[:2], app._tolerance_bands[2:])):
                for band, key in zip(bands, ("target_range_hz", "predicted_cutoff_range_hz")):
                    interval = report[key]
                    low, high = interval["minimum"], interval["maximum"]
                    assert band.axes is axis
                    assert band.get_clip_on()
                    if low == high:
                        assert isinstance(band, Line2D)
                        assert list(band.get_xdata()) == [low, high]
                    else:
                        assert isinstance(band, Rectangle)
                        assert band.get_x() == low and band.get_width() == high - low

        assert_bands(expected)
        assert expected_text in app.tolerance_notice.get()
        assert "Partly within target" in app.tolerance_notice.get()
        assert "No new simulator calls" in app.tolerance_notice.get()
        assert "Even 0% C tolerance exceeds the target range at this R tolerance." in app.tolerance_notice.get()
        assert "Even 0% R tolerance exceeds the target range at this C tolerance." in app.tolerance_notice.get()
        equal_text = "Equal R and C tolerance limit: about ±0.085636% each"
        assert equal_text in app.tolerance_notice.get()
        assert app.tolerance_save_button.instate(["!disabled"])
        assert app.tradeoff_canvas is None
        app.tradeoff_button.invoke()
        assert app.tradeoff_canvas.get_tk_widget().winfo_manager() == "pack"
        assert not app.canvas.get_tk_widget().winfo_manager()
        tradeoff_axis = app.tradeoff_canvas.figure.axes[0]
        rows = tolerance_budget(archive, ComponentTolerances(resistance_fraction=.01, capacitance_fraction=.05),
                                tradeoff_samples=51)["component_tolerance_tradeoff"]
        boundary, = tradeoff_axis.lines
        assert list(boundary.get_xdata()) == [100 * row["resistance_fraction"] for row in rows]
        assert list(boundary.get_ydata()) == [100 * row["maximum_capacitance_fraction"] for row in rows]
        marker = tradeoff_axis.collections[-1]
        assert marker.get_label() == "Selected pair exceeds target" and marker.get_offsets().tolist() == [[1., 5.]]

        def click_tradeoff(r, c, button=MouseButton.LEFT):
            canvas = app.tradeoff_canvas
            canvas.draw()
            x, y = tradeoff_axis.transData.transform((r, c))
            event = MouseEvent("button_press_event", canvas, x, y, button=button)
            canvas.callbacks.process(event.name, event)

        original_limits = tradeoff_axis.get_xlim(), tradeoff_axis.get_ylim()
        click_tradeoff(.02, .03, MouseButton.RIGHT)
        click_tradeoff(-.2, .03)
        legend_box = tradeoff_axis.get_legend().get_window_extent()
        event = MouseEvent("button_press_event", app.tradeoff_canvas,
                           (legend_box.x0 + legend_box.x1) / 2, (legend_box.y0 + legend_box.y1) / 2,
                           button=MouseButton.LEFT)
        app.tradeoff_canvas.callbacks.process(event.name, event)
        assert (app.tolerance_r.get(), app.tolerance_c.get()) == ("1", "5")
        click_tradeoff(.02, .03)
        assert (app.tolerance_r.get(), app.tolerance_c.get()) == ("0.02", "0.03")
        assert (tradeoff_axis.get_xlim(), tradeoff_axis.get_ylim()) == original_limits
        assert tradeoff_axis.collections[-1].get_label() == "Selected pair fits"
        selected_tolerances = ComponentTolerances(resistance_fraction=.0002, capacitance_fraction=.0003)
        assert app._tolerance_report == tolerance_report(archive, selected_tolerances)
        click_tradeoff(.45, 2.)
        assert tradeoff_axis.collections[-1].get_label() == "Selected pair exceeds target"
        assert (app.tolerance_r.get(), app.tolerance_c.get()) == ("0.45", "2")
        tradeoff_axis.set_xlim(0, 25)
        click_tradeoff(21., 1.)
        assert (app.tolerance_r.get(), app.tolerance_c.get()) == ("0.45", "2")
        app.tolerance_r.set("1")
        app.tolerance_c.set("5")

        destination = ""
        selections = []

        def choose_export(**kwargs):
            selections.append(kwargs)
            return str(destination)

        monkeypatch.setattr(filedialog, "asksaveasfilename", choose_export)
        app.tolerance_save_button.invoke()
        assert len(selections) == 1 and not app.tolerance_save_label.winfo_manager()
        for invalid in ("", "abc", "nan", "inf", "-1", "20.1"):
            app.tolerance_r.set(invalid)
            assert app.tolerance_notice.get() == "Enter an R and C tolerance from 0% to 20%."
            assert app.tolerance_save_button.instate(["disabled"])
            assert not app._tolerance_bands
            assert all(not item.get_label().startswith("Selected pair") for item in tradeoff_axis.collections)
            assert len(tradeoff_axis.lines) == 1
            assert [entry.get_text() for entry in app.axes[0].get_legend().get_texts()] == base_legend
            app.tolerance_save_button.invoke()
        assert len(selections) == 1
        assert app.tradeoff_save_button.instate(["!disabled"])
        destination = tmp_path / "tradeoff with spaces.csv"
        app.tradeoff_save_button.invoke()
        with destination.open(newline="", encoding="utf-8") as stream:
            reader = csv.reader(stream)
            assert next(reader) == ["resistance_percent", "maximum_capacitance_percent"]
            assert [tuple(map(float, row)) for row in reader] == [
                (100 * row["resistance_fraction"], 100 * row["maximum_capacitance_fraction"]) for row in rows
            ]
        assert app.tolerance_save_label.cget("text") == f"Saved {destination.name}"
        contents = destination.read_bytes()
        app.tradeoff_save_button.invoke()
        assert "already exists" in app.tolerance_save_label.cget("text")
        assert destination.read_bytes() == contents
        app.tolerance_r.set("20")
        assert "Predicted cutoff" in app.tolerance_notice.get()
        app.tolerance_r.set("0")
        assert "C tolerance limit at this R: about ±0.0999%" in app.tolerance_notice.get()
        app.tolerance_c.set("0")
        assert "Fully within target" in app.tolerance_notice.get()
        assert "C tolerance limit at this R: about ±0.0999%" in app.tolerance_notice.get()
        assert "R tolerance limit at this C: about ±0.59821%" in app.tolerance_notice.get()
        assert equal_text in app.tolerance_notice.get()
        marker = tradeoff_axis.collections[-1]
        assert marker.get_label() == "Selected pair fits" and marker.get_offsets().tolist() == [[0., 0.]]
        app.tradeoff_button.invoke()
        assert app.canvas.get_tk_widget().winfo_manager() == "pack"
        assert not app.tradeoff_canvas.get_tk_widget().winfo_manager()
        assert app.tradeoff_save_button.instate(["disabled"]) and not app.tradeoff_save_button.winfo_manager()
        click_tradeoff(.02, .03)
        assert (app.tolerance_r.get(), app.tolerance_c.get()) == ("0", "0")
        assert_bands(tolerance_report(archive, ComponentTolerances(resistance_fraction=0, capacitance_fraction=0)))

        app.tolerance_r.set("1")
        app.tolerance_c.set("5")
        app.variables["target_hz"].set("9876")
        assert expected_text in app.tolerance_notice.get()
        destination = tmp_path / "preview with spaces.json"
        app.tolerance_save_button.invoke()
        assert json.loads(destination.read_bytes()) == expected
        assert destination.read_bytes() == (json.dumps(expected, indent=2, allow_nan=False) + "\n").encode()
        assert app.tolerance_save_label.cget("text") == f"Saved {destination.name}"
        assert "Predicted cutoff" in app.tolerance_notice.get()

        destination = original_output / "report.json"
        app.tolerance_save_button.invoke()
        assert "already exists" in app.tolerance_save_label.cget("text")
        assert destination.read_bytes() == saved_bytes[destination]
        destination = tmp_path / "missing" / "report.json"
        app.tolerance_save_button.invoke()
        assert "Could not save tolerance report" in app.tolerance_save_label.cget("text")
        assert not destination.parent.exists()

        monkeypatch.setattr(filedialog, "askopenfilename", lambda **kwargs: str(archive))
        app.saved_zip_button.invoke()
        assert app.tolerance_button.instate(["disabled"])
        assert app.tolerance_save_button.instate(["disabled"])
        assert app.response_save_button.instate(["disabled"])
        settle()
        assert app.result == original
        assert not app.response_save_label.winfo_manager()
        with monkeypatch.context() as dialogs:
            dialogs.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(tmp_path / "ZIP response.csv"))
            app.response_save_button.invoke()
            assert (tmp_path / "ZIP response.csv").read_bytes() == response_bytes
        assert app.metrics["calls"].get() == "1"
        assert app.status.get() == "PASSED — measured target met"
        assert expected_text in app.tolerance_notice.get()
        assert_bands(expected)
        assert not app.tolerance_save_label.winfo_manager()
        app.tolerance_r.set("20")
        app.tolerance_c.set("0")
        destination = tmp_path / "reopened.json"
        app.tolerance_save_button.invoke()
        updated = tolerance_report(archive, ComponentTolerances(resistance_fraction=.2, capacitance_fraction=0))
        assert json.loads(destination.read_bytes()) == updated
        assert_bands(updated)
        app.tradeoff_button.invoke()
        assert app.tradeoff_canvas.get_tk_widget().winfo_manager() == "pack"
        old_bands = tuple(app._tolerance_bands)
        assert not list(tmp_path.rglob(".circuforge-tolerances-*.tmp"))
        app.tolerance_button.invoke()
        assert app.tolerance_save_button.instate(["disabled"])
        assert not app.tolerance_panel.winfo_manager() and not app.tolerance_notice.get()
        assert not app.tradeoff_button.winfo_manager() and not app.tradeoff_canvas.get_tk_widget().winfo_manager()
        assert app.canvas.get_tk_widget().winfo_manager() == "pack"
        assert not app._tolerance_bands
        assert all(artist not in axis.get_children() for artist in old_bands for axis in app.axes)
        assert [entry.get_text() for entry in app.axes[0].get_legend().get_texts()] == base_legend
        assert list((tmp_path / "runs").iterdir()) == [original_output]
        assert all(path.read_bytes() == data for path, data in saved_bytes.items())
    finally:
        root.update_idletasks()
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()
