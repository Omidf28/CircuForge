"""Pin-to-pin editor for typed small-signal schematics."""
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from circuforge.desktop.project_store import ProjectSession
from circuforge.desktop.measurement_store import Instruments, InstrumentSettings
from circuforge.portable import EDIT_LIMIT, EditTimeline, ThermalSettings

from pydantic import ValidationError

from circuforge.desktop.drawing_tools import DrawingTools
from circuforge.desktop.edit_history import EditHistory, bind_history
from circuforge.desktop.history_panel import HistoryPanel
from circuforge.domain.schematic_edits import delete_parts, transform
from circuforge.desktop.generator import GeneratorBar
from circuforge.desktop.guide import PARTS, TIPS
from circuforge.desktop.part_library import PRESETS, UNITS, PartPicker, pin_summary
from circuforge.desktop.schematic_board import SheetBoard, draw_board
from circuforge.desktop.schematic_canvas import GREEN, H, INK, W, cell_size, draw_schematic
from circuforge.desktop.studio_theme import LIGHT, icon_button
from circuforge.domain.schematic import (
    BOARD_CAPACITY, COLS, DEFAULTS, DRAW_COLS, DRAW_ROWS, MAX_PARTS, ROWS, Schematic, two_stage,
)
from circuforge.domain.schematic_examples import EXAMPLES
from circuforge.domain.schematic_router import RoutingOptions
from circuforge.domain.pcb_revisions import BoardState, BoardVersion
from circuforge.synthesis.kicad_board import export_schematic_board
from circuforge.synthesis.schematic_ac import can_sweep


class SchematicEditor(ttk.Frame):
    def __init__(self, window, on_run=None, *, persian=False, theme=None):
        super().__init__(window, padding=7)
        self.session = None
        self.measurements = {}
        self.thermal_settings = ThermalSettings()
        self.save_error = False
        self.theme = theme
        self.window = window
        self.board = None
        self.on_board = False
        self.tools_open = True
        self.placement_view = None
        self.placement_job = None
        self.routed_sheet = None
        self.copper_route = self.run_route = None
        self.routing_options = RoutingOptions()
        self.on_run = on_run
        self.run_drive = None
        self.live = self.run_panel = None
        self.run_stream = None
        self.breadboard = None
        self.breadboard_file = None
        self.breadboard_baseline = None
        self.breadboard_capture = None
        self.breadboard_origin = None
        self.run_session = None
        self.run_meter = False
        self.sheet = self.saved = two_stage()
        self.timeline = EditHistory[BoardVersion](EDIT_LIMIT)
        self.undo, self.redo = self.timeline.past, self.timeline.future
        self.history_buttons = {}
        self.history_panel = HistoryPanel(self, self.snapshot, self.jump_history)
        window.bind("<F9>", self.history_panel.open)
        self.wire_drag = self.wire_preview = None
        self.selected = self.pending = self.tool = self.drag = None
        self.notice = tk.StringVar(self)
        self.value = tk.StringVar(self)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        tools = self.tools = ttk.Frame(self)
        tools.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        for icon, label, action in (
            ("new", "New", lambda: self.replace(Schematic())),
            ("open", "Open…", self.open), ("save", "Save as…", self.save),
            ("undo", "Undo", lambda: self.history(self.undo, self.redo)),
            ("redo", "Redo", lambda: self.history(self.redo, self.undo)),
        ):
            if icon == "undo":
                ttk.Separator(tools, orient="vertical").pack(side="left", fill="y", padx=5)
            button = icon_button(tools, icon, text=label, command=action, width=-4)
            button.pack(side="left", padx=2)
            if icon in ("undo", "redo"):
                self.history_buttons[icon] = button
        bind_history(window, lambda: self.history(self.undo, self.redo),
                     lambda: self.history(self.redo, self.undo))
        examples = ttk.Menubutton(tools, text="Examples")
        self.examples = tk.Menu(examples, tearoff=False)
        for name, factory in EXAMPLES.items():
            self.examples.add_command(label=name, command=lambda make=factory: self.replace(make()))
        examples.configure(menu=self.examples)
        examples.pack(side="left", padx=2)
        self.persian = tk.BooleanVar(self, persian)
        ttk.Checkbutton(tools, text="راهنمای فارسی", variable=self.persian,
                        command=self.update_tip).pack(side="right", padx=5)
        self.fold = icon_button(tools, "tools", text="Hide tools   F8", command=self.toggle_tools)
        self.fold.pack(side="right")
        self.quick_board = icon_button(tools, "board", text="Board", command=self.preview)
        self.quick_board.pack(side="right", padx=5)
        self.canvas = tk.Canvas(self, width=COLS*W, height=ROWS*H, bg="#f4f8fa",
                                highlightthickness=1, highlightbackground="#bfd1d9")
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.motion)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Button-3>", lambda _: self.cancel())
        self.view = DrawingTools(self)
        self.view.menu.add_separator()
        self.view.menu.add_command(label="History…", accelerator="F9", command=self.history_panel.open)
        window.bind("<Escape>", lambda _: self.cancel())
        self.tabs = ttk.Notebook(self)
        self.tabs.grid(row=1, column=1, sticky="nsew", padx=(10, 0))
        self.panels = {}
        for key, label in (("Draw", "Draw"), ("Test", "Test"), ("PCB", "PCB / 3D")):
            if key == "Test" and on_run is None:
                continue
            page = self.panels[key] = ttk.Frame(self.tabs, padding=7)
            self.tabs.add(page, text="  " + label + "  ")
        side = self.panels["Draw"]
        self.query = tk.StringVar(self)
        search = ttk.Frame(side)
        search.pack(fill="x", pady=(0, 4))
        ttk.Label(search, text="Find part", foreground=GREEN).pack(side="left")
        self.find = ttk.Entry(search, textvariable=self.query, width=11)
        self.find.bind("<Return>", self.pick_match)
        self.find.pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(search, text="×", width=2, command=self.clear_search).pack(side="right")
        self.library = PartPicker(side, self.arm, self.preview_drop,
                                  lambda kind, event: self.place_part(kind, self.drop_cell(event)))
        self.library.pack(fill="x")
        self.components = self.library.buttons
        self.query.trace_add("write", lambda *_: self.library.filter(self.query.get()))
        self.value_title = ttk.Label(side, text="Select a part to edit", foreground=GREEN)
        self.value_title.pack(anchor="w", pady=(7, 2))
        row = ttk.Frame(side)
        row.pack(fill="x")
        self.entry = ttk.Combobox(row, textvariable=self.value, width=10)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda _: self.apply_value())
        self.apply = ttk.Button(row, text="Apply", width=6, command=self.apply_value)
        self.apply.pack(side="right", padx=(4, 0))
        self.detail = ttk.Label(side, foreground="#40576c", wraplength=234)
        self.detail.pack(anchor="w", pady=2)
        self.value.trace_add("write", self.update_properties)
        test = self.panels.get("Test")
        if test is None:
            test = ttk.Frame(self)
        ttk.Label(test, text="FREQUENCY RESPONSE", foreground=GREEN).pack(anchor="w")
        bias_row = ttk.Frame(test)
        bias_row.pack(fill="x", pady=3)
        ttk.Label(bias_row, text="AC bias (V)").pack(side="left")
        self.bias = ttk.Combobox(bias_row, width=5, state="disabled",
                                 values=tuple(f"{i/10:.1f}" for i in range(11)))
        self.bias.pack(side="right")
        self.bias.bind("<<ComboboxSelected>>", self.apply_bias)
        self.simulate_button = ttk.Button(test, text="Simulate AC", command=self.simulate, style="Task.TButton")
        self.simulate_button.pack(fill="x")
        ttk.Separator(test).pack(fill="x", pady=7)
        ttk.Label(test, text="TIME & MEASUREMENTS", foreground=GREEN).pack(anchor="w")
        self.generator = GeneratorBar(test, self.run_transient, self.save_settings)
        self._saved_settings = self.instrument_settings()
        self.generator.pack(fill="x")
        self.drive, self.transient = self.generator.drive, self.generator.run
        self.meter = ttk.Button(test, text="Meter   /   Power & heat", style="Task.TButton",
                                command=lambda: self.run_transient(meter=True))
        self.meter.pack(fill="x")
        self.breadboard_button = ttk.Button(test, text="3D breadboard", command=self.open_breadboard)
        self.breadboard_button.pack(fill="x", pady=3)
        self.live_button = ttk.Button(test, text="Live controls", command=self.open_live)
        pcb = self.panels["PCB"]
        ttk.Label(pcb, text="BOARD LAYOUT", foreground=GREEN).pack(anchor="w")
        self.pcb_hint = ttk.Label(pcb, wraplength=210, justify="left")
        self.pcb_hint.pack(anchor="w", pady=8)
        self.board_button = ttk.Button(pcb, text="Place & route", command=lambda: self.preview(0),
                                       style="Task.TButton")
        self.board_button.pack(fill="x")
        self.view_3d = icon_button(pcb, "cube", text="View 3D assembly", command=lambda: self.preview(1))
        self.view_3d.pack(fill="x", pady=4)
        ttk.Separator(pcb).pack(fill="x", pady=12)
        ttk.Label(pcb, text="EXPORT", foreground=GREEN).pack(anchor="w")
        ttk.Label(pcb, text="Save an editable board with the current placement and any routed copper.",
                  wraplength=210, justify="left").pack(anchor="w", pady=8)
        self.export_button = ttk.Button(pcb, text="Export KiCad PCB…", command=self.export)
        self.export_button.pack(fill="x")
        if on_run is not None:
            ttk.Button(pcb, text="Go to measurements", command=lambda: self.show_mode("Test")).pack(
                side="bottom", fill="x")
        ttk.Label(side, text="Connections", foreground=GREEN).pack(anchor="w", pady=(5, 2))
        self.listing = tk.Listbox(side, width=21, height=2, exportselection=False,
                                  activestyle="none", selectbackground=GREEN, relief="flat")
        self.listing.pack(fill="both", expand=True)
        self.listing.bind("<<ListboxSelect>>", self.pick_wire)
        self.listing.bind("<n>", lambda _: self.view.rename())
        self.listing.bind("<Delete>", lambda _: self.remove())
        ttk.Button(side, text="Delete selected", command=self.remove).pack(fill="x", pady=4)
        self.status_bar = tk.Label(self, textvariable=self.notice, anchor="w", bg=INK, fg="white",
                                   width=1, wraplength=960, justify="left", padx=10, pady=6)
        self.status_bar.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(5, 0))
        self.tip = ttk.Label(self, wraplength=940, padding=(6, 4), foreground=GREEN)
        self.tip.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.tabs.bind("<<NotebookTabChanged>>", self.tab_changed)
        window.bind("<Control-s>", self.checkpoint)
        window.bind("<Control-f>", self.focus_search)
        window.bind("<F8>", self.toggle_tools)
        window.bind("<Control-Key-1>", lambda _: self.show_mode("Draw"))
        if on_run is not None:
            window.bind("<Control-Key-2>", lambda _: self.show_mode("Test"))
        window.bind("<Control-Key-3>", lambda _: self.preview(0))
        window.bind("<Control-Key-4>", lambda _: self.preview(1))
        self.refresh()
        self.apply_theme()

    def apply_theme(self):
        if self.theme:
            self.theme.apply(self)
            self.history_panel.apply_theme()
            self.library.reserve_width()
            if self.board:
                self.board.paint_hint()
            self.draw()

    def toggle_tools(self, _event=None):
        self.library.cancel()
        if self.on_board:
            self.board.toggle_tools()
        else:
            self.tools_open = not self.tools_open
            self.layout_tools()
        return "break"

    def layout_tools(self):
        self.canvas.grid(columnspan=1 if self.tools_open else 2)
        if self.tools_open:
            self.tabs.grid()
        else:
            self.canvas.focus_set()
            self.tabs.grid_remove()
        self.fold.configure(text="Hide tools   F8" if self.tools_open else "Show tools   F8")

    def title(self):
        page = "Board   ·   70 × 56 mm" if self.on_board else "Schematic"
        if self.session:
            state = "Autosave failed" if self.save_error else "Saved locally" if self.session.last else "Ctrl+S to name"
            page += f"   /   {self.session.name}   ·   {state}"
        self.window.title(f"CircuForge   /   {page}" + ("  *" if self.sheet != self.saved else ""))

    def show_mode(self, name, *, reveal=True):
        if self.on_board:
            ref = self.board.ref.get()
            self.board.drag = None
            self.board.stop_lights()
            self.board.grid_remove()
            self.on_board = False
            if any(p.ref == ref for p in self.sheet.parts):
                self.select(ref)
            for widget in (self.tools, self.status_bar, self.tip):
                widget.grid()
            self.title()
            self.canvas.focus_set()
        if reveal:
            self.tools_open = True
        self.layout_tools()
        self.tabs.select(self.panels[name])
        self.update_tip()

    def tab_changed(self, _event):
        self.library.cancel()
        if self.pending or self.tool or self.view.pasting:
            self.cancel()
        self.update_tip()

    def focus_search(self, _event):
        self.show_mode("Draw")
        self.find.focus_set()
        self.find.selection_range(0, "end")
        return "break"

    def clear_search(self):
        self.library.group.current(0)
        self.query.set("")

    def pick_match(self, _event):
        matches = [key for key, button in self.components.items() if button.winfo_manager()]
        symbol = self.query.get().strip().upper()
        if symbol in matches or len(matches) == 1:
            self.arm(symbol if symbol in matches else matches[0])
            self.canvas.focus_set()
        return "break"

    def update_tip(self):
        name = next(key for key, page in self.panels.items() if str(page) == self.tabs.select())
        if name == "PCB":
            if not self.sheet.supports_pcb:
                name = "capacity" if len(self.sheet.parts) > BOARD_CAPACITY else "unsupported"
            elif any(p.ref[0] in "WSB" for p in self.sheet.parts):
                name = "controls"
            elif self.copper_route:
                name = "routed"
        fa = self.persian.get()
        self.tip.configure(text=TIPS[name][int(fa)], anchor="e" if fa else "w",
                           justify="right" if fa else "left")

    def refresh(self, selected=None):
        if any(p.ref[0] in "TWSB" for p in self.sheet.parts):
            self.live_button.pack(fill="x", before=self.meter)
        else:
            self.live_button.pack_forget()
        self.library.cancel()
        self.listing.delete(0, "end")
        labels = {edge: style.label for style in self.sheet.styles or () if style.label
                  for edge in self.sheet.connected_wires(style.wire)}
        for a, b in self.sheet.wires:
            self.listing.insert("end", f"  {a}  —  {b}  {labels.get((a, b), '')}")
        self.title()
        self.bias.current((self.sheet.bias_mv or 0) // 100)
        self.bias.configure(state="readonly" if self.sheet.bias_mv is not None else "disabled")
        for button in (self.export_button, self.board_button, self.view_3d, self.quick_board):
            button.configure(state="normal" if self.sheet.supports_pcb else "disabled")
        self.select(selected)
        self.refresh_route()

    def refresh_route(self):
        """A background route must not replace a pending value in the editor."""
        if self.routed_sheet and self.routed_sheet != self.sheet:
            # The drawing angle does not affect footprint poses or routing inputs.
            omit = {"styles": True, "parts": {"__all__": {"turns"}}}
            if self.routed_sheet.model_dump(exclude=omit) == self.sheet.model_dump(exclude=omit):
                self.routed_sheet = self.sheet
            else:
                self.routed_sheet = None
        if self.routed_sheet is None:
            self.copper_route = None
        self.sync_history()
        self.update_tip()
        if not self.sheet.supports_pcb:
            hint = self.sheet.placement_errors()[0]
        elif self.copper_route:
            hint = "Routed. Inspect the copper in 3D or open Gerber / DFM to check manufacturing files."
        else:
            hint = "Place parts and run Autoroute for copper. Enable B.Cu GND plane to add a rear ground fill."
        self.pcb_hint.configure(text=hint)
        if self.board is not None and self.board.winfo_exists():
            if not self.sheet.parts or not self.sheet.supports_pcb:
                self.close_board()
            elif self.on_board:
                self.board.refresh()
            elif self.board.job_sheet is not self.sheet:
                self.board.job_sheet = None
        try:
            count = len(set(self.sheet.nets().values()))
            if len(self.sheet.parts) > BOARD_CAPACITY:
                self.notice.set(self.sheet.placement_errors()[0])
                return
            if any(p.ref[0] in "TWSB" for p in self.sheet.parts):
                self.notice.set("Test → Live controls   ·   Adjust the wiper, switch or button")
                return
            if not can_sweep(self.sheet):
                self.notice.set("Transient and Meter   ·   +5 V rail   ·   Choose Pulse for switching")
                return
            if not self.sheet.supports_pcb:
                self.notice.set(f"Simulation only   ·   {count} nets   ·   1 V small-signal AC"
                                f" on {self.sheet.bias_v} V DC   ·   No PCB footprints")
                return
            if errors := self.sheet.placement_errors():
                self.notice.set(errors[0])
                return
            mode = "Routed" if self.routed_sheet else "Unrouted"
            if any(p.powered_amp for p in self.sheet.parts):
                self.notice.set(f"{mode}   ·   5 V op amp   ·   AC uses linear gain   ·   Transient shows rail limits")
                return
            self.notice.set(f"{len(self.sheet.parts)} parts    /    {count} nets    ·    {mode} 70 × 56 mm KiCad board")
        except ValueError as exc:
            self.notice.set(str(exc))

    def select(self, item):
        self.view.pasting = False
        self.view.group = (item if isinstance(item, frozenset) else
                           frozenset([item]) if isinstance(item, str) else frozenset())
        if isinstance(item, frozenset):
            item = next(iter(item)) if len(item) == 1 else None
        self.wire_drag = self.wire_preview = None
        self.selected = item
        self.pending = self.tool = self.drag = None
        part = self.current_part
        kind = part.ref[0] if part else ""
        self.entry.configure(values=PRESETS.get(kind, ()))
        self.value_title.configure(text=f"{part.ref}   {UNITS.get(kind, PARTS[kind][0])}"
                                   if part else "Select a part to edit")
        state = "normal" if kind in PRESETS else "disabled"
        self.entry.configure(state="readonly" if kind in ("D", "Q", "M", "U", "W", "S", "B") else state)
        self.apply.configure(state=state)
        self.value.set(part.value if part else "")
        self.listing.selection_clear(0, "end")
        if isinstance(item, tuple):
            index = self.sheet.wires.index(item)
            self.listing.selection_set(index)
            self.listing.see(index)
            self.notice.set("Drag the wire to another row   ·   N names the network   ·   W arranges wires")
        self.draw()

    def pick_wire(self, _event):
        if indices := self.listing.curselection():
            self.select(self.sheet.wires[indices[0]])

    def cancel(self):
        if self.on_board and self.board.controls3d and self.board.controls3d.cancel_wiper():
            return
        if self.library.gesture:
            self.library.cancel()
            return
        if self.on_board:
            self.board.refresh()
        else:
            self.refresh()

    @property
    def current_part(self):
        return next((p for p in self.sheet.parts if p.ref == self.selected), None)

    def has_pending_value(self):
        part = self.current_part
        return part is not None and self.value.get().strip() != part.value

    def arm(self, kind):
        if self.has_pending_value():
            self.notice.set("Apply the edited value first")
            return
        self.select(None)
        self.tool = kind
        self.draw()
        self.notice.set("Click an empty cell to place the component. Esc cancels.")

    def drop_cell(self, event):
        x = event.x_root - self.canvas.winfo_rootx()
        y = event.y_root - self.canvas.winfo_rooty()
        if 0 <= x < self.canvas.winfo_width() and 0 <= y < self.canvas.winfo_height():
            col, row = self.view.cell(x, y)
            if 0 <= col < DRAW_COLS and 0 <= row < DRAW_ROWS:
                return col, row

    def placement_error(self, kind, cell):
        if self.has_pending_value():
            return "Apply the edited value first"
        if len(self.sheet.parts) >= MAX_PARTS:
            return f"Sheet limit of {MAX_PARTS} parts"
        if any(p.cell == cell for p in self.sheet.parts):
            return "Occupied"
        if kind in "JP" and any(p.ref == kind+"1" for p in self.sheet.parts):
            return f"{kind}1 already exists"
        if sum(p.ref[0] == kind for p in self.sheet.parts) >= 19:
            return f"Limit of 19 {kind} parts"
        return ""

    def preview_drop(self, kind, event):
        self.canvas.delete("drop")
        if kind is None or (cell := self.drop_cell(event)) is None:
            return
        x, y, w, h = self.view.box(cell)
        error = self.placement_error(kind, cell)
        palette = self.theme.colors if self.theme else LIGHT
        color = palette.warning if error else palette.accent
        self.canvas.create_rectangle(x+3, y+3, x+w-3, y+h-3, outline=color,
                                     width=2, dash=(5, 3), tags="drop")
        label = self.canvas.create_text(x+w//2, y+h//2, fill=color, width=w-16, justify="center",
                                        text=error or f"{PARTS[kind][0]}\n{DEFAULTS[kind]}", tags="drop")
        left, top, right, bottom = self.canvas.bbox(label)
        backdrop = self.canvas.create_rectangle(left-4, top-3, right+4, bottom+3,
                                                fill=palette.panel, outline=color, tags="drop")
        self.canvas.tag_lower(backdrop, label)

    def place_part(self, kind, cell):
        if cell is None:
            return
        if error := self.placement_error(kind, cell):
            self.notice.set(error)
            return
        self.canvas.focus_set()
        self.change(self.sheet.add, kind, cell)

    def update_properties(self, *_):
        part = self.current_part
        if not part:
            n = len(self.view.group)
            self.detail.configure(text=f"{n} selected · Ctrl+C to copy" if n else "Drag to place or click a part")
            return
        text = pin_summary(self.sheet, part)
        if part.ref[0] in PRESETS:
            try:
                updated = self.sheet.edit(part.ref, value=self.value.get().strip())
            except ValueError:
                if part.powered_amp and self.value.get() == DEFAULTS["U"]:
                    text = ("Cancel with Esc. Use PCB → Follow schematic before disconnecting V− and V+."
                            if part.pcb else "Disconnect V− and V+ before using the 3-pin model.")
                elif part.ref[0] in "DQMU":
                    text = "Select a built-in model"
                else:
                    text = "Positive value, e.g. " + DEFAULTS[part.ref[0]]
                self.apply.state(["disabled"])
            else:
                if part.ref.startswith("U") and updated != self.sheet:
                    draft = next(p for p in updated.parts if p.ref == part.ref)
                    text = pin_summary(updated, draft)
                self.apply.state(["!disabled"])
        self.detail.configure(text=text)

    def instrument_settings(self):
        return InstrumentSettings(active=self.generator.drive.get(), presets=self.generator.presets(),
                                  thermal=self.thermal_settings.for_sheet(self.sheet))

    def save_settings(self):
        if self.session and self.instrument_settings() != self._saved_settings:
            self.record()

    def restore_instruments(self, instruments: Instruments):
        settings = instruments.settings
        self.generator.restore(settings.active, settings.presets)
        self.thermal_settings = settings.thermal
        self.measurements = dict(instruments.results)
        self._saved_settings = settings

    def recover_instruments(self, number):
        try:
            saved, damaged = self.session.store.load_instruments(number, self.sheet)
        except (sqlite3.Error, OSError, ValueError, TypeError):
            self.notice.set("Instrument data unavailable. Check settings before running again.")
            return
        if saved is None:
            return
        self.restore_instruments(saved)
        if damaged:
            message = "Could not restore " + ", ".join(damaged) + "."
            if "settings" in damaged:
                message += " Check default generator and thermal settings."
            self.notice.set(message)
        elif saved.results:
            from circuforge.desktop.portable_files import matching_results
            if available := matching_results(self):
                label = f"Edit → Saved results ({len(available)})"
                self.notice.set("   ·   ".join(filter(None, (self.notice.get(), label))))

    def bench_state(self):
        from circuforge.desktop.breadboard_store import Bench

        if self.breadboard:
            return Bench(self.breadboard.snapshot(), self.breadboard.capture)
        if self.breadboard_file is not None:
            return Bench(self.breadboard_file, self.breadboard_capture)
        return None

    def recover_bench(self, number):
        try:
            bench, lost_trace = self.session.store.load_bench(number)
        except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, ArithmeticError):
            label = "Breadboard unreadable. Try an earlier version."
        else:
            if bench is None:
                return
            self.breadboard_file = self.breadboard_baseline = bench.draft
            self.breadboard_origin = bench.draft.origin
            self.breadboard_capture = bench.capture
            label = "Test → 3D breadboard to resume"
            if lost_trace:
                label += "   ·   Missing measurement. Run ngspice again."
        self.notice.set("   ·   ".join(filter(None, (self.notice.get(), label))))

    def record(self, kind="Autosave", name=None):
        if not self.session:
            return
        try:
            current = self.snapshot()
            instruments = Instruments(self.instrument_settings(), self.measurements)
            bench = self.bench_state()
            self.session.record(current.sheet, kind, name, current.board, self.edit_timeline(current),
                                instruments, bench=bench)
        except (sqlite3.Error, OSError, ValueError):
            self.save_error = True
            self.notice.set("Project save failed. Check the name and free space. Try Ctrl+Shift+S for a .cforge copy.")
        else:
            self.save_error = False
            self._saved_settings = instruments.settings
            if bench is not None:
                self.breadboard_baseline = bench.draft
        if self.breadboard:
            self.breadboard.saved(self.save_error)
        self.title()

    def checkpoint(self, _event=None):
        if self.session and not self.on_board:
            if self.has_pending_value():
                self.notice.set("Apply the edited value before saving a version.")
                return "break"
            name = simpledialog.askstring("Save version", "Project name", parent=self.window,
                                          initialvalue=self.session.name)
            if name is not None:
                self.record("Checkpoint", name.strip())
                if not self.save_error:
                    self.saved = self.sheet
                    self.title()
                    self.notice.set("Version saved in Projects & recovery.")
        return "break"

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
        changed = updated != self.sheet
        if changed:
            if len(updated.parts) > len(self.sheet.parts):
                select = frozenset(p.ref for p in updated.parts[len(self.sheet.parts):])
            self.timeline.remember(self.snapshot())
            self.sheet = updated
        self.refresh(select)
        if changed:
            self.record()

    def snapshot(self):
        route = self.copper_route if self.routed_sheet == self.sheet else None
        return BoardVersion(self.sheet, BoardState(options=self.routing_options, route=route))

    def edit_timeline(self, current: BoardVersion) -> EditTimeline | None:
        if self.undo or self.redo:
            return EditTimeline(cursor=len(self.undo), states=self.timeline.states(current))
        return None

    def recover_history(self, number: int):
        """Resume the saved cursor without replaying edits or writing a new revision."""
        try:
            timeline = self.session.store.load_timeline(number, self.snapshot())
            if timeline is None:
                return
            self.timeline.restore(timeline.states, timeline.cursor)
        except (sqlite3.Error, OSError, ValueError, TypeError, ArithmeticError, KeyError):
            self.notice.set("Opened the saved drawing and board. Undo and Redo history could not be recovered.")
            return
        self.sync_history()
        self.notice.set(f"History restored   ·   {len(self.undo)} Undo   ·   {len(self.redo)} Redo   ·   F9 History")

    def sync_history(self):
        self.history_panel.refresh()
        for view in (self, self.board):
            if view is not None:
                for key, stack in (("undo", self.undo), ("redo", self.redo)):
                    view.history_buttons[key].state(["!disabled" if stack else "disabled"])

    def commit_board(self, route, *, sheet=None, options=None, group=None):
        """Commit a route, preset or complete thermal placement as one edit."""
        previous = self.snapshot()
        updated = BoardVersion(sheet if sheet is not None else self.sheet,
                               BoardState(options=options or self.routing_options, route=route))
        if previous == updated:
            return
        self.timeline.remember(previous, group=group)
        self._restore(updated, refresh_sheet=updated.sheet != self.sheet, sync_controls=False)

    def _restore(self, version, *, refresh_sheet=True, sync_controls=True):
        self.sheet = version.sheet
        self.routing_options = version.board.options
        self.copper_route = version.board.route
        self.routed_sheet = self.sheet if self.copper_route is not None else None
        if self.board is not None:
            # A worker may still finish even after undo returns to the same sheet.
            self.board.job_sheet = None
            if sync_controls:
                self.board.sync_options()
        if refresh_sheet:
            self.refresh()
        else:
            self.refresh_route()
        self.record()

    def jump_history(self, index):
        if self.has_pending_value():
            return "Apply or cancel the edited component value first."
        if index != len(self.undo):
            self._restore(self.timeline.jump(self.snapshot(), index))

    def history(self, source, target):
        if not source:
            return
        if self.has_pending_value():
            self.notice.set("Apply or cancel the edited value before Undo or Redo.")
            return
        self._restore(self.timeline.step(self.snapshot(), redo=target is self.undo))

    def apply_bias(self, _event):
        self.change(self.sheet.with_bias, self.bias.current() * 100)

    def apply_value(self):
        if isinstance(self.selected, str) and self.selected[0] in PRESETS:
            self.change(self.sheet.edit, self.selected, value=self.value.get().strip(), select=self.selected)

    def remove(self):
        if self.view.group:
            self.change(delete_parts, self.sheet, self.view.group)
        elif self.selected:
            self.change(self.sheet.remove, self.selected)

    def scale(self):
        return cell_size(self.canvas)

    def cell(self, event):
        return self.view.cell(event.x, event.y)

    def press(self, event):
        self.canvas.focus_set()
        self.canvas.delete("guide")
        if self.view.pasting:
            self.view.insert(self.cell(event))
            return
        if self.tool:
            self.place_part(self.tool, self.cell(event))
            return
        if self.pending and (target := self.view.pin_at(event)):
            if target == self.pending:
                self.cancel()
            else:
                self.change(self.sheet.check_connection, self.pending, target)
            return
        hits = self.canvas.find_overlapping(event.x-3, event.y-3, event.x+3, event.y+3)
        for hit in reversed(hits):
            tags = self.canvas.gettags(hit)
            if not tags:
                continue
            kind, _, name = tags[0].partition(":")
            if kind == "pin":
                self.select(None)
                self.pending = name
                self.notice.set(f"From {name}    ·    Choose a second pin")
                self.draw()
                return
            if kind == "part":
                if getattr(event, "state", 0) & 1:
                    if self.view.editable():
                        self.view.choose(self.view.group ^ {name})
                    return
                if name not in self.view.group:
                    self.select(name)
                if self.view.editable():
                    self.drag = (name, event.x, event.y)
                return
            if kind == "wire":
                self.select(self.sheet.wires[int(name)])
                self.wire_drag = event.y
                return
        self.cancel()

    def motion(self, event):
        if self.wire_drag is not None and abs(event.y-self.wire_drag) >= 5:
            _, top, _, height = self.view.box((0, 0))
            lane = max(0, min(DRAW_ROWS, round((event.y-top)/height)))
            self.wire_preview = (self.selected, lane)
            self.draw()
            return
        if self.pending or self.view.pasting:
            self.view.hover(event)
        if self.drag:
            ref, x, y = self.drag
            for name in self.view.group:
                self.canvas.move("part:" + name, event.x-x, event.y-y)
            self.drag = ref, event.x, event.y

    def release(self, event):
        if self.wire_drag is not None:
            self.wire_drag = None
            if self.wire_preview:
                wire, lane = self.wire_preview
                self.wire_preview = None
                self.change(self.sheet.layout, wire=wire, lane=lane, select=wire)
            return
        if self.pending:
            target = self.view.pin_at(event)
            if target and target != self.pending:
                self.change(self.sheet.check_connection, self.pending, target)
            return
        if self.drag:
            ref = self.drag[0]
            self.drag = None
            part = next(p for p in self.sheet.parts if p.ref == ref)
            col, row = self.cell(event)
            self.change(transform, self.sheet, self.view.group, delta=(col-part.col, row-part.row),
                        select=self.view.group)

    def open_breadboard(self):
        from circuforge.desktop.breadboard import BreadboardView
        if self.breadboard:
            self.breadboard.window.lift()
        elif self.has_pending_value():
            self.notice.set("Apply the edited value before opening the breadboard.")
        else:
            try:
                self.breadboard = BreadboardView(self)
            except ValueError as exc:
                self.notice.set(str(exc))

    def open_live(self):
        from circuforge.desktop.live_controls import LiveControls
        if self.live:
            self.live.window.lift()
        else:
            self.live = LiveControls(self)
            self.live.queue()

    def run_transient(self, *, meter=False):
        try:
            self.simulate(self.generator.snapshot(), meter=meter)
        except ValueError as exc:
            self.notice.set(str(exc))

    def simulate(self, drive=None, *, meter=False, panel=None, sheet=None, preview=False, stream=None):
        if self.on_run is None:
            return
        if self.run_stream is not None:
            self.notice.set("Stop continuous simulation before starting another run.")
            return
        if self.has_pending_value():
            self.notice.set("Apply the edited value before running the sweep.")
            return
        self.run_drive = drive
        self.run_sheet = sheet if sheet is not None else self.sheet
        self.run_panel = panel
        self.run_stream = stream
        self.run_preview = preview
        self.run_session = self.session
        self.run_meter = meter
        self.run_options = self.routing_options
        self.run_route = self.copper_route if meter and self.routed_sheet == self.run_sheet else None
        try:
            self.on_run(self)
        except (ValueError, RuntimeError, OSError) as exc:
            self.run_panel = None
            self.run_stream = None
            self.notice.set(str(exc).splitlines()[0][:108])
            return
        self.simulate_button.configure(state="disabled", text="Running…")
        self.transient.configure(state="disabled")
        self.meter.configure(state="disabled")
        if meter:
            self.notice.set(f"Measuring all pins   ·   {drive.waveform} at {drive.frequency_hz:g} Hz   ·   AC bias ignored")
            return True
        if drive:
            self.notice.set(f"Transient   ·   {drive.waveform} at {drive.frequency_hz:g} Hz   ·   {drive.cycles} cycles / {drive.cycles * drive.period:.5g} s   ·   AC bias ignored")
            return True
        self.notice.set(f"Running ngspice   ·   1 Hz – 1 MHz   ·   1 V AC on {self.sheet.bias_v} V DC, no load")

    def finish_run(self, event, open_path):
        self.run_stream = None
        self.simulate_button.configure(state="normal", text="Simulate AC")
        self.transient.configure(state="normal")
        self.meter.configure(state="normal")
        panel, self.run_panel = self.run_panel, None
        if panel is not None:
            if panel is self.live or panel is self.breadboard or (self.board and panel is self.board.controls3d):
                panel.finish(event)
            return
        mode = "Meter" if self.run_meter else "Transient" if self.run_drive else "AC"
        if event.error:
            self.notice.set(mode + " failed — " + " ".join(event.error.split())[:108])
            return
        if self.sheet != event.measurement.sheet or self.run_session is not self.session:
            self.notice.set("Schematic changed during simulation. Run again to see the current response.")
            return
        self.measurements[mode] = event.measurement
        from circuforge.desktop.schematic_plot import show_measurement
        from circuforge.desktop.scope import show_scope
        label = mode + " captured" if self.run_drive else "AC verified"
        self.notice.set(f"{label}    ·    Results saved in {event.output.name}")
        self.record()
        try:
            if self.run_meter:
                from circuforge.desktop.meter import MeterView
                MeterView(tk.Toplevel(self.window), event.measurement, event.output, open_path,
                          route=self.run_route, editor=self, routing_options=self.run_options)
                return
            if self.run_drive:
                show_scope(self.window, event.measurement, event.output, open_path, editor=self)
            else:
                show_measurement(self.window, event.measurement, event.output, open_path)
        except (tk.TclError, OSError, ValueError, ImportError) as exc:
            self.notice.set(f"Saved in {event.output.name}. Plot failed — {str(exc)[:56]}")

    def close_board(self):
        if self.on_board:
            self.show_mode("Draw")
        if self.board is not None:
            self.board.destroy()
            self.board = None

    def preview(self, page=None):
        self.library.cancel()
        if self.on_board:
            if page is not None:
                self.board.tabs.select(page)
            return
        if not self.sheet.supports_pcb:
            self.notice.set(self.sheet.placement_errors()[0])
            return
        try:
            self.sheet.nets()
        except ValueError as exc:
            self.notice.set(str(exc))
            return
        selected = self.current_part
        if selected and self.value.get().strip() != selected.value:
            self.show_mode("Draw")
            self.notice.set("Apply the edited value before opening the board.")
            return
        if self.board is None:
            self.board = SheetBoard(self)
        if self.live:
            self.live.window.destroy()
        if selected:
            self.board.ref.set(selected.ref)
        self.pending = self.tool = self.drag = None
        for widget in (self.tools, self.canvas, self.tabs, self.status_bar, self.tip):
            widget.grid_remove()
        self.on_board = True
        self.board.grid(row=0, column=0, rowspan=5, columnspan=2, sticky="nsew")
        if page is not None:
            self.board.tabs.select(page)
        self.board.refresh()
        self.board.tabs.focus_set()
        self.title()

    def draw(self):
        draw_schematic(self.canvas, self.sheet, self.selected, self.pending, self.tool,
                       palette=self.theme.colors if self.theme else None, group=self.view.group,
                       editing=True, preview=self.wire_preview)
        wired = {pin for wire in self.sheet.wires for pin in wire}
        warning = self.theme.colors.warning if self.theme else LIGHT.warning
        for part in self.sheet.parts:
            for pin in part.pins:
                if pin not in wired and pin != self.pending:
                    self.canvas.itemconfigure("pin:"+pin, outline=warning, width=2)
        self.view.render()

    def confirm_leave(self):
        self.generator.flush()
        draft = self.breadboard.snapshot() if self.breadboard else self.breadboard_file
        if draft is not None and draft != self.breadboard_baseline:
            if not messagebox.askyesno("Unsaved breadboard",
                                        "Discard breadboard edits? Choose No to save a .cforge first.",
                                        parent=self.window):
                return False
        if self.session and self.has_pending_value():
            if not messagebox.askyesno("Unapplied value", "Discard the uncommitted component value?",
                                        parent=self.window):
                return False
        if self.session and self.session.last and not self.save_error and self.session.initial == self.sheet:
            return True
        return self.sheet == self.saved or messagebox.askyesno(
            "Unsaved schematic", "Discard unsaved schematic changes?", parent=self.window)

    def replace(self, sheet, name=""):
        if self.confirm_leave():
            if self.breadboard:
                self.breadboard.window.destroy()
            self.breadboard_file = self.breadboard_origin = None
            self.breadboard_baseline = None
            self.breadboard_capture = None
            if self.live:
                self.live.window.destroy()
            self.close_board()
            self.clear_search()
            self.view.reset()
            self.sheet = self.saved = sheet
            self.measurements.clear()
            self.thermal_settings = ThermalSettings()
            self.routing_options = RoutingOptions()
            if self.session:
                self.session = ProjectSession(self.session.store, sheet, name)
                self.save_error = False
            if any(p.col >= COLS or p.row >= ROWS for p in sheet.parts):
                self.view.factor = .5
            self.generator.restore("Pulse" if any(p.ref.startswith(("Q", "M")) for p in sheet.parts) else "Sine")
            self._saved_settings = self.instrument_settings()
            self.routed_sheet = None
            self.timeline.reset()
            self.refresh()
            if name:
                self.record("Opened")

    def open(self):
        path = filedialog.askopenfilename(parent=self.window, filetypes=[
            ("Drawings and projects", "*.json *.cforge"), ("CircuForge project", "*.cforge")])
        if path:
            if Path(path).suffix.lower() == ".cforge" and hasattr(self, "open_portable"):
                self.open_portable(Path(path), self.notice.set)
                return
            try:
                self.replace(Schematic.load(Path(path)), Path(path).stem)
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
            path = filedialog.asksaveasfilename(parent=self.window, defaultextension=suffix,
                title="Choose a new filename", filetypes=[("KiCad board" if pcb else "Schematic", "*"+suffix)])
            if path:
                if pcb:
                    export_schematic_board(self.sheet, Path(path), routed=self.routed_sheet == self.sheet,
                                           options=self.routing_options, route=self.copper_route)
                else:
                    self.sheet.save(Path(path))
                    self.saved = self.sheet
                    self.refresh()
                self.notice.set("Saved " + Path(path).name)
                if not pcb:
                    self.record("Exported", Path(path).stem)
        except (ValueError, OSError) as exc:
            self.notice.set(str(exc).splitlines()[0][:110])
        if board:
            board.status.set(self.notice.get())

    def close(self):
        if self.confirm_leave():
            self.window.destroy()


def build_schematic_editor(window, on_run=None, *, persian=False, theme=None):
    window.minsize(1020, 620)
    editor = SchematicEditor(window, on_run, persian=persian, theme=theme)
    editor.pack(fill="both", expand=True)
    window.protocol("WM_DELETE_WINDOW", editor.close)
    return editor
