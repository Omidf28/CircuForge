"""Inspect any terminal or wire in a single, immutable measurement."""
import tkinter as tk
from tkinter import ttk

from circuforge.desktop.schematic_canvas import GREEN, INK, H, W, cell_size, draw_schematic
from circuforge.desktop.thermal import ThermalView, status, style_rows, tags
from circuforge.domain.schematic import COLS, ROWS, DRAW_COLS, DRAW_ROWS
from circuforge.simulation.meter import MeterCapture
from circuforge.simulation.thermal import thermal_report

COLORS = {"V+": "#c24023", "V−": "#3054b5", "I": "#8a319d"}


def quantity(value, unit):
    if value == 0:
        return f"0 {unit}"
    for scale, prefix in ((1e12, "T"), (1e9, "G"), (1e6, "M"), (1e3, "k"), (1, ""), (.001, "m"),
                          (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")):
        if abs(value) >= scale:
            return f"{value/scale:.5g} {prefix}{unit}"
    return f"{value:.3g} {unit}"


class MeterView(ttk.Frame):
    """Independent picks on a read-only copy so later edits cannot change a reading."""

    def __init__(self, window, capture: MeterCapture, output, open_path, *, route=None,
                 editor=None, routing_options=None):
        super().__init__(window, padding=10)
        self.capture = capture
        self.route = route
        self.editor = editor
        self.routing_options = routing_options
        self.output = output
        from circuforge.portable import ThermalSettings
        self.profile = getattr(editor, "thermal_settings", ThermalSettings())
        settings = self.profile.for_sheet(capture.sheet)
        self.overrides = settings.overrides.copy()
        self.report = thermal_report(capture, ambient_c=settings.ambient_c, overrides=self.overrides)
        self.thermal = None
        self.pack(fill="both", expand=True)
        window.title("CircuForge   /   Virtual multimeter")
        window.minsize(880, 555)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        top = ttk.Frame(self)
        top.grid(row=0, column=0, columnspan=2, sticky="ew")
        g = capture.generator
        ttk.Label(top, foreground=GREEN, text="METER    /    CAPTURE", font=("Segoe UI", 10, "bold")).pack(side="left")
        ttk.Label(top, text=f"     {g.waveform}    {g.frequency_hz:g} Hz    {g.amplitude_v:g} Vp"
                  f"    {g.offset_v:+g} V offset    {g.cycles} cycles    ·    {len(capture.time_s)} samples").pack(side="left")
        self.status = tk.StringVar(self)

        def open_results():
            try:
                open_path(output)
            except OSError as exc:
                self.status.set(str(exc)[:80])

        ttk.Button(top, text="Open results folder", command=open_results).pack(side="right")
        controls = ttk.Frame(self)
        controls.grid(row=1, column=0, columnspan=2, sticky="ew", pady=8)
        self.active = tk.StringVar(self, "V+")
        self.pickers = {}
        self.locations = {}
        pins = {f"{pin}   ·   {net}": pin for pin, net in capture.nets.items()}
        wires = {f"{a} → {b}": (a, b) for a, b in capture.sheet.wires}
        default_current = next(p for p in capture.amps
                               if not p.startswith("J") and capture.nets[p] == "VIN")
        for key, pin in zip(COLORS, ("J1.2", "J1.3", default_current)):
            choices = pins | wires if key == "I" else pins
            self.locations[key] = tuple(choices.values())
            tk.Radiobutton(controls, text=key, variable=self.active, value=key,
                           fg=COLORS[key], font=("Segoe UI", 10, "bold"),
                           command=self.redraw).pack(side="left")
            picker = ttk.Combobox(controls, width=18, values=tuple(choices), state="readonly")
            picker.current(self.locations[key].index(pin))
            picker.pack(side="left", padx=(0, 9))
            picker.bind("<<ComboboxSelected>>", lambda event, k=key: self.select(k))
            self.pickers[key] = picker
        ttk.Button(controls, text="Swap V ±", command=self.swap).pack(side="left")
        surface = ttk.Frame(self)
        surface.grid(row=2, column=0, sticky="nsew")
        surface.columnconfigure(0, weight=1)
        surface.rowconfigure(0, weight=1)
        c = self.canvas = tk.Canvas(surface, width=COLS*W, height=ROWS*H, bg="#f4f8fa",
                                    highlightthickness=0, cursor="crosshair")
        sx = ttk.Scrollbar(surface, orient="horizontal", command=c.xview)
        sy = ttk.Scrollbar(surface, command=c.yview)
        sx.grid(row=1, column=0, sticky="ew")
        sy.grid(row=0, column=1, sticky="ns")
        c.configure(xscrollcommand=sx.set, yscrollcommand=sy.set)
        c.grid(row=0, column=0, sticky="nsew")
        c.bind("<Configure>", lambda _: self.draw())
        c.bind("<Button-1>", self.pick)
        side = ttk.Frame(self, padding=(12, 0, 0, 0))
        side.grid(row=2, column=1, sticky="nsew")
        side.columnconfigure((1, 2), weight=1)
        side.rowconfigure(8, weight=1)
        for col, label in enumerate(("READING", "V+ − V−", "CURRENT")):
            ttk.Label(side, text=label, foreground=GREEN).grid(row=0, column=col, sticky="e" if col else "w")
        self.values = {}
        for row, (key, title) in enumerate((("dc", "DC mean"), ("rms", "True RMS"),
                                             ("ac_rms", "AC RMS"), ("min", "Min"), ("max", "Max")), 1):
            ttk.Label(side, text=title).grid(row=row, column=0, sticky="w")
            for col, unit in enumerate(("V", "A"), 1):
                value = tk.StringVar(self)
                self.values[unit, key] = value
                tk.Label(side, textvariable=value, width=14, anchor="e", font=("Consolas", 10),
                         fg="white", bg=INK, padx=5, pady=4).grid(row=row, column=col, sticky="ew")
        self.ohms = tk.StringVar(self)
        ttk.Label(side, text="DC Ω   /   V+ to V− with sources unplugged", foreground=GREEN).grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(8, 2))
        tk.Label(side, textvariable=self.ohms, font=("Consolas", 11, "bold"), bg=INK,
                 fg="white", anchor="e", padx=6, pady=4).grid(
            row=7, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        table = self.table = ttk.Treeview(side, columns=("part", "power", "temp", "status"),
                                         show="headings", height=6, selectmode="browse")
        table.heading("part", text="Part")
        table.heading("power", text="Mean power")
        table.heading("temp", text="Est. °C")
        table.heading("status", text="Status")
        table.column("part", width=64)
        table.column("power", width=96, anchor="e")
        table.column("temp", width=66, anchor="e")
        table.column("status", width=130)
        table.grid(row=8, column=0, columnspan=3, sticky="nsew")
        scroll = ttk.Scrollbar(side, command=table.yview)
        scroll.grid(row=8, column=3, sticky="ns")
        table.configure(yscrollcommand=scroll.set)
        style_rows(table)
        table.bind("<<TreeviewSelect>>", self.highlight)
        table.bind("<Double-Button-1>", lambda _: self.open_thermal())
        self.alert = tk.StringVar(self)
        self.banner = tk.Label(side, textvariable=self.alert, anchor="w", padx=5, pady=4)
        self.banner.grid(row=9, column=0, columnspan=3, sticky="ew")
        self.assumptions = tk.StringVar(self)
        ttk.Label(side, textvariable=self.assumptions, foreground=INK).grid(
            row=10, column=0, columnspan=3, sticky="w", pady=4)
        self.thermal_button = ttk.Button(side, text="Temperature and power limits…", command=self.open_thermal)
        self.thermal_button.grid(row=11, column=0, columnspan=3, sticky="ew")
        self.refresh_power()
        tk.Label(self, textvariable=self.status, bg=INK, fg="white", anchor="w", padx=8, pady=7).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.redraw()

    def refresh_power(self):
        alerts, flagged = [], []
        for ref, watts in self.capture.power.items():
            name = "J1 / VIN" if ref == "J1" else ref
            row = self.report.parts[ref]
            temp = "—" if row.temperature_c is None else f"{row.temperature_c:.2f}"
            values = (name, quantity(watts, "W"), temp, status(row))
            if self.table.exists(ref):
                self.table.item(ref, values=values, tags=tags(row))
            else:
                self.table.insert("", "end", iid=ref, values=values, tags=tags(row))
            if row.warnings:
                (alerts if tags(row) == ("limit",) else flagged).append(ref)
        if alerts or flagged:
            message = f"{len(alerts)} at/over limit    ·    {len(flagged)} near limit"
            self.banner.configure(bg="#a92419" if alerts else "#86430d", fg="white")
            self.table.see((alerts or flagged)[0])
        else:
            count = sum(r.loss_w is not None for r in self.report.parts.values())
            message = f"{count} of {len(self.report.parts)} parts estimated   ·   No alerts on estimates"
            self.banner.configure(bg="#e5edf2", fg=INK)
        self.alert.set(message)
        self.assumptions.set(f"Ambient {self.report.ambient_c:g} °C   ·   Example limits unless edited\n"
                             "− delivers   + absorbs   ·   Power includes storage")

    def open_thermal(self):
        selected = next(iter(self.table.selection()), None)
        if self.thermal is None or not self.thermal.winfo_exists():
            self.thermal = ThermalView(tk.Toplevel(self.winfo_toplevel()), self, selected)
        else:
            if selected:
                self.thermal.choose(selected)
            self.thermal.winfo_toplevel().lift()

    def location(self, key):
        return self.locations[key][self.pickers[key].current()]

    def select(self, key):
        self.active.set(key)
        self.redraw()

    def swap(self):
        plus, minus = self.pickers["V+"], self.pickers["V−"]
        a, b = plus.current(), minus.current()
        plus.current(b)
        minus.current(a)
        self.redraw()

    def pick(self, event):
        c, key = self.canvas, self.active.get()
        x, y = c.canvasx(event.x), c.canvasy(event.y)
        for item in reversed(c.find_overlapping(x-3, y-3, x+3, y+3)):
            tags = c.gettags(item)
            if not tags:
                continue
            kind, _, name = tags[0].partition(":")
            if kind == "wire":
                wire = self.capture.sheet.wires[int(name)]
                location = wire if key == "I" else wire[0]
            elif kind == "pin":
                location = name
            else:
                continue
            self.pickers[key].current(self.locations[key].index(location))
            self.redraw()
            return

    def highlight(self, _event):
        if selected := self.table.selection():
            self.draw(selected[0])

    def draw(self, selected=None):
        c = self.canvas
        current = self.location("I")
        pins = draw_schematic(c, self.capture.sheet, selected, tool=True)
        w, h = cell_size(c)
        c.configure(scrollregion=(0, 0, DRAW_COLS*w, DRAW_ROWS*h))
        if isinstance(current, tuple):
            idx = self.capture.sheet.wires.index(current)
            c.itemconfigure(f"wire:{idx}", fill=COLORS["I"], width=4, arrow="last",
                            arrowshape=(13, 15, 6))
            c.tag_raise(f"wire:{idx}")
            for pin in pins:
                c.tag_raise("pin:" + pin)
        for i, (key, color) in enumerate(COLORS.items()):
            pin = self.location(key)
            if isinstance(pin, str):
                x, y = pins[pin]
                r = 8 + 2*i
                c.create_oval(x-r, y-r, x+r, y+r, outline=color, width=2, tags="pin:" + pin)

    def redraw(self):
        self.draw()
        dc = self.capture.resistance(self.location("V+"), self.location("V−"))
        if dc.status == "nonlinear":
            self.ohms.set("Unavailable · active network")
        elif dc.status == "open":
            self.ohms.set("OL · open circuit")
        else:
            self.ohms.set(quantity(dc.ohms, "Ω"))
        v = self.capture.voltage(self.location("V+"), self.location("V−"))
        readings = {"V": self.capture.readings(v), "A": {}}
        try:
            readings["A"] = self.capture.readings(self.capture.current(self.location("I")))
            self.status.set(f"Pick {self.active.get()} on a pin or wire    ·    Current enters the pin or follows the arrow"
                            "    ·    J1.3 is the common return")
        except ValueError as exc:
            self.status.set(str(exc))
        for (unit, key), field in self.values.items():
            field.set(quantity(readings[unit][key], unit) if readings[unit] else "—")
