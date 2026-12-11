"""Read-only, millimetre-scale Matplotlib preview of the placement draft."""

from dataclasses import dataclass
from tkinter import ttk

from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
from circuforge.domain.board_placement import (
    BOARD_HEIGHT_MM, BOARD_WIDTH_MM, BoardLayout, Bounds, Pad, courtyard, placed_pads,
)

BOARD_THICKNESS_MM = 1.6
_HEIGHTS = {"R1": .65, "C1": 1.0, "J1": 2.5}
_COLORS = {"R1": "#304252", "C1": "#a77949", "J1": "#405369"}


@dataclass(frozen=True)
class PreviewPart:
    ref: str
    bounds: Bounds
    height: float
    pads: tuple[Pad, ...]


def preview_parts(layout: BoardLayout) -> tuple[PreviewPart, ...]:
    return tuple(PreviewPart(part.ref, courtyard(part), _HEIGHTS[part.ref], placed_pads(part))
                 for part in layout.placements)


def _prism(axes, bounds: Bounds, low: float, high: float, color: str, *, alpha: float = 1):
    x1, y1, x2, y2 = bounds
    footprint = ((x1, y1), (x2, y1), (x2, y2), (x1, y2))
    bottom = [(x, y, low) for x, y in footprint]
    top = [(x, y, high) for x, y in footprint]
    sides = [[bottom[i], bottom[(i + 1) % 4], top[(i + 1) % 4], top[i]] for i in range(4)]
    axes.add_collection3d(Poly3DCollection([bottom, *sides, top], facecolors=color, edgecolors="#192a35",
                                          linewidths=.35, alpha=alpha))


class BoardPreview(ttk.Frame):
    def __init__(self, parent, layout: BoardLayout):
        super().__init__(parent, padding=10)
        self.layout = layout
        self.redraw_id = None
        self.parts: tuple[PreviewPart, ...] = ()
        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x")
        for label, action in (("Zoom in", lambda: self._zoom(.8)), ("Zoom out", lambda: self._zoom(1.25)),
                              ("Reset view", self.reset_view)):
            ttk.Button(toolbar, text=label, command=action).pack(side="left", padx=(0, 6))
        ttk.Label(self, text="Drag to orbit. Component bodies are placeholders.").pack(anchor="w", pady=6)
        figure = Figure(figsize=(7, 5), layout="constrained")
        self.axes = figure.add_subplot(projection="3d", proj_type="ortho")
        self.canvas = EmbeddedFigureCanvas(figure, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.mpl_connect("scroll_event", lambda event: self._zoom(.8 if event.step > 0 else 1.25))
        self._draw()
        self.reset_view()

    def set_layout(self, layout: BoardLayout):
        self.layout = layout
        if self.redraw_id is None:
            self.redraw_id = self.after_idle(self._draw)

    def _draw(self):
        self.redraw_id = None
        axes = self.axes
        limits = axes.get_xlim(), axes.get_ylim(), axes.get_zlim()
        have_view = bool(self.parts)
        view = axes.elev, axes.azim, axes.roll
        axes.clear()
        self.parts = preview_parts(self.layout)
        _prism(axes, (0, 0, BOARD_WIDTH_MM, BOARD_HEIGHT_MM), -BOARD_THICKNESS_MM, 0, "#21604b")
        for part in self.parts:
            _prism(axes, part.bounds, .04, part.height, _COLORS[part.ref], alpha=.65)
            for index, pad in enumerate(part.pads, 1):
                half_w, half_h = pad.width_mm / 2, pad.height_mm / 2
                _prism(axes, (pad.x_mm - half_w, pad.y_mm - half_h, pad.x_mm + half_w, pad.y_mm + half_h),
                       0, .04, "#f7de8a" if index == 1 else "#d7a648")
            x1, y1, x2, y2 = part.bounds
            axes.text((x1 + x2) / 2, (y1 + y2) / 2, part.height + .35,
                      part.ref, ha="center", color="#18232c")
        axes.set(xlabel="X (mm)", ylabel="Y (mm)", zlabel="Z (mm)")
        axes.view_init(*view)
        if have_view:
            self._set_limits(limits)
        self.canvas.draw_idle()

    def _set_limits(self, limits):
        self.axes.set(xlim=limits[0], ylim=limits[1], zlim=limits[2])
        self.axes.set_box_aspect(tuple(abs(b - a) for a, b in limits))

    def reset_view(self):
        bounds = [part.bounds for part in preview_parts(self.layout)]
        x1 = min(0, *(box[0] for box in bounds))
        y1 = min(0, *(box[1] for box in bounds))
        x2 = max(BOARD_WIDTH_MM, *(box[2] for box in bounds))
        y2 = max(BOARD_HEIGHT_MM, *(box[3] for box in bounds))
        self.axes.view_init(elev=31, azim=-67, roll=0)
        self._set_limits(((x1 - 2, x2 + 2), (y2 + 2, y1 - 2), (-BOARD_THICKNESS_MM - 1, 5)))
        self.canvas.draw_idle()

    def _zoom(self, factor: float):
        limits = self.axes.get_xlim(), self.axes.get_ylim(), self.axes.get_zlim()
        span = abs(limits[0][1] - limits[0][0]) * factor
        if 1 <= span <= 4000:
            new = tuple(((a + b) / 2 - (b - a) * factor / 2, (a + b) / 2 + (b - a) * factor / 2)
                        for a, b in limits)
            self._set_limits(new)
            self.canvas.draw_idle()

    def destroy(self):
        if self.redraw_id is not None:
            self.after_cancel(self.redraw_id)
            self.redraw_id = None
        super().destroy()
