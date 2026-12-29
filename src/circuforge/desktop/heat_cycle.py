"""Scrubbable heating and cooling curves linked to the actual PCB placements."""
import tkinter as tk
from tkinter import ttk
from uuid import uuid4

from matplotlib import colormaps
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d import Axes3D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from pydantic import ValidationError

from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
from circuforge.desktop.schematic_board import draw_assembly
from circuforge.simulation.board_heat import (
    BoardCycle, BoardMaterial, CELLS, DX_MM, DY_MM, NX, NY, centre_mm,
)
from circuforge.simulation.heat_cycle import HeatCycle, Timing
from circuforge.simulation.copper_heat import CopperCycle, STACKS


class _BoardSurface(Poly3DCollection):
    """Place the front field between the substrate and package meshes."""

    def do_3d_projection(self):
        super().do_3d_projection()
        return 5e5 if self.axes.elev % 360 < 180 else float("inf")


def _tiles():
    for row in range(NY):
        for col in range(NX):
            yield [((col + i)*DX_MM, (row + j)*DY_MM, .002)
                   for i, j in ((0, 0), (1, 0), (1, 1), (0, 1))]


class HeatPlot:
    def __init__(self, sheet, cycle):
        self.cycle = cycle
        self.figure = fig = Figure(figsize=(10, 5), dpi=100, facecolor="#eef4f5")
        coupled = isinstance(cycle, BoardCycle)
        self.layer = 0
        refs = tuple(cycle.temperatures(0))
        if coupled:
            curves = cycle.samples[:, -len(refs):].T
            hottest = cycle.samples[:, :-len(refs)].max(axis=1)
        else:
            samples = [cycle.temperatures(t) for t in cycle.times]
            curves = [[s[ref] for s in samples] for ref in refs]
        low = cycle.report.ambient_c
        high = max([low + 1] + [max(curve) for curve in curves])
        self.scale = ScalarMappable(norm=Normalize(low, high), cmap="coolwarm")
        self.packages = {}
        self.tiles = None
        self.hotspot = None
        if sheet.supports_pcb:
            board = fig.add_axes((0, .13, .51, .79), axes_class=Axes3D, facecolor="#eef4f5")
            board.view_init(56, -66)
            self.packages = draw_assembly(board, sheet, None, label_height=5.)
            board.set_box_aspect((74, 60, 16), zoom=.92)
            if coupled:
                self.tiles = _BoardSurface(list(_tiles()), edgecolors="none", antialiased=False)
                board.add_collection(self.tiles, autolim=False)
                self.pcb_scale = ScalarMappable(norm=Normalize(low, max(low + 1, hottest.max())), cmap="inferno")
                pcb_bar = fig.colorbar(self.pcb_scale, cax=fig.add_axes((.04, .109, .19, .022)),
                                       orientation="horizontal")
                pcb_bar.set_label("PCB cells (°C)")
            pos = (.29, .109, .19, .022) if coupled else (.08, .105, .35, .025)
            bar = fig.colorbar(self.scale, cax=fig.add_axes(pos), orientation="horizontal")
            bar.set_label("Components (°C)")
            board.set_title("3D assembly   /   Drag to orbit", fontsize=10)
        left = .59 if self.packages else .11
        axes = fig.add_axes((left, .21, .96-left, .65))
        axes.set(xlabel="Elapsed time (s)", ylabel="Temperature (°C)", xlim=(0, cycle.duration))
        axes.axvspan(cycle.timing.on_s, cycle.duration, color="#e3f1fa")
        axes.grid(color="#d7e4ea")
        for ref, curve in zip(refs, curves, strict=True):
            color = colormaps["tab10"](len(axes.lines) % 10)
            axes.plot(cycle.times, curve, label=ref, color=color, lw=2)
        if isinstance(cycle, CopperCycle):
            for i, (side, color) in enumerate((("Front", "#782860"), ("Back", "#007769"))):
                peak = cycle.samples[:, i*CELLS:(i+1)*CELLS].max(axis=1)
                axes.plot(cycle.times, peak, label=side + " max", color=color, ls="--", lw=2)
            self.board = board
        elif coupled:
            axes.plot(cycle.times, hottest, label="Hottest PCB cell", color="#782860", ls="--", lw=2)
        for limit in sorted({cycle.report.parts[r].limits.max_c for r in refs}):
            if low <= limit <= high + .2*(high-low):
                axes.axhline(limit, ls="--", color="#b83d23", lw=1)
        axes.legend(loc="lower center", bbox_to_anchor=(.5, 1), ncol=5, fontsize=8)
        self.cursor = axes.axvline(0, color="#192d3c", lw=1)
        self.seek(0.)

    def seek(self, seconds):
        values = self.cycle.temperatures(seconds)
        self.cursor.set_xdata([seconds, seconds])
        if self.tiles is not None:
            if isinstance(self.cycle, CopperCycle):
                field = self.cycle.field(seconds, self.layer).ravel()
                self.board.set_title(("Front" if not self.layer else "Back") +
                                     " slab   /   Top projection", fontsize=10)
            else:
                field = self.cycle.field(seconds).ravel()
            self.tiles.set_facecolor(self.pcb_scale.to_rgba(field))
            self.hotspot = float(field.max()), centre_mm(int(field.argmax()))
        for ref, (mesh, label) in self.packages.items():
            if ref in values:
                temp = values[ref]
                color = self.scale.to_rgba(temp)
                mesh.set_facecolor(color)
                label.set_text(f"{ref}  {temp:.1f} °C")
                label.get_bbox_patch().set_facecolor(color)
                label.set_color("black" if .15 < self.scale.norm(temp) < .85 else "white")
        return values


class HeatView(ttk.Frame):
    def __init__(self, window, owner):
        super().__init__(window, padding=10)
        self.pack(fill="both", expand=True)
        self.owner = owner
        self.placement = None
        self.timer = None
        window.title("CircuForge   /   Heating and cooling")
        window.minsize(800, 520)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        profile = owner.profile
        self.on = tk.StringVar(self, str(profile.timing.on_s))
        self.cool = tk.StringVar(self, str(profile.timing.cool_s))
        for name, var in (("Powered (s)", self.on), ("Cooling (s)", self.cool)):
            ttk.Label(bar, text=name).pack(side="left", padx=4)
            ttk.Entry(bar, textvariable=var, width=8).pack(side="left")
        ttk.Button(bar, text="Recalculate", command=self.refresh).pack(side="left", padx=6)
        self.export = ttk.Button(bar, text="Save CSV", command=self.save)
        self.export.pack(side="right")
        self.coupled = tk.BooleanVar(self, profile.coupled and owner.capture.sheet.supports_pcb)
        self.options = {}
        if self.owner.capture.sheet.supports_pcb:
            self.switch = ttk.Checkbutton(bar, text="PCB heat spreading", variable=self.coupled,
                                          command=self.refresh)
            self.switch.pack(side="left", padx=8)
            self.properties = ttk.Frame(self)
            metal = ttk.Frame(self.properties)
            metal.pack(side="bottom", fill="x", pady=(4, 0))
            ttk.Label(metal, text="Model").pack(side="left")
            route = owner.route
            self.stack = ttk.Combobox(metal, width=16, state="readonly" if route else "disabled",
                                      values=("Uniform", *STACKS))
            self.stack.set(profile.stack if route else "Uniform")
            self.stack.pack(side="left", padx=5)
            self.stack.bind("<<ComboboxSelected>>", lambda _: self.refresh())
            self.side = ttk.Combobox(metal, width=10, state="disabled", values=("Front", "Back"))
            self.side.current(0)
            self.side.pack(side="left", padx=4)
            self.side.bind("<<ComboboxSelected>>", lambda _: self.seek(self.slider.get()))
            hint = (f"{len(route.traces)} traces · {len(route.vias)} vias · "
                    + ("rear plane" if route.plane else "no plane") if route else
                    "For copper, autoroute in PCB / 3D first, then run Meter again.")
            ttk.Label(metal, text=hint).pack(side="left")
            if route and owner.editor is not None:
                self.placement = ttk.Button(metal, text="Optimize placement…", command=self.optimize)
                self.placement.pack(side="right")
            for key, title in (("conductivity", "In-plane W/(m·K)"), ("capacity_mj_m3k", "MJ/(m³·K)"),
                               ("convection", "Air W/(m²·K)"), ("contact_percent", "PCB path %")):
                ttk.Label(self.properties, text=title).pack(side="left", padx=(5, 3))
                self.options[key] = tk.StringVar(self, str(getattr(profile.material, key)))
                ttk.Entry(self.properties, textvariable=self.options[key], width=7).pack(side="left")
        self.info = tk.StringVar(self)
        self.readout = tk.StringVar(self)
        self.details = ttk.Label(self, textvariable=self.info, wraplength=760)
        self.details.pack(anchor="w", pady=4)
        self.surface = ttk.Frame(self)
        self.surface.pack(fill="both", expand=True)
        controls = ttk.Frame(self)
        controls.pack(fill="x")
        self.play = ttk.Button(controls, text="Play", command=self.toggle)
        self.play.pack(side="left")
        self.jump = ttk.Button(controls, text="Peak", command=self.peak)
        self.jump.pack(side="right")
        self.slider = ttk.Scale(controls, from_=0, to=1, command=self.seek)
        self.slider.pack(fill="x", expand=True, padx=8)
        tk.Label(self, textvariable=self.readout, anchor="w", bg="#132c3b", fg="white",
                 wraplength=780, justify="left", padx=6, pady=6).pack(fill="x", pady=3)
        self.canvas = None
        self.bind("<Destroy>", self.close)
        self.refresh()

    def optimize(self):
        from circuforge.desktop.thermal_placement import PlacementView
        editor = self.owner.editor
        if editor.placement_view is not None and editor.placement_view.winfo_exists():
            editor.placement_view.winfo_toplevel().lift()
            return
        self.refresh()
        if self.placement.instate(["disabled"]):
            return
        editor.placement_view = PlacementView(tk.Toplevel(self.winfo_toplevel()), self)

    def refresh(self):
        self.stop()
        if self.placement is not None:
            self.placement.configure(state="disabled")
            preview = self.owner.editor.placement_view
            if preview is not None and preview.winfo_exists() and preview.source is self:
                preview.winfo_toplevel().destroy()
        if self.coupled.get():
            self.properties.pack(before=self.details, fill="x", pady=(6, 0))
        elif self.options:
            self.properties.pack_forget()
        try:
            timing = Timing(on_s=float(self.on.get()), cool_s=float(self.cool.get()))
        except ValueError:
            self.info.set("Enter 0.01 to 86400 seconds for each interval. Previous plot retained.")
            return
        sheet = self.owner.capture.sheet
        if self.coupled.get():
            try:
                material = BoardMaterial(**{k: float(v.get()) for k, v in self.options.items()})
                if self.stack.current() > 0 and self.owner.route:
                    cycle = CopperCycle(self.owner.report, timing, sheet, material,
                                        self.owner.route, self.stack.get())
                else:
                    cycle = BoardCycle(self.owner.report, timing, sheet, material)
                cycle.temperatures(timing.on_s)  # Validate before replacing the previous view.
            except ValidationError:
                self.info.set("Use conductivity 0.05–400, capacity 0.1–10, air 0.1–500 and PCB share 0–100%. "
                              "Previous plot retained.")
                return
            except ValueError as exc:
                self.info.set(f"{str(exc)[:90]}. Previous plot retained.")
                return
        else:
            cycle = HeatCycle(self.owner.report, timing)
        editor = self.owner.editor
        if editor is not None and getattr(editor, "thermal_settings", None) is self.owner.profile:
            changes = {"timing": timing, "coupled": self.coupled.get()}
            if self.coupled.get():
                changes["material"] = material
                if self.owner.route:
                    changes["stack"] = self.stack.get()
            editor.thermal_settings = self.owner.profile.model_copy(update=changes)
            self.owner.profile = editor.thermal_settings
            editor.save_settings()
        self.cycle = cycle
        if self.placement is not None and isinstance(cycle, CopperCycle) and cycle.stack == "All copper":
            self.placement.configure(state="normal")
        if self.options:
            self.side.configure(state="readonly" if isinstance(cycle, CopperCycle) else "disabled")
        self.export.configure(text="Save ZIP" if self.coupled.get() else "Save CSV")
        self.jump.configure(text="Power off" if self.coupled.get() else "Peak")
        if self.canvas:
            self.canvas._cancel_pending_draw(None)
            self.canvas.get_tk_widget().destroy()
        self.plot = HeatPlot(self.owner.capture.sheet, self.cycle)
        self.canvas = EmbeddedFigureCanvas(self.plot.figure, master=self.surface)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.slider.configure(to=self.cycle.duration)
        alerts = ", ".join(f"{p} at {t:.3g} s" for p, t in self.cycle.crossings().items())
        board = "Uncolored parts have no estimate." if self.plot.packages else "No PCB for this schematic."
        if self.coupled.get():
            board = "Uniform PCB. Path % splits conductance. Separate scales for cells and parts."
        if isinstance(cycle, CopperCycle):
            board = cycle.stack + " · Two slabs, example material. Separate PCB and part scales."
        self.info.set(f"Mean loss for {timing.on_s:g} s, then zero for {timing.cool_s:g} s. "
                      f"Ambient {self.owner.report.ambient_c:g} °C. {board} "
                      + ("First limit detected for " + alerts if alerts else "No temperature limit detected."))
        self.peak()

    def peak(self):
        self.stop()
        self.slider.set(self.cycle.timing.on_s)

    def seek(self, value):
        seconds = min(self.cycle.duration, max(0., float(value)))
        if isinstance(self.cycle, CopperCycle):
            self.plot.layer = self.side.current()
        values = self.plot.seek(seconds)
        mode = "Heating" if seconds < self.cycle.timing.on_s else "Cooling"
        fields = [f"{mode}  {seconds:.3g} s"]
        if self.plot.hotspot:
            hottest, (x, y) = self.plot.hotspot
            location = f" at ({x:.1f}, {y:.1f}) mm" if hottest > self.cycle.report.ambient_c + .005 else ""
            face = self.side.get() if isinstance(self.cycle, CopperCycle) else "PCB"
            fields.append(f"{face} max {hottest:.2f} °C{location}")
        for ref, temp in values.items():
            hot = temp >= self.cycle.report.parts[ref].limits.max_c
            fields.append(f"{ref}  {temp:.2f} °C" + (" HOT" if hot else ""))
        self.readout.set("    ·    ".join(fields))
        self.canvas.draw_idle()

    def stop(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None
        if self.play.winfo_exists():
            self.play.configure(text="Play")

    def toggle(self):
        if self.timer is not None:
            self.stop()
            return
        if self.slider.get() >= self.cycle.duration:
            self.slider.set(0.)
        self.play.configure(text="Pause")
        self.timer = self.after(80, self.advance)

    def advance(self):
        self.timer = None
        now = self.slider.get()
        boundary = self.cycle.timing.on_s if now < self.cycle.timing.on_s else self.cycle.duration
        self.slider.set(min(boundary, now + self.cycle.duration / 150))
        if self.slider.get() >= self.cycle.duration:
            self.stop()
        else:
            self.timer = self.after(80, self.advance)

    def save(self):
        suffix = "zip" if isinstance(self.cycle, BoardCycle) else "csv"
        path = self.owner.output / f"temperatures-{uuid4().hex[:10]}.{suffix}"
        try:
            self.cycle.save(path)
            self.info.set(f"Saved {path.name} in the capture folder.")
        except OSError as exc:
            self.info.set(str(exc)[:90])

    def close(self, event):
        if event.widget is self:
            self.stop()
