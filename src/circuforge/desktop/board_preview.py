"""Orthographic preview and direct editing of the placement draft."""

from collections.abc import Callable
from dataclasses import dataclass
from math import asin, atan2, cos, degrees, hypot, pi, radians, sin, sqrt
from tkinter import BooleanVar, StringVar, ttk

import numpy as np
from matplotlib.backend_bases import MouseButton
from matplotlib.colors import LightSource, to_rgb
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Text3D

from circuforge.desktop.board_mesh import drilled_faces
from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
from circuforge.desktop.package_measure import measurements
from circuforge.desktop.package_mesh import (
    BOARD_THICKNESS_MM, PIN_BOTTOM, PIN_TOP, hit_height, package_surfaces,
)
from circuforge.domain.board_placement import (
    BoardLayout, Bounds, Pad, Placement, courtyard, geometry_findings, placed_pads,
)
from circuforge.domain.board_routing import DEFAULT_RULES, RoutingRules, Trace
from circuforge.domain.rc_router import display_route
from circuforge.domain.ground_plane import fill

_WARNING_COLOR = "#9f1239"
_PAIRS = {"J1 – R1": ("J1", "R1"), "J1 – C1": ("J1", "C1"), "R1 – C1": ("R1", "C1")}
_NAVIGATION = "Drag to orbit · Illustrative 0805 parts and 2.54 mm header"
_EDIT = "Drag a part to move · Right-click to rotate 90° · Esc cancels"
_VIEWS = {
    "Top": (90, -90),
    "Bottom": (-90, 90),  # Flip about the board's Y axis.
    "Isometric": (degrees(asin(1 / sqrt(3))), -45),
}


@dataclass(frozen=True)
class _Drag:
    part: Placement
    pixel: tuple[int, int]
    # Freeze the screen-to-board transform so a redraw cannot shift the grab point.
    inverse: np.ndarray


def _pick(axes, pixel, layout: BoardLayout) -> _Drag | None:
    """Intersect the orthographic viewing ray with each body, including its sides."""
    matrix = axes.get_proj()
    # In orthographic projection w is constant. Convert XY and Z to display pixels.
    projection = axes.transData.get_affine().get_matrix()[:2] @ matrix[[0, 1, 3]] / matrix[3, 3]
    inverse = np.linalg.inv(projection[:, :2])
    origin = inverse @ (pixel - projection[:, 3])
    slope = -inverse @ projection[:, 2]
    nearest = None
    highest = 0.
    for part in layout.placements:
        height = hit_height(part, origin, slope)
        if height > highest:
            highest = height
            nearest = _Drag(part, pixel, inverse)
    return nearest


@dataclass(frozen=True)
class PreviewPart:
    ref: str
    bounds: Bounds
    height: float
    pads: tuple[Pad, ...]


def preview_parts(layout: BoardLayout) -> tuple[PreviewPart, ...]:
    def height(part):
        return max(z for surface in package_surfaces(part) for face in surface.faces for _, _, z in face)

    return tuple(PreviewPart(part.ref, courtyard(part), height(part), placed_pads(part))
                 for part in layout.placements)


class _Substrate(Poly3DCollection):
    def do_3d_projection(self):
        # The nearest board corner would otherwise occlude copper on the top face.
        super().do_3d_projection()
        return 1e6 if self.axes.elev % 360 < 180 else -1e6


class _FrontLabel(Text3D):
    def draw(self, renderer):
        if self.axes.elev % 360 < 180:
            super().draw(renderer)


class _BackCopper(Poly3DCollection):
    def do_3d_projection(self):
        super().do_3d_projection()
        # Draw behind the substrate from above, in front of it from below.
        return float("inf") if self.axes.elev % 360 < 180 else float("-inf")


class LedPackage(Poly3DCollection):
    """Reuse projected geometry and change only the resin face colors."""

    def __init__(self, surfaces, color, label):
        faces = [f for s in surfaces for f in s.faces]
        rgb = np.array([to_rgb(s.color) for s in surfaces for _ in s.faces])
        lens = np.array([s.name == "lens" for s in surfaces for _ in s.faces])
        # Smooth radial highlight on the dome, independent of the lead colors.
        normals = np.array([np.mean(f, axis=0) for f in faces])[lens]
        normals[:, :2] -= normals[:, :2].mean(axis=0)
        shine = np.exp(-((normals[:, 0]+1)**2 + (normals[:, 1]+1)**2)/1.6)[:, None]
        tint = np.array(to_rgb(color))
        rgb[lens] = .08 + .25*tint + .23*shine
        self.dark = rgb.copy()
        rgb[lens] = tint + (1-tint)*shine
        self.bright = rgb
        self.lit = False
        super().__init__(faces, facecolors=self.dark, linewidths=0, label=label, antialiased=False)

    def illuminate(self, on):
        if self.lit == on:
            return False
        self.lit = bool(on)
        self.set_facecolor(self.bright if on else self.dark)
        return True


def _draw_package(axes, part: Placement, warning: bool, *, ref: str | None = None,
                  led_color=None, state=None, front_only=False):
    front = None
    for rear in ((False,) if front_only else (False, True)):
        surfaces = package_surfaces(part, rear=rear, state=state)
        if not surfaces:
            continue
        faces = [face for surface in surfaces for face in surface.faces]
        colors = [_WARNING_COLOR if warning else surface.color
                  for surface in surfaces for _ in surface.faces]
        collection = _BackCopper if rear else Poly3DCollection
        label = f"{ref or part.ref} tails" if rear else f"{ref or part.ref} package"
        light = LightSource(azdeg=70, altdeg=-45 if rear else 45)
        # Already a 3D artist. The camera owns the limits. Matplotlib 3.11
        # otherwise includes unused padding from mixed-size faces in autoscaling.
        if led_color and not rear and not warning:
            artist = LedPackage(surfaces, led_color, label)
        else:
            artist = collection(faces, facecolors=colors, shade=True, lightsource=light,
                                linewidths=0, label=label, antialiased=False)
        axes.add_collection(artist, autolim=False)
        if not rear:
            front = artist
    return front


def _ring(axes, centre, diameter, drill, layer, label):
    """Annular copper around a plated hole on one side of the board."""
    back = layer == "B.Cu"
    z = -BOARD_THICKNESS_MM - .05 if back else .05
    x, y = centre

    def circle(radius):
        return [(x + radius * cos(i * pi / 12), y + radius * sin(i * pi / 12), z) for i in range(25)]

    outer, inner = circle(diameter / 2), circle(drill / 2)
    faces = [[outer[i], outer[i + 1], inner[i + 1], inner[i]] for i in range(24)]
    collection = _BackCopper if back else Poly3DCollection
    axes.add_collection3d(collection(faces, facecolors="#ffe19a", edgecolors="none", label=label))


def _trace_face(trace: Trace):
    """Round-ended strip on the corresponding face, in board coordinates."""
    x1, y1 = trace.start
    x2, y2 = trace.end
    heading = atan2(y2 - y1, x2 - x1)
    radius = trace.width_mm / 2
    z = .04 if trace.layer == "F.Cu" else -BOARD_THICKNESS_MM - .04
    points = []
    for (x, y), angle in ((trace.start, heading + pi / 2), (trace.end, heading - pi / 2)):
        for step in range(9):
            theta = angle + step * pi / 8
            points.append((x + radius * cos(theta), y + radius * sin(theta), z))
    return points


def _prism(axes, bounds: Bounds, low: float, high: float, color: str, *, alpha: float = 1, substrate=False):
    x1, y1, x2, y2 = bounds
    footprint = ((x1, y1), (x2, y1), (x2, y2), (x1, y2))
    bottom = [(x, y, low) for x, y in footprint]
    top = [(x, y, high) for x, y in footprint]
    sides = [[bottom[i], bottom[(i + 1) % 4], top[(i + 1) % 4], top[i]] for i in range(4)]
    collection = _Substrate if substrate else Poly3DCollection
    axes.add_collection3d(collection([bottom, *sides, top], facecolors=color, edgecolors="#192a35",
                                     linewidths=.35, alpha=alpha))


class BoardPreview(ttk.Frame):
    def __init__(self, parent, layout: BoardLayout, *, net: str | None = None, copper=False,
                 rules: RoutingRules = DEFAULT_RULES, snap: Callable[[float, float], tuple[float, float]],
                 place: Callable[[Placement], None], selected: StringVar, on_select: Callable[[], None]):
        super().__init__(parent, padding=10)
        self.layout = layout
        self._snap = snap
        self._place = place
        self.selected = selected
        self._on_select = on_select
        self._drag: _Drag | None = None
        self._draft: Placement | None = None
        self.editing = BooleanVar(self)
        self.hint = StringVar(self, value=_NAVIGATION)
        self.rules = rules
        self.net = net
        self.copper = copper
        self.net_notice = StringVar(self)
        self.geometry_notice = StringVar(self)
        self.pair = StringVar(self, value="Off")
        self.dimensions = BooleanVar(self)
        self.distance_notice = StringVar(self)
        self.collision_notice = StringVar(self)
        self.redraw_id = None
        self.parts: tuple[PreviewPart, ...] = ()
        views = ttk.Frame(self)
        views.pack(fill="x", pady=(0, 4))
        for name in _VIEWS:
            ttk.Button(views, text=name, width=len(name) + 2,
                       command=lambda name=name: self.set_view(name)).pack(side="left", padx=(0, 4))
        self.fullscreen_button = ttk.Button(views, text="Full screen (F11)", width=21, command=self.toggle_fullscreen)
        self.fullscreen_button.pack(side="right")
        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x")
        for label, action in (("Zoom in", lambda: self._zoom(.8)), ("Zoom out", lambda: self._zoom(1.25)),
                              ("Reset view", self.reset_view)):
            ttk.Button(toolbar, text=label, command=action, width=len(label) + 1).pack(side="left", padx=(0, 4))
        self.part_selector = ttk.Combobox(toolbar, state="readonly", width=3, textvariable=selected,
                                          values=tuple(p.ref for p in layout.placements))
        self.part_selector.pack(side="left", padx=(2, 4))
        self.part_selector.bind("<<ComboboxSelected>>", lambda event: self._on_select())
        ttk.Button(toolbar, text="Focus", width=6, command=self.focus_part).pack(side="left", padx=(0, 6))
        self.edit_button = ttk.Checkbutton(toolbar, text="Edit parts", variable=self.editing,
                                           command=self._change_mode)
        self.edit_button.pack(side="left")
        ruler = ttk.Frame(self)
        ruler.pack(fill="x", pady=(4, 0))
        ttk.Label(ruler, text="Measure").pack(side="left")
        self.pair_selector = ttk.Combobox(ruler, state="readonly", width=10, textvariable=self.pair,
                                          values=("Off", *_PAIRS))
        self.pair_selector.pack(side="left", padx=6)
        self.pair_selector.bind("<<ComboboxSelected>>", lambda event: self._schedule_redraw())
        self.dimension_button = ttk.Checkbutton(ruler, variable=self.dimensions,
                                                command=self._schedule_redraw)
        self.dimension_button.pack(side="right")
        self.distance_label = ttk.Label(self, textvariable=self.distance_notice, foreground="#155e75")
        ttk.Label(self, textvariable=self.hint, wraplength=445).pack(anchor="w", pady=4)
        self.collision_label = ttk.Label(self, textvariable=self.collision_notice, wraplength=440)
        self.collision_label.pack(anchor="w")
        ttk.Label(self, textvariable=self.net_notice).pack(anchor="w")
        ttk.Label(self, textvariable=self.geometry_notice, wraplength=420).pack(anchor="w")
        # Close-ups can put other 3D labels far outside the viewport. Keep
        # them out of layout calculations so the axes never collapse.
        figure = Figure(figsize=(7, 5))
        figure.subplots_adjust(left=.04, bottom=.06, right=.96, top=.98)
        self.axes = figure.add_subplot(projection="3d", proj_type="ortho")
        self.canvas = EmbeddedFigureCanvas(figure, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.mpl_connect("scroll_event", lambda event: self._zoom(.8 if event.step > 0 else 1.25))
        self.canvas.mpl_connect("button_press_event", self._press)
        self.canvas.mpl_connect("motion_notify_event", self._motion)
        self.canvas.mpl_connect("button_release_event", self._release)
        parent.bind("<F11>", self.toggle_fullscreen, add="+")
        parent.bind("<Escape>", self._escape, add="+")
        self.canvas.get_tk_widget().bind("<FocusOut>", self._cancel, add="+")
        self._draw()
        self.reset_view()
        # The packed rows have not been laid out yet. Include padding at high DPI.
        row_widths = [sum(widget.winfo_reqwidth() + 6 for widget in row.winfo_children())
                      for row in (views, toolbar, ruler)]
        parent.minsize(max(480, max(row_widths) + 20), 400)

    def toggle_fullscreen(self, event=None):
        self._cancel()
        window = self.winfo_toplevel()
        enter = not self.tk.getboolean(window.attributes("-fullscreen"))
        window.attributes("-fullscreen", enter)
        self.fullscreen_button.configure(text="Exit full screen (F11)" if enter else "Full screen (F11)")
        return "break"

    def _escape(self, event=None):
        if self._drag is not None:
            self._cancel()
        elif self.tk.getboolean(self.winfo_toplevel().attributes("-fullscreen")):
            return self.toggle_fullscreen()
        return "break"

    def set_view(self, name: str):
        """Keep the current framing when changing the viewing direction."""
        self._cancel()
        if name == "Bottom" and self.editing.get():
            self.edit_button.invoke()
        elevation, azimuth = _VIEWS[name]
        self.axes.view_init(elev=elevation, azim=azimuth, roll=0)
        self._update_axes()
        self.canvas.draw_idle()

    def focus_part(self):
        """Frame the rotated courtyard and the full exposed height of the part."""
        self._cancel()
        part = next(p for p in preview_parts(self.layout) if p.ref == self.selected.get())
        if part.ref != "J1" and sin(radians(self.axes.elev)) <= 0:
            self.set_view("Top")
        x1, y1, x2, y2 = part.bounds
        bottom = PIN_BOTTOM if part.ref == "J1" else 0.
        self._set_limits(((x1 - .5, x2 + .5), (y2 + .5, y1 - .5), (bottom - .5, part.height + 1.)))
        self.canvas.draw_idle()

    def set_layout(self, layout: BoardLayout):
        self._cancel()
        resized = layout.size != self.layout.size
        self.layout = layout
        if resized:
            self.reset_view()
        self._schedule_redraw()

    def set_display(self, net: str | None, copper: bool):
        self.net = net
        self.copper = copper
        self._schedule_redraw()

    def _change_mode(self):
        self._cancel()
        if self.editing.get():
            self.axes.disable_mouse_rotation()
            if sin(radians(self.axes.elev)) < .15:
                self.reset_view()
            self.hint.set(_EDIT)
        else:
            self.axes.mouse_init()
            self.hint.set(_NAVIGATION)

    def _press(self, event):
        if not self.editing.get() or event.inaxes is not self.axes or self._drag:
            return
        if event.button not in (MouseButton.LEFT, MouseButton.RIGHT) or sin(radians(self.axes.elev)) < .15:
            return
        hit = _pick(self.axes, (event.x, event.y), self.layout)
        if hit is None:
            return
        part = hit.part
        if event.button == MouseButton.RIGHT:
            self._place(Placement(ref=part.ref, x_mm=part.x_mm, y_mm=part.y_mm,
                                  rotation_deg=(part.rotation_deg + 90) % 360))
        else:
            if self.selected.get() != part.ref:
                self.selected.set(part.ref)
                self._on_select()
            self._drag = hit
            self.hint.set(f"{part.ref} · Drag to move · Esc cancels")

    def _motion(self, event):
        drag = self._drag
        if drag is None:
            return
        delta = np.array((event.x, event.y)) - drag.pixel
        draft = None
        if event.inaxes is self.axes and hypot(*delta) >= 3:
            dx, dy = drag.inverse @ delta
            x, y = self._snap(drag.part.x_mm + dx, drag.part.y_mm + dy)
            try:
                draft = Placement(ref=drag.part.ref, x_mm=x, y_mm=y, rotation_deg=drag.part.rotation_deg)
            except ValueError:
                self.hint.set("Outside coordinate range · Release to cancel")
            else:
                self.hint.set(f"{draft.ref} · X {x:g} mm · Y {y:g} mm · Esc cancels")
        else:
            self.hint.set("Release to cancel")
        if draft != self._draft:
            self._draft = draft
            self._schedule_redraw()

    def _release(self, event):
        if not self.editing.get() and event.button == MouseButton.LEFT:
            self._update_axes()
            self.canvas.draw_idle()
            return
        if self._drag is None or event.button != MouseButton.LEFT:
            return
        self._motion(event)
        draft = self._draft
        self._cancel()
        if draft is not None:
            self._place(draft)

    def _cancel(self, event=None):
        if self._drag is not None:
            self._drag = self._draft = None
            self.hint.set(_EDIT)
            self._schedule_redraw()

    def _schedule_redraw(self):
        if self.redraw_id is None:
            self.redraw_id = self.after_idle(self._draw)

    def _measure(self, layout: BoardLayout):
        results = measurements(layout)
        collisions = ["–".join(m.refs) for m in results if m.collision]
        contacts = ["–".join(m.refs) for m in results if not m.collision and m.gap_mm == 0]
        status = []
        if collisions:
            status.append("3D collision  " + ", ".join(collisions))
        if contacts:
            status.append("Touching  " + ", ".join(contacts))
        self.collision_notice.set(" · ".join(status) or "No 3D body contact")
        color = _WARNING_COLOR if collisions else "#92400e" if contacts else "#21604b"
        self.collision_label.configure(foreground=color)
        if self.dimensions.get():
            self._draw_dimensions()
        pair = _PAIRS.get(self.pair.get())
        if pair is None:
            self.distance_label.pack_forget()
            self.distance_notice.set("")
            return
        result = next(m for m in results if set(m.refs) == set(pair))
        gap = "<0.001" if 0 < result.gap_mm < .001 else f"{result.gap_mm:.3f}"
        self.distance_notice.set(f"XY centres  {result.centre_mm:.3f} mm    ·    3D gap  {gap} mm")
        self.distance_label.pack(anchor="w", before=self.collision_label)
        x, y = zip(*result.centres, strict=True)
        self.axes.plot(x, y, [.06, .06], color="#00cfe8", linestyle="--", marker="o",
                       markeredgecolor="#164e63", linewidth=2, zorder=900, label="XY centre spacing")

    def _draw_dimensions(self):
        width, height = self.layout.size.width_mm, self.layout.size.height_mm
        for x, y, length in (((0, width), (-1, -1), width), ((-1, -1), (0, height), height)):
            label = f"{length:g} mm"
            self.axes.plot(x, y, [0, 0], marker="o", markersize=3, color="#155e75",
                           linewidth=1, label=label, zorder=901)
            self.axes.text(sum(x) / 2, sum(y) / 2, 0, label, ha="center", va="center",
                           fontsize=9, color="#155e75", zorder=902, clip_on=True,
                           bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#155e75", lw=.6))

    def _draw(self):
        self.redraw_id = None
        axes = self.axes
        limits = axes.get_xlim(), axes.get_ylim(), axes.get_zlim()
        have_view = bool(self.parts)
        view = axes.elev, axes.azim, axes.roll
        axes.clear()
        layout = self.layout.place(self._draft) if self._draft else self.layout
        self.parts = preview_parts(layout)
        findings = geometry_findings(layout)
        self.geometry_notice.set(" · ".join(finding.message for finding in findings))
        flagged = {ref for finding in findings for ref in finding.refs}
        self.dimension_button.configure(text=f"Board  {layout.size} × {BOARD_THICKNESS_MM:g} mm")
        if layout.holes or layout.size.vertices:
            faces, colors = zip(*drilled_faces(layout, BOARD_THICKNESS_MM))
            axes.add_collection3d(_Substrate(faces, facecolors=colors, edgecolors="none",
                                            antialiaseds=False, label="Drilled board" if layout.holes else "Board outline"))
        else:
            _prism(axes, (0, 0, layout.size.width_mm, layout.size.height_mm), -BOARD_THICKNESS_MM, 0,
                   "#21604b", substrate=True)
        for index, area in enumerate(layout.keepouts, 1):
            # Keep the through opening visible if a user rectangle covers it.
            covers_hole = any(area.left < h.x_mm + h.diameter_mm / 2 and area.right > h.x_mm - h.diameter_mm / 2
                              and area.top < h.y_mm + h.diameter_mm / 2 and area.bottom > h.y_mm - h.diameter_mm / 2
                              for h in layout.holes)
            for z, collection in ((.01, Poly3DCollection), (-BOARD_THICKNESS_MM - .01, _BackCopper)):
                axes.add_collection3d(collection(
                    [[(x, y, z) for x, y in area.corners]], facecolors="#b5513c00" if covers_hole else "#b5513c",
                    edgecolors="#ffbc83", label=f"Keep-out {index}",
                ))
        route = display_route(layout, self.rules) if self.copper and not self._draft else None
        traces = route.traces if route else ()
        plane = fill(layout, route, self.rules) if route and self.net in (None, "GND") else ()
        if plane:
            z = -BOARD_THICKNESS_MM - .005
            faces = [[(x, y, z), (u, y, z), (u, v, z), (x, v, z)] for x, y, u, v in plane]
            axes.add_collection3d(_BackCopper(faces, facecolors="#23766c", edgecolors="none",
                                              label="B.Cu GND plane"))
        for trace in traces:
            if self.net is None or self.net == trace.net:
                back = trace.layer == "B.Cu"
                collection = _BackCopper if back else Poly3DCollection
                color = "#72baff" if back else ("#a5f3fc" if self.net else "#ffb060")
                axes.add_collection3d(collection(
                    [_trace_face(trace)], facecolors=color,
                    edgecolors="none", label=f"{trace.layer} {trace.net}",
                ))
        if route and route.vias:
            for via in route.vias:
                if self.net is None or self.net == via.net:
                    for layer in ("F.Cu", "B.Cu"):
                        _ring(axes, via.centre, via.diameter_mm, via.drill_mm, layer, f"Via {layer} {via.net}")
        for part in self.parts:
            for pad in part.pads:
                if pad.drill_mm:
                    _ring(axes, (pad.x_mm, pad.y_mm), pad.width_mm, pad.drill_mm, "B.Cu", f"Pin {pad.net}")
        marked_pads = []
        pin_ids = []
        for placement, part in zip(layout.placements, self.parts, strict=True):
            warning = part.ref in flagged
            _draw_package(axes, placement, warning)
            for index, pad in enumerate(part.pads, 1):
                half_w, half_h = pad.width_mm / 2, pad.height_mm / 2
                color = "#f7de8a" if index == 1 else "#d7a648"
                if pad.net == self.net:
                    color = "#a5f3fc"
                    pin_ids.append(f"{part.ref}.{index}")
                    # Keep markers above the terminals and post tips.
                    marked_pads.append((pad.x_mm, pad.y_mm, part.height + .15))
                _prism(axes, (pad.x_mm - half_w, pad.y_mm - half_h, pad.x_mm + half_w, pad.y_mm + half_h),
                       0, .04, color)
            x1, y1, x2, y2 = part.bounds
            axes.add_artist(_FrontLabel(
                (x1 + x2) / 2, (y1 + y2) / 2, part.height + .55,
                f"{part.ref} !" if warning else part.ref, zdir=None, ha="center", va="bottom", clip_on=True,
                color=_WARNING_COLOR if warning else "#18232c", fontsize=9, zorder=1000,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=.88),
            ))
        if marked_pads:
            x, y, z = zip(*marked_pads, strict=True)
            axes.scatter(x, y, z, color="#a5f3fc", edgecolors="#164e63", depthshade=False,
                         label="Highlighted net pads")
        label = f"{self.net} · {', '.join(pin_ids)}" if pin_ids else ""
        if route is not None:
            layers = "F.Cu + B.Cu" if plane or any(self.net in (None, v.net) for v in route.vias) else "F.Cu"
            label = " · ".join(filter(None, (label, layers if traces else "Copper hidden")))
            if layout.copper is not None and route.error:
                label += " · Manual draft"
        self.net_notice.set(label)
        self._measure(layout)
        axes.set(xlabel="X (mm)", ylabel="Y (mm)", zlabel="Z (mm)")
        axes.view_init(*view)
        if have_view:
            self._set_limits(limits)
        self.canvas.draw_idle()

    def _set_limits(self, limits):
        self.axes.set(xlim=limits[0], ylim=limits[1], zlim=limits[2])
        self.axes.set_box_aspect(tuple(abs(b - a) for a, b in limits))
        self._update_axes()

    def _update_axes(self):
        # The Z ticks coincide in a plan view. At close range the board
        # itself covers the tick labels, so leave the plot clear.
        left, right = self.axes.get_xlim()
        if abs(cos(radians(self.axes.elev))) < .01 or abs(right - left) < self.layout.size.width_mm:
            self.axes.set_axis_off()
        else:
            self.axes.set_axis_on()

    def reset_view(self):
        self._cancel()
        bounds = [part.bounds for part in preview_parts(self.layout)]
        x1 = min(0, *(box[0] for box in bounds))
        y1 = min(0, *(box[1] for box in bounds))
        x2 = max(self.layout.size.width_mm, *(box[2] for box in bounds))
        y2 = max(self.layout.size.height_mm, *(box[3] for box in bounds))
        self.axes.view_init(elev=31, azim=-67, roll=0)
        self._set_limits(((x1 - 2, x2 + 2), (y2 + 2, y1 - 2), (PIN_BOTTOM - 1, PIN_TOP + 1)))
        self.canvas.draw_idle()

    def _zoom(self, factor: float):
        if self._drag is not None:
            return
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
