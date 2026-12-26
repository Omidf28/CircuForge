"""Two aligned FFT plots for one immutable scope snapshot."""
import tkinter as tk
from tkinter import ttk

from matplotlib.figure import Figure
import numpy as np

from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
from circuforge.simulation.spectrum import CYCLES, LAST_HARMONIC, Channel, Spectrum


def thd_text(channel: Channel) -> str:
    value = channel.thd_percent
    if value is None:
        return f"THD unavailable · {channel.reason}"
    return "THD < 0.001%" if value < .001 else f"THD {value:.5g}%"


def spectrum_figure(data: Spectrum):
    fig = Figure(figsize=(9.6, 6), facecolor="#102432", layout="constrained")
    axes = fig.subplots(2, 1, sharex=True)
    f = data.frequency_hz
    scale, unit = ((1e6, "MHz") if f[-1] >= 1e6 else
                   (1000, "kHz") if f[-1] >= 1000 else (1, "Hz"))
    for ax, name, channel, color in zip(axes, ("CH1 VIN", "CH2 VOUT"),
                                         (data.vin, data.vout), ("#ffc45a", "#4fe4ca")):
        ax.set_facecolor("#091c28")
        ax.tick_params(colors="#c5dae4")
        ax.set_axisbelow(True)
        ax.grid(color="#254252", axis="y")
        db = 20 * np.log10(np.maximum(channel.rms_v, 1e-15))
        ceiling = max(0, np.ceil(db.max() / 20) * 20)
        floor = ceiling - 140
        x = f / scale
        ax.vlines(x, floor, np.maximum(db, floor), color="#7592a5", lw=1.2)
        ax.vlines(x[::CYCLES], floor, np.maximum(db[::CYCLES], floor), color=color, lw=3)
        ax.set_ylim(floor, ceiling + 6)
        ax.set_xlim(-x[1], x[-1]+x[1])
        ax.set_ylabel("dBV RMS", color="#c5dae4")
        ax.set_title(f"{name}     {thd_text(channel)}", loc="left", color=color, fontsize=10)
        if channel.thd_percent is not None:
            ax.set_title(f"DC {channel.dc_v:.5g} V   ·   H1 {channel.rms_v[CYCLES]:.5g} V RMS",
                         loc="right", color="white", fontsize=9)
    axes[-1].set_xlabel(f"Frequency ({unit})", color="white")
    return fig, scale


def show_spectrum(parent, data: Spectrum):
    window = tk.Toplevel(parent)
    window.title("CircuForge   /   FFT spectrum")
    window.minsize(820, 460)
    fundamental = data.frequency_hz[CYCLES]
    title = (f"H1 {fundamental:.6g} Hz    ·    THD H2–H{LAST_HARMONIC}    ·    "
             f"Last {CYCLES} periods    ·    Gray lines are nonharmonic bins")
    ttk.Label(window, text=title, padding=10).pack(anchor="w")
    hint = tk.StringVar(window, value="Move over a frequency bin to inspect both channels.")
    ttk.Label(window, textvariable=hint, padding=10).pack(side="bottom", anchor="w")
    fig, scale = spectrum_figure(data)
    canvas = EmbeddedFigureCanvas(fig, master=window)
    canvas.get_tk_widget().pack(fill="both", expand=True)

    def inspect(event):
        if event.xdata is None:
            return
        i = int(np.argmin(abs(data.frequency_hz - event.xdata * scale)))
        label = "DC" if not i else (f"H{i//CYCLES}" if i % CYCLES == 0 else f"Bin {i}")
        hint.set(f"{label}   ·   {data.frequency_hz[i]:.7g} Hz   ·   "
                 f"VIN {data.vin.rms_v[i]:.6g} V RMS   ·   VOUT {data.vout.rms_v[i]:.6g} V RMS")

    canvas.mpl_connect("motion_notify_event", inspect)
    canvas.draw()
    return window
