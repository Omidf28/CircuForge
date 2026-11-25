"""Exercise comparison export with the app's own withdrawn Tk widgets."""
from pathlib import Path
from threading import Event
import time
import tkinter as tk

from circuforge.desktop import model
from circuforge.desktop.app import DesktopApp, filedialog
from circuforge.domain.specs import DesignSpec
from circuforge.evaluation import comparison_report
from circuforge.optimization.baselines import compare
from circuforge.simulation.ngspice import Ngspice


def wait_until_idle(root, app):
    deadline = time.monotonic() + 20
    while app.controller.busy and time.monotonic() < deadline:
        root.update()
        assert root.state() == "withdrawn" and not root.winfo_ismapped()
        time.sleep(.01)
    assert not app.controller.busy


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
        app.run_button.invoke()
        wait_until_idle(root, app)
        assert app.result.status == "passed" and app.result.simulator_calls == 1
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
                assert str(app.run_button.cget("state")) == "disabled"
                app.run_button.invoke()
                app.comparison_button.invoke()
            finally:
                release.set()
            wait_until_idle(root, app)

        assert output.read_bytes() == expected.read_bytes()
        assert app.comparison_notice.get() == f"Comparison saved to {output}"
        assert (app.result, app.output, app.status.get(), app.saved.get()) == design_state
        assert {key: var.get() for key, var in app.metrics.items()} == metrics

        app.comparison_button.invoke()
        wait_until_idle(root, app)
        assert "output already exists" in app.comparison_notice.get()
        assert output.read_bytes() == expected.read_bytes()
        assert (app.result, app.output, app.status.get(), app.saved.get()) == design_state
        assert str(app.run_button.cget("state")) == str(app.comparison_button.cget("state")) == "normal"
    finally:
        root.destroy()
