"""Two-channel virtual oscilloscope for a completed ngspice capture."""
import tkinter as tk
from tkinter import ttk

from matplotlib.figure import Figure
import numpy as np

from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
from circuforge.desktop.scope_controls import ScopeControls, set_grid
from circuforge.desktop.spectrum import show_spectrum, thd_text
from circuforge.simulation.transient import Capture


def _time_axis(data: Capture):
    if data.time_s[-1] < .001:
        return data.time_s * 1e6, "µs"
    if data.time_s[-1] >= 1:
        return data.time_s, "s"
    return data.time_s * 1000, "ms"


def scope_figure(data: Capture):
    fig = Figure(figsize=(8.6, 4.4), facecolor="#102432", layout="constrained")
    ax = fig.subplots()
    ax.set_facecolor("#091c28")
    times, unit = _time_axis(data)
    readings = data.measurements
    for channel, key, values, color in (("CH1 VIN", "vin", data.vin, "#ffc45a"),
                                        ("CH2 VOUT", "vout", data.vout, "#4fe4ca")):
        m = readings[key]
        label = f"{channel}   {m['rms_v']:.5g} V RMS    {m['vpp_v']:.5g} Vpp"
        if data.spectrum is not None:
            channel = getattr(data.spectrum, key)
            label += "    ·    " + (thd_text(channel) if channel.reason is None else "THD unavailable · see FFT")
        ax.plot(times, values, color=color, lw=1.8, label=label)
    ax.grid(color="#254252")
    ax.axhline(0, color="#718b98", lw=.8, zorder=1)
    ax.tick_params(colors="#c5dae4")
    ax.set_xlabel(f"Time ({unit})", color="white")
    ax.set_ylabel("Voltage (V)", color="white")
    set_grid(ax, (0., times[-1]), ax.get_ylim())
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncol=1, fontsize=9, labelcolor="linecolor", frameon=False)
    return fig, ax


def phase_label(data: Capture) -> str:
    spectrum = data.spectrum
    if spectrum is None:
        return "No spectrum"
    delta = spectrum.phase_difference_deg
    if delta is None:
        channel = spectrum.vin if spectrum.vin.reason else spectrum.vout
        name = "VIN" if channel is spectrum.vin else "VOUT"
        return f"H1 phase unavailable   ·   {name}   ·   {channel.reason}"
    start = max(spectrum.vin.stable_from_cycle, spectrum.vout.stable_from_cycle)
    return f"H1 phase (VOUT − VIN)  {delta:+.3f}°   ·   Both channels stable from cycle {start}"


def show_scope(parent, data: Capture, output, open_path, *, editor=None):
    window = tk.Toplevel(parent)
    g = data.generator
    title = f"CircuForge   /   Oscilloscope   /   {data.drive}"
    if g:
        title += f"   {g.frequency_hz:g} Hz    ±{g.amplitude_v:g} V    offset {g.offset_v:g} V"
        if g.waveform == "Pulse":
            title += f"    duty {g.duty_percent:g}%"
    window.title(title)
    window.minsize(860, 490)
    bar = ttk.Frame(window, padding=10)
    bar.pack(fill="x")
    ttk.Label(bar, text=f"Full capture   ·   {len(data.vin):,} samples   ·   VOUT"
              f"    ·    {data.vout.min():.4g} to {data.vout.max():.4g} V").pack(side="left")
    hint = tk.StringVar(window, value="Move to read both channels. Click twice to measure an interval.")
    ttk.Label(window, textvariable=hint, padding=10).pack(side="bottom")
    fig, ax = scope_figure(data)
    canvas = EmbeddedFigureCanvas(fig, master=window)
    times, unit = _time_axis(data)
    controls = ScopeControls(window, data, times, unit, ax, hint, canvas.draw_idle)
    controls.pack(fill="x")
    playback = None
    if data.led_amps:
        from circuforge.desktop.led_playback import LedPlayback
        playback = LedPlayback(window, data, times, unit, ax, canvas.draw_idle, editor)
        playback.pack(fill="x")
        if editor is not None and editor.on_board and editor.board.tabs.index("current") == 1:
            editor.board.refresh()
    ttk.Label(window, text=f"{phase_label(data)}    ·    {times[-1]:.6g} {unit} capture",
              padding=(12, 5)).pack(anchor="w")
    canvas.get_tk_widget().pack(fill="both", expand=True)
    cursors = [ax.axvline(0, color="white", ls="--", lw=1, visible=False) for _ in range(2)]
    marks = []

    def inspect(event):
        if event.xdata is None:
            return
        i = int(np.argmin(abs(times - event.xdata)))
        if event.name == "button_press_event":
            if playback:
                playback.seek(data.time_s[i])
            if len(marks) == 2:
                marks.clear()
                cursors[1].set_visible(False)
            line = cursors[len(marks)]
            marks.append(i)
            line.set_xdata([times[i]] * 2)
            line.set_visible(True)
            canvas.draw_idle()
        text = f"{times[i]:.6g} {unit}   ·   VIN {data.vin[i]:+.4f} V   ·   VOUT {data.vout[i]:+.4f} V"
        if marks:
            a, b = marks[0], marks[1] if len(marks) == 2 else i
            text += f"   |   Δt {abs(data.time_s[b]-data.time_s[a])*1e6:.2f} µs   ·   ΔVOUT {data.vout[b]-data.vout[a]:+.4f} V"
        hint.set(text)

    def zoom():
        if len(marks) == 2 and marks[0] != marks[1]:
            set_grid(ax, sorted(times[marks]), ax.get_ylim())
            canvas.draw_idle()
        else:
            hint.set("Click two different times on the trace to select a zoom interval.")

    def reset():
        if playback:
            playback.seek(0.)
        controls.reset()
        marks.clear()
        for line in cursors:
            line.set_visible(False)
        hint.set("Click twice to measure an interval.")
        canvas.draw_idle()

    def results():
        try:
            open_path(output)
        except OSError as exc:
            hint.set(str(exc)[:80])

    for label, action in (("Open results", results), ("Reset", reset), ("Zoom A–B", zoom)):
        ttk.Button(bar, text=label, command=action).pack(side="right", padx=2)
    if data.spectrum is not None:
        ttk.Button(bar, text="FFT…", width=6, command=lambda: show_spectrum(
            window, data.spectrum)).pack(side="right", padx=2)
    canvas.mpl_connect("motion_notify_event", inspect)
    canvas.mpl_connect("button_press_event", inspect)
    canvas.draw()
    return window
