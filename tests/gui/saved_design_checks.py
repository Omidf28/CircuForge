"""Open and recover saved designs with withdrawn widgets."""
from hashlib import sha256
from shutil import copytree
import time
import tkinter as tk

from circuforge.application import load_request, run_design
from circuforge.contracts import DesignRequest
from circuforge.desktop import app as desktop, model
from circuforge.desktop.app import DesktopApp, filedialog
from circuforge.desktop.model import FormValues, build_request, execute_run


def test_open_saved_design_keeps_target_miss_form_and_previous_result(tmp_path, monkeypatch):
    source = tmp_path / "طراحی ذخیره‌شده"
    request_data = build_request(FormValues(topology="High-pass", mode="Simulate R/C")).model_dump()
    request_data["spec"].update(
        source_amplitude_v=0.375,
        timeout_s=1.75,
        sweep={"start_hz": 41.0, "stop_hz": 36800.0, "points_per_decade": 71},
    )
    request_data["seed"] = 17
    request = DesignRequest.model_validate(request_data)
    saved = execute_run(request, source, None)
    assert saved.status == "target_missed"
    original = {p.relative_to(source): sha256(p.read_bytes()).digest() for p in source.rglob("*") if p.is_file()}
    damaged = tmp_path / "damaged design"
    copytree(source, damaged)
    (damaged / "response.csv").write_text("no response", encoding="utf-8")
    cli_source = tmp_path / "grid design"
    cli_request = build_request(FormValues()).model_copy(update={"method": "grid"})
    cli_result = run_design(cli_request, model.Ngspice(None), cli_source)
    assert cli_result.waveform is not None

    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "runs")
        assert str(app.reuse_request_button.cget("state")) == "disabled"
        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(source))

        def settle():
            deadline = time.monotonic() + 20
            while app.controller.busy and time.monotonic() < deadline:
                root.update()
                assert root.state() == "withdrawn" and not root.winfo_ismapped()
                time.sleep(.01)
            assert not app.controller.busy

        def forbidden(*args):
            raise AssertionError("saved design opened the simulator")

        simulator = model.Ngspice
        monkeypatch.setattr(model, "Ngspice", forbidden)
        form = {name: value.get() for name, value in app.variables.items()}
        app.saved_design_button.invoke()
        assert app.controller.busy and str(app.run_button.cget("state")) == "disabled"
        assert str(app.reuse_request_button.cget("state")) == "disabled"
        settle()
        assert app.result == saved and app.output == source
        assert app.filter_page.winfo_manager() == "pack"
        app.home_button.invoke()
        assert app.filter_button.cget("text") == "Return to filter"
        app.filter_button.invoke()
        assert app.result == saved and app.output == source and not app.controller.busy
        assert all(axis.get_xscale() == "log" and axis.get_xlim()[0] > 0 for axis in app.axes)
        line = app.axes[0].lines[0]
        app.axes[0].set_xlim(45., 7800.)
        limits = app.axes[0].get_xlim()
        for _ in range(2):
            app.theme_button.invoke()
            app.canvas.draw()
            assert app.axes[0].get_xlim() == limits
            assert app.axes[0].lines[0] is line
            assert line.get_color() == app.theme.colors.accent
            assert app.result == saved and app.output == source
        assert app.status.get().startswith("TARGET MISSED") and "No new simulator calls" in app.details.get()
        assert app.metrics["calls"].get() == "1"
        assert all(axis.lines for axis in app.axes)
        assert {name: value.get() for name, value in app.variables.items()} == form
        assert str(app.reuse_request_button.cget("state")) == "normal"
        app.reuse_request_button.invoke()
        assert app.loaded_request == request
        assert app.variables["topology"].get() == "High-pass"
        assert app.variables["mode"].get() == "Simulate R/C"
        assert app.status.get().startswith("TARGET MISSED")
        app.variables["target_hz"].set("3000")
        assert app.loaded_request is None and app.status.get().startswith("Settings changed")
        app.reuse_request_button.invoke()
        assert app.loaded_request == request and app.status.get().startswith("TARGET MISSED")
        assert str(app.open_button.cget("text")) == "Open results folder"
        assert not (tmp_path / "runs").exists()

        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(damaged))
        app.saved_design_button.invoke()
        settle()
        assert "Could not open" in app.details.get() and "previous design" in app.details.get()
        assert app.result == saved and app.output == source
        assert app.status.get().startswith("TARGET MISSED") and all(axis.lines for axis in app.axes)
        assert original == {p.relative_to(source): sha256(p.read_bytes()).digest()
                            for p in source.rglob("*") if p.is_file()}

        bundle = tmp_path / "آرشیو طراحی.zip"
        bundle_data = (source / "bundle.zip").read_bytes()
        bundle.write_bytes(bundle_data)
        app.variables["topology"].set("Low-pass")
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(bundle))
        app.saved_zip_button.invoke()
        assert app.controller.busy and str(app.saved_design_button.cget("state")) == "disabled"
        settle()
        assert app.result == saved and app.output == bundle
        assert "Opened design ZIP" in app.saved.get() and all(axis.lines for axis in app.axes)
        assert str(app.open_button.cget("text")) == "Open ZIP folder"
        assert app.loaded_request is None and app.variables["topology"].get() == "Low-pass"
        lines = [axis.lines[0] for axis in app.axes]
        opened = []
        monkeypatch.setattr(desktop, "_open_path", opened.append)
        app.open_button.invoke()
        assert opened == [bundle.parent] and bundle.read_bytes() == bundle_data

        invalid_bundle = tmp_path / "invalid.zip"
        invalid_bundle.write_bytes(b"invalid archive")
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(invalid_bundle))
        app.saved_zip_button.invoke()
        settle()
        assert "Could not open" in app.details.get()
        assert app.output == bundle and app.result == saved and all(axis.lines for axis in app.axes)
        app.reuse_request_button.invoke()
        assert app.loaded_request == request and app.status.get().startswith("TARGET MISSED")
        assert [axis.lines[0] for axis in app.axes] == lines
        assert app.output == bundle and str(app.open_button.cget("text")) == "Open ZIP folder"
        exported_request = tmp_path / "restored request.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(exported_request))
        app.save_request_button.invoke()
        assert load_request(exported_request) == request

        monkeypatch.setattr(filedialog, "askdirectory", lambda **options: str(cli_source))
        app.saved_design_button.invoke()
        settle()
        assert app.result == cli_result and app.loaded_request == request
        restored_form = {name: value.get() for name, value in app.variables.items()}
        app.reuse_request_button.invoke()
        assert "Desktop runs require" in app.request_notice.get()
        assert {name: value.get() for name, value in app.variables.items()} == restored_form
        assert app.loaded_request == request and app.result == cli_result
        assert not (tmp_path / "runs").exists()

        # Loading, using, and exporting requests never reached ngspice. Only the
        # explicit Run action below measures again with a new output directory.
        monkeypatch.setattr(model, "Ngspice", simulator)
        app.run_button.invoke()
        assert app.controller.busy and str(app.reuse_request_button.cget("state")) == "disabled"
        settle()
        assert app.output.parent == tmp_path / "runs" and load_request(app.output / "request.json") == request
        assert app.result.simulator_calls == 1 and app.result.status == saved.status
        assert app.result.waveform == saved.waveform
        assert original == {p.relative_to(source): sha256(p.read_bytes()).digest()
                            for p in source.rglob("*") if p.is_file()}
        assert bundle.read_bytes() == bundle_data
    finally:
        root.destroy()
