"""Editable, per-capture heat and power assumptions for the meter."""
import json
import tkinter as tk
from tkinter import ttk
from uuid import uuid4

from circuforge.desktop.schematic_canvas import GREEN, INK
from circuforge.simulation.thermal import Environment, Limits, thermal_report


def status(row):
    if row.warnings:
        return " + ".join(row.warnings)
    if row.temperature_c is not None:
        return "Below limits"
    return "No model" if row.limits is None else row.basis


def style_rows(table):
    table.tag_configure("limit", foreground="#a92419", background="#ffe8e4")
    table.tag_configure("near", foreground="#86430d", background="#fff0d8")
    table.tag_configure("unknown", foreground="#54697b")


def tags(row):
    if "Power limit" in row.warnings or "Hot" in row.warnings:
        return ("limit",)
    if row.warnings:
        return ("near",)
    return ("unknown",) if row.temperature_c is None else ()


class ThermalView(ttk.Frame):
    """Apply edits to one component and ambient to the whole recording."""

    def __init__(self, window, owner, selected=None):
        super().__init__(window, padding=12)
        self.owner = owner
        self.pack(fill="both", expand=True)
        window.title("CircuForge   /   Temperature and power limits")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text="STEADY-STATE ESTIMATE    /    Average loss held constant",
                  foreground=GREEN, font=("Segoe UI", 10, "bold")).grid(row=0, sticky="w", pady=(0, 8))
        fields = (("ref", "Part", 55), ("basis", "Loss model", 136), ("loss", "Loss mW", 85),
                  ("limit", "Rated mW", 80), ("usage", "Load", 74), ("temp", "Est. °C", 75),
                  ("max", "Max °C", 68), ("status", "Status", 144))
        table = self.table = ttk.Treeview(self, columns=[k for k, _, _ in fields],
                                          show="headings", selectmode="browse", height=8)
        table.grid(row=1, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(self, command=table.yview)
        scrollbar.grid(row=1, column=1, sticky="ns")
        table.configure(yscrollcommand=scrollbar.set)
        for key, title, width in fields:
            table.heading(key, text=title)
            table.column(key, width=width, anchor="w" if key in ("ref", "basis", "status") else "e")
        style_rows(table)
        self.settings, self.entries = {}, {}
        form = ttk.Frame(self)
        form.grid(row=2, sticky="ew", pady=(10, 4))
        self.title = tk.StringVar(self)
        ttk.Label(form, textvariable=self.title, foreground=GREEN, width=7).grid(row=1, column=0)
        for col, (key, label) in enumerate((("ambient", "Ambient °C (all)"), ("rated", "Rated mW"),
                                            ("theta", "Effective °C/W"), ("max", "Limit °C"),
                                            ("series", "ESR / DCR Ω"), ("tau", "Time constant s")), 1):
            ttk.Label(form, text=label).grid(row=0, column=col, sticky="w", padx=4)
            self.settings[key] = tk.StringVar(self)
            entry = ttk.Entry(form, width=14, textvariable=self.settings[key])
            entry.grid(row=1, column=col, sticky="ew", padx=4)
            form.columnconfigure(col, weight=1)
            self.entries[key] = entry
        buttons = ttk.Frame(self)
        buttons.grid(row=3, sticky="ew", pady=5)
        self.apply = ttk.Button(buttons, text="Apply", command=self.update_limits)
        self.apply.pack(side="left")
        self.history = None
        self.simulate = ttk.Button(buttons, text="Heating / 3D…", command=self.open_cycle)
        self.simulate.pack(side="left", padx=5)
        ttk.Button(buttons, text="Reset selected", command=self.reset).pack(side="left", padx=5)
        ttk.Button(buttons, text="Save applied report", command=self.save).pack(side="right")
        ttk.Label(self, text="Values start as examples. Use the allowed continuous power at this ambient and the effective thermal\n"
                  "resistance for your assembly. Near limit starts at 80%. Power and temperature limits trigger at 100%.\n"
                  "Enter capacitor ESR or inductor winding resistance to estimate series loss. Blank means unknown.",
                  foreground=INK).grid(row=4, sticky="w", pady=(5, 8))
        self.message = tk.StringVar(self, "Apply changes before switching parts. Settings belong to this capture.")
        tk.Label(self, textvariable=self.message, anchor="w", bg=INK, fg="white", pady=6, padx=6).grid(
            row=5, sticky="ew")
        self.refresh()
        table.bind("<<TreeviewSelect>>", self.load)
        if selected is None:
            selected = next((ref for ref, r in owner.report.parts.items() if r.warnings), None)
        if selected is None:
            selected = next((ref for ref, r in owner.report.parts.items() if r.temperature_c is not None), "J1")
        self.choose(selected)

    def refresh(self):
        self.simulate.configure(state="normal" if any(r.loss_w is not None
                                for r in self.owner.report.parts.values()) else "disabled")
        for ref, row in self.owner.report.parts.items():
            limits = row.limits
            values = (ref, row.basis, "—" if row.loss_w is None else f"{row.loss_w*1000:.5g}",
                      "—" if limits is None else f"{limits.rated_w*1000:.6g}",
                      "—" if row.load_percent is None else f"{row.load_percent:.4g}%",
                      "—" if row.temperature_c is None else f"{row.temperature_c:.2f}",
                      "—" if limits is None else f"{limits.max_c:g}", status(row))
            if self.table.exists(ref):
                self.table.item(ref, values=values, tags=tags(row))
            else:
                self.table.insert("", "end", iid=ref, values=values, tags=tags(row))

    def choose(self, ref):
        self.table.selection_set(ref)
        self.table.see(ref)
        self.load()

    def load(self, _event=None):
        if not self.table.selection():
            return
        ref, = self.table.selection()
        self.title.set(ref)
        row = self.owner.report.parts[ref]
        limits = row.limits
        self.settings["ambient"].set(str(self.owner.report.ambient_c))
        for key in ("rated", "theta", "max", "tau"):
            self.entries[key].configure(state="normal" if limits else "disabled")
        self.entries["series"].configure(state="normal" if ref[0] in "CL" else "disabled")
        self.settings["series"].set("" if not limits or limits.series_ohm is None else str(limits.series_ohm))
        self.settings["rated"].set(str(limits.rated_w * 1000) if limits else "")
        self.settings["theta"].set(str(limits.theta_c_per_w) if limits else "")
        self.settings["max"].set(str(limits.max_c) if limits else "")
        self.settings["tau"].set(str(limits.tau_s) if limits else "")

    def update_limits(self):
        ref = self.title.get()
        updated = self.owner.overrides.copy()
        values = {k: variable.get().strip() for k, variable in self.settings.items()}
        try:
            ambient = Environment(ambient_c=float(values["ambient"])).ambient_c
            if self.owner.report.parts[ref].limits:
                updated[ref] = Limits(rated_w=float(values["rated"]) / 1000, tau_s=float(values["tau"]),
                                      theta_c_per_w=float(values["theta"]), max_c=float(values["max"]),
                                      series_ohm=float(values["series"]) if values["series"] else None)
            return self.commit(ambient, updated)
        except (ValueError, OverflowError):
            self.message.set("Check temperatures, rating, °C/W, ESR and time constant (0.001–1e6 s). No change applied.")

    def open_cycle(self):
        if not self.update_limits():
            return
        if not any(r.loss_w is not None for r in self.owner.report.parts.values()):
            self.message.set("Enter a series resistance to estimate heating.")
            return
        from circuforge.desktop.heat_cycle import HeatView
        if self.history is None or not self.history.winfo_exists():
            self.history = HeatView(tk.Toplevel(self.winfo_toplevel()), self.owner)
        else:
            self.history.winfo_toplevel().lift()

    def reset(self):
        updated = self.owner.overrides.copy()
        updated.pop(self.title.get(), None)
        self.commit(self.owner.report.ambient_c, updated)
        self.load()

    def commit(self, ambient, updated):
        report = thermal_report(self.owner.capture, ambient_c=ambient, overrides=updated)
        editor = getattr(self.owner, "editor", None)
        if editor is not None and hasattr(editor, "thermal_settings"):
            if editor.thermal_settings is not self.owner.profile:
                self.message.set("Settings changed elsewhere. Reopen the meter before editing.")
                return
            editor.thermal_settings = self.owner.profile.model_copy(
                update={"ambient_c": ambient, "overrides": updated.copy()})
            self.owner.profile = editor.thermal_settings
            editor.save_settings()
        self.owner.overrides = updated
        if self.history is not None and self.history.winfo_exists():
            self.history.winfo_toplevel().destroy()
        self.owner.report = report
        self.owner.refresh_power()
        self.refresh()
        self.message.set(f"Applied at {ambient:g} °C ambient. " + self.owner.alert.get())
        return True

    def save(self):
        path = self.owner.output / f"thermal-{uuid4().hex[:10]}.json"
        data = self.owner.report.summary()
        data["edited_parts"] = sorted(self.owner.overrides)
        data["capture"] = "measurement.json"
        try:
            with path.open("x", encoding="utf-8") as stream:
                json.dump(data, stream, indent=2, allow_nan=False)
                stream.write("\n")
        except OSError as exc:
            self.message.set(f"Cannot save report. {str(exc)[:75]}")
            return
        self.message.set(f"Saved applied settings and results to {path.name} in the capture folder.")
