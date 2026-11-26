"""Open and recover saved designs with withdrawn widgets."""
from hashlib import sha256
from shutil import copytree
import time
import tkinter as tk

from circuforge.desktop import app as desktop, model
from circuforge.desktop.app import DesktopApp, filedialog
from circuforge.desktop.model import FormValues, build_request, execute_run


def test_open_saved_design_keeps_target_miss_form_and_previous_result(tmp_path, monkeypatch):
    source = tmp_path / "طراحی ذخیره‌شده"
    request = build_request(FormValues(topology="High-pass", mode="Simulate R/C"))
    saved = execute_run(request, source, None)
    assert saved.status == "target_missed"
    original = {p.relative_to(source): sha256(p.read_bytes()).digest() for p in source.rglob("*") if p.is_file()}
    damaged = tmp_path / "damaged design"
    copytree(source, damaged)
    (damaged / "response.csv").write_text("no response", encoding="utf-8")

    root = tk.Tk()
    root.withdraw()
    try:
        app = DesktopApp(root, output_root=tmp_path / "runs", executable=str(tmp_path / "missing.exe"))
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

        monkeypatch.setattr(model, "Ngspice", forbidden)
        form = {name: value.get() for name, value in app.variables.items()}
        app.saved_design_button.invoke()
        assert app.controller.busy and str(app.run_button.cget("state")) == "disabled"
        settle()
        assert app.result == saved and app.output == source
        assert app.status.get().startswith("TARGET MISSED") and "No new simulator calls" in app.details.get()
        assert app.metrics["calls"].get() == "1"
        assert all(axis.lines for axis in app.axes)
        assert {name: value.get() for name, value in app.variables.items()} == form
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
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(bundle))
        app.saved_zip_button.invoke()
        assert app.controller.busy and str(app.saved_design_button.cget("state")) == "disabled"
        settle()
        assert app.result == saved and app.output == bundle
        assert "Opened design ZIP" in app.saved.get() and all(axis.lines for axis in app.axes)
        assert str(app.open_button.cget("text")) == "Open ZIP folder"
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
        assert {name: value.get() for name, value in app.variables.items()} == form
    finally:
        root.destroy()
