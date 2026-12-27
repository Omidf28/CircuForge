"""View transforms and selection tools belonging to one schematic editor."""
from math import hypot
import tkinter as tk
from tkinter import simpledialog, ttk

from circuforge.desktop.schematic_canvas import cell_size
from circuforge.desktop.studio_theme import LIGHT
from circuforge.domain.schematic import DRAW_COLS, DRAW_ROWS
from circuforge.domain.schematic_edits import fragment, paste, transform


class DrawingTools:
    def __init__(self, editor):
        self.editor = editor
        self.canvas = c = editor.canvas
        self.clip = None
        self.reset()
        self.button = ttk.Menubutton(editor.tools, text="Edit", width=4)
        menu = tk.Menu(self.button, tearoff=False)
        self.button.configure(menu=menu)
        self.button.pack(side="left")
        self.menu = menu
        for label, key, action in (
                ("Name network…", "n", self.rename),
                ("Arrange wires", "w", self.arrange),
                ("Rotate clockwise", "r", self.rotate),
                ("Select all", "Control-a", self.select_all),
                ("Copy selection", "Control-c", self.copy),
                ("Paste at cell", "Control-v", self.begin_paste),
                ("Delete selection", "Delete", editor.remove),
                ("Zoom in", "plus", lambda: self.zoom(1.25)),
                ("Zoom out", "minus", lambda: self.zoom(.8)),
                ("Full sheet  10 × 8", "f", self.overview),
                ("Reset view", "0", self.fit)):
            menu.add_command(label=label, accelerator=key.replace("Control-", "Ctrl+"),
                             command=action)
            c.bind(f"<{key}>", lambda _, fn=action: fn())
        c.bind("<MouseWheel>", lambda e: self.zoom(1.25 if e.delta > 0 else .8, e.x, e.y))
        c.bind("<Button-4>", lambda e: self.zoom(1.25, e.x, e.y))
        c.bind("<Button-5>", lambda e: self.zoom(.8, e.x, e.y))
        c.bind("<ButtonPress-2>", self.start_pan)
        c.bind("<B2-Motion>", self.pan)
        c.bind("<ButtonRelease-2>", self.end_pan)
        c.bind("<Motion>", self.hover)
        c.bind("<Leave>", self.clear_guide)

    def clear_guide(self, _):
        self.canvas.delete("guide")
        if self.editor.pending:
            self.editor.notice.set(f"From {self.editor.pending}    ·    Choose a second pin")

    def rename(self):
        editor = self.editor
        wire = editor.selected
        if not isinstance(wire, tuple):
            editor.notice.set("Select a wire on the drawing or in Connections first.")
            return
        network = editor.sheet.connected_wires(wire)
        current = next((s.label for s in editor.sheet.styles or ()
                        if s.label and s.wire in network), "")
        value = simpledialog.askstring("Network label", "Display name (blank clears, up to 16 characters)",
                                       initialvalue=current, parent=editor.window)
        if value is not None:
            editor.change(editor.sheet.layout, wire=wire, label=value.strip(), select=wire)

    def arrange(self):
        if self.editable():
            self.editor.change(self.editor.sheet.layout, tidy=True)

    def reset(self):
        self.factor = 1.
        self.x = self.y = 0.
        self.pan_origin = None
        self.pasting = False
        self.group = frozenset()

    def overview(self):
        self.factor = .5
        self.x = self.y = 0.
        self.editor.draw()

    def fit(self):
        self.factor = 1.
        self.x = self.y = 0.
        self.editor.draw()

    def zoom(self, ratio, x=None, y=None):
        if self.editor.drag:
            return
        if x is None:
            x, y = self.canvas.winfo_width()/2, self.canvas.winfo_height()/2
        scale = max(.5, min(3., self.factor * ratio))
        self.x = x - (x-self.x)*scale/self.factor
        self.y = y - (y-self.y)*scale/self.factor
        self.factor = scale
        self.editor.draw()

    def start_pan(self, event):
        if not self.editor.drag:
            self.pan_origin = event.x-self.x, event.y-self.y
            self.canvas.focus_set()

    def pan(self, event):
        if self.pan_origin:
            self.x, self.y = event.x-self.pan_origin[0], event.y-self.pan_origin[1]
            self.editor.draw()
            self.canvas.configure(cursor="fleur")

    def end_pan(self, _):
        self.pan_origin = None
        self.editor.draw()

    def render(self):
        c = self.canvas
        if self.factor != 1:
            c.scale("all", 0, 0, self.factor, self.factor)
            for item in c.find_all():
                if c.type(item) == "text":
                    bold = "bold" in c.itemcget(item, "font")
                    size = max(6, round((11 if bold else 9)*self.factor))
                    c.itemconfigure(item, font=("Segoe UI", size, "bold" if bold else "normal"))
        c.move("all", self.x, self.y)
        if self.pasting:
            c.configure(cursor="crosshair")

    def cell(self, x, y):
        w, h = cell_size(self.canvas)
        return int((x-self.x)//(w*self.factor)), int((y-self.y)//(h*self.factor))

    def box(self, cell):
        w, h = cell_size(self.canvas)
        w, h = w*self.factor, h*self.factor
        return self.x+cell[0]*w, self.y+cell[1]*h, w, h

    def editable(self):
        if self.editor.has_pending_value():
            self.editor.notice.set("Apply the edited value first")
            return False
        return True

    def choose(self, refs):
        self.editor.select(frozenset(refs))
        self.canvas.focus_set()
        self.editor.notice.set(f"{len(refs)} selected    ·    Shift+click to toggle    ·    R rotate    ·    Ctrl+C copy")

    def select_all(self):
        if self.editable():
            self.choose({p.ref for p in self.editor.sheet.parts})

    def rotate(self):
        if self.editable() and self.group:
            self.editor.change(transform, self.editor.sheet, self.group, rotate=True, select=self.group)

    def copy(self):
        if self.editable() and self.group:
            self.clip = fragment(self.editor.sheet, self.group)
            self.editor.notice.set(f"Copied {len(self.clip.parts)} parts and {len(self.clip.wires)} internal wires. Ctrl+V to paste.")

    def begin_paste(self):
        if self.clip and self.editable():
            self.editor.select(None)
            self.pasting = True
            self.canvas.focus_set()
            self.editor.draw()
            self.editor.notice.set("Click the top-left cell of the copy. Esc cancels.")

    def insert(self, cell):
        self.editor.change(paste, self.editor.sheet, self.clip, cell)

    def pin_at(self, event):
        # Work in screen pixels so zoom never enlarges the magnetic radius.
        c = self.canvas
        radius = max(14, 6*self.factor+3)
        nearest = None
        for item in c.find_overlapping(event.x-radius, event.y-radius, event.x+radius, event.y+radius):
            tags = c.gettags(item)
            if tags and tags[0].startswith("pin:"):
                a, b, u, v = c.coords(item)
                distance = hypot(event.x-(a+u)/2, event.y-(b+v)/2)
                if distance <= radius:
                    radius, nearest = distance, tags[0][4:]
        return nearest

    def hover(self, event):
        c = self.canvas
        c.delete("guide")
        palette = self.editor.theme.colors if self.editor.theme else LIGHT
        if self.pasting:
            col, row = self.cell(event.x, event.y)
            occupied = {p.cell for p in self.editor.sheet.parts}
            for part in self.clip.parts:
                cell = col+part.col, row+part.row
                x, y, w, h = self.box(cell)
                valid = (cell not in occupied and 0 <= cell[0] < DRAW_COLS and 0 <= cell[1] < DRAW_ROWS
                         and not (part.ref in ("J1", "P1") and
                                  any(p.ref == part.ref for p in self.editor.sheet.parts)))
                color = palette.accent if valid else palette.warning
                c.create_rectangle(x+3, y+3, x+w-3, y+h-3, outline=color, width=2,
                                   dash=(4, 2), tags="guide")
                c.create_text(x+w/2, y+h/2, text=part.ref[0], fill=color, tags="guide")
        elif self.editor.pending:
            a, b, u, v = c.coords("pin:"+self.editor.pending)
            x, y = (a+u)/2, (b+v)/2
            end = event.x, event.y
            color = palette.accent
            source = self.editor.pending
            message = f"From {source}    ·    Choose a second pin"
            target = self.pin_at(event)
            if target and target != source:
                try:
                    self.editor.sheet.check_connection(source, target)
                except ValueError as exc:
                    color = palette.warning
                    message = f"Blocked   ·   {str(exc).splitlines()[0]}"
                else:
                    message = f"Connect {source} → {target}"
                a, b, u, v = c.coords("pin:"+target)
                end = (a+u)/2, (b+v)/2
                c.create_oval(a-3, b-3, u+3, v+3, outline=color, width=2, tags="guide")
            self.editor.notice.set(message)
            c.create_line(x, y, end[0], y, *end, dash=(5, 3), width=2,
                          fill=color, tags="guide")
