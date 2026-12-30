"""Live PCB placement and package views for a custom drawing."""
import gc
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import ttk

from circuforge.desktop.studio_theme import icon_button

from pydantic import ValidationError

from circuforge.domain.board_placement import courtyard, placed_pads
from circuforge.domain.schematic import BOARD, TERMINALS, Pose
from circuforge.domain.schematic_router import RoutingOptions, length_mm, route_schematic

SCALE, MARGIN = 9, 15
INK = "#132c3b"
WIDTH, HEIGHT = BOARD.width_mm, BOARD.height_mm
DRAW_WIDTH = WIDTH * SCALE + 2*MARGIN
DRAW_HEIGHT = HEIGHT * SCALE + 2*MARGIN


def screen(x, y):
    return MARGIN + x*SCALE, MARGIN + y*SCALE


def draw_board(canvas, sheet, nets, selected=None, route=None):
    canvas.delete("all")
    canvas.create_rectangle(MARGIN, MARGIN, *screen(WIDTH, HEIGHT), fill="#074e4c", outline="#69c8b7")
    if route:
        for x, y, u, v in route.plane:
            canvas.create_rectangle(*screen(x, y), *screen(u, v), fill="#265581", outline="", tags="plane")
    for x in range(5, int(WIDTH), 5):
        for y in range(5, int(HEIGHT), 5):
            px, py = screen(x, y)
            canvas.create_line(px-1, py, px+1, py, fill="#277670")
    pads = {}
    for part in sheet.parts:
        footprint = part.footprint
        x0, y0, x1, y1 = courtyard(footprint)
        x, y = screen(x0, y0)
        u, v = screen(x1, y1)
        tag = "part:" + part.ref
        active = part.ref == selected
        canvas.create_rectangle(x, y, u, v, fill="" if route else "#164341", tags=tag,
                                outline="#ffe184" if active else "#b0d6cc", width=2 if active else 1)
        canvas.create_text((x+u)/2, y-10, text=part.ref, fill="white",
                           font=("Segoe UI", 10, "bold"), tags=tag)
        canvas.create_text((x+u)/2, v+10, text=part.value, fill="#bef1df", tags=tag)
        items = zip(part.pad_pins, placed_pads(footprint), strict=True)
        for number, (pin, pad) in enumerate(items, 1):
            px, py = screen(pad.x_mm, pad.y_mm)
            if pin:
                pads[pin] = (px, py)
            dx, dy = pad.width_mm*SCALE/2, pad.height_mm*SCALE/2
            pad_shape = canvas.create_oval if pad.drill_mm and number != 1 else canvas.create_rectangle
            fill = "#ffe097" if number == 1 else "#d39650" if pin else "#9da7ad"
            pad_shape(px-dx, py-dy, px+dx, py+dy, tags=tag, outline="", fill=fill)
            if pad.drill_mm:
                radius = pad.drill_mm*SCALE/2
                canvas.create_oval(px-radius, py-radius, px+radius, py+radius, fill=INK, tags=tag)
    if route:
        for t in sorted(route.traces, key=lambda t: t.layer):
            canvas.create_line(*screen(*t.start), *screen(*t.end), tags=("track", t.layer),
                               width=t.width_mm*SCALE, capstyle="round",
                               fill="#ffb060" if t.layer == "F.Cu" else "#72baff")
        for via in route.vias:
            x, y = screen(*via.centre)
            r = via.diameter_mm*SCALE/2
            canvas.create_oval(x-r, y-r, x+r, y+r, outline="#ffe699", fill=INK, width=2, tags="via")
        canvas.tag_lower("track", "part:"+sheet.parts[0].ref)
        return
    for a, b in sheet.wires:
        color = {"VIN": "#ffcf86", "VOUT": "#88ebff", "GND": "#a3ffb7"}.get(nets.get(a), "#f4b7ff")
        canvas.create_line(*pads[a], *pads[b], fill=color, dash=(5, 4), tags="airwire")


def draw_assembly(axes, sheet, selected, route=None, *, label_height=1.5):
    from circuforge.desktop.board_preview import _draw_package, _FrontLabel, _prism, _ring
    from circuforge.desktop.package_mesh import BOARD_THICKNESS_MM, PIN_TOP

    from circuforge.domain.diodes import DIODES

    view = axes.elev, axes.azim, axes.roll
    axes.clear()
    axes.set_axis_off()
    axes.set_proj_type("ortho")
    _prism(axes, (0, 0, WIDTH, HEIGHT), -BOARD_THICKNESS_MM, 0, "#21604b", substrate=True)
    if route:
        from circuforge.desktop.board_preview import _BackCopper, _trace_face, Poly3DCollection
        if route.plane:
            z = -BOARD_THICKNESS_MM - .005
            faces = [[(x, y, z), (u, y, z), (u, v, z), (x, v, z)] for x, y, u, v in route.plane]
            axes.add_collection3d(_BackCopper(faces, facecolors="#265581", edgecolors="none",
                                              label="B.Cu GND plane"))
        for trace in route.traces:
            back = trace.layer == "B.Cu"
            collection = _BackCopper if back else Poly3DCollection
            axes.add_collection3d(collection(
                [_trace_face(trace)], facecolors="#72baff" if back else "#ffb060",
                edgecolors="none", label=f"{trace.layer} {trace.net}"))
        for via in route.vias:
            for layer in ("F.Cu", "B.Cu"):
                _ring(axes, via.centre, via.diameter_mm, via.drill_mm, layer, f"Via {layer} {via.net}")
    packages = {}
    for part in sheet.parts:
        footprint = part.footprint
        color = DIODES[part.value].color if footprint.ref == "LED1" else None
        state = part.value if part.ref[0] in "WSB" else None
        package = _draw_package(axes, footprint, False, ref=part.ref, led_color=color, state=state)
        for number, pad in enumerate(placed_pads(footprint), 1):
            pin = f"{part.ref}.{number}"
            x, y = pad.x_mm, pad.y_mm
            if pad.drill_mm:
                for layer in ("F.Cu", "B.Cu"):
                    _ring(axes, (x, y), pad.width_mm, pad.drill_mm, layer, pin)
            else:
                dx, dy = pad.width_mm/2, pad.height_mm/2
                _prism(axes, (x-dx, y-dy, x+dx, y+dy), 0, .04, "#e8b763")
        x0, y0, x1, y1 = courtyard(footprint)
        top = {"J1": PIN_TOP, "P1": PIN_TOP, "LED1": 8.5, "M1": 10, "Q1": 6.9, "D1": 2.5,
              "L1": 8.2, "DIP8": 4.25, "SOIC8": 1.7, "T1": 4.25,
              "W1": 7.22, "B1": 6.2, "S1": 6.6}
        height = max(label_height, top.get(footprint.ref, 0)+.5)
        label_y = y0 - .6 if state else (y0+y1)/2
        label = _FrontLabel((x0+x1)/2, label_y, height,
                                    part.ref, zdir=None, ha="center", va="bottom", clip_on=True,
                                    fontsize=9, zorder=1000, color=INK,
                                    bbox=dict(boxstyle="round,pad=0.2", ec="none",
                                              fc="#ffe184" if part.ref == selected else "white"))
        axes.add_artist(label)
        packages[part.ref] = package, label
    axes.set(xlim=(-2, WIDTH+2), ylim=(HEIGHT+2, -2), zlim=(-5, 11))
    axes.set_box_aspect((WIDTH+4, HEIGHT+4, 16), zoom=1.18)
    axes.view_init(*view)
    return packages


class SheetBoard(ttk.Frame):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.theme = editor.theme
        self.tools_open = True
        self.zoom = 1.
        self.drag = self.figure_canvas = None
        self.player = None
        self.controls3d = None
        self.packages = {}
        self.job = None
        self.job_sheet = None
        self.route_timer = None
        self.ref = tk.StringVar(self)
        self.status = tk.StringVar(self)
        self.x, self.y = tk.StringVar(self), tk.StringVar(self)
        self.angle = tk.StringVar(self)
        self.navigation()
        self.routing_controls()
        self.tabs = ttk.Notebook(self)
        self.tabs.grid(row=2, column=0, sticky="nsew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        planar = ttk.Frame(self.tabs)
        self.solid = ttk.Frame(self.tabs)
        self.tabs.add(planar, text="  PCB placement  ")
        self.tabs.add(self.solid, text="  3D assembly  ")
        self.artwork = ttk.Frame(self.tabs)
        self.tabs.add(self.artwork, text="  Gerber / DFM  ")
        self.gerber = None
        self.canvas = tk.Canvas(planar, width=660, height=436, bg=INK, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.motion)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.tabs.bind("<<NotebookTabChanged>>", self.tab_changed)
        side = self.side = ttk.Frame(self, padding=(12, 6, 0, 0))
        side.grid(row=2, column=1, sticky="ns")
        ttk.Label(side, text="COMPONENT", foreground="#087868").pack(anchor="w")
        self.choice = ttk.Combobox(side, state="readonly", width=18, textvariable=self.ref)
        self.choice.pack(fill="x", pady=5)
        self.choice.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        self.info = ttk.Label(side, width=24)
        self.info.pack(anchor="w")
        for name, var in (("X (mm)", self.x), ("Y (mm)", self.y)):
            line = ttk.Frame(side)
            line.pack(fill="x", pady=3)
            ttk.Label(line, text=name).pack(side="left")
            entry = ttk.Entry(line, width=10, textvariable=var)
            entry.pack(side="right")
            entry.bind("<Return>", lambda _: self.apply())
        ttk.Button(side, text="Apply position", command=self.apply).pack(fill="x")
        ttk.Button(side, textvariable=self.angle, command=self.rotate).pack(fill="x", pady=3)
        ttk.Button(side, text="Follow schematic", command=lambda: self.commit(None)).pack(fill="x")
        ttk.Separator(side).pack(fill="x", pady=8)
        self.auto = ttk.Button(side, text="Autoroute · 45°", command=self.autoroute, style="Task.TButton")
        self.auto.pack(fill="x")
        self.clear = ttk.Button(side, text="Clear copper", command=self.clear_route)
        self.clear.pack(fill="x", pady=3)
        self.hint = ttk.Label(side, foreground="#40576c", wraplength=176)
        self.hint.pack(fill="x", pady=6)
        self.footer = tk.Label(self, textvariable=self.status, width=1, bg=INK, fg="white",
                               anchor="w", justify="left", wraplength=960, padx=10, pady=6)
        self.footer.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(5, 0))
        if editor.theme:
            editor.theme.apply(self)
            self.paint_hint()

    def navigation(self):
        editor = self.editor
        bar = self.nav = ttk.Frame(self)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        self.back = icon_button(bar, "draw", text="Schematic", command=lambda: editor.show_mode("Draw", reveal=False))
        self.back.pack(side="left")
        if editor.on_run is not None:
            self.test = icon_button(bar, "test", text="Test circuit", command=lambda: editor.show_mode("Test"))
            self.test.pack(side="left", padx=4)
        self.history_buttons = {}
        for name, src, dst in (("Undo", editor.undo, editor.redo), ("Redo", editor.redo, editor.undo)):
            button = icon_button(bar, name.lower(), text=name, width=-4,
                                 command=lambda s=src, d=dst: editor.history(s, d))
            button.pack(side="left", padx=2)
            self.history_buttons[name.lower()] = button
        ttk.Button(bar, text="History", width=-6, command=editor.history_panel.open).pack(side="left", padx=2)
        self.fold = icon_button(bar, "tools", text="Hide tools   F8", command=self.toggle_tools)
        self.fold.pack(side="right")
        ttk.Button(bar, text="Export KiCad PCB…", command=editor.export).pack(side="right", padx=5)
        icon_button(bar, "save", text="Save drawing…", command=editor.save).pack(side="right")

    def toggle_tools(self):
        if self.tabs.select() != str(self.artwork):
            self.tools_open = not self.tools_open
            self.layout_tools()

    def layout_tools(self):
        artwork = self.tabs.select() == str(self.artwork)
        expanded = self.tools_open and not artwork
        self.tabs.grid_configure(columnspan=1 if expanded else 2)
        if expanded:
            self.side.grid()
            self.routing_bar.grid()
        else:
            self.tabs.focus_set()
            self.side.grid_remove()
            self.routing_bar.grid_remove()
        self.fold.configure(text="Hide tools   F8" if expanded else "Show tools   F8",
                            state="disabled" if artwork else "normal")

    def tab_changed(self, _event):
        self.layout_tools()
        self.refresh()

    def resize(self, event):
        self.zoom = min(max(1, event.width) / DRAW_WIDTH, max(1, event.height) / DRAW_HEIGHT)
        if self.drag:
            self.refresh()
        else:
            self.paint(self.editor.sheet, self.active_route())

    def paint(self, sheet, route=None):
        try:
            nets = sheet.nets()
        except ValueError:
            nets = {}
        draw_board(self.canvas, sheet, nets, self.ref.get(), route)
        if self.canvas.winfo_width() > 1:
            self.canvas.scale("all", 0, 0, self.zoom, self.zoom)
            self.canvas.move("all", (self.canvas.winfo_width() - DRAW_WIDTH*self.zoom)/2,
                             (self.canvas.winfo_height() - DRAW_HEIGHT*self.zoom)/2)
            if route:
                for item in self.canvas.find_withtag("track"):
                    width = float(self.canvas.itemcget(item, "width"))
                    self.canvas.itemconfigure(item, width=width*self.zoom)

    def routing_controls(self):
        self.syncing = False
        bar = self.routing_bar = ttk.Frame(self, padding=(0, 0, 0, 6))
        bar.grid(row=1, column=0, columnspan=2, sticky="ew")
        options = self.editor.routing_options
        self.ground_plane = tk.BooleanVar(self, options.ground_plane)
        self.stitch = tk.BooleanVar(self, options.stitch)
        self.current_ma = tk.StringVar(self, str(options.current_ma))
        ttk.Checkbutton(bar, text="B.Cu GND plane", variable=self.ground_plane).pack(side="left")
        self.stitch_toggle = ttk.Checkbutton(bar, text="Stitch GND", variable=self.stitch)
        self.stitch_toggle.pack(side="left", padx=12)
        ttk.Label(bar, text="Port current preset (mA)").pack(side="left")
        self.current_group = None
        current = ttk.Entry(bar, textvariable=self.current_ma, width=6)
        current.pack(side="left", padx=5)
        current.bind("<FocusIn>", lambda _: self.start_current_edit())
        current.bind("<Return>", lambda _: self.start_current_edit())
        current.bind("<FocusOut>", lambda _: self.end_current_edit())
        self.width_hint = ttk.Label(bar, foreground="#087868")
        self.width_hint.pack(side="left")
        self.update_preset()
        self.option_traces = [(var, var.trace_add("write", self.options_changed))
                              for var in (self.ground_plane, self.stitch, self.current_ma)]

    def start_current_edit(self):
        self.current_group = object()

    def end_current_edit(self):
        self.current_group = None

    def update_preset(self):
        plane = self.ground_plane.get()
        self.stitch_toggle.configure(state="normal" if plane else "disabled")
        current = self.current_ma.get().strip()
        try:
            if len(current) > 4 or not current.isascii() or not current.isdecimal():
                raise ValueError
            options = RoutingOptions(ground_plane=plane, stitch=self.stitch.get(), current_ma=int(current))
        except ValueError:
            self.width_hint.configure(text="Enter 0–1000 mA")
            self.options_valid = False
        else:
            self.width_hint.configure(text=f"VIN / VOUT / GND   {options.port_width_mm:.2f} mm")
            self.options_valid = True
        self.paint_hint()
        return options if self.options_valid else None

    def sync_options(self):
        options = self.editor.routing_options
        self.syncing = True
        try:
            self.ground_plane.set(options.ground_plane)
            self.stitch.set(options.stitch)
            self.current_ma.set(str(options.current_ma))
            self.update_preset()
        finally:
            self.syncing = False

    def paint_hint(self):
        palette = self.editor.theme.colors if self.editor.theme else None
        ok, error = (palette.accent, palette.warning) if palette else ("#087868", "#b9421f")
        self.width_hint.configure(foreground=ok if self.options_valid else error)
        if self.figure_canvas and palette:
            self.axes.set_facecolor(palette.field)
            self.figure_canvas.figure.set_facecolor(palette.field)
            self.figure_canvas.draw_idle()

    def options_changed(self, variable=None, *_):
        if self.syncing:
            return
        if not self.ground_plane.get() and self.stitch.get():
            self.stitch.set(False)
            return
        self.job_sheet = None
        options = self.update_preset()
        if options is not None and options != self.editor.routing_options:
            group = self.current_group if variable == str(self.current_ma) else None
            self.editor.commit_board(None, options=options, group=group)
        self.auto.configure(state="normal" if self.options_valid and not self.job and not self.active_route()
                            else "disabled")
        self.refresh_artwork()
        self.status.set("Routing settings changed   ·   Run Autoroute to update copper."
                        if self.options_valid else "Enter a whole current from 0 to 1000 mA.")

    @property
    def part(self):
        return next(p for p in self.editor.sheet.parts if p.ref == self.ref.get())

    def autoroute(self):
        if self.job is not None or not self.options_valid:
            return
        self.job_sheet = self.editor.sheet
        self.auto.configure(state="disabled")
        self.status.set("Comparing copper length and vias across both layers…")
        # A search allocates many nodes. Finalize unreachable Tk objects from
        # earlier windows on the UI thread before those allocations trigger GC.
        gc.collect()
        pool = ThreadPoolExecutor(max_workers=1)
        self.job = pool.submit(route_schematic, self.job_sheet, self.editor.routing_options)
        pool.shutdown(wait=False)
        self.route_timer = self.after(25, self.finish_route)

    def finish_route(self):
        if not self.job.done():
            self.route_timer = self.after(25, self.finish_route)
            return
        self.route_timer = None
        job, self.job = self.job, None
        sheet, self.job_sheet = self.job_sheet, None
        self.auto.configure(state="normal" if self.options_valid else "disabled")
        if self.editor.sheet is not sheet:
            self.auto.configure(state="disabled" if self.active_route() or not self.options_valid else "normal")
            return
        try:
            route = job.result()
        except ValueError as exc:
            self.status.set(str(exc))
            if not self.editor.on_board:
                self.editor.notice.set(str(exc))
            return
        self.editor.commit_board(route)

    def clear_route(self):
        self.editor.commit_board(None)

    def refresh(self):
        self.editor.sync_history()
        sheet = self.editor.sheet
        fa = self.editor.persian.get()
        self.hint.configure(anchor="e" if fa else "w", justify="right" if fa else "left",
                            text=("نارنجی روی برد و آبی پشت برد است. تغییر جای قطعه مسیرها را پاک می‌کند."
                                  if fa else "Orange front · Blue back\nMoving a part clears copper.\nJSON saves placement only."))
        if sheet is not self.job_sheet:
            self.job_sheet = None
        self.drag = None
        refs = [p.ref for p in sheet.parts]
        self.choice.configure(values=refs)
        if self.ref.get() not in refs:
            self.ref.set(refs[0])
        part = self.part
        x, y = part.position_mm
        self.x.set(f"{x:g}")
        self.y.set(f"{y:g}")
        self.angle.set(f"Rotate 90°   ·   {part.footprint.rotation_deg}° now")
        try:
            nets = sheet.nets()
            errors = sheet.placement_errors()
            self.status.set(errors[0] if errors else "Placement valid   ·   Front side   ·   Positive angles clockwise")
        except ValueError as exc:
            nets = {}
            self.status.set(str(exc))
        if part.powered_amp:
            pins = "2 −   3 +   6 OUT\n4 V−   7 V+\n1, 5, 8 NC"
        else:
            names = TERMINALS.get(part.ref[0])
            pins = "   ".join((f"{names[i]}=" if names else "") + nets.get(pin, "—")
                              for i, pin in enumerate(part.pins))
        self.info.configure(text=f"{part.value}\n{pins}")
        route = self.active_route()
        self.clear.configure(state="normal" if route else "disabled")
        self.auto.configure(state="disabled" if route or self.job or not self.options_valid else "normal")
        if route:
            summary = f"Routed   ·   {length_mm(route):.2f} mm   ·   Vias: {len(route.vias)-route.stitches}"
            if route.plane:
                summary += f"   ·   GND plane + {route.stitches} stitches"
            summary += f"   ·   {route.diagonals} of {len(route.traces)} segments at 45°"
            if route.original_mm is not None:
                summary += f"   |   Orthogonal: {route.original_mm:.2f} mm, vias: {route.original_vias}"
            self.status.set(summary)
        self.paint(sheet, route)
        if self.tabs.index("current") == 1:
            self.render()
        else:
            self.stop_lights()
        self.refresh_artwork()

    def fabrication_request(self):
        if self.job is not None:
            raise ValueError("Wait for routing to finish.")
        if not self.options_valid:
            raise ValueError("Enter a whole current from 0 to 1000 mA.")
        if self.editor.routed_sheet != self.editor.sheet:
            raise ValueError("Choose Autoroute to generate Gerber layers and run local DFM checks.")
        return self.editor.sheet, self.editor.routing_options, self.active_route()

    def refresh_artwork(self):
        if self.tabs.index("current") != 2:
            return
        if self.gerber is None:
            from circuforge.desktop.gerber_view import GerberView
            self.gerber = GerberView(self.artwork, self, drawing=self.fabrication_request)
            self.gerber.pack(fill="both", expand=True)
        elif self.gerber.live:
            self.gerber.current()

    def active_route(self):
        if self.editor.routed_sheet == self.editor.sheet:
            return self.editor.copper_route
        return None

    def render(self):
        if self.figure_canvas is None:
            from matplotlib.figure import Figure
            from mpl_toolkits.mplot3d import Axes3D
            from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
            fig = Figure(figsize=(6.5, 3.8), dpi=100, facecolor="#eef4f5")
            self.axes = fig.add_axes((0, 0, 1, 1), axes_class=Axes3D, facecolor="#eef4f5")
            self.axes.view_init(32, -55)
            bar = ttk.Frame(self.solid)
            bar.pack(fill="x")
            for title, angle in (("Top", (90, -90)), ("Bottom", (-90, 90)), ("Isometric", (35.264, -45))):
                ttk.Button(bar, text=title, command=lambda a=angle: self.view(a)).pack(side="left")
            ttk.Label(bar, text="   Drag to orbit · right-drag to zoom").pack(side="left")
            self.light_bar = ttk.Frame(self.solid)
            self.light_bar.pack(fill="x")
            self.figure_canvas = EmbeddedFigureCanvas(fig, master=self.solid)
            self.figure_canvas.get_tk_widget().pack(fill="both", expand=True)
            if self.theme:
                self.theme.apply(bar)
                self.paint_hint()
        sheet = self.editor.sheet
        self.packages = draw_assembly(self.axes, sheet, self.ref.get(), self.active_route())
        if any(p.ref[0] in "WSB" for p in sheet.parts):
            from circuforge.desktop.board_controls import BoardControls
            if self.controls3d is None or self.controls3d.sheet != sheet:
                self.stop_lights()
                self.controls3d = BoardControls(self)
            self.controls3d.repaint()
        else:
            if self.controls3d:
                self.stop_lights()
            self.start_lights()
        self.figure_canvas.draw_idle()

    def stop_lights(self):
        if self.controls3d:
            self.controls3d.close()
            self.controls3d = None
        if self.player is not None:
            self.player.listener = None
            self.player = None
        if self.figure_canvas is not None:
            for widget in self.light_bar.winfo_children():
                widget.destroy()

    def illuminate(self, states):
        if states is None:
            # Closing the scope leaves the same capture available on the board.
            seconds = self.player.seconds
            self.player = None
            self.after_idle(self.resume_lights, seconds)
            return
        changed = False
        for ref, on in states.items():
            changed |= self.packages[ref][0].illuminate(on)
        if changed:
            self.figure_canvas.draw_idle()

    def resume_lights(self, seconds):
        if self.editor.on_board and self.tabs.index("current") == 1 and self.player is None:
            self.start_lights()
            if self.player and self.player.master is self.light_bar:
                self.player.seek(seconds)

    def start_lights(self):
        from circuforge.domain.diodes import led_refs
        from circuforge.desktop.portable_files import matching_results
        from circuforge.desktop.scope import _time_axis
        from circuforge.desktop.led_playback import LedPlayback

        refs = led_refs(self.editor.sheet)
        data = matching_results(self.editor).get("Transient") if refs else None
        scope = getattr(self.editor, "led_player", None)
        if scope and (not data or scope.data.led_amps is not data.led_amps):
            scope = None
        if (self.player and data and self.player.data.led_amps is data.led_amps
                and (scope is self.player or (not scope and self.player.master is self.light_bar))):
            self.illuminate(self.player.states)
            return
        self.stop_lights()
        if not refs:
            return
        if not data or set(data.led_amps or {}) != set(refs):
            ttk.Label(self.light_bar, text="LEDs idle   ·   Run Test → Transient to capture currents.").pack()
            return
        if scope:
            ttk.Label(self.light_bar, text="LEDs synced to scope   ·   Pause or seek on the waveform.").pack()
            self.player = scope
        else:
            self.player = LedPlayback(self.light_bar, data, *_time_axis(data), None, lambda: None)
            self.player.pack(fill="x")
        self.player.listener = self.illuminate
        self.illuminate(self.player.states)

    def view(self, angle):
        self.axes.view_init(*angle)
        self.figure_canvas.draw_idle()

    def press(self, event):
        self.canvas.focus_set()
        for item in reversed(self.canvas.find_overlapping(event.x-2, event.y-2, event.x+2, event.y+2)):
            for tag in self.canvas.gettags(item):
                if tag.startswith("part:"):
                    self.ref.set(tag[5:])
                    self.refresh()
                    self.drag = (event.x, event.y, self.part)
                    return

    def motion(self, event):
        if self.drag:
            x, y, part = self.drag
            a, b = part.position_mm
            self.x.set(str(round(a+(event.x-x)/(SCALE*self.zoom), 1)))
            self.y.set(str(round(b+(event.y-y)/(SCALE*self.zoom), 1)))
            try:
                draft = self.editor.sheet.place(part.ref, self.pose())
            except ValueError as exc:
                self.status.set(self.reason(exc))
                return
            self.status.set("Release to place   ·   Esc cancels")
            self.paint(draft)

    def release(self, event):
        if self.drag:
            x, y, _ = self.drag
            if (event.x, event.y) == (x, y):
                self.refresh()
            else:
                self.motion(event)
                self.apply()

    @staticmethod
    def reason(exc):
        if isinstance(exc, ValidationError):
            return "Enter coordinates on the board with at most three decimal places."
        return str(exc)

    def pose(self, turn=0):
        try:
            x, y = float(self.x.get()), float(self.y.get())
        except ValueError as exc:
            raise ValueError("Enter numeric X and Y coordinates in mm.") from exc
        return Pose(x_mm=x, y_mm=y, rotation_deg=(self.part.footprint.rotation_deg+turn) % 360)

    def apply(self, turn=0):
        try:
            self.commit(self.pose(turn))
        except ValueError as exc:
            self.refresh()
            self.status.set(self.reason(exc))

    def rotate(self):
        self.apply(90)

    def commit(self, pose):
        try:
            updated = self.editor.sheet.place(self.ref.get(), pose)
        except ValueError as exc:
            self.refresh()
            self.status.set(self.reason(exc))
            return
        self.editor.change(lambda: updated, select=self.ref.get())

    def destroy(self):
        self.stop_lights()
        for var, name in self.option_traces:
            var.trace_remove("write", name)
        if self.route_timer is not None:
            self.after_cancel(self.route_timer)
            self.route_timer = None
        if self.figure_canvas is not None:
            self.figure_canvas._cancel_pending_draw(None)
        super().destroy()
