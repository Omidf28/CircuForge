"""Review a routed placement against a frozen meter capture before editing."""
from concurrent.futures import CancelledError, ThreadPoolExecutor
import gc
from threading import Event
import tkinter as tk
from tkinter import ttk

from circuforge.desktop.schematic_board import INK, draw_board
from circuforge.simulation.thermal_placement import BUDGET, optimize


class PlacementView(ttk.Frame):
    def __init__(self, window, source):
        super().__init__(window, padding=10)
        window.title("CircuForge   /   Thermal placement")
        self.pack(fill="both", expand=True)
        self.source = source
        self.editor = source.owner.editor
        self.options = source.owner.routing_options
        self.cycle = source.cycle
        self.job = self.timer = self.result = None
        self.applied = False
        self.cancel = Event()
        self.canvas = tk.Canvas(self, width=660, height=534, bg=INK, highlightthickness=0)
        self.canvas.grid(row=0, column=0)
        panel = ttk.Frame(self, padding=(12, 0, 0, 0))
        panel.grid(row=0, column=1, sticky="ns")
        ttk.Label(panel, text="FIXED PARTS", foreground="#087868").pack(anchor="w")
        ttk.Label(panel, text="J1 always stays fixed.\nSelect others to lock.").pack(anchor="w")
        self.locks = tk.Listbox(panel, selectmode="multiple", exportselection=False, height=5)
        self.locks.pack(fill="x", pady=4)
        for part in self.cycle.sheet.parts:
            if part.ref != "J1":
                self.locks.insert("end", part.ref)
        self.locks.bind("<<ListboxSelect>>", self.reset)
        self.search = ttk.Button(panel, text=f"Try up to {BUDGET} layouts", command=self.start)
        self.search.pack(fill="x")
        self.stop = ttk.Button(panel, text="Cancel search", command=self.cancel.set, state="disabled")
        self.stop.pack(fill="x", pady=3)
        self.preview = tk.BooleanVar(self, False)
        self.toggle = ttk.Checkbutton(panel, text="Show proposal", variable=self.preview,
                                      command=self.draw, state="disabled")
        self.toggle.pack(anchor="w", pady=5)
        self.summary = tk.StringVar(self)
        ttk.Label(panel, textvariable=self.summary, width=30).pack(anchor="w")
        self.warning = tk.StringVar(self)
        ttk.Label(panel, textvariable=self.warning, wraplength=210, foreground="#ad4018").pack(anchor="w")
        self.apply = ttk.Button(panel, text="Apply proposal + copper", state="disabled", command=self.commit)
        self.apply.pack(side="bottom", fill="x")
        self.message = tk.StringVar(self)
        ttk.Label(self, textvariable=self.message, width=1).grid(row=1, column=0, columnspan=2,
                                                                 sticky="ew", pady=(6, 0))
        self.reset()
        self.bind("<Destroy>", self.close)

    def reset(self, event=None):
        self.result = None
        self.apply.configure(state="disabled")
        self.toggle.configure(state="disabled")
        self.preview.set(False)
        self.summary.set("")
        self.warning.set("")
        self.message.set("All copper   ·   Measured losses fixed   ·   Estimates include cooldown.")
        self.draw()

    def draw(self):
        cycle = self.result.cycle if self.preview.get() and self.result else self.cycle
        if self.result and self.result.cycle is not self.cycle:
            self.apply.configure(state="normal" if self.preview.get() and self.current() else "disabled")
        draw_board(self.canvas, cycle.sheet, cycle.sheet.nets(), route=cycle.route)

    def current(self):
        editor = self.editor
        return (not self.applied and editor.winfo_exists() and editor.sheet == self.cycle.sheet
                and editor.routing_options == self.options and editor.copper_route == self.cycle.route
                and editor.routed_sheet == editor.sheet)

    def start(self):
        if not self.current():
            self.message.set("Board or copper changed. Route and run Meter again.")
            return
        active = self.editor.placement_job
        if active is not None and not active.done():
            self.message.set("Waiting for the previous search to stop. Try again shortly.")
            return
        self.reset()
        locked = frozenset(self.locks.get(i) for i in self.locks.curselection())
        self.search.configure(state="disabled")
        self.locks.configure(state="disabled")
        self.stop.configure(state="normal")
        self.cancel.clear()
        self.message.set("Routing alternatives and checking both PCB faces and component temperatures…")
        gc.collect()
        pool = ThreadPoolExecutor(max_workers=1)
        self.editor.placement_job = self.job = pool.submit(
            optimize, self.cycle, self.options, locked, cancel=self.cancel)
        pool.shutdown(wait=False)
        self.timer = self.after(50, self.finish)

    def finish(self):
        if not self.job.done():
            self.timer = self.after(50, self.finish)
            return
        self.timer = None
        job, self.job = self.job, None
        self.search.configure(state="normal")
        self.locks.configure(state="normal")
        self.stop.configure(state="disabled")
        if self.cancel.is_set():
            self.message.set("Search cancelled. Original layout kept.")
            return
        try:
            result = job.result()
        except (ValueError, RuntimeError, CancelledError) as exc:
            self.message.set(str(exc)[:110])
            return
        if not self.current():
            self.message.set("Board changed during search. Run Meter again.")
            return
        self.result = result
        a, b = result.before, result.after
        self.summary.set(f"Sampled peaks   ·   °C\nPart   {a.part_c:.2f} → {b.part_c:.2f}\n"
                         f"PCB   {a.board_c:.2f} → {b.board_c:.2f}\n\n"
                         f"Copper   ·   mm\n{a.length_mm:.2f} → {b.length_mm:.2f}\n"
                         f"Vias incl. stitches   {a.vias} → {b.vias}\n"
                         f"Evaluated   {result.evaluated} / {result.attempted}")
        hot = sorted(result.cycle.crossings())
        self.warning.set("Temperature limit reached: " + ", ".join(hot) if hot else
                         "Illustrative model. Check power ratings separately.")
        if result.cycle is self.cycle:
            self.message.set("No improvement without a trade-off. Original layout kept.")
            return
        self.message.set("Compare the two layouts before applying. The meter recording stays unchanged.")
        self.toggle.configure(state="normal")
        self.preview.set(True)
        self.draw()
        self.apply.configure(state="normal")

    def commit(self):
        if self.editor.winfo_exists() and self.editor.has_pending_value():
            self.message.set("Apply or cancel the pending part value before changing placement.")
            return
        if not self.current():
            self.message.set("Board or copper changed. Run Meter again. No edits applied.")
            self.apply.configure(state="disabled")
            return
        new = self.result.cycle
        editor = self.editor
        editor.commit_board(new.route, sheet=new.sheet)
        self.applied = True
        self.toggle.configure(state="disabled")
        self.apply.configure(state="disabled")
        self.search.configure(state="disabled")
        self.locks.configure(state="disabled")
        self.message.set("Applied. Use Undo in the editor to restore placement. Run Meter again for the new map.")

    def close(self, event):
        if event.widget is self:
            self.cancel.set()
            if self.timer is not None:
                self.after_cancel(self.timer)
            if self.editor.placement_view is self:
                self.editor.placement_view = None
