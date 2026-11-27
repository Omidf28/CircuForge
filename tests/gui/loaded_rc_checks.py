"""Check the manual source/load controls and saved request with withdrawn Tk."""
import time
import tkinter as tk

from circuforge.desktop.app import DesktopApp, filedialog
from circuforge.evaluation.design_acceptance import audit_design


def test_desktop_loaded_rc_measures_and_restores_exact_settings(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "runs")
        for key, value in {"mode": "Simulate R/C", "source_impedance_ohm": "1000", "load_ohm": "1000",
                           "target_hz": "2387.32414637843"}.items():
            app.variables[key].set(value)

        def settle():
            deadline = time.monotonic() + 20
            while app.controller.busy and time.monotonic() < deadline:
                root.update()
                assert root.state() == "withdrawn" and not root.winfo_ismapped()
                time.sleep(.01)
            assert not app.controller.busy

        app.run_button.invoke()
        assert app.controller.busy
        settle()
        assert app.result is not None, app.details.get()
        original = audit_design(app.output, app.result.request)
        assert original == app.result and original.status == "passed"
        assert original.simulator_calls == 1 and original.request.spec.has_external_resistance
        assert "reference passband -9.54 dB" in app.details.get()
        archive = app.output / "bundle.zip"

        app.variables["source_impedance_ohm"].set("0")
        app.variables["load_ohm"].set("")
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **kwargs: str(archive))
        app.saved_zip_button.invoke()
        settle()
        assert app.variables["load_ohm"].get() == ""
        app.reuse_request_button.invoke()
        assert app.result == original and app.loaded_request == original.request
        assert app.variables["source_impedance_ohm"].get() == app.variables["load_ohm"].get() == "1000"
        assert len(list((tmp_path / "runs").iterdir())) == 1

        app.variables["mode"].set("Analytic design")
        app.run_button.invoke()
        assert app.controller.busy
        settle()
        designed = audit_design(app.output, app.result.request)
        assert designed.status == "passed" and designed.simulator_calls == 1
        assert designed.request.method == "analytic_rc"
        assert designed.request.spec.source_impedance_ohm == designed.request.spec.load == 1000
    finally:
        root.destroy()
