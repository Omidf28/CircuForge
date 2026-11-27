"""Exercise the tolerance panel with a real result and a withdrawn Tk root."""
import time
import tkinter as tk

from circuforge.desktop.app import DesktopApp, filedialog
from circuforge.domain.tolerance import ComponentTolerances
from circuforge.evaluation.design_acceptance import audit_design
from circuforge.evaluation.tolerance_report import tolerance_report


def test_tolerance_panel_uses_measured_request_and_preserves_saved_files(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "runs")
        assert app.tolerance_button.instate(["disabled"])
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
        settle()
        original = audit_design(app.output, app.result.request)
        assert original.status == "passed" and original.simulator_calls == 1
        original_output = app.output
        archive = original_output / "bundle.zip"
        saved_bytes = {path: path.read_bytes() for path in (archive, original_output / "report.json")}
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
        assert expected_text in app.tolerance_notice.get()
        assert "Partly within target" in app.tolerance_notice.get()
        assert "No new simulator calls" in app.tolerance_notice.get()
        for invalid in ("", "abc", "nan", "inf", "-1", "20.1"):
            app.tolerance_r.set(invalid)
            assert app.tolerance_notice.get() == "Enter an R and C tolerance from 0% to 20%."
        app.tolerance_r.set("20")
        assert "Predicted cutoff" in app.tolerance_notice.get()
        app.tolerance_r.set("0")
        app.tolerance_c.set("0")
        assert "Fully within target" in app.tolerance_notice.get()

        app.tolerance_r.set("1")
        app.tolerance_c.set("5")
        app.variables["target_hz"].set("9876")
        assert expected_text in app.tolerance_notice.get()
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **kwargs: str(archive))
        app.saved_zip_button.invoke()
        assert app.tolerance_button.instate(["disabled"])
        settle()
        assert app.result == original
        assert app.metrics["calls"].get() == "1"
        assert app.status.get() == "PASSED — measured target met"
        assert expected_text in app.tolerance_notice.get()
        app.tolerance_button.invoke()
        assert not app.tolerance_panel.winfo_manager() and not app.tolerance_notice.get()
        assert list((tmp_path / "runs").iterdir()) == [original_output]
        assert all(path.read_bytes() == data for path, data in saved_bytes.items())
    finally:
        for callback in root.tk.splitlist(root.tk.call("after", "info")):
            root.after_cancel(callback)
        root.destroy()
