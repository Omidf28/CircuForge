"""Session-local settings for the RC board editor."""

from collections.abc import Callable
import tkinter as tk
from tkinter import ttk

from circuforge.domain.board_routing import (
    CLEARANCES, DEFAULT_RULES, TRACK_WIDTHS, VIA_DIAMETERS, RoutingRules,
)


class RoutingSettings(ttk.Frame):
    def __init__(self, window: tk.Toplevel, rules: RoutingRules, apply: Callable[[RoutingRules], None]):
        super().__init__(window, padding=16)
        window.title("RC routing settings")
        window.transient(window.master.winfo_toplevel())
        window.bind("<Escape>", lambda _: window.destroy())
        self._apply = apply
        self.width_mm = tk.StringVar(self)
        self.clearance_mm = tk.StringVar(self)
        self.via_mm = tk.StringVar(self)
        self.allow_via = tk.BooleanVar(self)
        ttk.Label(self, text="Routing settings (mm)").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        for row, (label, variable, values) in enumerate((
            ("Track width", self.width_mm, TRACK_WIDTHS),
            ("Copper clearance", self.clearance_mm, CLEARANCES),
            ("Via diameter", self.via_mm, VIA_DIAMETERS),
        ), 1):
            ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", pady=4)
            field = ttk.Combobox(self, state="readonly", textvariable=variable, width=10,
                                 values=tuple(f"{value:.2f}" for value in values))
            field.grid(row=row, column=1, sticky="e")
            if variable is self.via_mm:
                self.via_selector = field
        self.allow_via.trace_add("write", self._sync_via)
        ttk.Checkbutton(self, text="Allow one via to the back layer", variable=self.allow_via).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=6,
        )
        ttk.Label(self, text="Fixed drill 0.40 mm · Board edge 0.50 mm\n"
                             "Settings apply to this editor only. Layout JSON keeps positions and angles.",
                  wraplength=320).grid(row=5, column=0, columnspan=2, sticky="w")
        actions = ttk.Frame(self)
        actions.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        ttk.Button(actions, text="Defaults", command=lambda: self.load(DEFAULT_RULES)).pack(side="left")
        ttk.Button(actions, text="Apply", command=self.apply).pack(side="right")
        ttk.Button(actions, text="Cancel", command=window.destroy).pack(side="right", padx=6)
        self.load(rules)

    def _sync_via(self, *_):
        self.via_selector.configure(state="readonly" if self.allow_via.get() else "disabled")

    def load(self, rules: RoutingRules):
        self.width_mm.set(f"{rules.width_mm:.2f}")
        self.clearance_mm.set(f"{rules.clearance_mm:.2f}")
        self.via_mm.set(f"{rules.via_mm:.2f}")
        self.allow_via.set(rules.allow_via)

    def apply(self):
        self._apply(RoutingRules(float(self.width_mm.get()), float(self.clearance_mm.get()),
                                 float(self.via_mm.get()), self.allow_via.get()))
        self.winfo_toplevel().destroy()
