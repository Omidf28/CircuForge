"""Scope cursor and zoom checks with a withdrawn Tk parent."""
from tkinter import ttk
import tkinter as tk

from matplotlib.backend_bases import MouseEvent
import numpy as np
import pytest

from circuforge.desktop import scope
from circuforge.domain.schematic import two_stage
from circuforge.simulation.transient import Capture


@pytest.fixture(scope="module")
def interpreter():
    master = tk.Tk()
    master.withdraw()
    try:
        yield master
    finally:
        master.destroy()


def test_measure_zoom_reset_and_open(monkeypatch, tmp_path, interpreter):
    root = tk.Toplevel(interpreter)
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
        bar, hint = window.winfo_children()[:2]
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


def test_trigger_interpolation_and_no_match():
    from circuforge.desktop.scope_controls import trigger_time

    t = np.array([0., .2, .5, .9, 1.])
    y = np.array([-1., 1., -1., 1., 0.])
    assert trigger_time(t, y, 0, "Falling", .5) == pytest.approx(.35)
    assert trigger_time(t, y, 0, "Rising", .1) == pytest.approx(.7)
    assert trigger_time(t, y, 0, "Rising", .5) == pytest.approx(.1)
    with pytest.raises(ValueError, match="No matching"):
        trigger_time(t, y, 2, "Rising", .2)


def test_scope_controls_change_graticule_and_keep_data(interpreter):
    from circuforge.desktop.scope_controls import ScopeControls

    root = tk.Toplevel(interpreter)
    root.withdraw()
    t = np.linspace(0, .008, 4001)
    wave = np.sin(2*np.pi*1000*t)
    data = Capture(two_stage(), "Sine", t, wave, -wave)
    try:
        fig, axis = scope.scope_figure(data)
        hint = tk.StringVar(root)
        panel = ScopeControls(root, data, t*1000, "ms", axis, hint, lambda: None)
        panel.source.set("VOUT")
        panel.edge.set("Rising")
        panel.time_div.set(".1")
        panel.volt_div.set(".5")
        panel.apply()
        assert axis.get_xlim() == pytest.approx((6.3, 7.3))
        assert axis.get_ylim() == pytest.approx((-2., 2.))
        assert len(axis.get_xticks()) == 11 and len(axis.get_yticks()) == 9
        assert panel.marker.get_xdata()[0] == pytest.approx(6.5)
        panel.level.set("5")
        panel.apply()
        assert "No matching" in hint.get()
        assert axis.get_xlim() == pytest.approx((6.3, 7.3))
        panel.time_div.set("-2")
        panel.apply()
        assert "ms/div" in hint.get()
        panel.reset()
        assert axis.get_xlim() == pytest.approx((0, 8))
        assert not panel.marker.get_visible()
        np.testing.assert_array_equal(data.vout, -wave)
        assert not root.winfo_ismapped()
    finally:
        root.destroy()
