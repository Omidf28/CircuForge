"""Read-only layer viewer and manufacturing review for the RC editor."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from circuforge.domain.dfm import review, review_schematic
from circuforge.domain.gerber import open_artwork, parse_film
from circuforge.synthesis.fabrication import (
    export_schematic_fabrication, fabrication_files, schematic_files,
)

COLORS = {"F.Cu": "#ffb358", "B.Cu": "#51b8ff", "F.Mask": "#58d89a", "B.Mask": "#b297ff",
          "F.Paste": "#df9ace", "Edge.Cuts": "#f8fafc", "F.SilkS": "#f5ed9b"}


class GerberView(ttk.Frame):
    def __init__(self, window, editor, *, drawing=None):
        super().__init__(window, padding=10)
        self.editor = editor
        self.drawing = drawing
        self.snapshot = None
        self.films = {}
        self.visible = {}
        self.status = tk.StringVar(self)
        self.source = tk.StringVar(self)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        for label, action in (("Current board", self.current), ("Open ZIP / GBR…", self.open),
                              ("−", lambda: self.zoom(.8)), ("+", lambda: self.zoom(1.25)), ("Fit", self.fit)):
            ttk.Button(bar, text=label, width=-3, command=action).pack(side="left", padx=2)
        if drawing:
            self.export_button = ttk.Button(bar, text="Export fabrication ZIP…", command=self.export_zip)
            self.export_button.pack(side="right", padx=2)
        ttk.Label(bar, textvariable=self.source, width=15 if drawing else 0).pack(side="left", padx=8)
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True, pady=8)
        self.sidebar = ttk.Frame(self.body)
        self.sidebar.pack(side="left", fill="y", padx=(0, 8))
        self.canvas = tk.Canvas(self.body, bg="#101d2b", highlightthickness=0, width=560,
                                height=230 if drawing else 320)
        self.canvas.pack(side="right", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.canvas.bind("<MouseWheel>", lambda e: self.zoom(1.25 if e.delta > 0 else .8))
        self.canvas.bind("<Button-1>", lambda e: self.canvas.scan_mark(e.x, e.y))
        self.canvas.bind("<B1-Motion>", lambda e: self.canvas.scan_dragto(e.x, e.y, gain=1))
        table = ttk.Frame(self)
        table.pack(fill="x")
        self.report = ttk.Treeview(table, columns=("result", "rule", "detail"), show="headings",
                                   height=3 if drawing else 5)
        for key, title, width in (("result", "DFM", 65), ("rule", "Check", 175), ("detail", "Local profile", 410)):
            self.report.heading(key, text=title)
            self.report.column(key, width=width, stretch=key == "detail")
        self.report.tag_configure("FAIL", foreground="#b52336")
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.report.yview)
        scroll.pack(side="right", fill="y")
        self.report.configure(yscrollcommand=scroll.set)
        self.report.pack(fill="x", expand=True)
        ttk.Label(self, textvariable=self.status, wraplength=670).pack(anchor="w", pady=(5, 0))
        self.factor = 1.
        self.live = True
        self.current()
        if drawing and editor.theme:
            editor.theme.apply(self)

    def current(self):
        self.live = True
        self.source.set("Current board")
        self.report.delete(*self.report.get_children())
        if self.drawing:
            self.export_button.configure(state="disabled")
            self.snapshot = None
            try:
                source = self.drawing()
            except ValueError as exc:
                self.load({})
                self.status.set(str(exc))
                return
            checks = review_schematic(*source)
        else:
            source = self.editor.layout, self.editor.rules
            checks = review(*source)
        for check in sorted(checks, key=lambda c: c.passed):
            state = "PASS" if check.passed else "FAIL"
            self.report.insert("", "end", values=(state, check.name, check.detail), tags=(state,))
        try:
            data = schematic_files(*source) if self.drawing else fabrication_files(*source)
            films = {name: parse_film(content) for name, content in data.items() if name.endswith(".gbr")}
        except ValueError as exc:
            self.load({})
            self.status.set(f"Export blocked · {exc}")
            return
        self.load(films)
        if self.drawing:
            self.snapshot = source
            self.export_button.configure(state="normal")
        self.status.set(f"{len(checks)} local checks passed · Top view · Drag to pan, wheel to zoom")

    def export_zip(self):
        snapshot = self.snapshot
        if not self.live or not snapshot:
            return
        path = filedialog.asksaveasfilename(
            parent=self, title="Save a new fabrication archive", defaultextension=".zip",
            filetypes=[("Fabrication ZIP", "*.zip")])
        if not path:
            return
        try:
            if not self.live or self.drawing() != snapshot:
                raise ValueError("Board changed. Review the current board before exporting.")
            sheet, options, route = snapshot
            export_schematic_fabrication(sheet, Path(path), options=options, route=route)
        except (ValueError, OSError) as exc:
            self.status.set(f"Export blocked · {exc}")
            return
        self.status.set(f"Saved {Path(path).name} · Gerber, Excellon, BOM, PickPlace and DFM")

    def open(self):
        path = filedialog.askopenfilename(parent=self, filetypes=(("CircuForge artwork", "*.zip *.gbr"),))
        if not path:
            return
        try:
            films = open_artwork(Path(path))
        except (ValueError, OSError) as exc:
            self.status.set(f"Could not open artwork · {exc}")
            return
        self.live = False
        if self.drawing:
            self.snapshot = None
            self.export_button.configure(state="disabled")
        self.source.set(Path(path).name)
        self.report.delete(*self.report.get_children())
        self.load(films)
        self.status.set("File preview only · Select Current board to check the editor layout.")

    def load(self, films):
        for widget in self.sidebar.winfo_children():
            widget.destroy()
        self.films = films
        self.visible.clear()
        for name in sorted(films):
            layer = name.removeprefix("rc-").removesuffix(".gbr")
            enabled = len(films) == 1 or layer in ("F.Cu", "Edge.Cuts", "F.SilkS")
            self.visible[name] = tk.BooleanVar(self, enabled)
            ttk.Checkbutton(self.sidebar, text=layer, variable=self.visible[name],
                            command=self.draw).pack(anchor="w")
        if films and not any(v.get() for v in self.visible.values()):
            self.visible[next(iter(films))].set(True)
        self.fit()
        if self.drawing and self.editor.theme:
            self.editor.theme.apply(self.sidebar)

    def fit(self):
        self.factor = 1.
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        self.draw()

    def zoom(self, multiplier):
        self.factor = max(.5, min(16, self.factor * multiplier))
        self.draw()

    def draw(self):
        canvas = self.canvas
        canvas.delete("all")
        if not self.films:
            return
        xs, ys = [], []
        for marks in self.films.values():
            for mark in marks:
                xs.extend(mark.bounds[::2])
                ys.extend(mark.bounds[1::2])
        w, h = canvas.winfo_width(), canvas.winfo_height()
        scale = self.factor * .92 * min(w/max(.1, max(xs)-min(xs)), h/max(.1, max(ys)-min(ys)))
        dx, dy = (w-scale*(min(xs)+max(xs)))/2, (h-scale*(min(ys)+max(ys)))/2
        for name in sorted(self.films, key=lambda n: ("Edge.Cuts" in n, n)):
            if not self.visible[name].get():
                continue
            color = COLORS.get(name.removeprefix("rc-").removesuffix(".gbr"), "#ffb358")
            for mark in self.films[name]:
                x, y, u, v = mark.bounds
                coords = (dx+x*scale, dy+y*scale, dx+u*scale, dy+v*scale)
                if mark.shape == "line":
                    canvas.create_line(*coords, fill=color, width=max(1, scale*mark.width),
                                       capstyle="round", tags=(name,))
                else:
                    draw = canvas.create_rectangle if mark.shape == "R" else canvas.create_oval
                    draw(*coords, fill=color, outline="", tags=(name,))
