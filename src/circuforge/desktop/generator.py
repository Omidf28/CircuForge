"""Compact function generator with independent waveform settings."""
import tkinter as tk
from tkinter import ttk

from pydantic import ValidationError

from circuforge.domain.generator import Generator, WAVEFORMS


FIELDS = {
    "cycles": ("Cycles", "Enter a whole number of cycles from 4 to 16"),
    "frequency_hz": ("Hz", "Frequency must be 1 to 1,000,000 Hz"),
    "amplitude_v": ("Amp (Vp)", "Amplitude must be 0.001 to 10 V"),
    "offset_v": ("Offset V", "Offset must be between -10 and +10 V"),
    "duty_percent": ("Duty %", "Pulse duty must be 1 to 99%"),
}


class GeneratorBar(ttk.Frame):
    def __init__(self, parent, run):
        super().__init__(parent, padding=(0, 6))
        self.settings = {}
        for kind in WAVEFORMS:
            preset = Generator.preset(kind)
            self.settings[kind] = {key: tk.StringVar(self, value=f"{getattr(preset, key):g}")
                                   for key in FIELDS}
        ttk.Label(self, text="GENERATOR", foreground="#087868").pack(side="left", padx=(0, 6))
        self.drive = ttk.Combobox(self, width=10, values=tuple(self.settings), state="readonly")
        self.drive.pack(side="left")
        self.drive.bind("<<ComboboxSelected>>", lambda _: self.select(self.drive.get()))
        self.entries = {}
        for key, (label, _) in FIELDS.items():
            ttk.Label(self, text=label).pack(side="left", padx=(9, 3))
            entry = ttk.Entry(self, width={"frequency_hz": 9, "cycles": 3}.get(key, 6))
            entry.pack(side="left")
            self.entries[key] = entry
        self.run = ttk.Button(self, text="Transient", command=run)
        self.run.pack(side="right")
        ttk.Button(self, text="Defaults", command=self.reset).pack(side="right", padx=5)
        self.select("Sine")

    def select(self, kind):
        self.drive.set(kind)
        for key, entry in self.entries.items():
            entry.configure(textvariable=self.settings[kind][key],
                            state="disabled" if kind != "Pulse" and key == "duty_percent" else "normal")

    def reset(self, kind=None):
        kind = kind or self.drive.get()
        preset = Generator.preset(kind)
        for key, variable in self.settings[kind].items():
            variable.set(f"{getattr(preset, key):g}")

    def snapshot(self) -> Generator:
        kind = self.drive.get()
        values = {}
        for key, variable in self.settings[kind].items():
            try:
                values[key] = int(variable.get()) if key == "cycles" else float(variable.get())
            except ValueError:
                raise ValueError(FIELDS[key][1]) from None
        try:
            return Generator(waveform=kind, **values)
        except ValidationError as exc:
            error = exc.errors()[0]
            if error["loc"]:
                raise ValueError(FIELDS[error["loc"][0]][1]) from None
            raise ValueError(error["msg"].removeprefix("Value error, ")) from None
