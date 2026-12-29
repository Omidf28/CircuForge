"""Slowed playback of synchronized ngspice anode current samples."""
import time
import tkinter as tk
from tkinter import ttk

import numpy as np

from circuforge.domain.diodes import DIODES


# Display convention only. The model does not predict optical output.
ON_AMPS = 100e-6
SECONDS_PER_CYCLE = 2.


class LedPlayback(ttk.Frame):
    def __init__(self, parent, data, times, unit, ax, redraw, editor=None):
        super().__init__(parent, padding=(10, 2))
        self.data, self.times, self.unit = data, times, unit
        self.editor = editor
        self.session = editor.session if editor is not None else None
        self.redraw = redraw
        self.listener = None
        self.states = {}
        self.marker = None if ax is None else ax.axvline(0, color="#f09bdf", lw=1.2)
        self.pending = None
        self.seconds = 0.
        self.lamps = {}
        self.colors = {p.ref: DIODES[p.value].color for p in data.sheet.parts if p.ref in data.led_amps}
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.toggle = ttk.Button(bar, text="Play", width=8, command=self.toggle_play)
        self.toggle.pack(side="left")
        self.position = tk.DoubleVar(self)
        self.slider = ttk.Scale(bar, from_=0, to=data.time_s[-1], variable=self.position,
                                command=self.seek)
        self.slider.pack(side="left", fill="x", expand=True, padx=8)
        self.clock = ttk.Label(bar, width=16)
        self.clock.pack(side="left")
        ttk.Label(bar, text="LED replay   ·   2 s/cycle   ·   ON ≥ 0.1 mA").pack(side="right")
        row = ttk.Frame(self)
        row.pack(fill="x")
        for i, ref in enumerate(sorted(data.led_amps)):
            cell = ttk.Frame(row)
            cell.grid(row=i // 5, column=i % 5, sticky="w", padx=4)
            lamp = tk.Canvas(cell, width=24, height=24, bg="#102432", highlightthickness=0)
            lamp.pack(side="left")
            lamp.create_oval(3, 3, 21, 21, outline=self.colors[ref], width=2, tags="dot")
            label = ttk.Label(cell, width=19)
            label.pack(side="left", padx=3)
            self.lamps[ref] = lamp, label
        self.bind("<Destroy>", self.close)
        if editor is not None:
            editor.led_player = self
        self.display(0.)
        self.toggle_play()

    def linked(self):
        return (self.editor is not None and self.editor.led_player is self and self.editor.session is self.session
                and self.editor.sheet == self.data.sheet and self.editor.canvas.winfo_exists())

    def display(self, seconds):
        self.seconds = max(0., min(float(seconds), self.data.time_s[-1]))
        self.position.set(self.seconds)
        x = self.seconds * self.times[-1] / self.data.time_s[-1]
        if self.marker is not None:
            self.marker.set_xdata([x, x])
        self.clock.configure(text=f"{x:.5g} {self.unit}")
        linked = self.linked()
        for ref, (lamp, label) in self.lamps.items():
            amps = np.interp(self.seconds, self.data.time_s, self.data.led_amps[ref])
            on = amps >= ON_AMPS
            self.states[ref] = bool(on)
            fill = self.colors[ref] if on else "#263a48"
            lamp.itemconfigure("dot", fill=fill)
            label.configure(text=f"{ref} {'ON' if on else 'OFF'}  {amps*1000:.3g} mA")
            if linked:
                self.editor.canvas.itemconfigure("led:" + ref, fill=fill)
        if self.listener:
            self.listener(self.states)
        self.redraw()

    def pause(self):
        if self.pending is not None:
            self.after_cancel(self.pending)
            self.pending = None
        self.toggle.configure(text="Play")

    def seek(self, seconds):
        self.pause()
        self.display(float(seconds))

    def toggle_play(self):
        if self.pending is not None:
            self.pause()
            return
        self.toggle.configure(text="Pause")
        self.started = time.monotonic()
        self.origin = self.seconds
        self.pending = self.after_idle(self.arm)

    def arm(self):
        # Wait for the pending scope redraw before timing the next frame.
        self.pending = self.after(50, self.tick)

    def tick(self):
        elapsed = time.monotonic() - self.started
        delta = elapsed * self.data.generator.period / SECONDS_PER_CYCLE
        self.display((self.origin + delta) % self.data.time_s[-1])
        self.pending = self.after_idle(self.arm)

    def close(self, event):
        if event.widget is not self:
            return
        if self.pending is not None:
            self.after_cancel(self.pending)
            self.pending = None
        if self.linked():
            for ref in self.lamps:
                self.editor.canvas.itemconfigure("led:" + ref, fill="#263a48")
        if self.editor is not None and self.editor.led_player is self:
            self.editor.led_player = None
        if self.listener:
            self.listener(None)
            self.listener = None
