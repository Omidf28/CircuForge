"""Read-only small-signal AC snapshots for the schematic editor."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from matplotlib.figure import Figure
import numpy as np

from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
from circuforge.simulation.schematic import HALF_POWER_DB, SheetMeasurement


def show_measurement(parent, measurement: SheetMeasurement, output: Path, open_path):
    window = tk.Toplevel(parent)
    window.title(f"CircuForge   /   AC snapshot   /   {output.name}")
    window.minsize(640, 460)
    data = measurement.response
    f, gain, phase = data.frequency_hz, data.gain_db, data.phase_deg
    headings = tk.Frame(window, bg="#112a3b", padx=18, pady=12)
    headings.pack(fill="x")
    hits = ",  ".join(f"{hz:.6g} Hz" for hz in measurement.crossings) or "none in sweep"
    tk.Label(headings, text=f"−3.0103 dB relative to VIN    ·    {hits}",
             font=("Segoe UI", 13, "bold"), fg="white", bg="#112a3b", wraplength=610).pack(anchor="w")
    tk.Label(headings, text=f"ngspice   /   {len(f):,} verified samples   ·   1 V AC on "
             f"{measurement.sheet.bias_v} V DC, 0 Ω source, unloaded VOUT",
             fg="#b6e3db", bg="#112a3b").pack(anchor="w")

    fig = Figure(figsize=(7.6, 4.4), dpi=100, layout="constrained")
    top, bottom = fig.subplots(2, 1, sharex=True)
    for ax, values, label, color in ((top, gain, "Gain (dB)", "#087868"),
                                     (bottom, phase, "Phase (°)", "#265eaa")):
        ax.semilogx(f, values, color=color, linewidth=2)
        ax.set_ylabel(label)
        ax.set_xlim(f[0], f[-1])
        ax.grid(True, color="#dde7ed")
        for frequency in measurement.crossings:
            ax.axvline(frequency, color="#bc5818", linewidth=1, linestyle="--")
    if measurement.crossings:
        top.axhline(HALF_POWER_DB, color="#bc5818", linewidth=1, linestyle=":")
    bottom.set_xlabel("Frequency (Hz)")
    foot = ttk.Frame(window, padding=10)
    foot.pack(side="bottom", fill="x")
    readout = tk.StringVar(window, value="Move over either plot to inspect measured samples.")
    ttk.Label(foot, textvariable=readout).pack(side="left")

    def open_results():
        try:
            open_path(output)
        except OSError as exc:
            readout.set(str(exc)[:70])

    ttk.Button(foot, text="Open results folder", command=open_results).pack(side="right")
    canvas = EmbeddedFigureCanvas(fig, master=window)
    canvas.get_tk_widget().pack(fill="both", expand=True)

    def inspect(event):
        if event.xdata is not None and event.xdata > 0:
            i = np.argmin(np.abs(np.log(f / event.xdata)))
            readout.set(f"{f[i]:.6g} Hz     {gain[i]:+.4f} dB     {phase[i]:+.3f}°")

    canvas.mpl_connect("motion_notify_event", inspect)
    canvas.draw()
    return window
