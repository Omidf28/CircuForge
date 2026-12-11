"""Tk tabs and navigation controls for verified comparison plots."""
from bisect import bisect_left
import math
from pathlib import Path
from tkinter import StringVar, filedialog, ttk

from matplotlib.backend_bases import MouseButton
from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
from circuforge.evaluation.response_comparison import (
    ResponseComparisonPlot, draw_verified_response_plot, summarize_comparison_band, validate_frequency_band,
    write_comparison_band_csv, write_comparison_band_json,
)


class _ComparisonToolbar(NavigationToolbar2Tk):
    toolitems = tuple(item for item in NavigationToolbar2Tk.toolitems
                      if item[3] in {"home", "back", "forward", "pan", "zoom"})


class _FrequencyRange(ttk.Frame):
    """Keep editable frequency bounds in sync with the active chart."""

    def __init__(self, window, tabs: ttk.Notebook, toolbars: list[_ComparisonToolbar]):
        super().__init__(window)
        self.tabs = tabs
        self.toolbars = toolbars
        self.axes = [toolbar.canvas.figure.axes[0] for toolbar in toolbars]
        self.home_limits = [axis.get_xlim() for axis in self.axes]
        self.minimum = StringVar(self)
        self.maximum = StringVar(self)
        self.notice = StringVar(self)
        for column, (label, value) in enumerate((("Minimum (Hz)", self.minimum), ("Maximum (Hz)", self.maximum))):
            ttk.Label(self, text=label).grid(row=0, column=column * 2, sticky="w")
            entry = ttk.Entry(self, textvariable=value, width=14)
            entry.grid(row=0, column=column * 2 + 1, sticky="w", padx=(6, 8))
            entry.bind("<Return>", self._apply)
        ttk.Button(self, text="Set range", command=self._apply).grid(row=0, column=4, sticky="w")
        notice = ttk.Label(self, textvariable=self.notice)
        notice.grid(row=1, column=0, columnspan=6, sticky="ew")
        notice.bind("<Configure>", lambda event: notice.configure(wraplength=event.width))
        self.columnconfigure(5, weight=1)
        for axis in self.axes:
            axis.callbacks.connect("xlim_changed", self._axis_changed)
        tabs.bind("<<NotebookTabChanged>>", self._sync, add=True)
        self._sync()

    def _axis_changed(self, axis):
        if axis is self.axes[self.tabs.index("current")]:
            self._sync()

    def _sync(self, event=None):
        minimum, maximum = self.axes[self.tabs.index("current")].get_xlim()
        self.minimum.set(str(minimum))
        self.maximum.set(str(maximum))
        self.notice.set("")

    def _apply(self, event=None):
        try:
            band = float(self.minimum.get()), float(self.maximum.get())
        except ValueError:
            self.notice.set("Enter two frequencies in Hz.")
            return
        try:
            validate_frequency_band(band)
        except ValueError as exc:
            self.notice.set(str(exc))
            return
        index = self.tabs.index("current")
        axis = self.axes[index]
        if band == axis.get_xlim():
            self._sync()
            return
        lower, upper = self.home_limits[index]
        if not lower <= band[0] < band[1] <= upper:
            self.notice.set(f"Use a range within the original view ({lower} to {upper} Hz).")
            return
        if math.log10(band[0]) >= math.log10(band[1]):
            self.notice.set("Choose a wider frequency range for the logarithmic chart.")
            return
        axis.set_xlim(*band)
        toolbar = self.toolbars[index]
        toolbar.push_current()
        toolbar.canvas.draw_idle()


class _FrequencyInspector(ttk.Frame):
    def __init__(self, window, plot: ResponseComparisonPlot, toolbars: list[_ComparisonToolbar]):
        super().__init__(window)
        aligned = plot.aligned
        assert aligned is not None
        self.aligned = aligned
        self.toolbars = toolbars
        self.markers = []
        self.frequency = StringVar(self)
        self.notice = StringVar(self)
        self.values = [[StringVar(self) for _ in range(3)] for _ in range(2)]
        ttk.Label(self, text="Frequency (Hz)").grid(row=0, column=0, sticky="w")
        entry = ttk.Entry(self, textvariable=self.frequency, width=16)
        entry.grid(row=0, column=1, sticky="w", padx=(6, 6))
        entry.bind("<Return>", self._inspect_entry)
        ttk.Button(self, text="Inspect", command=self._inspect_entry).grid(row=0, column=2, sticky="w")
        ttk.Label(self, textvariable=self.notice).grid(row=1, column=0, columnspan=4, sticky="w", pady=(4, 0))
        for column, name in enumerate(("Design A", "Design B", "B − A"), start=1):
            ttk.Label(self, text=name).grid(row=2, column=column, sticky="w", padx=6)
            self.columnconfigure(column, weight=1)
        for row, (name, values) in enumerate(zip(("Gain (dB)", "Phase (°)"), self.values, strict=True), start=3):
            ttk.Label(self, text=name).grid(row=row, column=0, sticky="w")
            for column, value in enumerate(values, start=1):
                ttk.Label(self, textvariable=value).grid(row=row, column=column, sticky="w", padx=6)

        initial = len(aligned.frequency) // 2
        frequency = aligned.frequency[initial]
        for toolbar in toolbars:
            canvas = toolbar.canvas
            for axis in canvas.figure.axes:
                marker = Line2D((frequency, frequency), (0, 1), transform=axis.get_xaxis_transform(),
                                color="#334155", linestyle="--", linewidth=1.1, gid="comparison-frequency-cursor")
                axis.add_artist(marker)
                self.markers.append(marker)
            canvas.mpl_connect("button_press_event", self._inspect_click)
        self._show_sample(initial)

    def _inspect_entry(self, event=None):
        try:
            frequency = float(self.frequency.get())
        except ValueError:
            self.notice.set("Enter a frequency in Hz.")
        else:
            self._inspect_frequency(frequency)

    def _inspect_click(self, event):
        if (event.button == MouseButton.LEFT and event.inaxes is not None and event.xdata is not None
                and not event.canvas.toolbar.mode):
            self._inspect_frequency(event.xdata)

    def _inspect_frequency(self, requested: float):
        samples = self.aligned.frequency
        if not math.isfinite(requested) or not samples[0] <= requested <= samples[-1]:
            self.notice.set(f"Choose a frequency from {samples[0]:.12g} to {samples[-1]:.12g} Hz.")
            return
        index = bisect_left(samples, requested)
        # The charts use a log axis, so the midpoint is the geometric mean.
        if index and requested != samples[index] and requested <= math.sqrt(samples[index - 1] * samples[index]):
            index -= 1
        self._show_sample(index)

    def _show_sample(self, index: int):
        aligned = self.aligned
        frequency = float(aligned.frequency[index])
        self.frequency.set(str(frequency))
        self.notice.set(f"Selected sample {frequency:.12g} Hz")
        series = ((aligned.gain_a, aligned.gain_b, aligned.gain_delta),
                  (aligned.phase_a, aligned.phase_b, aligned.phase_delta))
        for values, traces in zip(self.values, series, strict=True):
            a, b, delta = (float(trace[index]) for trace in traces)
            for value, text in zip(values, (f"{a:.8g}", f"{b:.8g}", f"{delta:+.8g}"), strict=True):
                value.set(text)
        for marker in self.markers:
            marker.set_xdata((frequency, frequency))
        for toolbar in self.toolbars:
            toolbar.canvas.draw_idle()


def _visible_band(plot: ResponseComparisonPlot, visible: tuple[float, float]) -> tuple[float, float]:
    available = plot.frequency_range
    if available is None:
        raise ValueError("The comparison has no shared frequency range.")
    minimum, maximum = sorted(visible)
    band = max(minimum, available[0]), min(maximum, available[1])
    if band[0] >= band[1]:
        raise ValueError("The visible view must cover a frequency interval in the verified comparison.")
    return band


def _inspect_visible_band(plot: ResponseComparisonPlot, visible: tuple[float, float], notice: StringVar) -> None:
    try:
        lower, upper = _visible_band(plot, visible)
        summary = summarize_comparison_band(plot, frequency_band_hz=(lower, upper))
    except ValueError as exc:
        notice.set(str(exc))
        return
    lines = [f"Visible band {lower}–{upper} Hz · {summary['difference_samples']} aligned samples"]
    assessment = summary.get("difference_assessment")
    if assessment is None:
        lines.append("No recorded difference limits")
    else:
        lines.append("Within recorded limits" if assessment["status"] == "within_limits" else "Outside recorded limits")
    for metric, label, unit in (("gain_db", "Gain", "dB"), ("phase_deg", "Phase", "°")):
        peak = summary["difference_peaks"][metric]
        line = f"{label} peak (B − A) {peak['delta']:+.8g} {unit} at {peak['frequency_hz']:.8g} Hz"
        if assessment and (check := assessment["metrics"].get(metric)):
            relation = "within" if check["within_limit"] else "exceeds"
            line += f" · {relation} {check['limit']:.8g} {unit} limit"
        lines.append(line)
    notice.set("\n".join(lines))


def _save_visible_band(window, plot: ResponseComparisonPlot, visible: tuple[float, float],
                       notice: StringVar, *, as_json: bool = False) -> None:
    try:
        band = _visible_band(plot, visible)
    except ValueError as exc:
        notice.set(str(exc))
        return
    suffix, label, writer = (".json", "JSON comparison report", write_comparison_band_json) if as_json else (
        ".csv", "CSV differences", write_comparison_band_csv,
    )
    chosen = filedialog.asksaveasfilename(
        parent=window, title="Save visible comparison band", initialfile=f"comparison-band{suffix}",
        defaultextension=suffix, confirmoverwrite=False, filetypes=((label, f"*{suffix}"),),
    )
    if not chosen:
        return
    path = Path(chosen)
    if path.suffix.lower() != suffix:
        notice.set(f"Choose a {suffix} filename for the visible band.")
        return
    try:
        result = writer(plot, path, frequency_band_hz=band)
    except (ValueError, OSError) as exc:
        notice.set(f"Could not save visible band. {exc}")
        return
    notice.set(f"Saved {result['difference_samples']} samples to {path.name} · {band[0]:.12g}–{band[1]:.12g} Hz")


def _add_visible_band_actions(window, tabs: ttk.Notebook, toolbars: list[_ComparisonToolbar],
                              plot: ResponseComparisonPlot) -> None:
    notice = StringVar(window)
    axes = [toolbar.canvas.figure.axes[0] for toolbar in toolbars]

    def active_axis():
        return axes[tabs.index("current")]

    def clear_for_tab(event):
        notice.set("")

    def clear_for_axis(axis):
        if axis is active_axis():
            notice.set("")

    tabs.bind("<<NotebookTabChanged>>", clear_for_tab, add=True)
    for axis in axes:
        axis.callbacks.connect("xlim_changed", clear_for_axis)

    actions = ttk.Frame(window)
    actions.pack(fill="x", padx=12)
    ttk.Button(actions, text="Inspect visible band",
               command=lambda: _inspect_visible_band(plot, active_axis().get_xlim(), notice)).pack(side="left")
    ttk.Button(actions, text="Save visible band CSV…",
               command=lambda: _save_visible_band(window, plot, active_axis().get_xlim(), notice)).pack(side="left", padx=(6, 0))
    ttk.Button(actions, text="Save band JSON…",
               command=lambda: _save_visible_band(window, plot, active_axis().get_xlim(), notice, as_json=True)
               ).pack(side="left", padx=(6, 0))
    status = ttk.Label(window, textvariable=notice, justify="left")
    status.pack(fill="x", padx=12)
    status.bind("<Configure>", lambda event: status.configure(wraplength=event.width))


def build_bundle_plot(window, plot: ResponseComparisonPlot) -> None:
    tabs = ttk.Notebook(window)
    tabs.pack(fill="both", expand=True, padx=12, pady=(12, 6))
    tabs.enable_traversal()
    views = [("Responses", False)]
    toolbars = []
    if plot.aligned is not None:
        views.append(("Differences (B − A)", True))
    for label, differences in views:
        view = ttk.Frame(tabs)
        tabs.add(view, text=label)
        figure = Figure(figsize=(7.5, 5), layout="constrained")
        canvas = EmbeddedFigureCanvas(figure, master=view)
        draw_verified_response_plot(figure, plot, differences=differences)
        toolbar = _ComparisonToolbar(canvas, view, pack_toolbar=False)
        toolbar.update()
        toolbar.pack(side="top", anchor="w")
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw()
        toolbar.push_current()
        toolbars.append(toolbar)
    _FrequencyRange(window, tabs, toolbars).pack(fill="x", padx=12, pady=(0, 6))
    if plot.aligned is None:
        ttk.Label(window, text="The recorded frequency ranges do not overlap.").pack(anchor="w", padx=12)
    else:
        _FrequencyInspector(window, plot, toolbars).pack(fill="x", padx=12, pady=(0, 8))
        _add_visible_band_actions(window, tabs, toolbars, plot)
    ttk.Button(window, text="Close", command=window.destroy).pack(anchor="e", padx=12, pady=(0, 12))
