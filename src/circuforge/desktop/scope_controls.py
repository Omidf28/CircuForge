"""Post-capture edge trigger and shared oscilloscope graticule."""
import math
from tkinter import ttk

import numpy as np


def trigger_time(times, values, level, edge, width):
    """Prefer the last crossing with two divisions of pretrigger history."""
    if not math.isfinite(level) or edge not in ("Rising", "Falling"):
        raise ValueError("Choose an edge and a finite trigger level.")
    a, b = values[:-1], values[1:]
    hits = np.flatnonzero((a < level) & (b >= level) if edge == "Rising"
                          else (a > level) & (b <= level))
    if not len(hits):
        raise ValueError("No matching edge in this capture. Check the trigger source and level.")
    weights = (level - a[hits]) / (b[hits] - a[hits])
    crossings = times[hits] + weights * (times[hits + 1] - times[hits])
    inside = crossings[(crossings >= times[0] + .2*width) & (crossings <= times[-1] - .8*width)]
    return float(inside[-1] if len(inside) else crossings[-1])


def set_grid(axis, horizontal, vertical):
    """Ten horizontal and eight vertical divisions, with labeled major ticks."""
    axis.set_xticks(np.linspace(*horizontal, 11))
    axis.set_yticks(np.linspace(*vertical, 9))
    axis.set_xlim(*horizontal)
    axis.set_ylim(*vertical)


class ScopeControls(ttk.Frame):
    def __init__(self, parent, data, times, unit, axis, hint, redraw):
        super().__init__(parent, padding=(8, 2))
        self.data, self.times, self.unit = data, times, unit
        self.axis, self.hint, self.redraw = axis, hint, redraw
        self.full = (0., times[-1])
        self.vertical = axis.get_ylim()
        self.marker = axis.axvline(0, color="#fa92ca", ls=":", lw=1.6, visible=False)
        self.source = self.choice("Trigger", ("Off", "VIN", "VOUT"), 5)
        self.edge = self.choice("Edge", ("Rising", "Falling"), 7)
        self.level = self.choice("Level V", ("0", "1", "2.5"), 6, editable=True)
        self.time_div = self.choice(f"{unit}/div", ("Auto",) + tuple(
            f"{times[-1]/n:.6g}" for n in (20, 40, 100, 200, 500)), 9, editable=True)
        self.volt_div = self.choice("V/div", ("Auto", "0.01", "0.05", "0.1", "0.2",
                                                 "0.5", "1", "2", "5"), 6, editable=True)
        ttk.Button(self, text="Apply", width=7, command=self.apply).pack(side="right")
        for field in (self.level, self.time_div, self.volt_div):
            field.bind("<Return>", lambda _: self.apply())
        self.reset()

    def choice(self, label, values, width, editable=False):
        ttk.Label(self, text=label).pack(side="left", padx=(6, 3))
        entry = ttk.Combobox(self, values=values, width=width, state="normal" if editable else "readonly")
        entry.pack(side="left")
        return entry

    def reset(self):
        for field in (self.source, self.edge, self.level, self.time_div, self.volt_div):
            field.current(0)
        self.marker.set_visible(False)
        set_grid(self.axis, self.full, self.vertical)

    def apply(self):
        t, v = self.time_div.get().strip(), self.volt_div.get().strip()
        end = self.times[-1]
        try:
            width = end if t == "Auto" else float(t) * 10
            if not end/500 <= width <= end * (1+1e-6):
                raise ValueError(f"Use Auto or {end/5000:.5g} to {end/10:.5g} {self.unit}/div.")
            width = min(end, width)
            vertical = self.vertical
            if v != "Auto":
                step = float(v)
                if not 1e-9 <= step <= 1e9:
                    raise ValueError("Use Auto or 1e-9 to 1e9 V/div.")
                vertical = (-4*step, 4*step)
            source = self.source.get()
            trigger = None
            if source != "Off":
                values = self.data.vin if source == "VIN" else self.data.vout
                trigger = trigger_time(self.times, values, float(self.level.get()), self.edge.get(), width)
        except ValueError as exc:
            self.hint.set("Enter numeric values or select a preset." if "convert" in str(exc) else str(exc))
            return
        start = end - width if trigger is None else np.clip(trigger - .2*width, 0., end-width)
        self.marker.set_visible(trigger is not None)
        if trigger is not None:
            self.marker.set_xdata([trigger, trigger])
        set_grid(self.axis, (start, start + width), vertical)
        message = f"{width/10:.5g} {self.unit}/div   ·   {(vertical[1]-vertical[0])/8:.5g} V/div"
        if trigger is not None:
            message += f"   ·   {source} {self.edge.get()} at {trigger:.6g} {self.unit}"
        self.hint.set(message)
        self.redraw()
