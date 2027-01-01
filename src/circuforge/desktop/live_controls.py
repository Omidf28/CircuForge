"""Wall-clock playback with debounced ngspice runs on the shared worker."""
import time
import tkinter as tk
from tkinter import ttk

import numpy as np

from circuforge.desktop.led_playback import ON_AMPS
from circuforge.domain.diodes import DIODES, led_refs
from circuforge.domain.generator import Generator


def _edges(t, signal, threshold, *, rising):
    high = signal >= threshold
    i = np.flatnonzero(~high[:-1] & high[1:] if rising else high[:-1] & ~high[1:])
    return t[i] + (threshold - signal[i]) * (t[i+1] - t[i]) / (signal[i+1] - signal[i])


def pulse_window(t, signal, threshold):
    """Skip startup while the empty timing capacitor charges."""
    edges = _edges(t, signal, threshold, rising=True)
    if len(edges) < 3:
        return None, 0., float(t[-1])
    return 1/float(np.median(np.diff(edges[1:]))), float(edges[1]), float(edges[-1])


def led_summary(t, amps):
    """Median on-time and duty from complete pulses after startup."""
    peak = f"Peak {max(0., float(np.max(amps)) * 1000):.2f} mA"
    starts = _edges(t, amps, ON_AMPS, rising=True)[1:]
    if len(starts) < 2:
        return peak
    ends = _edges(t, amps, ON_AMPS, rising=False)
    widths = ends[np.searchsorted(ends, starts[:-1])] - starts[:-1]
    duty = np.median(widths / np.diff(starts))
    return f"On {np.median(widths)*1000:.1f} ms   ·   Duty {duty:.1%}   ·   {peak}"


def live_drive(editor, sheet=None):
    if any(p.ref.startswith("T") for p in (sheet if sheet is not None else editor.sheet).parts):
        return Generator(waveform="Sine", frequency_hz=1.)
    return editor.generator.snapshot()


def playback_time(elapsed, start, end):
    return elapsed if elapsed < end else start + (elapsed - end) % (end - start)


class LiveControls:
    def __init__(self, editor):
        self.editor, self.sheet = editor, editor.sheet
        self.window = tk.Toplevel(editor.window)
        self.window.title("Live controls   /   ngspice")
        self.pending = self.timer = self.data = None
        self.busy = False
        self.pressed = set()
        self.controls, self.values = {}, {}
        self.traces = []
        self.refs = led_refs(self.sheet)
        self.colors = {p.ref: DIODES[p.value].color for p in self.sheet.parts if p.ref in self.refs}
        self.panel = panel = ttk.Frame(self.window, padding=16)
        panel.pack(fill="both", expand=True)
        self.rate = ttk.Label(panel, text="Measuring…", font=("Segoe UI", 17, "bold"))
        self.rate.pack(anchor="w")
        self.scope = tk.Canvas(panel, width=480, height=150, bg="#112936", highlightthickness=0)
        self.scope.pack(pady=10)
        self.readout = ttk.Label(panel)
        self.readout.pack(anchor="w")
        for part in self.sheet.parts:
            if part.ref[0] in "WSB":
                self.add_control(part)
        self.status = ttk.Label(panel, wraplength=470)
        self.status.pack(anchor="w", pady=6)
        ttk.Button(panel, text="Run again", command=self.queue).pack(side="right")
        ttk.Label(panel, text="Fresh trace after each change   ·   1× playback").pack(side="left")
        self.window.bind("<Destroy>", self.cleanup)

    def add_control(self, part):
        ref = part.ref
        row = ttk.Frame(self.panel, padding=(0, 6))
        row.pack(fill="x")
        ttk.Label(row, text=ref, width=6).pack(side="left")
        if ref.startswith("W"):
            var = self.values[ref] = tk.IntVar(row, int(part.value[:-1]))
            label = ttk.Label(row, width=17)
            label.pack(side="right")

            def adjust(*_):
                label.configure(text=f"{var.get()}%   ·   {var.get()} kΩ")
                self.queue(180)

            widget = tk.Scale(row, from_=0, to=100, variable=var, orient="horizontal",
                              showvalue=False, resolution=1)
            label.configure(text=f"{part.value}   ·   {var.get()} kΩ")
            self.traces.append((var, var.trace_add("write", adjust)))
        elif ref.startswith("S"):
            var = self.values[ref] = tk.BooleanVar(row, part.value == "Closed")
            widget = ttk.Checkbutton(row, text="Switch closed", variable=var, command=self.queue)
        else:
            widget = ttk.Button(row, text="Hold to press")
            for event in ("<ButtonPress-1>", "<KeyPress-space>"):
                widget.bind(event, lambda _: self.hold(ref, True))
            for event in ("<ButtonRelease-1>", "<KeyRelease-space>", "<FocusOut>"):
                widget.bind(event, lambda _: self.hold(ref, False))
        widget.pack(side="left", fill="x", expand=True)
        self.controls[ref] = widget

    def hold(self, ref, down):
        if down != (ref in self.pressed):
            (self.pressed.add if down else self.pressed.discard)(ref)
            self.controls[ref].configure(text="Pressed" if down else "Hold to press")
            self.queue()

    def queue(self, delay=1):
        if self.pending is not None:
            self.window.after_cancel(self.pending)
        self.pending = self.window.after(delay, self.start)
        if self.data is not None:
            self.clear_trace()
        self.rate.configure(text="Measuring…")
        self.status.configure(text="Updating with ngspice…")

    def start(self):
        self.pending = None
        if self.busy:
            self.queue(60)
            return
        editor = self.editor
        if editor.sheet != self.sheet:
            self.status.configure(text="Drawing changed. Reopen Live controls.")
            return
        if editor.simulate_button.instate(["disabled"]) or editor.has_pending_value():
            self.status.configure(text="Finish the current edit or run, then run again.")
            return
        updated = self.sheet
        for ref, var in self.values.items():
            value = f"{var.get()}%" if ref.startswith("W") else ("Closed" if var.get() else "Open")
            updated = updated.edit(ref, value=value)
        if updated != self.sheet:
            self.sheet = updated
            editor.commit_board(editor.snapshot().board.route, sheet=updated)
        # Presses are temporary and never overwrite the released drawing.
        for ref in self.controls:
            if ref.startswith("B"):
                updated = updated.edit(ref, value="Pressed" if ref in self.pressed else "Released")
        try:
            drive = live_drive(editor)
            self.busy = bool(editor.simulate(drive, panel=self, sheet=updated))
            if not self.busy:
                self.status.configure(text=editor.notice.get())
        except ValueError as exc:
            self.status.configure(text=str(exc))

    def finish(self, event):
        self.busy = False
        if self.pending is not None:
            return
        self.clear_trace()
        if self.sheet != self.editor.sheet or event.error:
            self.rate.configure(text="No capture")
            self.status.configure(text=str(event.error or "Drawing changed. Reopen Live controls.")[:180])
            return
        data = self.data = event.measurement
        if data.sheet == self.sheet:
            self.editor.measurements["Transient"] = data
            self.editor.record()
        self.editor.notice.set("Live capture ready   ·   Adjust the controls to rerun")
        t = data.time_s
        signal = data.led_amps[self.refs[0]] if self.refs else data.vout
        threshold = ON_AMPS if self.refs else 2.5
        hz, self.loop_start, self.loop_end = pulse_window(t, signal, threshold)
        label = self.refs[0] if self.refs else "OUT"
        state = "OFF" if max(signal) < threshold else "No steady pulse"
        self.rate.configure(text=f"{label}    {hz:.3f} Hz" if hz else f"{label}    {state}")
        details = led_summary(t, signal) if self.refs else f"{len(t):,} samples"
        self.status.configure(text=f"VOUT   ·   {t[-1]:g} s   ·   {details}")
        low, high = min(0., min(data.vout)), max(5., max(data.vout))
        x = np.linspace(0, t[-1], 961)
        y = 128 - 104*(np.interp(x, t, data.vout)-low)/(high-low)
        self.scope.create_line(*np.column_stack((x/t[-1]*396+8,y)).ravel(), fill="#6de3cd", width=2)
        self.cursor = self.scope.create_line(8, 10, 8, 140, fill="#f9cf6b")
        self.dot = self.scope.create_oval(420, 50, 468, 98, outline="#c1dce2", width=2)
        self.origin = time.monotonic()
        self.tick()

    def tick(self):
        if self.editor.sheet != self.sheet:
            self.clear_trace()
            self.status.configure(text="Drawing changed. Reopen Live controls.")
            return
        t = self.data.time_s
        now = playback_time(time.monotonic() - self.origin, self.loop_start, self.loop_end)
        x = 8+396*now/t[-1]
        self.scope.coords(self.cursor, x, 10, x, 140)
        out = np.interp(now, t, self.data.vout)
        text = f"{now:.3f} s    ·    OUT {out:.3f} V"
        fill = "#6de3cd" if out >= 2.5 else "#263a48"
        for ref in self.refs:
            amps = np.interp(now, t, self.data.led_amps[ref])
            color = self.colors[ref] if amps >= ON_AMPS else "#263a48"
            self.editor.canvas.itemconfigure("led:"+ref, fill=color)
            if ref == self.refs[0]:
                fill = color
                text += f"    ·    {ref} {amps*1000:.3f} mA"
        self.scope.itemconfigure(self.dot, fill=fill)
        self.readout.configure(text=text)
        self.timer = self.window.after(25, self.tick)

    def clear_trace(self):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None
        self.data = None
        if self.scope.winfo_exists():
            self.scope.delete("all")
            self.readout.configure(text="")
        if self.editor.canvas.winfo_exists():
            for ref in self.refs:
                self.editor.canvas.itemconfigure("led:"+ref, fill="#263a48")

    def cleanup(self, event):
        if event.widget is self.window:
            for var, trace in self.traces:
                var.trace_remove("write", trace)
            if self.pending is not None:
                self.window.after_cancel(self.pending)
            self.clear_trace()
            self.editor.live = None
