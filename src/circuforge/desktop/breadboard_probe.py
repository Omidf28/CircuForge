"""Socket measurements from one shared all-pin ngspice capture."""
import tkinter as tk
from tkinter import ttk

import numpy as np

from circuforge.domain.breadboard import Rail


class ProbeStrip(ttk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.reset()
        self.summary = tk.StringVar(self)
        ttk.Label(self, textvariable=self.summary).pack(fill="x")
        self.plot = tk.Canvas(self, height=96, width=320, background="#102b3a",
                              highlightthickness=0)
        self.plot.pack(fill="x")
        self.plot.bind("<Configure>", self.render)
        self.plot.bind("<Motion>", self.inspect)
        self.plot.bind("<Leave>", lambda _: self.plot.delete("cursor"))

    def reset(self):
        self.positive = None
        self.negative = Rail(1, False)
        self.current = False
        self.hide_signal()

    def hide_signal(self):
        self.signal = None
        self.pack_forget()

    @property
    def markers(self):
        if self.positive is None:
            return ()
        return (self.positive,) if self.current else (self.positive, self.negative)

    def select(self, mode, hole):
        self.current = mode == "Current"
        if mode == "V−":
            self.negative = hole
        else:
            self.positive = hole

    def display(self, board, capture):
        if self.positive is None or capture is None:
            return
        pin = board.pin(self.positive)
        if self.current:
            self.signal = capture.current(pin) * 1000
            self.unit = "mA"
            label = f"Into {pin}"
        else:
            ref = board.pin(self.negative)
            self.signal = capture.voltage(pin, ref)
            self.unit = "V"
            label = f"{self.positive} − {self.negative}   ({pin} − {ref})"
        self.times = capture.time_s
        self.stats = capture.readings(self.signal)
        pp = self.stats["max"] - self.stats["min"]
        self.summary.set(f"{label}     DC {self.stats['dc']:.4g} {self.unit}     "
                         f"RMS {self.stats['rms']:.4g} {self.unit}     "
                         f"p-p {pp:.4g} {self.unit}")
        self.pack(side="bottom", fill="x", padx=6)
        self.render()

    def render(self, _event=None):
        if self.signal is None:
            return
        c = self.plot
        c.delete("all")
        self.width = max(120, c.winfo_width()) - 76
        self.span = self.times[-1] - self.times[0]
        for i in range(11):
            x = 60 + self.width * i / 10
            c.create_line(x, 6, x, 75, fill="#285060")
        lo, hi = self.stats["min"], self.stats["max"]
        if hi - lo < 1e-8:
            lo, hi = lo - .01, hi + .01
        for i in range(3):
            y = 8 + i*32
            c.create_line(60, y, 60+self.width, y, fill="#285060")
            c.create_text(56, y, text=f"{hi-(hi-lo)*i/2:.4g}", anchor="e", fill="#b9cfd7")
        for i in range(3):
            t = self.times[0] + i*self.span/2
            c.create_text(60+i*self.width/2, 85, text=f"{t:.3g}s",
                          anchor="e" if i == 2 else "center", fill="#b9cfd7")
        x = 60 + (self.times-self.times[0]) * self.width/self.span
        y = 72 - 64*(self.signal-lo)/(hi-lo)
        c.create_line(*np.column_stack((x, y)).ravel(), fill="#54edce", width=1.6)

    def inspect(self, event):
        if self.signal is None:
            return
        x = min(60+self.width, max(60, event.x))
        t = self.times[0] + (x-60)*self.span/self.width
        value = np.interp(t, self.times, self.signal)
        self.plot.delete("cursor")
        self.plot.create_line(x, 3, x, 75, fill="#ffc864", tags="cursor")
        left = x < self.width/2+60
        self.plot.create_text(x+(6 if left else -6), 21, anchor="w" if left else "e",
                              text=f"{t:.5g} s    {value:.5g} {self.unit}",
                              fill="#ffdb87", tags="cursor")
