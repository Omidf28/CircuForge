"""Screen-local placement editor for the reference RC board."""

from decimal import Decimal
from math import ceil, floor
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from circuforge.desktop.copper_editor import CopperEditor
from circuforge.desktop.edit_history import EditHistory, bind_history
from circuforge.desktop.history_panel import HistoryPanel
from circuforge.desktop.outline_editor import OutlineEditor, grid_segments
from circuforge.desktop.placement_comparison import show_placement_comparison
from circuforge.desktop.routing_settings import RoutingSettings
from circuforge.domain.auto_placement import auto_place
from circuforge.domain.board_placement import (
    BOARD_LAYERS, FOOTPRINTS, HOLE_MARGIN_MM, MAX_HOLES, MAX_KEEPOUTS,
    BoardDocument, BoardLayout, BoardSize, Keepout, MountingHole, Placement,
    courtyard, geometry_findings, geometry_issues, load_board_document, load_layout, placed_pads,
    reference_layout, save_layout,
)
from circuforge.domain.board_routing import DEFAULT_RULES, RoutingRules
from circuforge.domain.rc_router import display_route, route_layout
from circuforge.domain.ground_plane import fill
from circuforge.synthesis.fabrication import export_fabrication
from circuforge.evaluation.placement_report import export_placement_report, load_placement_report
from circuforge.synthesis.kicad_board import export_reference_board
from circuforge.synthesis.kicad_project import (
    export_reference_project, load_kicad_project_placement, load_reference_rc_passives,
)


PLACEMENT_HISTORY_LIMIT = 50
BOARD_TITLE = "CircuForge · Reference RC board"
ALL_NETS = "All nets"
NETS = tuple(dict.fromkeys(pad.net for footprint in FOOTPRINTS.values() for pad in footprint.pads))
NET_HIGHLIGHT = "#a5f3fc"
GEOMETRY_HIGHLIGHT = "#fda4af"
GRID_STEPS = {"Off": 0.0, "0.25": .25, "0.5": .5, "1": 1.0}
NUDGE_DIRECTIONS = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}
KICAD_FILE_TYPES = (
    ("KiCad files", ("*.kicad_pcb", "*.zip")), ("KiCad PCB", "*.kicad_pcb"), ("Project ZIP", "*.zip"),
)


class BoardEditor(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=12)
        self.layout = reference_layout()
        self._saved_document: BoardDocument | None = BoardDocument(self.layout)
        self.selected = tk.StringVar(self, value="J1")
        self.x = tk.StringVar(self)
        self.y = tk.StringVar(self)
        self.angle = tk.StringVar(self)
        self.notice = tk.StringVar(self)
        self.geometry_notice = tk.StringVar(self)
        self.selected_net = tk.StringVar(self, value=ALL_NETS)
        self.net_notice = tk.StringVar(self)
        self.grid_choice = tk.StringVar(self, value="Off")
        self.drag_offset: tuple[float, float] | None = None
        self._drag_start: BoardLayout | None = None
        self.timeline = EditHistory[BoardLayout](PLACEMENT_HISTORY_LIMIT)
        self._undo, self._redo = self.timeline.past, self.timeline.future
        bind_history(self.winfo_toplevel(), self.undo, self.redo)
        self.history_panel = HistoryPanel(self, lambda: self.layout, self.jump_history)
        self.winfo_toplevel().bind("<F9>", self.history_panel.open)
        self.preview = None
        self.gerber = None
        self.rules = DEFAULT_RULES
        self.routing_settings = None

        self.file_actions = ttk.Frame(self)
        self.file_actions.pack(fill="x")
        for label, action in (("Open layout…", self.open_layout), ("Import KiCad…", self.import_pcb),
                              ("Save layout as…", self.save_layout)):
            ttk.Button(self.file_actions, text=label, command=action).pack(side="left", padx=(0, 6))
        ttk.Button(self.file_actions, text="3D preview…", command=self.open_preview).pack(side="left")
        ttk.Button(self.file_actions, text="Routing…", width=9, command=self.open_routing_settings).pack(side="right")

        exports = ttk.Frame(self)
        exports.pack(fill="x", pady=(6, 0))
        ttk.Button(exports, text="Export PCB…", command=self.export_pcb).pack(side="left", padx=(0, 6))
        ttk.Button(exports, text="Export KiCad project…", command=self.export_project).pack(side="left", padx=(0, 6))
        ttk.Button(exports, text="Placement report…", command=self.export_report).pack(side="left", padx=(0, 6))
        ttk.Button(exports, text="Open report…", command=self.open_report).pack(side="left")

        edit_actions = ttk.Frame(self)
        edit_actions.pack(fill="x", pady=(6, 0))
        self.undo_button = ttk.Button(edit_actions, text="Undo", width=-1, command=self.undo)
        self.undo_button.pack(side="left", padx=(0, 3))
        self.redo_button = ttk.Button(edit_actions, text="Redo", width=-1, command=self.redo)
        self.redo_button.pack(side="left")
        ttk.Button(edit_actions, text="History", width=-1, command=self.history_panel.open).pack(side="left", padx=3)
        ttk.Label(edit_actions, text="Grid (mm)").pack(side="left", padx=(6, 3))
        self.grid_selector = ttk.Combobox(
            edit_actions, textvariable=self.grid_choice, values=tuple(GRID_STEPS), width=4, state="readonly",
        )
        self.grid_selector.pack(side="left")
        compare = ttk.Menubutton(edit_actions, text="Compare…", width=-1)
        self.comparison_menu = tk.Menu(compare, tearoff=False)
        for label, loader, filetypes in (
            ("With saved layout…", load_layout, (("CircuForge layout", "*.json"),)),
            ("With placement report…", load_placement_report, (("Placement report", "*.json"),)),
            ("With KiCad file…", load_kicad_project_placement, KICAD_FILE_TYPES),
        ):
            self.comparison_menu.add_command(
                label=label, command=lambda read=loader, types=filetypes: self._compare_layout(read, types),
            )
        compare.configure(menu=self.comparison_menu)
        compare.pack(side="left", padx=(5, 0))
        ttk.Button(edit_actions, text="Export routed RC…", command=self.export_routed_project).pack(side="right")

        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=6)
        ttk.Label(controls, text="Part").pack(side="left")
        selector = ttk.Combobox(controls, textvariable=self.selected, values=tuple(FOOTPRINTS), width=3, state="readonly")
        selector.pack(side="left", padx=3)
        selector.bind("<<ComboboxSelected>>", self._refresh)
        for label, value in (("X mm", self.x), ("Y mm", self.y)):
            ttk.Label(controls, text=label).pack(side="left", padx=(4, 2))
            entry = ttk.Entry(controls, textvariable=value, width=7)
            entry.pack(side="left")
            entry.bind("<Return>", self.apply_position)
        ttk.Button(controls, text="Move", width=-1, command=self.apply_position).pack(side="left", padx=4)
        ttk.Button(controls, text="Rotate 90°", width=-1, command=self.rotate).pack(side="left")
        ttk.Label(controls, textvariable=self.angle).pack(side="left", padx=5)
        locks = ttk.Frame(self)
        locks.pack(fill="x", pady=(0, 4))
        ttk.Label(locks, text="Lock for Auto place").pack(side="left", padx=(0, 8))
        self.lock_vars = {ref: tk.BooleanVar(self) for ref in ("J1", "R1", "C1")}
        self.lock_buttons = {}
        for ref, variable in self.lock_vars.items():
            button = ttk.Checkbutton(locks, text=ref, variable=variable, command=self._change_locks)
            button.pack(side="left", padx=(0, 8))
            self.lock_buttons[ref] = button
        self.auto_button = ttk.Button(locks, text="Auto place", width=-1, command=self.auto_place)
        self.auto_button.pack(side="right")
        self.keepout_button = ttk.Button(locks, text="Keep-outs…", width=-1, command=self.open_keepouts)
        self.keepout_button.pack(side="right", padx=6)
        self.hole_button = ttk.Button(locks, text="Holes…", width=-1, command=self.open_holes)
        self.hole_button.pack(side="right")
        self.hole_panel = ttk.Frame(self)
        self.hole_choice = ttk.Combobox(self.hole_panel, state="readonly", width=5)
        self.hole_choice.pack(side="left")
        self.hole_choice.bind("<<ComboboxSelected>>", self._select_hole)
        self.hole_fields = {}
        for name, label in (("x_mm", "X"), ("y_mm", "Y"), ("diameter_mm", "Ø mm")):
            value = tk.StringVar(self)
            self.hole_fields[name] = value
            ttk.Label(self.hole_panel, text=label).pack(side="left", padx=(5, 2))
            ttk.Entry(self.hole_panel, textvariable=value, width=7).pack(side="left")
        for label, action in (("Apply", self.apply_hole), ("Delete", self.delete_hole),
                              ("Close", self.close_holes)):
            ttk.Button(self.hole_panel, text=label, width=-1, command=action).pack(side="left", padx=3)
        self.keepout_panel = ttk.Frame(self)
        actions = ttk.Frame(self.keepout_panel)
        actions.pack(fill="x", pady=(0, 3))
        ttk.Label(actions, text="Keep-out").pack(side="left")
        self.area_choice = ttk.Combobox(actions, state="readonly", width=5)
        self.area_choice.pack(side="left", padx=5)
        self.area_choice.bind("<<ComboboxSelected>>", self._select_area)
        self.area_fields = {}
        for edge in ("left", "top", "right", "bottom"):
            value = tk.StringVar(self)
            self.area_fields[edge] = value
            ttk.Label(self.keepout_panel, text=edge.title()).pack(side="left", padx=(5, 2))
            ttk.Entry(self.keepout_panel, textvariable=value, width=7).pack(side="left")
        ttk.Label(self.keepout_panel, text="mm").pack(side="left", padx=4)
        for label, action in (("Apply", self.apply_keepout), ("Delete", self.delete_keepout),
                              ("Close", self.close_keepouts)):
            ttk.Button(actions, text=label, width=-1, command=action).pack(side="left", padx=3)

        self.canvas = tk.Canvas(
            self, width=630, height=100, background="#eef1f4", takefocus=True,
            highlightthickness=2, highlightbackground="#eef1f4", highlightcolor="#0e7490",
        )
        self.canvas.pack(fill="both", expand=True)
        self.router = CopperEditor(self, controls)
        self.canvas.bind("<Configure>", self._draw)
        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._end_drag)
        self.canvas.bind("<Button-3>", self._remove_corner)
        self.canvas.bind("<Escape>", self._escape)
        for key in NUDGE_DIRECTIONS:
            self.canvas.bind(f"<{key}>", self._nudge)
        board_info = ttk.Frame(self)
        board_info.pack(fill="x", pady=(6, 0))
        ttk.Label(board_info, text="Net").pack(side="left")
        self.net_selector = ttk.Combobox(
            board_info, textvariable=self.selected_net, values=(ALL_NETS, *NETS), width=8, state="readonly",
        )
        self.net_selector.pack(side="left", padx=(5, 8))
        ttk.Label(board_info, textvariable=self.net_notice).pack(side="left")
        self.show_copper = tk.BooleanVar(self)
        self.copper_toggle = ttk.Checkbutton(board_info, text="Show copper", variable=self.show_copper,
                                             command=self._refresh_net)
        self.copper_toggle.pack(side="right")
        self.size_button = ttk.Button(board_info, text="Size & shape…", width=-1, command=self.open_size)
        self.size_button.pack(side="right", padx=6)
        self.size_panel = ttk.Frame(self)
        self.outline = OutlineEditor(self.size_panel, self._draw)
        self.outline.pack(fill="x", pady=(0, 3))
        self.width_mm = tk.StringVar(self)
        self.height_mm = tk.StringVar(self)
        self.scale_centres = tk.BooleanVar(self)
        for label, variable in (("Width", self.width_mm), ("Height", self.height_mm)):
            ttk.Label(self.size_panel, text=label).pack(side="left")
            ttk.Entry(self.size_panel, textvariable=variable, width=7).pack(side="left", padx=4)
        ttk.Label(self.size_panel, text="mm").pack(side="left")
        ttk.Checkbutton(self.size_panel, text="Scale centres", variable=self.scale_centres).pack(side="left", padx=8)
        ttk.Button(self.size_panel, text="Apply", command=self.apply_size, width=7).pack(side="left")
        ttk.Button(self.size_panel, text="Close", command=self._cancel_outline, width=7).pack(side="left")
        self.selected_net.trace_add("write", self._refresh_net)
        self.grid_choice.trace_add("write", lambda *_: self._draw())
        ttk.Label(self, textvariable=self.geometry_notice, wraplength=540).pack(anchor="w")
        ttk.Label(self, textvariable=self.notice, wraplength=540).pack(anchor="w")
        self._refresh()

    @property
    def active_part(self) -> Placement:
        return next(part for part in self.layout.placements if part.ref == self.selected.get())

    @property
    def active_net(self) -> str | None:
        selected = self.selected_net.get()
        return selected if selected != ALL_NETS else None

    @property
    def copper_enabled(self):
        return self.show_copper.get() and self._drag_start is None

    def _refresh_net(self, *_):
        if self.router.enabled.get():
            if not self.show_copper.get():
                self.router.close()
                return
            if self.router.path or self.router.drag:
                self.router.cancel()
        self._draw()
        if self.preview is not None and self.preview.winfo_exists():
            self.preview.set_display(self.active_net, self.copper_enabled)

    def _refresh(self, event=None):
        self.router.refresh_locks()
        for ref, variable in self.lock_vars.items():
            variable.set(ref in self.layout.locked)
        part = self.active_part
        self.x.set(str(part.x_mm).removesuffix(".0"))
        self.y.set(str(part.y_mm).removesuffix(".0"))
        self.angle.set(f"{part.rotation_deg}°")
        self._refresh_title()
        self._refresh_history_buttons()
        self._draw()

    @property
    def has_changes(self):
        return BoardDocument(self.layout, self.rules) != self._saved_document

    def _refresh_title(self):
        suffix = " · Unsaved changes" if self.has_changes else ""
        self.winfo_toplevel().title(f"{BOARD_TITLE} · {self.layout.size} mm · {BOARD_LAYERS}L{suffix}")

    def _refresh_history_buttons(self):
        if self._drag_start is None:
            self.history_panel.refresh()
        pending = self.router.path
        self.undo_button.state(("!disabled" if pending or self._undo else "disabled",))
        redo = self.router.redo_steps if pending else self._redo
        self.redo_button.state(("!disabled" if redo else "disabled",))

    def _transform(self) -> tuple[float, float, float]:
        width = max(self.canvas.winfo_width(), 60)
        height = max(self.canvas.winfo_height(), 60)
        size = self.layout.size
        scale = min((width - 40) / size.width_mm, (height - 40) / size.height_mm)
        return scale, (width - size.width_mm * scale) / 2, (height - size.height_mm * scale) / 2

    def _draw(self, event=None):
        width, height = self.layout.size.width_mm, self.layout.size.height_mm
        canvas = self.canvas
        canvas.delete("all")
        scale, left, top = self._transform()

        def xy(x, y):
            return left + x * scale, top + y * scale

        size = self.layout.size
        canvas.create_polygon(*(xy(*p) for p in size.perimeter), fill="#184b3d", outline="#10372c",
                              tags=("board-outline",))
        if step := GRID_STEPS[self.grid_choice.get()]:
            # Show a multiple of the snap interval when adjacent lines would be crowded.
            while step * scale < 6:
                step *= 2
            for axis, limit in enumerate((width, height)):
                for index in range(1, ceil(limit / step)):
                    for x, y, u, v in grid_segments(size, axis, index*step):
                        canvas.create_line(*xy(x, y), *xy(u, v), fill="#376255", tags=("placement-grid",))
        for i, k in enumerate(self.layout.keepouts, 1):
            canvas.create_rectangle(*xy(k.left, k.top), *xy(k.right, k.bottom), outline="#ffbc83",
                                    fill="#873e36", width=2, tags=("keepout",))
            canvas.create_text(*xy((k.left + k.right) / 2, (k.top + k.bottom) / 2),
                               text=f"K{i}", fill="#ffe3c7", tags=("keepout-label",))
        for i, hole in enumerate(self.layout.holes, 1):
            area = hole.reservation
            x, y, r = hole.x_mm, hole.y_mm, hole.diameter_mm / 2
            canvas.create_rectangle(*xy(area.left, area.top), *xy(area.right, area.bottom),
                                    outline="#ffbc83", dash=(4, 2), tags=("hole-margin",))
            canvas.create_oval(*xy(x-r, y-r), *xy(x+r, y+r), outline="#b18c58", width=2,
                               fill="#eef1f4", tags=("mounting-hole",))
            if 2*r*scale >= 20:
                canvas.create_text(*xy(x, y), text=f"H{i}", fill="#243744", tags=("hole-label",))
        selected_net = self.active_net
        parts = [(part, placed_pads(part), courtyard(part)) for part in self.layout.placements]
        endpoints: dict[str, list[tuple[str, tuple[float, float]]]] = {}
        for part, pads, _ in parts:
            for number, pad in enumerate(pads, 1):
                endpoints.setdefault(pad.net, []).append((f"{part.ref}.{number}", xy(pad.x_mm, pad.y_mm)))

        route = display_route(self.layout, self.rules) if self.copper_enabled else None
        copper = route.traces if route else ()
        if selected_net is None:
            count = len(route.vias) if route else 0
            layers = (f"F.Cu + B.Cu · {count} via{'s' if count > 1 else ''}" if count
                      else f"F.Cu · {self.rules.width_mm:.2f} mm")
            self.net_notice.set(layers if copper else "Dashed lines show connections.")
            visible_nets = endpoints.items()
        else:
            pins = endpoints.get(selected_net, [])
            self.net_notice.set(", ".join(pin for pin, _ in pins))
            visible_nets = [(selected_net, pins)]
        if route and self.layout.ground_plane and selected_net in (None, "GND"):
            rectangles = fill(self.layout, route, self.rules)
            for x, y, u, v in rectangles:
                canvas.create_rectangle(*xy(x, y), *xy(u, v), fill="#23766c", outline="",
                                        tags=("ground-plane",))
            area = sum((u-x)*(v-y) for x, y, u, v in rectangles)
            self.net_notice.set(f"B.Cu GND · {area:.2f} mm²" if area else "GND plane unavailable")
        if copper:
            for trace in sorted(copper, key=lambda t: t.layer):
                if selected_net is None or trace.net == selected_net:
                    back = trace.layer == "B.Cu"
                    color = "#72baff" if back else "#ffb060"
                    canvas.create_line(*xy(*trace.start), *xy(*trace.end), capstyle=tk.ROUND,
                                       width=max(1, scale * trace.width_mm),
                                       fill=NET_HIGHLIGHT if selected_net and not back else color,
                                       tags=("trace", f"trace:{trace.net}", trace.layer))
            for via in route.vias:
                if selected_net is None or via.net == selected_net:
                    x, y = xy(*via.centre)
                    for diameter, color in ((via.diameter_mm, "#ffe19a"), (via.drill_mm, "#102823")):
                        radius = scale * diameter / 2
                        canvas.create_oval(x - radius, y - radius, x + radius, y + radius, outline="", fill=color,
                                           tags=("via", f"via:{via.net}"))
            visible_nets = ()
        for net, pins in visible_nets:
            if not pins:
                continue
            start = pins[0][1]
            highlighted = net == selected_net
            for _, point in pins[1:]:
                canvas.create_line(*start, *point, fill=NET_HIGHLIGHT if highlighted else "#94c2b9",
                                   dash=(4, 4), width=2 if highlighted else 1, tags=("net-guide", f"net-guide:{net}"))

        findings = geometry_findings(self.layout)
        status = " · ".join(finding.message for finding in findings) or "Placement geometry fits the board."
        if route and route.error:
            status = route.error
        elif route and self.layout.copper is not None:
            status = "Manual copper · All pads connected · Clearance OK"
        elif route and any(selected_net in (None, via.net) for via in route.vias):
            status = "Blue tracks are on B.Cu. Rings mark through vias between layers."
        elif self.show_copper.get() and self._drag_start is not None:
            status = "Release to recalculate copper."
        self.geometry_notice.set(status)
        flagged = {ref for finding in findings for ref in finding.refs}
        for part, pads, (x1, y1, x2, y2) in parts:
            active = part.ref == self.selected.get()
            warning = part.ref in flagged
            outline = "#fde68a" if active else "#bac7c3"
            canvas.create_rectangle(
                *xy(x1, y1), *xy(x2, y2), outline=GEOMETRY_HIGHLIGHT if warning else outline,
                fill="" if copper else "#2c5e50", width=1 + int(active) + int(warning),
                tags=(f"courtyard:{part.ref}", "geometry-warning" if warning else "courtyard"),
            )
            for index, pad in enumerate(pads, 1):
                pad_box = (*xy(pad.x_mm - pad.width_mm / 2, pad.y_mm - pad.height_mm / 2),
                           *xy(pad.x_mm + pad.width_mm / 2, pad.y_mm + pad.height_mm / 2))
                draw = canvas.create_oval if pad.drill_mm and index != 1 else canvas.create_rectangle
                highlighted = pad.net == selected_net
                pad_tag = "highlighted-pad" if highlighted else "pad"
                draw(*pad_box, outline=NET_HIGHLIGHT if highlighted else "",
                     fill=NET_HIGHLIGHT if highlighted else "#f3c76e", width=2 if highlighted else 1,
                     tags=(f"pad:{part.ref}.{index}", pad_tag))
                if pad.drill_mm:
                    radius = pad.drill_mm / 2
                    canvas.create_oval(*xy(pad.x_mm - radius, pad.y_mm - radius),
                                       *xy(pad.x_mm + radius, pad.y_mm + radius), fill="#102823", outline="")
        for finding in findings:
            if finding.overlap is not None:
                x1, y1, x2, y2 = finding.overlap
                canvas.create_rectangle(*xy(x1, y1), *xy(x2, y2), outline=GEOMETRY_HIGHLIGHT,
                                        dash=(3, 3), tags=("geometry-overlap",))
        for part, _, (x1, y1, x2, _) in parts:
            label_x, label_y = (x1 + x2) / 2, y1 - 1
            warning = part.ref in flagged
            if warning:
                # Keep an identifier on the board even when its footprint is off screen.
                label_x = min(max(label_x, 2), width - 2)
                label_y = min(max(label_y, 1), height - 1)
            canvas.create_text(*xy(label_x, label_y), text=f"{part.ref} !" if warning else part.ref,
                               fill=GEOMETRY_HIGHLIGHT if warning else "#ffffff", tags=(f"part-label:{part.ref}",))

        self.outline.draw(canvas, size, xy)
        self.router.handles(xy)

    def _escape(self, event=None):
        if self.router.enabled.get():
            self.router.cancel()
        else:
            self._cancel_outline()

    def _canvas_xy(self, x, y):
        scale, left, top = self._transform()
        return left + x * scale, top + y * scale

    def _cancel_outline(self, event=None):
        self.outline.drag = None
        self.size_panel.pack_forget()
        self._draw()

    def _remove_corner(self, event):
        if self.router.enabled.get():
            self.router.remove(event)
            return
        if self.outline.editing:
            self.outline.pick(self.layout.size, self._canvas_xy, event)
            if self.outline.drag is not None:
                self._finish_corner(None)

    def _finish_corner(self, point):
        old = self.layout.size
        points = self.outline.modified(old, point)
        self.outline.drag = None
        try:
            size = BoardSize(width_mm=old.width_mm, height_mm=old.height_mm, vertices=points)
            layout = self.layout.resized(size)
        except ValueError:
            self.notice.set("Keep a simple outline touching all four bounds and enclosing holes and keep-outs.")
            self._draw()
            return
        if size != old:
            self._remember(self.layout)
            self._set_layout(layout)
            self.open_size(edit=True)
            self.notice.set("Outline applied. Undo reverses this edit.")
        else:
            self._draw()

    def _board_point(self, event) -> tuple[float, float]:
        scale, left, top = self._transform()
        return (event.x - left) / scale, (event.y - top) / scale

    def _start_drag(self, event):
        self.canvas.focus_set()
        if self.router.enabled.get():
            self.router.press(event)
            return
        self._end_drag()
        if self.outline.editing:
            self.outline.pick(self.layout.size, self._canvas_xy, event)
            return
        x, y = self._board_point(event)
        for part in reversed(self.layout.placements):
            x1, y1, x2, y2 = courtyard(part)
            if x1 <= x <= x2 and y1 <= y <= y2:
                self.selected.set(part.ref)
                self.drag_offset = part.x_mm - x, part.y_mm - y
                self._drag_start = self.layout
                self._refresh()
                if self.preview is not None and self.preview.winfo_exists():
                    self.preview.set_display(self.active_net, False)
                break

    def _drag(self, event):
        if self.router.enabled.get():
            self.router.motion(event)
            return
        if self.outline.drag is not None:
            points = self.outline.modified(self.layout.size, self._snap(*self._board_point(event)))
            self.canvas.delete("outline-draft")
            self.canvas.create_polygon(*(self._canvas_xy(*p) for p in points), fill="", outline="#f59e0b",
                                       width=2, dash=(4, 3), tags=("outline-draft",))
            return
        if self.drag_offset is not None:
            x, y = self._board_point(event)
            dx, dy = self.drag_offset
            x, y = self._snap(x + dx, y + dy)
            self._move(x, y, self.active_part.rotation_deg)

    def _snap(self, x: float, y: float) -> tuple[float, float]:
        if step := GRID_STEPS[self.grid_choice.get()]:
            return floor(x / step + .5) * step, floor(y / step + .5) * step
        return round(x, 2), round(y, 2)

    def _place_from_preview(self, part: Placement):
        self._end_drag()
        self.selected.set(part.ref)
        self._move(part.x_mm, part.y_mm, part.rotation_deg)

    def _end_drag(self, event=None):
        if self.router.enabled.get() and (self.router.drag or self.router.path):
            if event is None:
                self.router.cancel()
            else:
                self.router.release(event)
            return
        if self.outline.drag is not None:
            if event is not None and self.canvas.find_withtag("outline-draft"):
                self._finish_corner(self._snap(*self._board_point(event)))
            else:
                self.outline.drag = None
                self.canvas.delete("outline-draft")
            return
        start = self._drag_start
        self.drag_offset = None
        self._drag_start = None
        if start is not None and start != self.layout:
            self._remember(start)
            self._refresh_history_buttons()
        if start is not None and self.show_copper.get():
            self._refresh_net()

    def _remember(self, previous: BoardLayout):
        self.timeline.remember(previous)

    def _nudge(self, event):
        self._end_drag()
        dx, dy = NUDGE_DIRECTIONS[event.keysym]
        step = Decimal(str(GRID_STEPS[self.grid_choice.get()] or 0.1))
        part = self.active_part
        x = float(Decimal(str(part.x_mm)) + dx * step)
        y = float(Decimal(str(part.y_mm)) + dy * step)
        self._move(x, y, part.rotation_deg)
        return "break"

    def _move(self, x, y, angle):
        try:
            part = Placement(ref=self.active_part.ref, x_mm=x, y_mm=y, rotation_deg=angle)
        except ValueError:
            self.notice.set("Use finite coordinates from −1000 to 1000 mm.")
            return
        layout = self.layout.place(part)
        if self._drag_start is None and layout != self.layout:
            self._remember(self.layout)
        self.notice.set("")
        self._set_layout(layout)

    def _set_layout(self, layout: BoardLayout):
        if self.router.path or self.router.drag:
            self.router.cancel()
        if self.layout.holes != layout.holes or self.layout.size != layout.size:
            self.hole_panel.pack_forget()
        if self.layout.keepouts != layout.keepouts or self.layout.size != layout.size:
            self.keepout_panel.pack_forget()
        self.keepout_button.configure(text=f"Keep-outs ({len(layout.keepouts)})…" if layout.keepouts else "Keep-outs…")
        if self.layout.size != layout.size:
            self.size_panel.pack_forget()
        self.layout = layout
        self._refresh()
        self._refresh_gerber()
        if self.preview is not None and self.preview.winfo_exists():
            self.preview.set_layout(layout)

    def jump_history(self, index):
        if self.router.path or self.router.drag or self.outline.drag or self._drag_start is not None:
            return "Finish or cancel the current drawing or drag first."
        if index != len(self._undo):
            self.notice.set("")
            self._set_layout(self.timeline.jump(self.layout, index))

    def undo(self):
        if self.router.path:
            self.router.back()
            return
        self._end_drag()
        if self._undo:
            self.notice.set("")
            self._set_layout(self.timeline.step(self.layout, redo=False))

    def redo(self):
        if self.router.path:
            self.router.forward()
            return
        self._end_drag()
        if self._redo:
            self.notice.set("")
            self._set_layout(self.timeline.step(self.layout, redo=True))

    def _change_locks(self):
        self._end_drag()
        refs = tuple(ref for ref, variable in self.lock_vars.items() if variable.get())
        updated = self.layout.with_locks(refs)
        if updated != self.layout:
            self._remember(self.layout)
            self._set_layout(updated)
            self.notice.set("Locked parts keep their pose during Auto place and Scale centres." if refs else "")

    def auto_place(self):
        self._end_drag()
        if self.layout.copper is not None:
            self.notice.set("Manual copper is fixed. Choose Route → Auto route before Auto place.")
            return
        if len(self.layout.locked) == len(self.layout.placements):
            self.notice.set("All parts are locked. Unlock a part to use Auto place.")
            return
        result = auto_place(self.layout, self.rules)
        if not result.changed:
            if result.before_mm is None:
                self.notice.set("No valid routed placement found. Check locks and spacing. Layout unchanged.")
            else:
                self.notice.set(f"No shorter route found. Kept {result.before_mm:.2f} mm of copper.")
            return
        self._remember(self.layout)
        self.show_copper.set(True)
        self._set_layout(result.layout)
        self._refresh_net()
        before = "unrouted" if result.before_mm is None else f"{result.before_mm:.2f} mm"
        self.notice.set(f"Auto place · Copper {before} → {result.after_mm:.2f} mm · Undo restores the layout.")

    def open_holes(self):
        self.router.close()
        self._end_drag()
        self._cancel_outline()
        self.keepout_panel.pack_forget()
        self.hole_choice.configure(values=["New", *(f"H{i+1}" for i in range(len(self.layout.holes)))])
        self.hole_choice.current(0)
        self._select_hole()
        self.hole_panel.pack(before=self.canvas, fill="x", pady=4)

    def close_holes(self):
        self.hole_panel.pack_forget()
        self.notice.set("")

    def _select_hole(self, event=None):
        index = self.hole_choice.current()
        for name, field in self.hole_fields.items():
            default = "3.2" if name == "diameter_mm" else ""
            field.set(f"{getattr(self.layout.holes[index - 1], name):g}" if index > 0 else default)
        self.notice.set(f"Unplated hole · Centre from top left in mm · Dashed square adds {HOLE_MARGIN_MM:g} mm.")

    def apply_hole(self):
        holes = list(self.layout.holes)
        index = self.hole_choice.current()
        if index == 0 and len(holes) >= MAX_HOLES:
            self.notice.set(f"Up to {MAX_HOLES} mounting holes. Select one to edit or delete.")
            return
        try:
            hole = MountingHole(**{k: float(v.get()) for k, v in self.hole_fields.items()})
        except ValueError:
            self.notice.set("Use X and Y in mm with up to three decimals and diameter 1–8 mm with up to two.")
            return
        if index > 0:
            holes[index - 1] = hole
        else:
            holes.append(hole)
        self._change_holes(holes)

    def delete_hole(self):
        index = self.hole_choice.current()
        if index <= 0:
            self.notice.set("Select a mounting hole to delete.")
            return
        holes = list(self.layout.holes)
        holes.pop(index - 1)
        self._change_holes(holes)

    def _change_holes(self, holes):
        self._end_drag()
        try:
            layout = self.layout.with_holes(tuple(holes))
        except ValueError:
            self.notice.set("Keep hole margins inside the board and clear of other hole margins.")
            return
        self.close_holes()
        if layout != self.layout:
            self._remember(self.layout)
            self._set_layout(layout)

    def open_keepouts(self):
        self.router.close()
        self._end_drag()
        self.hole_panel.pack_forget()
        self._cancel_outline()
        choices = ["New", *(f"K{i+1}" for i in range(len(self.layout.keepouts)))]
        self.area_choice.configure(values=choices)
        self.area_choice.current(0)
        self._select_area()
        self.keepout_panel.pack(before=self.canvas, fill="x", pady=4)

    def close_keepouts(self):
        self.keepout_panel.pack_forget()
        self.notice.set("")

    def _select_area(self, event=None):
        index = self.area_choice.current()
        for name, field in self.area_fields.items():
            field.set(f"{getattr(self.layout.keepouts[index - 1], name):g}" if index > 0 else "")
        self.notice.set("Enter opposite corners in mm from the top left. Both layers exclude parts and copper.")

    def apply_keepout(self):
        areas = list(self.layout.keepouts)
        index = self.area_choice.current()
        if index == 0 and len(areas) >= MAX_KEEPOUTS:
            self.notice.set(f"Up to {MAX_KEEPOUTS} keep-outs. Select one to edit or delete.")
            return
        try:
            area = Keepout(**{name: float(field.get()) for name, field in self.area_fields.items()})
        except ValueError:
            self.notice.set("Use mm with up to three decimals. Enter Left < Right and Top < Bottom.")
            return
        if index > 0:
            areas[index - 1] = area
        else:
            areas.append(area)
        self._change_keepouts(areas)

    def delete_keepout(self):
        index = self.area_choice.current()
        if index <= 0:
            self.notice.set("Select a keep-out to delete.")
            return
        areas = list(self.layout.keepouts)
        areas.pop(index - 1)
        self._change_keepouts(areas)

    def _change_keepouts(self, areas):
        self._end_drag()
        try:
            layout = self.layout.with_keepouts(tuple(areas))
        except ValueError:
            self.notice.set("Each keep-out must be unique and inside the board.")
            return
        self.keepout_panel.pack_forget()
        if layout != self.layout:
            self._remember(self.layout)
            self._set_layout(layout)
        self.notice.set("Keep-outs apply to both layers. Save the layout to keep changes.")

    def open_size(self, *, edit=False):
        self.router.close()
        self._end_drag()
        self.hole_panel.pack_forget()
        self.close_keepouts()
        self.width_mm.set(f"{self.layout.size.width_mm:g}")
        self.height_mm.set(f"{self.layout.size.height_mm:g}")
        self.scale_centres.set(False)
        self.size_panel.pack(before=self.canvas, fill="x", pady=4)
        self.outline.mode.set("Edit edges" if edit else "Keep shape")
        self.outline.changed()

    def apply_size(self):
        try:
            size = self.outline.size(self.layout.size, float(self.width_mm.get()), float(self.height_mm.get()))
        except ValueError:
            self.notice.set("Use 10–100 mm sides, up to three decimals. Check radius or cut dimensions.")
            return
        self._end_drag()
        try:
            updated = self.layout.resized(size, scale_centres=self.scale_centres.get())
        except ValueError:
            self.notice.set("Resize would cut off a keep-out or hole margin. Edit or delete it first.")
            return
        self._cancel_outline()
        self.notice.set("")
        if updated != self.layout:
            self._remember(self.layout)
            self._set_layout(updated)

    def open_routing_settings(self):
        if self.routing_settings is not None and self.routing_settings.winfo_exists():
            self.routing_settings.winfo_toplevel().lift()
            return
        window = tk.Toplevel(self)
        self.routing_settings = RoutingSettings(window, self.rules, self.apply_routing_settings)
        self.routing_settings.pack(fill="both", expand=True)

    def apply_routing_settings(self, rules: RoutingRules):
        self._end_drag()
        self.rules = rules
        self._refresh_gerber()
        self._refresh_title()
        self.show_copper.set(True)
        self.notice.set("")
        if self.preview is not None and self.preview.winfo_exists():
            self.preview.rules = rules
        self._refresh_net()

    def _refresh_gerber(self):
        if self.gerber is not None and self.gerber.winfo_exists() and self.gerber.live:
            self.gerber.current()

    def open_gerber(self):
        from circuforge.desktop.gerber_view import GerberView

        if self.gerber is not None and self.gerber.winfo_exists():
            self.gerber.winfo_toplevel().lift()
            return
        window = tk.Toplevel(self)
        window.title("CircuForge · Gerber and DFM")
        window.geometry("820x610")
        self.gerber = GerberView(window, self)
        self.gerber.pack(fill="both", expand=True)

    def open_preview(self):
        from circuforge.desktop.board_preview import BoardPreview

        if self.preview is not None and self.preview.winfo_exists():
            self.preview.winfo_toplevel().lift()
            return
        window = tk.Toplevel(self)
        window.title("CircuForge · RC board 3D preview")
        bind_history(window, self.undo, self.redo)
        window.bind("<F9>", self.history_panel.open)
        window.geometry("760x580")
        self.preview = BoardPreview(window, self.layout, net=self.active_net, copper=self.copper_enabled,
                                    rules=self.rules, snap=self._snap, place=self._place_from_preview,
                                    selected=self.selected, on_select=self._refresh)
        self.preview.pack(fill="both", expand=True)

    def apply_position(self, event=None):
        self._end_drag()
        try:
            x, y = float(self.x.get()), float(self.y.get())
        except ValueError:
            self.notice.set("Enter numeric coordinates in millimetres.")
            return
        self._move(x, y, self.active_part.rotation_deg)

    def rotate(self):
        self._end_drag()
        part = self.active_part
        self._move(part.x_mm, part.y_mm, (part.rotation_deg + 90) % 360)

    def open_layout(self):
        self._open_layout(load_board_document, (("CircuForge layout", "*.json"),))

    def import_pcb(self):
        self._open_layout(
            load_kicad_project_placement,
            KICAD_FILE_TYPES,
            imported="KiCad file",
        )

    def open_report(self):
        self._open_layout(load_placement_report, (("Placement report", "*.json"),), imported="placement report")

    def _compare_layout(self, loader, filetypes):
        filename = filedialog.askopenfilename(parent=self, filetypes=filetypes)
        if not filename:
            return
        source = Path(filename)
        try:
            baseline = loader(source)
        except (OSError, ValueError) as exc:
            self.notice.set(f"Could not compare placement. {exc}")
            return
        show_placement_comparison(self, source.name, baseline, self.layout)

    def _open_layout(self, loader, filetypes, *, imported: str | None = None):
        path = filedialog.askopenfilename(parent=self, filetypes=filetypes)
        if not path:
            return
        try:
            loaded = loader(Path(path))
        except (OSError, ValueError) as exc:
            action = f"import {imported}" if imported else "open layout"
            self.notice.set(f"Could not {action}. {exc}")
            return
        if self.confirm_leave():
            self.outline.drag = None
            self.size_panel.pack_forget()
            self.hole_panel.pack_forget()
            self.keepout_panel.pack_forget()
            self.drag_offset = None
            self._drag_start = None
            self.timeline.reset()
            if self.routing_settings is not None and self.routing_settings.winfo_exists():
                self.routing_settings.winfo_toplevel().destroy()
            document = loaded if isinstance(loaded, BoardDocument) else BoardDocument(loaded, self.rules)
            self._saved_document = None if imported else document
            self.rules = document.rules
            if document.layout.copper is not None:
                self.show_copper.set(True)
            if self.preview is not None and self.preview.winfo_exists():
                self.preview.rules = self.rules
                self.preview.set_display(self.active_net, self.copper_enabled)
            self._set_layout(document.layout)
            if imported:
                self.notice.set(f"Imported {Path(path).name}. Save the layout as JSON to keep editing later.")
            else:
                self.notice.set(f"Opened {Path(path).name}")

    def save_layout(self) -> bool:
        if self.router.path or self.router.drag:
            self.notice.set("Finish or cancel the current stroke before saving.")
            return False
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".json", confirmoverwrite=False,
                                            filetypes=(("CircuForge layout", "*.json"),))
        if not path:
            return False
        try:
            save_layout(self.layout, Path(path), rules=self.rules)
        except (OSError, ValueError) as exc:
            self.notice.set(f"Could not save layout. {exc}")
            return False
        self._saved_document = BoardDocument(self.layout, self.rules)
        self._refresh_title()
        self.notice.set(f"Saved {Path(path).name}")
        return True

    def confirm_leave(self) -> bool:
        if not self.has_changes:
            return True
        save = messagebox.askyesnocancel(
            "Unsaved board layout",
            "Save changes to placement and routing settings before leaving?",
            parent=self.winfo_toplevel(),
            default=messagebox.CANCEL,
        )
        return self.save_layout() if save else save is False

    def close(self):
        if self.confirm_leave():
            self.winfo_toplevel().destroy()

    def export_pcb(self):
        self._export_board("PCB", "rc-lowpass.kicad_pcb", "KiCad PCB", export_reference_board)

    def export_fabrication(self):
        if self.router.path or self.router.drag:
            self.notice.set("Finish or cancel the current stroke before exporting.")
            return
        self._export_board("Gerber, Excellon and BOM", "rc-fabrication.zip", "Fabrication ZIP",
                           lambda layout, path: export_fabrication(layout, path, rules=self.rules))

    def export_routed_project(self):
        if self.router.path or self.router.drag:
            self.notice.set("Finish or cancel the current stroke before exporting.")
            return
        if error := route_layout(self.layout, rules=self.rules).error:
            self.notice.set(error)
            return
        self.export_project(routed=True)

    def export_project(self, *, routed=False):
        self._export_board(
            "KiCad project", "rc-lowpass-routed-project.zip" if routed else "rc-lowpass.zip",
            "KiCad project archive",
            lambda layout, path: export_reference_project(load_reference_rc_passives(), layout, path,
                                                          routed=routed, rules=self.rules),
        )

    def export_report(self):
        self._save_export("placement report", "rc-lowpass-placement-report.json", "Placement report",
                          export_placement_report)

    def _export_board(self, name, filename, filetype, writer):
        if issues := geometry_issues(self.layout):
            self.notice.set("Resolve placement geometry before export. " + ". ".join(issues))
            return
        self._save_export(name, filename, filetype, writer)

    def _save_export(self, name, filename, filetype, writer):
        extension = Path(filename).suffix
        path = filedialog.asksaveasfilename(parent=self, defaultextension=extension,
                                            confirmoverwrite=False, initialfile=filename,
                                            filetypes=((filetype, f"*{extension}"),))
        if not path:
            return
        try:
            writer(self.layout, Path(path))
        except (OSError, ValueError) as exc:
            self.notice.set(f"Could not export {name}. {exc}")
        else:
            self.notice.set(f"Exported {Path(path).name}")


def build_editor(window) -> BoardEditor:
    window.geometry("760x570")
    window.minsize(630, 460)
    editor = BoardEditor(window)
    editor.pack(fill="both", expand=True)
    window.protocol("WM_DELETE_WINDOW", editor.close)
    return editor


def main():
    window = tk.Tk()
    build_editor(window)
    window.mainloop()


if __name__ == "__main__":
    main()
