"""Pin-to-pin editor for the passive schematic format."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from pydantic import ValidationError

from circuforge.domain.board_placement import FOOTPRINTS
from circuforge.domain.schematic import COLS, ROWS, PITCH_MM, PORTS, Schematic, two_stage
from circuforge.synthesis.kicad_board import export_schematic_board

INK, GREEN, ORANGE = "#132c3b", "#087868", "#c14b13"
W, H = 144, 112


class SchematicEditor(ttk.Frame):
    def __init__(self, window, on_run=None):
        super().__init__(window, padding=10)
        self.window = window
        self.on_run = on_run
        self.sheet = self.saved = two_stage()
        self.undo, self.redo = [], []
        self.selected = self.pending = self.tool = self.drag = None
        self.notice = tk.StringVar(self)
        self.value = tk.StringVar(self)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        tools = ttk.Frame(self)
        tools.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 9))
        for label, action in (
            ("New", lambda: self.replace(Schematic())), ("Example", lambda: self.replace(two_stage())),
            ("Open…", self.open), ("Save as…", self.save),
            ("Undo", lambda: self.history(self.undo, self.redo)),
            ("Redo", lambda: self.history(self.redo, self.undo)),
        ):
            ttk.Button(tools, text=label, command=action, width=8).pack(side="left", padx=2)
        ttk.Button(tools, text="Export KiCad PCB…", command=self.export).pack(side="right")
        ttk.Button(tools, text="Preview PCB", command=self.preview).pack(side="right", padx=5)
        self.simulate_button = ttk.Button(tools, text="Simulate AC", command=self.simulate)
        if on_run is not None:
            self.simulate_button.pack(side="right", padx=4)
        self.canvas = tk.Canvas(self, width=COLS*W, height=ROWS*H, bg="#f4f8fa",
                                highlightthickness=1, highlightbackground="#bfd1d9")
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.motion)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Button-3>", lambda _: self.cancel())
        self.canvas.bind("<Delete>", lambda _: self.remove())
        window.bind("<Escape>", lambda _: self.cancel())
        side = ttk.Frame(self, padding=(12, 0, 0, 0))
        side.grid(row=1, column=1, sticky="ns")
        ttk.Label(side, text="ADD COMPONENT", foreground=GREEN).pack(anchor="w")
        for kind, title in (("R", "Resistor   ·   0805"), ("C", "Capacitor   ·   0805"),
                            ("J", "Header   ·   3 pins")):
            ttk.Button(side, text="+  " + title, command=lambda k=kind: self.arm(k)).pack(fill="x", pady=2)
        ttk.Label(side, text="VALUE   /   Ω or F", foreground=GREEN).pack(anchor="w", pady=(12, 3))
        self.entry = ttk.Entry(side, textvariable=self.value, width=18)
        self.entry.pack(fill="x")
        self.entry.bind("<Return>", lambda _: self.apply_value())
        self.apply = ttk.Button(side, text="Apply value", command=self.apply_value)
        self.apply.pack(fill="x", pady=2)
        ttk.Label(side, text="WIRES", foreground=GREEN).pack(anchor="w", pady=(12, 3))
        self.listing = tk.Listbox(side, width=21, height=7, exportselection=False,
                                  activestyle="none", selectbackground=GREEN, relief="flat")
        self.listing.pack(fill="both", expand=True)
        self.listing.bind("<<ListboxSelect>>", self.pick_wire)
        self.listing.bind("<Delete>", lambda _: self.remove())
        ttk.Button(side, text="Delete selected", command=self.remove).pack(fill="x", pady=4)
        tk.Label(self, textvariable=self.notice, anchor="w", bg=INK, fg="white",
                 padx=10, pady=8).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Label(self, text="Click two pins to wire   ·   Drag a symbol to move   ·   Crossings do not join"
                  "   ·   Esc cancels   ·   PCB is unrouted").grid(row=3, column=0, columnspan=2, pady=(5, 0))
        self.refresh()

    def refresh(self, selected=None):
        self.listing.delete(0, "end")
        for a, b in self.sheet.wires:
            self.listing.insert("end", f"  {a}  —  {b}")
        self.window.title("CircuForge   /   Passive schematic" + ("  *" if self.sheet != self.saved else ""))
        self.select(selected)
        try:
            count = len(set(self.sheet.nets().values()))
            self.notice.set(f"{len(self.sheet.parts)} parts    /    {count} nets    ·    Ready for a 70 × 56 mm KiCad board")
        except ValueError as exc:
            self.notice.set(str(exc))

    def select(self, item):
        self.selected = item
        self.pending = self.tool = self.drag = None
        part = next((p for p in self.sheet.parts if p.ref == item), None)
        self.value.set(part.value if part else "")
        for control in (self.entry, self.apply):
            control.configure(state="normal" if part and part.ref != "J1" else "disabled")
        self.listing.selection_clear(0, "end")
        if isinstance(item, tuple):
            index = self.sheet.wires.index(item)
            self.listing.selection_set(index)
            self.listing.see(index)
        self.draw()

    def pick_wire(self, _event):
        if indices := self.listing.curselection():
            self.select(self.sheet.wires[indices[0]])

    def cancel(self):
        self.refresh()

    def arm(self, kind):
        self.select(None)
        self.tool = kind
        self.draw()
        self.notice.set("Click an empty cell to place the component. Esc cancels.")

    def change(self, operation, *args, select=None, **kwargs):
        try:
            updated = operation(*args, **kwargs)
        except ValidationError as exc:
            self.notice.set(exc.errors()[0]["msg"].removeprefix("Value error, "))
            self.draw()
            return
        except ValueError as exc:
            self.notice.set(str(exc))
            self.draw()
            return
        if updated != self.sheet:
            self.undo = self.undo[-99:] + [self.sheet]
            self.redo.clear()
            self.sheet = updated
        self.refresh(select)

    def history(self, source, target):
        if source:
            target.append(self.sheet)
            self.sheet = source.pop()
            self.refresh()

    def apply_value(self):
        if isinstance(self.selected, str) and self.selected != "J1":
            self.change(self.sheet.edit, self.selected, value=self.value.get().strip(), select=self.selected)

    def remove(self):
        if self.selected:
            self.change(self.sheet.remove, self.selected)

    def scale(self):
        return max(W, self.canvas.winfo_width() // COLS), max(H, self.canvas.winfo_height() // ROWS)

    def cell(self, event):
        w, h = self.scale()
        return event.x // w, event.y // h

    def press(self, event):
        self.canvas.focus_set()
        if self.tool:
            self.change(self.sheet.add, self.tool, self.cell(event))
            return
        hits = self.canvas.find_overlapping(event.x-3, event.y-3, event.x+3, event.y+3)
        for hit in reversed(hits):
            tags = self.canvas.gettags(hit)
            if not tags:
                continue
            kind, _, name = tags[0].partition(":")
            if kind == "pin":
                if self.pending and name != self.pending:
                    self.change(self.sheet.connect, self.pending, name)
                elif self.pending:
                    self.cancel()
                else:
                    self.select(None)
                    self.pending = name
                    self.notice.set(f"From {name}    ·    Choose a second pin")
                    self.draw()
                return
            if kind == "part":
                self.select(name)
                self.drag = (name, event.x, event.y)
                return
            if kind == "wire":
                self.select(self.sheet.wires[int(name)])
                return
        self.cancel()

    def motion(self, event):
        if self.drag:
            ref, x, y = self.drag
            self.canvas.move("part:" + ref, event.x-x, event.y-y)
            self.drag = ref, event.x, event.y

    def release(self, event):
        if self.drag:
            ref = self.drag[0]
            self.drag = None
            self.change(self.sheet.edit, ref, cell=self.cell(event), select=ref)

    def simulate(self):
        if self.on_run is None:
            return
        selected = next((p for p in self.sheet.parts if p.ref == self.selected), None)
        if selected and self.value.get().strip() != selected.value:
            self.notice.set("Apply the edited value before running the sweep.")
            return
        try:
            self.on_run(self)
        except (ValueError, RuntimeError, OSError) as exc:
            self.notice.set(str(exc).splitlines()[0][:108])
            return
        self.simulate_button.configure(state="disabled", text="Running…")
        self.notice.set("Running ngspice on this snapshot    ·    1 Hz – 1 MHz    ·    ideal 1 V input, no load")

    def finish_run(self, event, open_path):
        self.simulate_button.configure(state="normal", text="Simulate AC")
        if event.error:
            self.notice.set("AC failed — " + " ".join(event.error.split())[:108])
            return
        if self.sheet != event.measurement.sheet:
            self.notice.set("Schematic changed during simulation. Run again to see the current response.")
            return
        from circuforge.desktop.schematic_plot import show_measurement
        self.notice.set(f"AC verified    ·    Results saved in {event.output.name}")
        try:
            show_measurement(self.window, event.measurement, event.output, open_path)
        except (tk.TclError, OSError, ValueError, ImportError) as exc:
            self.notice.set(f"Saved in {event.output.name}. Plot failed — {str(exc)[:56]}")

    def preview(self):
        try:
            nets = self.sheet.nets()
        except ValueError as exc:
            self.notice.set(str(exc))
            return
        window = tk.Toplevel(self.window)
        window.title("CircuForge   /   Unrouted PCB snapshot")
        ttk.Label(window, text="70 × 56 mm    /    Front view    ·    Dashed lines show connectivity only",
                  padding=10).pack()
        canvas = tk.Canvas(window, width=660, height=534, bg=INK, highlightthickness=0)
        canvas.pack()
        draw_board(canvas, self.sheet, nets)

    def draw(self):
        c = self.canvas
        c.delete("all")
        w, h = self.scale()
        for col in range(COLS):
            for row in range(ROWS):
                x, y = col*w + w//2, row*h + h//2
                c.create_oval(x-2, y-2, x+2, y+2, fill="#b4ccd5", outline="")
        pins = {}
        for part in self.sheet.parts:
            x, y = part.col*w + w//2, part.row*h + h//2
            selected = part.ref == self.selected
            tag = "part:" + part.ref
            color = ORANGE if selected else INK
            c.create_rectangle(x-51, y-45, x+51, y+45, fill="white",
                               outline=color if selected else "#d7e4eb", tags=tag)
            if part.ref == "J1":
                c.create_text(x-33, y, text="J1", fill=color, tags=tag)
                for i, pin in enumerate(part.pins):
                    py = y + (i-1)*28
                    pins[pin] = x+51, py
                    c.create_text(x+12, py, text=PORTS[pin], fill=color, tags=tag)
            else:
                pins[part.pins[0]], pins[part.pins[1]] = (x-51, y), (x+51, y)
                c.create_text(x, y-26, text=part.ref, fill=color, font=("Segoe UI", 11, "bold"), tags=tag)
                c.create_text(x, y+25, text=part.value, fill=GREEN, tags=tag)
                if part.ref.startswith("R"):
                    c.create_line(x-51,y,x-22,y,x-16,y-9,x-8,y+9,x,y-9,x+8,y+9,
                                  x+16,y-9,x+22,y,x+51,y, fill=color, width=2, tags=tag)
                else:
                    for sign in (-1, 1):
                        c.create_line(x+sign*51, y, x+sign*5, y, fill=color, width=2, tags=tag)
                        c.create_line(x+sign*5, y-12, x+sign*5, y+12, fill=color, width=3, tags=tag)
        for i, wire in enumerate(self.sheet.wires):
            a, b = wire
            x, y = pins[a]
            u, v = pins[b]
            # Leave each terminal horizontally, turn in the cell gutters.
            left = x + (-12 if not a.startswith("J") and a.endswith(".1") else 12)
            right = u + (-12 if not b.startswith("J") and b.endswith(".1") else 12)
            lane = max(y//h, v//h)*h + 4 + (i % 3)*3
            path = (left, y, left, lane, right, lane, right, v)
            if y == v and 0 < (u-x)*(left-x) and abs(u-x) < w:
                path = ()
            c.create_line(x, y, *path, u, v, fill=ORANGE if wire == self.selected else GREEN,
                          width=4 if wire == self.selected else 2, tags=f"wire:{i}")
        if isinstance(self.selected, tuple):
            c.tag_raise(f"wire:{self.sheet.wires.index(self.selected)}")
        for pin, (x, y) in pins.items():
            c.create_oval(x-6, y-6, x+6, y+6, fill=ORANGE if pin == self.pending else GREEN,
                          outline="white", tags="pin:" + pin)
        c.configure(cursor="crosshair" if self.pending or self.tool else "arrow")

    def confirm_leave(self):
        return self.sheet == self.saved or messagebox.askyesno(
            "Unsaved schematic", "Discard unsaved schematic changes?", parent=self.window)

    def replace(self, sheet):
        if self.confirm_leave():
            self.sheet = self.saved = sheet
            self.redo.clear()
            self.undo.clear()
            self.refresh()

    def open(self):
        path = filedialog.askopenfilename(parent=self.window, filetypes=[("Schematic JSON", "*.json")])
        if path:
            try:
                self.replace(Schematic.load(Path(path)))
            except (ValueError, OSError) as exc:
                self.notice.set("Cannot open schematic. " + str(exc).splitlines()[0][:90])

    def save(self):
        self.write(False)

    def export(self):
        self.write(True)

    def write(self, pcb):
        try:
            if pcb:
                self.sheet.nets()
            suffix = ".kicad_pcb" if pcb else ".json"
            path = filedialog.asksaveasfilename(parent=self.window, defaultextension=suffix,
                title="Choose a new filename", filetypes=[("KiCad board" if pcb else "Schematic", "*"+suffix)])
            if path:
                if pcb:
                    export_schematic_board(self.sheet, Path(path))
                else:
                    self.sheet.save(Path(path))
                    self.saved = self.sheet
                    self.refresh()
                self.notice.set("Saved " + Path(path).name)
        except (ValueError, OSError) as exc:
            self.notice.set(str(exc).splitlines()[0][:110])

    def close(self):
        if self.confirm_leave():
            self.window.destroy()


def draw_board(canvas, sheet, nets):
    """Draw the footprint centres and actual pad offsets used by the exporter."""
    scale, margin = 9, 15
    canvas.create_rectangle(margin, margin, margin+COLS*PITCH_MM*scale, margin+ROWS*PITCH_MM*scale,
                            fill="#074e4c", outline="#69c8b7")
    pads = {}
    for part in sheet.parts:
        x, y = part.position_mm
        template = FOOTPRINTS[part.ref[0]+"1"]
        cx, cy = margin+x*scale, margin+y*scale
        x0, y0, x1, y1 = template.courtyard
        canvas.create_rectangle(cx+x0*scale, cy+y0*scale, cx+x1*scale, cy+y1*scale, outline="#b0d6cc")
        canvas.create_text(cx, cy+y0*scale-10, text=part.ref, fill="white", font=("Segoe UI", 10, "bold"))
        canvas.create_text(cx, cy+y1*scale+10, text=part.value, fill="#bef1df")
        for pin, pad in zip(part.pins, template.pads, strict=True):
            px, py = cx+pad.x_mm*scale, cy+pad.y_mm*scale
            pads[pin] = (px, py)
            dx, dy = pad.width_mm*scale/2, pad.height_mm*scale/2
            canvas.create_rectangle(px-dx, py-dy, px+dx, py+dy, fill="#ffc981", outline="")
            if pad.drill_mm:
                radius = pad.drill_mm*scale/2
                canvas.create_oval(px-radius, py-radius, px+radius, py+radius, fill=INK)
    for a, b in sheet.wires:
        color = {"VIN": "#ffcf86", "VOUT": "#88ebff", "GND": "#a3ffb7"}.get(nets[a], "#f4b7ff")
        canvas.create_line(*pads[a], *pads[b], fill=color, dash=(5, 4), tags="airwire")


def build_schematic_editor(window, on_run=None):
    window.minsize(930, 580)
    editor = SchematicEditor(window, on_run)
    editor.pack(fill="both", expand=True)
    window.protocol("WM_DELETE_WINDOW", editor.close)
    return editor
