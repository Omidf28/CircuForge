"""Pin-to-pin editor for typed small-signal schematics."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from pydantic import ValidationError

from circuforge.desktop.generator import GeneratorBar
from circuforge.desktop.schematic_board import SheetBoard, draw_board
from circuforge.domain.schematic import COLS, ROWS, PORTS, TERMINALS, Schematic, two_stage
from circuforge.domain.schematic_examples import EXAMPLES
from circuforge.domain.schematic_router import RoutingOptions
from circuforge.synthesis.kicad_board import export_schematic_board

INK, GREEN, ORANGE = "#132c3b", "#087868", "#c14b13"
W, H = 144, 112


class SchematicEditor(ttk.Frame):
    def __init__(self, window, on_run=None):
        super().__init__(window, padding=10)
        self.window = window
        self.board = None
        self.routed_sheet = None
        self.routing_options = RoutingOptions()
        self.on_run = on_run
        self.run_drive = None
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
            ("New", lambda: self.replace(Schematic())),
            ("Open…", self.open), ("Save as…", self.save),
            ("Undo", lambda: self.history(self.undo, self.redo)),
            ("Redo", lambda: self.history(self.redo, self.undo)),
        ):
            ttk.Button(tools, text=label, command=action, width=8).pack(side="left", padx=2)
        examples = ttk.Menubutton(tools, text="Examples")
        self.examples = tk.Menu(examples, tearoff=False)
        for name, factory in EXAMPLES.items():
            self.examples.add_command(label=name, command=lambda make=factory: self.replace(make()))
        examples.configure(menu=self.examples)
        examples.pack(side="left", padx=2)
        self.export_button = ttk.Button(tools, text="Export KiCad PCB…", command=self.export)
        self.export_button.pack(side="right")
        self.board_button = ttk.Button(tools, text="PCB / 3D…", command=self.preview)
        self.board_button.pack(side="right", padx=5)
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
        library = ttk.Frame(side)
        library.pack(fill="x")
        library.columnconfigure((0, 1), weight=1, uniform="part")
        self.components = {}
        for i, (kind, title) in enumerate((("R", "Resistor"), ("C", "Capacitor"),
                                            ("L", "Inductor"), ("D", "Diode"),
                                            ("Q", "NPN"), ("U", "Op amp"),
                                            ("J", "Header"), ("P", "+5 V rail"))):
            button = ttk.Button(library, text="+ " + title, width=10, command=lambda k=kind: self.arm(k))
            button.grid(row=i//2, column=i%2,
                        sticky="ew", pady=2, padx=1)
            self.components[kind] = button
        ttk.Label(side, text="VALUE   /   Ω, F or H", foreground=GREEN).pack(anchor="w", pady=(12, 3))
        self.entry = ttk.Entry(side, textvariable=self.value, width=18)
        self.entry.pack(fill="x")
        self.entry.bind("<Return>", lambda _: self.apply_value())
        self.apply = ttk.Button(side, text="Apply value", command=self.apply_value)
        self.apply.pack(fill="x", pady=2)
        bias_row = ttk.Frame(side)
        bias_row.pack(fill="x", pady=(6, 0))
        ttk.Label(bias_row, text="AC bias (V)", foreground=GREEN).pack(side="left")
        self.bias = ttk.Combobox(bias_row, width=5, state="disabled",
                                 values=tuple(f"{i/10:.1f}" for i in range(11)))
        self.bias.pack(side="right")
        self.bias.bind("<<ComboboxSelected>>", self.apply_bias)
        self.generator = GeneratorBar(self, self.run_transient)
        self.drive, self.transient = self.generator.drive, self.generator.run
        if on_run is not None:
            self.generator.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Label(side, text="WIRES", foreground=GREEN).pack(anchor="w", pady=(12, 3))
        self.listing = tk.Listbox(side, width=21, height=4, exportselection=False,
                                  activestyle="none", selectbackground=GREEN, relief="flat")
        self.listing.pack(fill="both", expand=True)
        self.listing.bind("<<ListboxSelect>>", self.pick_wire)
        self.listing.bind("<Delete>", lambda _: self.remove())
        ttk.Button(side, text="Delete selected", command=self.remove).pack(fill="x", pady=4)
        tk.Label(self, textvariable=self.notice, anchor="w", bg=INK, fg="white",
                 padx=10, pady=8).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Label(self, text="Click two pins to wire   ·   Drag a symbol to move   ·   Crossings do not join"
                  "   ·   Esc cancels   ·   Autoroute in PCB / 3D").grid(row=4, column=0, columnspan=2, pady=(5, 0))
        self.refresh()

    def refresh(self, selected=None):
        self.listing.delete(0, "end")
        for a, b in self.sheet.wires:
            self.listing.insert("end", f"  {a}  —  {b}")
        self.window.title("CircuForge   /   Schematic" + ("  *" if self.sheet != self.saved else ""))
        self.bias.current((self.sheet.bias_mv or 0) // 100)
        self.bias.configure(state="readonly" if self.sheet.bias_mv is not None else "disabled")
        for button in (self.export_button, self.board_button):
            button.configure(state="normal" if self.sheet.supports_pcb else "disabled")
        self.select(selected)
        if self.routed_sheet != self.sheet:
            self.routed_sheet = None
        if self.board is not None and self.board.winfo_exists():
            self.board.refresh()
        try:
            count = len(set(self.sheet.nets().values()))
            if any(p.ref == "P1" for p in self.sheet.parts):
                self.notice.set("Transient only   ·   +5 V rail   ·   Choose Pulse for switching")
                return
            if not self.sheet.supports_pcb:
                self.notice.set(f"Simulation only   ·   {count} nets   ·   1 V small-signal AC"
                                f" on {self.sheet.bias_v} V DC   ·   No PCB footprints")
                return
            if errors := self.sheet.placement_errors():
                self.notice.set(errors[0])
                return
            mode = "Routed" if self.routed_sheet else "Unrouted"
            self.notice.set(f"{len(self.sheet.parts)} parts    /    {count} nets    ·    {mode} 70 × 56 mm KiCad board")
        except ValueError as exc:
            self.notice.set(str(exc))

    def select(self, item):
        self.selected = item
        self.pending = self.tool = self.drag = None
        part = next((p for p in self.sheet.parts if p.ref == item), None)
        self.value.set(part.value if part else "")
        for control in (self.entry, self.apply):
            control.configure(state="normal" if part and part.ref[0] in "RCL" else "disabled")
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
            self.undo.append(self.sheet)
            del self.undo[:-100]
            self.redo.clear()
            self.sheet = updated
        self.refresh(select)

    def history(self, source, target):
        if source:
            target.append(self.sheet)
            self.sheet = source.pop()
            self.refresh()

    def apply_bias(self, _event):
        self.change(self.sheet.with_bias, self.bias.current() * 100)

    def apply_value(self):
        if isinstance(self.selected, str) and self.selected[0] in "RCL":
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

    def run_transient(self):
        try:
            self.simulate(self.generator.snapshot())
        except ValueError as exc:
            self.notice.set(str(exc))

    def simulate(self, drive=None):
        if self.on_run is None:
            return
        selected = next((p for p in self.sheet.parts if p.ref == self.selected), None)
        if selected and self.value.get().strip() != selected.value:
            self.notice.set("Apply the edited value before running the sweep.")
            return
        self.run_drive = drive
        try:
            self.on_run(self)
        except (ValueError, RuntimeError, OSError) as exc:
            self.notice.set(str(exc).splitlines()[0][:108])
            return
        self.simulate_button.configure(state="disabled", text="Running…")
        self.transient.configure(state="disabled")
        if drive:
            self.notice.set(f"Transient   ·   {drive.waveform} at {drive.frequency_hz:g} Hz   ·   {drive.cycles} cycles / {drive.cycles * drive.period:.5g} s   ·   AC bias ignored")
            return
        self.notice.set(f"Running ngspice   ·   1 Hz – 1 MHz   ·   1 V AC on {self.sheet.bias_v} V DC, no load")

    def finish_run(self, event, open_path):
        self.simulate_button.configure(state="normal", text="Simulate AC")
        self.transient.configure(state="normal")
        mode = "Transient" if self.run_drive else "AC"
        if event.error:
            self.notice.set(mode + " failed — " + " ".join(event.error.split())[:108])
            return
        if self.sheet != event.measurement.sheet:
            self.notice.set("Schematic changed during simulation. Run again to see the current response.")
            return
        from circuforge.desktop.schematic_plot import show_measurement
        from circuforge.desktop.scope import show_scope
        label = "Transient captured" if self.run_drive else "AC verified"
        self.notice.set(f"{label}    ·    Results saved in {event.output.name}")
        try:
            plot = show_scope if self.run_drive else show_measurement
            plot(self.window, event.measurement, event.output, open_path)
        except (tk.TclError, OSError, ValueError, ImportError) as exc:
            self.notice.set(f"Saved in {event.output.name}. Plot failed — {str(exc)[:56]}")

    def preview(self):
        if not self.sheet.supports_pcb:
            self.notice.set(self.sheet.placement_errors()[0])
            return
        try:
            self.sheet.nets()
        except ValueError as exc:
            self.notice.set(str(exc))
            return
        if self.board is not None and self.board.winfo_exists():
            self.board.window.lift()
            return
        self.board = SheetBoard(tk.Toplevel(self.window), self)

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
            elif part.ref == "P1":
                pins["P1.1"] = x+51, y
                c.create_text(x, y-15, text="P1", fill=color, tags=tag)
                c.create_text(x, y+9, text="+5 V DC", fill=GREEN, tags=tag)
            elif part.ref[0] in ("Q", "U"):
                amp = part.ref.startswith("U")
                offsets = ((-51, -11), (-51, 11), (51, 0)) if amp else ((51, -15), (-51, 0), (51, 15))
                c.create_text(x, y-32, text=part.ref, fill=color, tags=tag)
                c.create_text(x, y+32, text=part.value, fill=GREEN, tags=tag)
                for pin, label, (dx, dy) in zip(part.pins, TERMINALS[part.ref[0]], offsets):
                    pins[pin] = x+dx, y+dy
                    c.create_text(x+dx*.64, y+dy, text=label, fill=color, tags=tag)
                if amp:
                    c.create_polygon(x-18, y-21, x-18, y+21, x+18, y,
                                     fill="", outline=color, width=2, tags=tag)
                else:
                    c.create_line(x-8, y-15, x-8, y+15, width=3, fill=color, tags=tag)
                    c.create_line(x-21, y, x-8, y, width=2, fill=color, tags=tag)
                    for sign in (-1, 1):
                        c.create_line(x-8, y+sign*5, x+15, y+sign*15, width=2,
                                      arrow="last" if sign == 1 else "none", fill=color, tags=tag)
            else:
                pins[part.pins[0]], pins[part.pins[1]] = (x-51, y), (x+51, y)
                c.create_text(x, y-26, text=part.ref, fill=color, font=("Segoe UI", 11, "bold"), tags=tag)
                c.create_text(x, y+25, text=part.value, fill=GREEN, tags=tag)
                if part.ref.startswith("R"):
                    c.create_line(x-51,y,x-22,y,x-16,y-9,x-8,y+9,x,y-9,x+8,y+9,
                                  x+16,y-9,x+22,y,x+51,y, fill=color, width=2, tags=tag)
                elif part.ref.startswith("D"):
                    c.create_line(x-51, y, x+51, y, fill=color, width=2, tags=tag)
                    c.create_polygon(x-12, y-13, x-12, y+13, x+10, y, fill=color, tags=tag)
                    c.create_line(x+10, y-13, x+10, y+13, fill=color, width=3, tags=tag)
                    for dx, label in zip((-34, 34), TERMINALS["D"]):
                        c.create_text(x+dx, y-12, text=label, fill=color, tags=tag)
                elif part.ref.startswith("L"):
                    for dx in (-24, -12, 0, 12):
                        c.create_arc(x+dx, y-10, x+dx+12, y+10, start=0, extent=180,
                                     style="arc", outline=color, width=2, tags=tag)
                    for sign in (-1, 1):
                        c.create_line(x+sign*51, y, x+sign*24, y, fill=color, width=2, tags=tag)
                else:
                    for sign in (-1, 1):
                        c.create_line(x+sign*51, y, x+sign*5, y, fill=color, width=2, tags=tag)
                        c.create_line(x+sign*5, y-12, x+sign*5, y+12, fill=color, width=3, tags=tag)
        for i, wire in enumerate(self.sheet.wires):
            a, b = wire
            x, y = pins[a]
            u, v = pins[b]
            # Leave each terminal horizontally, turn in the cell gutters.
            left = x + (-12 if x % w < w//2 else 12)
            right = u + (-12 if u % w < w//2 else 12)
            lane = max(y//h, v//h)*h + 4 + (i % 3)*3
            path = (left, y, left, lane, right, lane, right, v)
            if y == v and 0 < (u-x)*(left-x) and (left-x)*(right-u) < 0 and abs(u-x) < w:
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
            self.generator.select("Pulse" if any(p.ref.startswith("Q") for p in sheet.parts) else "Sine")
            self.routed_sheet = None
            for kind in self.generator.settings:
                self.generator.reset(kind)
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
        board = self.board if self.board is not None and self.board.winfo_exists() else None
        try:
            if pcb:
                if board and board.job is not None:
                    raise ValueError("Wait for routing to finish before exporting the PCB.")
                if board and not board.options_valid:
                    raise ValueError("Enter a whole current from 0 to 1000 mA before exporting the PCB.")
                self.sheet.nets()
                if issues := self.sheet.placement_errors():
                    raise ValueError(issues[0])
            suffix = ".kicad_pcb" if pcb else ".json"
            path = filedialog.asksaveasfilename(parent=board.window if board else self.window, defaultextension=suffix,
                title="Choose a new filename", filetypes=[("KiCad board" if pcb else "Schematic", "*"+suffix)])
            if path:
                if pcb:
                    export_schematic_board(self.sheet, Path(path), routed=self.routed_sheet == self.sheet,
                                           options=self.routing_options)
                else:
                    self.sheet.save(Path(path))
                    self.saved = self.sheet
                    self.refresh()
                self.notice.set("Saved " + Path(path).name)
        except (ValueError, OSError) as exc:
            self.notice.set(str(exc).splitlines()[0][:110])
        if board:
            board.status.set(self.notice.get())

    def close(self):
        if self.confirm_leave():
            self.window.destroy()


def build_schematic_editor(window, on_run=None):
    window.minsize(930, 580)
    editor = SchematicEditor(window, on_run)
    editor.pack(fill="both", expand=True)
    window.protocol("WM_DELETE_WINDOW", editor.close)
    return editor
