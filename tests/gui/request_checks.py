"""Verify request file round trips with the application's withdrawn widgets."""
from pathlib import Path
import time
import tkinter as tk

from circuforge.application import load_request
from circuforge.desktop.app import DesktopApp, filedialog
from circuforge.desktop.model import FormValues, build_request
from circuforge.evaluation.design_acceptance import audit_design
from circuforge.simulation.ngspice import Ngspice


def test_load_save_run_and_edit_a_saved_request(tmp_path, monkeypatch):
    initial = build_request(FormValues(topology="High-pass", mode="Simulate R/C", target_hz="1591.55"))
    spec = initial.spec.model_copy(update={"sweep": initial.spec.sweep.model_copy(update={"points_per_decade": 90}),
                                           "source_amplitude_v": 1.75, "timeout_s": 1.75})
    request = initial.model_copy(update={"spec": spec, "seed": 13})
    source = tmp_path / "درخواست مدار.json"
    source.write_text(request.model_dump_json(), encoding="utf-8")
    original = source.read_bytes()
    output = tmp_path / "saved request.json"
    simulator = Ngspice()

    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "runs", executable=simulator.info.executable)
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(source))
        app.load_request_button.invoke()
        assert app.loaded_request == request
        assert app.variables["topology"].get() == "High-pass"
        assert app.variables["mode"].get() == "Simulate R/C"
        assert app.variables["target_hz"].get() == "1591.55"
        assert not app.controller.busy and not (tmp_path / "runs").exists()

        bad = tmp_path / "invalid.json"
        bad.write_text("{", encoding="utf-8")
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(bad))
        app.load_request_button.invoke()
        assert app.loaded_request == request and "Could not load" in app.request_notice.get()

        app.output_root.set(str(tmp_path / "measured runs"))
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(output))
        app.save_request_button.invoke()
        assert load_request(output) == request
        app.save_request_button.invoke()
        assert load_request(output) == request and "already exists" in app.request_notice.get()

        app.run_button.invoke()
        assert app.controller.busy
        assert str(app.load_request_button.cget("state")) == str(app.save_request_button.cget("state")) == "disabled"
        deadline = time.monotonic() + 20
        while app.controller.busy and time.monotonic() < deadline:
            root.update()
            assert root.state() == "withdrawn" and not root.winfo_ismapped()
            time.sleep(.01)
        assert not app.controller.busy and app.result is not None
        assert app.result == audit_design(app.output, request)
        assert app.result.status == "passed" and app.result.simulator_calls == 1
        assert load_request(app.output / "request.json") == request
        assert str(app.load_request_button.cget("state")) == str(app.save_request_button.cget("state")) == "normal"

        app.variables["target_hz"].set("1650")
        assert app.loaded_request is None and "form's sweep" in app.request_notice.get()
        assert app.status.get().startswith("Settings changed")
        edited = tmp_path / "edited.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(edited))
        app.save_request_button.invoke()
        assert load_request(edited) == build_request(FormValues(topology="High-pass", mode="Simulate R/C", target_hz="1650"))
        assert source.read_bytes() == original
    finally:
        root.destroy()
