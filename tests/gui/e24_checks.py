"""Exercise the E24 selector and saved-result round trip with withdrawn Tk."""
import time
import tkinter as tk

from circuforge.desktop.app import DesktopApp, filedialog
from circuforge.evaluation.design_acceptance import audit_design


def test_e24_selector_measures_and_restores_the_nominal_pair(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "designs")
        for key, value in {"r_min_ohm": "1000", "r_max_ohm": "1000", "c_min_nf": "62", "c_max_nf": "75"}.items():
            app.variables[key].set(value)
        assert app.variables["value_policy"].get() == "Continuous"
        app.value_policy_control.current(1)
        assert app.variables["value_policy"].get() == "E24"

        def settle():
            deadline = time.monotonic() + 20
            while app.controller.busy and time.monotonic() < deadline:
                root.update()
                assert root.state() == "withdrawn" and not root.winfo_ismapped()
                time.sleep(.01)
            assert not app.controller.busy

        app.run_button.invoke()
        assert app.controller.busy and str(app.value_policy_control.cget("state")) == "disabled"
        settle()
        measured = audit_design(app.output, app.result.request)
        assert measured == app.result and measured.status == "target_missed"
        assert measured.request.spec.value_policy == "e24" and measured.simulator_calls == 1
        assert measured.best.candidate.resistance_ohm == 1000
        assert measured.best.candidate.capacitance_f == 68e-9
        assert "Nominal E24" in app.details.get()
        archive = app.output / "bundle.zip"
        app.value_policy_control.current(0)
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(archive))
        app.saved_zip_button.invoke()
        settle()
        assert app.variables["value_policy"].get() == "Continuous"
        app.reuse_request_button.invoke()
        assert app.variables["value_policy"].get() == "E24" and app.loaded_request == measured.request
        assert app.result == measured and app.status.get().startswith("TARGET MISSED")
        assert len(list((tmp_path / "designs").iterdir())) == 1
    finally:
        root.destroy()
