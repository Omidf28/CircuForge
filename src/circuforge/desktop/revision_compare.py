"""Side-by-side drawing comparison. Only explicit selections reach the new copy."""
import sqlite3
import tkinter as tk
from tkinter import ttk

from circuforge.desktop.project_store import ProjectSession
from circuforge.desktop.schematic_canvas import draw_schematic
from circuforge.domain.revisions import compare, restore, wire_key


def _draw(canvas, sheet, highlights, focus, colors):
    draw_schematic(canvas, sheet, editing=True, palette=colors)
    for item in canvas.find_all():
        if not canvas.gettags(item):
            canvas.delete(item)
    tags = {p.ref: "part:" + p.ref for p in sheet.parts}
    tags.update({wire_key(w): f"wire:{i}" for i, w in enumerate(sheet.wires)})
    for key, tag in tags.items():
        action = highlights.get(key)
        color = {"Add": colors.accent, "Remove": colors.warning, "Change": colors.blue}.get(action)
        for item in canvas.find_withtag(tag):
            kind = canvas.type(item)
            if kind == "line" and isinstance(key, tuple):
                canvas.itemconfigure(item, fill=color or colors.muted, width=4 if action else 1)
            if not action:
                continue
            canvas.addtag_withtag("diff-" + action, item)
            if kind == "rectangle":
                canvas.itemconfigure(item, outline=color, width=3)
            elif kind == "text":
                canvas.itemconfigure(item, fill=color)
            if key == focus:
                canvas.addtag_withtag("focused", item)
                if kind in ("line", "rectangle"):
                    canvas.itemconfigure(item, width=5, dash=(7, 3))
    return canvas.bbox("all")


def _fit_pair(canvases, bounds):
    """Use one coordinate transform so moving a single part stays visible."""
    boxes = [b for b in bounds if b]
    if not boxes:
        return
    x, y = min(b[0] for b in boxes), min(b[1] for b in boxes)
    u, v = max(b[2] for b in boxes), max(b[3] for b in boxes)
    width = max(60, min(c.winfo_width() for c in canvases))
    height = max(60, min(c.winfo_height() for c in canvases))
    scale = min((width-28)/(u-x), (height-28)/(v-y), 1.5)
    for c in canvases:
        c.scale("all", 0, 0, scale, scale)
        c.move("all", (width-(x+u)*scale)/2, (height-(y+v)*scale)/2)
        for item in c.find_all():
            if c.type(item) == "text":
                c.itemconfigure(item, font=("Segoe UI", max(5, round(10*scale))))


class RevisionCompare(ttk.Frame):
    def __init__(self, window, browser, index):
        super().__init__(window, padding=14)
        self.app = browser.app
        self.store = browser.store
        self.versions = tuple(browser.versions)
        self.browser = browser
        self.selection = set()
        self.preview = tk.BooleanVar(self)
        self.changes = ()
        self.base = self.source = self.draft = None
        window.title("CircuForge   /   Compare versions   /   " + self.versions[0].name)
        window.minsize(800, 530)
        self.pack(fill="both", expand=True)
        self.columnconfigure((0, 1), weight=1, uniform="versions")
        self.rowconfigure(1, weight=3)
        self.rowconfigure(3, weight=1)
        choices = [f"#{v.number}   {v.timestamp}   {v.kind}   {v.name}" for v in self.versions]
        self.pickers, self.canvases = [], []
        for col, (label, initial) in enumerate((("Start with", 0), ("Restore from", index))):
            top = ttk.Frame(self)
            top.grid(row=0, column=col, sticky="ew", padx=4, pady=(0, 8))
            heading = ttk.Label(top, text=label)
            heading.pack(side="left", padx=(0, 6))
            if col:
                self.right_heading = heading
            picker = ttk.Combobox(top, values=choices, state="readonly", width=29)
            picker.pack(fill="x", expand=True)
            picker.current(initial)
            picker.bind("<<ComboboxSelected>>", self.load)
            self.pickers.append(picker)
            canvas = tk.Canvas(self, width=444, height=246, highlightthickness=1)
            canvas.grid(row=1, column=col, sticky="nsew", padx=4)
            canvas.bind("<Configure>", self.render)
            canvas.bind("<Button-1>", lambda event, side=col: self.locate(event, side))
            self.canvases.append(canvas)
        bar = self.bar = ttk.Frame(self)
        bar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=7)
        palette = self.app.theme.colors
        for label, color in (("+ Add", palette.accent), ("− Remove", palette.warning), ("~ Change", palette.blue)):
            ttk.Label(bar, text=label, foreground=color).pack(side="left", padx=5)
        self.preview_button = ttk.Checkbutton(bar, text="Preview result", variable=self.preview,
                                              command=self.render)
        self.preview_button.pack(side="right")
        ttk.Button(bar, text="Clear", command=lambda: self.select_all(False)).pack(side="right", padx=4)
        ttk.Button(bar, text="Select all", command=lambda: self.select_all(True)).pack(side="right")
        grid = ttk.Frame(self)
        grid.grid(row=3, column=0, columnspan=2, sticky="nsew")
        columns = ("Use", "Action", "Part or wire", "Property", "Starting value", "Restored value")
        self.table = ttk.Treeview(grid, columns=columns, show="headings", selectmode="browse", height=6)
        for name, width in zip(columns, (50, 80, 133, 93, 190, 190)):
            self.table.heading(name, text=name, anchor="w")
            self.table.column(name, width=width, minwidth=40, stretch=width >= 130)
        scroll = ttk.Scrollbar(grid, command=self.table.yview)
        scroll.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(fill="both", expand=True)
        self.table.bind("<Button-1>", self.click)
        self.table.bind("<space>", self.toggle)
        self.table.bind("<<TreeviewSelect>>", self.render)
        footer = ttk.Frame(self)
        footer.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(9, 0))
        self.save = ttk.Button(footer, text="Restore into new copy", command=self.apply)
        self.save.pack(side="right")
        self.status = ttk.Label(footer, wraplength=560)
        self.status.pack(side="left", fill="x", expand=True)
        self.app.theme.apply(self)
        self.load()

    def load_pair(self, start, other):
        self.base = self.store.load(start)
        self.source = self.store.load(other)
        self.changes = compare(self.base, self.source)

    def load(self, _event=None):
        self.selection.clear()
        self.table.delete(*self.table.get_children())
        self.changes = ()
        self.base = self.source = self.draft = None
        self.preview.set(False)
        self.right_heading.configure(text="Restore from")
        self.pickers[1].configure(state="readonly")
        self.save.state(["disabled"])
        self.preview_button.state(["disabled"])
        self.start, other = (self.versions[p.current()] for p in self.pickers)
        try:
            self.load_pair(self.start.number, other.number)
        except (sqlite3.Error, OSError, ValueError, TypeError) as exc:
            self.base = self.source = None
            self.status.configure(text="Version unavailable. " + str(exc).splitlines()[0][:110])
            self.render()
            return
        for i, change in enumerate(self.changes):
            self.table.insert("", "end", iid=str(i), values=(
                "[ ]", change.action, change.item, change.field, change.current, change.source))
        self.update_selection()

    def click(self, event):
        row = self.table.identify_row(event.y)
        if row and self.table.identify_column(event.x) == "#1":
            self.table.focus_set()
            self.table.selection_set(row)
            self.table.focus(row)
            return self.toggle()

    def toggle(self, _event=None):
        if self.table.selection():
            self.selection.symmetric_difference_update({int(self.table.selection()[0])})
            self.update_selection()
        return "break"

    def select_all(self, enabled):
        if self.source is not None:
            self.selection = set(range(len(self.changes))) if enabled else set()
            self.update_selection()

    def proposal(self, chosen):
        draft = restore(self.base, self.source, chosen)
        try:
            draft.nets()
        except ValueError as exc:
            return draft, f"Unfinished drawing. {exc}"
        if draft.supports_pcb and (issues := draft.placement_errors()):
            return draft, f"Check PCB placement. {issues[0]}"
        return draft, "A new schematic copy will keep the starting drawing in its history."

    def update_selection(self):
        for i in range(len(self.changes)):
            self.table.set(str(i), "Use", "[x]" if i in self.selection else "[ ]")
        count = f"{len(self.selection)} of {len(self.changes)} selected"
        self.draft = None
        message = "Identical drawings." if not self.changes else f"{count}   ·   Click Use or press Space."
        if self.selection:
            try:
                self.draft, detail = self.proposal([self.changes[i] for i in sorted(self.selection)])
                message = f"{count}   ·   {detail}"
            except ValueError as exc:
                message = f"{count}   ·   {exc}"
        valid = self.draft is not None
        if not valid:
            self.preview.set(False)
        self.save.configure(state="normal" if valid else "disabled")
        self.preview_button.state(["!disabled" if valid else "disabled"])
        self.status.configure(text=message)
        self.render()

    def sheets(self):
        return self.base, self.draft if self.preview.get() else self.source

    def render(self, _event=None):
        if self.source is None:
            for c in self.canvases:
                c.delete("all")
            return
        focus = self.table.selection()
        key = self.changes[int(focus[0])].key if focus else None
        shown = {change.key: change.action for i, change in enumerate(self.changes)
                 if not self.preview.get() or i in self.selection}
        colors = self.app.theme.colors
        sheets = self.sheets()
        boxes = [_draw(c, sheet, shown, key, colors) for c, sheet in zip(self.canvases, sheets)]
        _fit_pair(self.canvases, boxes)
        for c, sheet in zip(self.canvases, sheets):
            if not sheet.parts:
                c.create_text(70, 30, text="Blank drawing", fill=colors.muted)
            for pin in c.find_withtag("junction"):
                c.itemconfigure(pin, fill=colors.muted)
        self.right_heading.configure(text="Result using" if self.preview.get() else "Restore from")
        self.pickers[1].configure(state="disabled" if self.preview.get() else "readonly")

    def locate(self, event, side):
        if self.source is None:
            return
        canvas = self.canvases[side]
        sheet = self.sheets()[side]
        for item in reversed(canvas.find_overlapping(event.x-2, event.y-2, event.x+2, event.y+2)):
            for tag in canvas.gettags(item):
                prefix, _, name = tag.partition(":")
                if prefix == "part":
                    key = name
                elif prefix == "wire":
                    key = wire_key(sheet.wires[int(name)])
                else:
                    continue
                for i, change in enumerate(self.changes):
                    if change.key == key and (not self.preview.get() or i in self.selection):
                        self.table.selection_set(str(i))
                        self.table.focus(str(i))
                        self.table.see(str(i))
                        return

    def copy_data(self):
        return self.base, None, self.draft, None

    def apply(self):
        if self.draft is None:
            return
        base, original, drawing, board = self.copy_data()
        session = ProjectSession(self.store, base, self.start.name[:48] + f" (from #{self.start.number})",
                                 board=original)
        try:
            revision = session.record(drawing, "Checkpoint", None, board)
        except (ValueError, sqlite3.Error, OSError):
            self.status.configure(text="Could not save the copy. Check disk space and permissions, then retry.")
            return
        self.app.open_schematic(revision=revision, drawing=drawing, board=board)
        self.browser.reload()
        self.winfo_toplevel().destroy()
