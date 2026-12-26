"""Scope cursor and zoom checks with a withdrawn Tk parent."""
from tkinter import ttk
import tkinter as tk

from matplotlib.backend_bases import MouseEvent
import numpy as np
import pytest

from circuforge.desktop import scope
from circuforge.domain.schematic import two_stage
from circuforge.simulation.transient import Capture


def test_measure_zoom_reset_and_open(monkeypatch, tmp_path):
    root = tk.Tk()
    root.withdraw()
    original = tk.Toplevel
    canvases, opened = [], []

    def hidden(parent):
        child = original(parent)
        child.withdraw()
        return child

    class Canvas(scope.EmbeddedFigureCanvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            canvases.append(self)

    monkeypatch.setattr(tk, "Toplevel", hidden)
    monkeypatch.setattr(scope, "EmbeddedFigureCanvas", Canvas)
    t = np.linspace(0, .004, 2001)
    data = Capture(two_stage(), "Sine", t, t*1000, t*500)
    try:
        window = scope.show_scope(root, data, tmp_path, opened.append)
        canvas, = canvases
        axis, = canvas.figure.axes
        bar, hint, _ = window.winfo_children()
        buttons = {w.cget("text"): w for w in bar.winfo_children() if isinstance(w, ttk.Button)}
        buttons["Zoom A–B"].invoke()
        assert "two different" in hint.cget("text")
        for x in (2, 1):
            event = MouseEvent("button_press_event", canvas, *axis.transData.transform((x, 1)), button=1)
            canvas.callbacks.process(event.name, event)
        assert "1000.00 µs" in hint.cget("text")
        assert "-0.5000" in hint.cget("text")
        buttons["Zoom A–B"].invoke()
        assert axis.get_xlim() == pytest.approx((1., 2.))
        buttons["Reset"].invoke()
        assert axis.get_xlim() == pytest.approx((0., 4.))
        buttons["Open results"].invoke()
        assert opened == [tmp_path]
        root.update_idletasks()
        assert not window.winfo_ismapped()
    finally:
        root.destroy()


@pytest.mark.parametrize("seconds,unit,span", [(4e-6, "µs", 4), (.01, "ms", 10), (4, "s", 4)])
def test_automatic_units_and_meter_labels(seconds, unit, span):
    t = np.linspace(0, seconds, 51)
    data = Capture(two_stage(), "Sine", t, np.ones_like(t), np.linspace(-3, 3, len(t)))
    _, ax = scope.scope_figure(data)
    assert ax.get_xlabel() == f"Time ({unit})"
    assert ax.get_xlim() == pytest.approx((0, span))
    vin, vout = (text.get_text() for text in ax.get_legend().get_texts())
    assert "1 V RMS" in vin and "0 Vpp" in vin
    assert "1.7321 V RMS" in vout and "6 Vpp" in vout
