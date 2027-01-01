"""Tk presentation for a continuous simulation. Only the worker touches ngspice."""
from tkinter import ttk

import numpy as np

from circuforge.desktop.led_playback import ON_AMPS
from circuforge.desktop.live_controls import live_drive
from circuforge.domain.diodes import led_refs
from circuforge.simulation.continuous import ContinuousRun


class BenchStream:
    def __init__(self, view, bar):
        self.view = view
        self.job = self.poll_id = self.last = None
        self.button = ttk.Button(bar, text="Continuous", command=self.toggle)
        self.button.pack(side="right", padx=3)

    @property
    def active(self):
        return self.job is not None

    def toggle(self):
        if self.active:
            self.request_stop()
            return
        v = self.view
        if v.editor.simulate_button.instate(["disabled"]):
            v.status.set("Wait for the current measurement to finish.")
            return
        if not v.current():
            return
        v.controls.discard()
        v.mode.set("Live")
        v.change_mode()
        try:
            sheet = v.board.drawing()
            drive = live_drive(v.editor, sheet)
            job = ContinuousRun(sheet, drive)
        except ValueError as exc:
            v.status.set(str(exc).splitlines()[0])
            return
        if not v.editor.simulate(drive, panel=v, meter=True, sheet=sheet, preview=True, stream=job):
            v.status.set(v.editor.notice.get())
            return
        self.job = job
        self.last = None
        self.changed_at = 0.
        self.reason = "Stopped"
        v.stop(keep_capture=True)
        v.run.configure(state="disabled")
        self.button.configure(text="Stop continuous")
        v.editor.notice.set("Continuous simulation running · Stop continuous before saving a portable copy")
        v.reading.set("Starting ngspice · continuous transient")
        self.poll()

    def change(self):
        """Send dial and contact changes only. A new topology needs a new analysis."""
        if self.job is None or self.job.stopped.is_set():
            return
        v = self.view
        sheet = v.board.drawing()
        if v.controls.held:
            sheet = sheet.edit(v.controls.held.ref, value=v.controls.value)
        if not self.job.update(sheet):
            self.request_stop("Circuit changed · start Continuous again")

    def request_stop(self, reason="Stopped"):
        if self.job is not None:
            self.job.stopped.set()
            self.reason = reason
            self.button.configure(state="disabled", text="Stopping…")

    def poll(self):
        self.poll_id = None
        if self.job is None or self.job.stopped.is_set():
            return
        data = self.job.latest()
        if data is not None and data is not self.last:
            self.present(data)
        self.poll_id = self.view.window.after(40, self.poll)

    def present(self, data):
        v = self.view
        t = data.time_s
        if self.last is not None and self.last.sheet != data.sheet:
            self.changed_at = self.last.time_s[-1]
        self.last = data
        v.probe.display(v.board, data)
        changed = False
        for ref, lamp in v.lamps.items():
            changed |= lamp.illuminate(data.current(ref + ".1")[-1] >= ON_AMPS)
        if changed:
            v.canvas.draw_idle()
        leds = led_refs(data.sheet)
        if leds:
            ref = leds[0]
            signal = data.current(ref + ".1")
            lit = signal >= ON_AMPS
            level = "ON" if lit[-1] else "OFF"
            detail = f"{ref} {level}   {signal[-1]*1000:.3f} mA"
            rising = t[1:][lit[1:] & ~lit[:-1]]
            rising = rising[rising > self.changed_at]
            if len(rising) >= 2:
                detail += f"   {1 / (rising[-1] - rising[-2]):.3f} Hz"
        else:
            detail = f"OUT {data.voltage('J1.2')[-1]:.4g} V"
        controls = "   ".join(f"{p.ref} {p.value}" for p in data.sheet.parts if p.ref[0] in "WSB")
        scale = "" if data.generator.frequency_hz == 1 else "   ·   1 input cycle/s"
        v.reading.set(f"t = {t[-1]:.6g} s   ·   {detail}   ·   {controls[:54]}{scale}")

    def detach(self):
        if self.poll_id is not None:
            self.view.window.after_cancel(self.poll_id)
            self.poll_id = None
        if self.job:
            self.job.stopped.set()
        self.job = None

    def finish(self, event):
        v = self.view
        message = "Session limit reached" if self.job.limit else self.reason
        self.detach()
        self.button.configure(state="normal", text="Continuous")
        if event.error or self.reason != "Stopped":
            v.stop(keep_capture=True)
        v.check()
        v.status.set((event.error or message)[:130])
        v.editor.notice.set(v.status.get())
        self.last = None
