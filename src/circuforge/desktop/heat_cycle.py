"""Scrubbable heating and cooling curves linked to the actual PCB placements."""
import tkinter as tk
from tkinter import ttk
from uuid import uuid4

from matplotlib import colormaps
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d import Axes3D

from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
from circuforge.desktop.schematic_board import draw_assembly
from circuforge.simulation.heat_cycle import HeatCycle, Timing


class HeatPlot:
    def __init__(self, sheet, cycle):
        self.cycle = cycle
        self.figure = fig = Figure(figsize=(10, 5), dpi=100, facecolor="#eef4f5")
        peaks = cycle.temperatures(cycle.timing.on_s)
        low = cycle.report.ambient_c
        high = max(low + 1, *peaks.values())
        self.scale = ScalarMappable(norm=Normalize(low, high), cmap="coolwarm")
        self.packages = {}
        if sheet.supports_pcb:
            board = fig.add_axes((0, .13, .51, .79), axes_class=Axes3D, facecolor="#eef4f5")
            board.view_init(56, -66)
            self.packages = draw_assembly(board, sheet, None, label_height=5.)
            board.set_box_aspect((74, 60, 16), zoom=.92)
            bar = fig.colorbar(self.scale, cax=fig.add_axes((.08, .105, .35, .025)), orientation="horizontal")
            bar.set_label("Component temperature (°C)")
            board.set_title("3D assembly   /   Drag to orbit", fontsize=10)
        left = .59 if self.packages else .11
        axes = fig.add_axes((left, .21, .96-left, .65))
        axes.set(xlabel="Elapsed time (s)", ylabel="Temperature (°C)", xlim=(0, cycle.duration))
        axes.axvspan(cycle.timing.on_s, cycle.duration, color="#e3f1fa")
        axes.grid(color="#d7e4ea")
        samples = [cycle.temperatures(t) for t in cycle.times]
        for ref in peaks:
            color = colormaps["tab20"](len(axes.lines) % 20)
            axes.plot(cycle.times, [s[ref] for s in samples], label=ref, color=color, lw=2)
        for limit in sorted({cycle.report.parts[r].limits.max_c for r in peaks}):
            if low <= limit <= high + .2*(high-low):
                axes.axhline(limit, ls="--", color="#b83d23", lw=1)
        axes.legend(loc="lower center", bbox_to_anchor=(.5, 1), ncol=5, fontsize=8)
        self.cursor = axes.axvline(0, color="#192d3c", lw=1)
        self.seek(0.)

    def seek(self, seconds):
        values = self.cycle.temperatures(seconds)
        self.cursor.set_xdata([seconds, seconds])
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
        self.timer = None
        window.title("CircuForge   /   Heating and cooling")
        window.minsize(800, 520)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.on = tk.StringVar(self, "60")
        self.cool = tk.StringVar(self, "60")
        for name, var in (("Powered (s)", self.on), ("Cooling (s)", self.cool)):
            ttk.Label(bar, text=name).pack(side="left", padx=4)
            ttk.Entry(bar, textvariable=var, width=8).pack(side="left")
        ttk.Button(bar, text="Recalculate", command=self.refresh).pack(side="left", padx=6)
        ttk.Button(bar, text="Save CSV", command=self.save).pack(side="right")
        self.info = tk.StringVar(self)
        self.readout = tk.StringVar(self)
        ttk.Label(self, textvariable=self.info, wraplength=760).pack(anchor="w", pady=4)
        self.surface = ttk.Frame(self)
        self.surface.pack(fill="both", expand=True)
        controls = ttk.Frame(self)
        controls.pack(fill="x")
        self.play = ttk.Button(controls, text="Play", command=self.toggle)
        self.play.pack(side="left")
        ttk.Button(controls, text="Peak", command=self.peak).pack(side="right")
        self.slider = ttk.Scale(controls, from_=0, to=1, command=self.seek)
        self.slider.pack(fill="x", expand=True, padx=8)
        tk.Label(self, textvariable=self.readout, anchor="w", bg="#132c3b", fg="white",
                 wraplength=780, justify="left", padx=6, pady=6).pack(fill="x", pady=3)
        self.canvas = None
        self.bind("<Destroy>", self.close)
        self.refresh()

    def refresh(self):
        self.stop()
        try:
            timing = Timing(on_s=float(self.on.get()), cool_s=float(self.cool.get()))
        except ValueError:
            self.info.set("Enter 0.01 to 86400 seconds for each interval. Previous plot retained.")
            return
        self.cycle = HeatCycle(self.owner.report, timing)
        if self.canvas:
            self.canvas._cancel_pending_draw(None)
            self.canvas.get_tk_widget().destroy()
        self.plot = HeatPlot(self.owner.capture.sheet, self.cycle)
        self.canvas = EmbeddedFigureCanvas(self.plot.figure, master=self.surface)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.slider.configure(to=self.cycle.duration)
        alerts = ", ".join(f"{p} at {t:.3g} s" for p, t in self.cycle.crossings().items())
        board = "Uncolored parts have no estimate." if self.plot.packages else "No PCB for this schematic."
        self.info.set(f"Mean loss for {timing.on_s:g} s, then zero for {timing.cool_s:g} s. "
                      f"Ambient {self.owner.report.ambient_c:g} °C. {board} "
                      + ("Temperature limit reached by " + alerts if alerts else "No temperature limit reached."))
        self.peak()

    def peak(self):
        self.stop()
        self.slider.set(self.cycle.timing.on_s)

    def seek(self, value):
        seconds = min(self.cycle.duration, max(0., float(value)))
        values = self.plot.seek(seconds)
        mode = "Heating" if seconds < self.cycle.timing.on_s else "Cooling"
        fields = [f"{mode}  {seconds:.3g} s"]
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
        path = self.owner.output / f"temperatures-{uuid4().hex[:10]}.csv"
        try:
            self.cycle.save(path)
            self.info.set(f"Saved {path.name} in the capture folder.")
        except OSError as exc:
            self.info.set(str(exc)[:90])

    def close(self, event):
        if event.widget is self:
            self.stop()
