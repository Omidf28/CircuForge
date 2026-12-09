"""Tk tabs and navigation controls for verified comparison plots."""
from tkinter import ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure

from circuforge.evaluation.response_comparison import ResponseComparisonPlot, draw_verified_response_plot


class _ComparisonToolbar(NavigationToolbar2Tk):
    toolitems = tuple(item for item in NavigationToolbar2Tk.toolitems
                      if item[3] in {"home", "back", "forward", "pan", "zoom"})


def build_bundle_plot(window, plot: ResponseComparisonPlot) -> None:
    tabs = ttk.Notebook(window)
    tabs.pack(fill="both", expand=True, padx=12, pady=(12, 6))
    tabs.enable_traversal()
    views = [("Responses", False)]
    if plot.aligned is not None:
        views.append(("Differences (B − A)", True))
    for label, differences in views:
        view = ttk.Frame(tabs)
        tabs.add(view, text=label)
        figure = Figure(figsize=(7.5, 5), layout="constrained")
        canvas = FigureCanvasTkAgg(figure, master=view)
        draw_verified_response_plot(figure, plot, differences=differences)
        toolbar = _ComparisonToolbar(canvas, view, pack_toolbar=False)
        toolbar.update()
        toolbar.pack(side="top", anchor="w")
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw()
    if plot.aligned is None:
        ttk.Label(window, text="The recorded frequency ranges do not overlap.").pack(anchor="w", padx=12)
    ttk.Button(window, text="Close", command=window.destroy).pack(anchor="e", padx=12, pady=(0, 12))
