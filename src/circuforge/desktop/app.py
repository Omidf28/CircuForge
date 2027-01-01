"""Optional Tk desktop for the existing measured RC design use case."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
try:
    import tkinter as tk
    from tkinter import filedialog, ttk
    from tkinter.scrolledtext import ScrolledText
except ImportError:
    tk = None

from pydantic import ValidationError

from circuforge import __version__
from circuforge.application import save_measured_response
from circuforge.artifacts import write_new_text
from circuforge.contracts import DesignRequest
from circuforge.desktop.model import (FormValues, MODES, TOPOLOGIES, VALUE_POLICIES, RunController,
                                     build_request, load_form_request, prepare_form_request,
                                     save_form_request)
from circuforge.domain.tolerance import (MAX_COMPONENT_TOLERANCE, ComponentTolerances,
                                        component_tolerance_tradeoff,
                                        maximum_capacitance_tolerance, maximum_equal_component_tolerance,
                                        maximum_resistance_tolerance)
from circuforge.evaluation.tolerance_report import format_tradeoff_csv, tolerance_summary
from circuforge.simulation.metrics import passband_gain

BG, INK, MUTED, TEAL = "#f1f5f9", "#172b42", "#586b80", "#087f79"
CREATE_RESPONSE_BUNDLE = "Create comparison bundle…"
VERIFY_RESPONSE_BUNDLE = "Verify comparison bundle…"
INSPECT_RESPONSE_BUNDLE = "Inspect comparison bundle…"
PLOT_RESPONSE_BUNDLE = "Plot comparison bundle…"
OPEN_RESPONSE_BUNDLE_DESIGN = "Open design from comparison bundle"
SAVE_RESPONSE_BUNDLE_DESIGN = "Save design from comparison bundle"
EXPORT_RESPONSE_BUNDLE_COMPARISON = "Export comparison from bundle"
TARGET_COVERAGE = {
    "fully_within_target": "Fully within target",
    "partially_within_target": "Partly within target",
    "outside_target": "Outside target",
}


def _open_path(path: Path) -> None:
    if os.name == "nt":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def _difference_assessment_message(assessment: dict, *, band_selected: bool = False) -> str:
    if assessment["status"] == "no_overlap":
        return "No shared frequency range. Difference limits could not be checked."
    verdict = "Within limits" if assessment["status"] == "within_limits" else "Outside limits"
    scope = "the selected frequency band" if band_selected else "the shared frequency range"
    lines = [f"{verdict} in {scope}"]
    for metric, label, unit in (("gain_db", "Gain", "dB"), ("phase_deg", "Phase", "°")):
        check = assessment["metrics"].get(metric)
        if check is not None:
            peak = check["peak"]
            relation = "within" if check["within_limit"] else "exceeds"
            lines.append(f"{label} {peak['delta']:+.6g} {unit} at {peak['frequency_hz']:.6g} Hz"
                         f" · {relation} {check['limit']:.6g} {unit} limit")
    return "\n".join(lines)


def _response_comparison_export_message(output: Path, band: tuple[float, float] | None,
                                        assessment: dict | None) -> str:
    message = f"Saved comparison to {output.name}"
    if band is not None:
        lower, upper = band
        message += f"\nFrequency band {lower:.12g}–{upper:.12g} Hz"
    if assessment is not None:
        message += "\n" + _difference_assessment_message(assessment, band_selected=band is not None)
    return message


def _verified_comparison_summary(comparison: dict) -> str:
    lines = []
    for role, design in (("A", comparison["design_a"]), ("B", comparison["design_b"])):
        topology = "Low-pass" if design["topology"] == "rc_lowpass" else "High-pass"
        target = "Target met" if design["measured_status"] == "passed" else "Target missed"
        lines.extend((
            f"Design {role} · {topology} · {target}",
            f"Measured cutoff {design['measured_cutoff_hz']:.8g} Hz · Target {design['target_cutoff_hz']:.8g} Hz",
            f"Recorded samples {design['samples']}",
            "",
        ))
    lines.append(f"Cutoff difference (B − A) {comparison['cutoff_delta_hz_b_minus_a']:+.8g} Hz")
    overlap = comparison["overlap_hz"]
    if overlap is None:
        lines.append("No shared frequency range")
    else:
        lines.append(f"Shared frequency range {overlap['minimum']:.8g}–{overlap['maximum']:.8g} Hz")
    if band := comparison.get("comparison_band_hz"):
        lines.append(f"Comparison band {band['minimum']:.8g}–{band['maximum']:.8g} Hz")
    lines.append(f"Aligned samples {comparison['difference_samples']}")

    assessment = comparison.get("difference_assessment")
    if assessment is not None:
        verdict = {
            "within_limits": "Within limits",
            "outside_limits": "Outside limits",
            "no_overlap": "Difference limits could not be checked",
        }[assessment["status"]]
        lines.extend(("", verdict))
    for metric, label, unit in (("gain_db", "Gain", "dB"), ("phase_deg", "Phase", "°")):
        peak = comparison["difference_peaks"][metric]
        if peak is None:
            continue
        line = f"{label} peak (B − A) {peak['delta']:+.8g} {unit} at {peak['frequency_hz']:.8g} Hz"
        if assessment and (check := assessment["metrics"].get(metric)):
            relation = "within" if check["within_limit"] else "exceeds"
            line += f" · {relation} {check['limit']:.8g} {unit} limit"
        lines.append(line)
    return "\n".join(lines)


def _response_verification_message(result: dict, *, displayed_a: bool = True) -> str:
    a = "matches" if result["design_a"]["matches"] else "differs"
    b = "matches" if result["design_b"]["matches"] else "differs"
    design_a = "Design A (displayed)" if displayed_a else "Design A"
    message = f"{design_a} {a} · Design B {b}"
    if result["status"] == "comparison_matches":
        return message + "\nThe recalculated results match the report."
    if result["status"] == "comparison_mismatch":
        labels = {
            "design_a": "design A summary",
            "design_b": "design B summary",
            "overlap_hz": "shared frequency range",
            "cutoff_delta_hz_b_minus_a": "cutoff difference",
            "new_simulator_calls": "simulator call count",
            "comparison_band_hz": "frequency band",
            "difference_samples": "sample count",
            "difference_grid": "frequency grid",
            "difference_interpolation": "interpolation method",
            "difference_assessment": "limit assessment",
            "difference_peaks": "gain and phase peaks",
        }
        fields = ", ".join(labels.get(field, field.replace("_", " ")) for field in result["mismatched_fields"])
        lines = [message, f"Differences in {fields}."]
        for difference in result["differences"][:2]:
            path = ".".join(difference["path"])
            if difference["reason"] == "missing":
                detail = "Missing from report"
            elif difference["reason"] == "unexpected_fields":
                detail = "Contains extra fields"
            else:
                recorded = (json.dumps(difference["recorded"], ensure_ascii=False) if "recorded" in difference
                            else f"({difference['recorded_type']})")
                recomputed = difference["recomputed"]
                expected = "an object" if isinstance(recomputed, dict) else json.dumps(recomputed, ensure_ascii=False)
                detail = f"Recorded {recorded} · Recomputed {expected}"
            lines.append(f"{path} · {detail}")
        return "\n".join(lines)
    return message


class DesktopApp:
    def __init__(self, root: tk.Tk, *, output_root: Path, executable: str | None = None,
                 projects_root: Path | None = None):
        from circuforge.desktop.project_store import ProjectStore
        self.projects = ProjectStore(projects_root or output_root / ".projects")
        from circuforge.desktop.backups import LibraryBackups
        self.backups = LibraryBackups(self.projects.path)
        from matplotlib.figure import Figure

        from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas

        self.root, self.controller = root, RunController()
        self.closing, self.output, self.result = False, None, None
        self.comparison_output: Path | None = None
        self.response_comparison_output: Path | None = None
        self.bundle_summary_window: tk.Toplevel | None = None
        self.bundle_plot_window: tk.Toplevel | None = None
        self._board_editors = []
        self._running_sheet = None
        self.loaded_request: DesignRequest | None = None
        self._applying_request = False
        self.variables = {name: tk.StringVar(root, value=value) for name, value in asdict(FormValues()).items()}
        self.output_root = tk.StringVar(root, value=str(output_root.expanduser().resolve()))
        self.executable = tk.StringVar(root, value=executable or "")
        self.controls = []
        self.status = tk.StringVar(root, value="Ready to design")
        self.details = tk.StringVar(root, value="Choose a target and component bounds, then run a measured design.")
        self.saved = tk.StringVar(root, value="Measured results are saved as JSON, CSV, PNG and ZIP.")
        self.comparison_notice = tk.StringVar(root)
        self.request_notice = tk.StringVar(root)
        self.root.title("CircuForge — Circuit studio")
        if sys.platform == "win32" and getattr(sys, "frozen", False):
            root.iconbitmap(default=str(Path(__file__).resolve().parents[1] / "CircuForge.ico"))
        self.root.configure(bg=BG)
        self.root.geometry(f"{min(1280, root.winfo_screenwidth() - 80)}x{min(900, root.winfo_screenheight() - 100)}")
        self.root.minsize(1040, 620)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._styles()
        from circuforge.desktop.start import StartPage
        from circuforge.desktop.studio_theme import StudioTheme, icon_button
        self.theme = StudioTheme(root)
        header = self.header = tk.Frame(root, bg=INK)
        header.pack(fill="x")
        tk.Label(header, text="CircuForge", bg=INK, fg="white", font=("Segoe UI", 19, "bold")).pack(
            side="left", padx=(20, 22), pady=10)
        nav = self.nav = tk.Frame(header, bg=INK)
        self.home_button = ttk.Button(nav, text="Home", command=self.show_home)
        self.home_button.pack(side="left")
        icon_button(nav, "draw", text="Schematic…", command=self.open_schematic).pack(side="left", padx=5)
        icon_button(nav, "board", text="Reference PCB…", command=self.open_reference_board).pack(side="left")
        tk.Label(header, text=__version__, bg=INK, fg="#b8d5e7").pack(side="right", padx=18)
        self.theme_button = icon_button(header, "theme", command=self.toggle_theme)
        self.theme_button.pack(side="right", padx=8)
        root.bind("<F7>", self.toggle_theme)
        self.persian = tk.BooleanVar(root)
        self.guide_button = ttk.Checkbutton(header, text="راهنمای فارسی", variable=self.persian,
                                            command=lambda: self.home.language(self.persian.get()))
        self.guide_button.pack(side="right")
        self.home = StartPage(root, self)
        self.projects_button = ttk.Button(self.home, text="Projects & recovery…", command=self.open_projects)
        self.projects_button.grid(row=0, column=2, sticky="e", pady=(0, 10))
        self.filter_button = self.home.buttons["Filter"]
        saved = self.home.saved
        self.saved_design_button = ttk.Button(saved, text="Open folder…", command=self.open_saved_design)
        self.saved_design_button.pack(side="left")
        self.saved_zip_button = ttk.Button(saved, text="Open design ZIP…",
                                           command=lambda: self.open_saved_design(archive=True))
        self.saved_zip_button.pack(side="left", padx=8)
        self.comparison_button = ttk.Button(saved, text="Export saved comparison…", command=self.export_comparison)
        self.comparison_button.pack(side="left")
        body = self.filter_page = tk.Frame(root, bg=BG)
        self.show_home()
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        sidebar = tk.Frame(body, bg="white")
        sidebar.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        sidebar.columnconfigure(0, weight=1)
        sidebar.rowconfigure(0, weight=1)
        self.form_canvas = tk.Canvas(sidebar, bg="white", width=330, highlightthickness=0)
        self.form_canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(sidebar, orient="vertical", command=self.form_canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.form_canvas.configure(yscrollcommand=scrollbar.set)
        left = tk.Frame(self.form_canvas, bg="white", padx=18, pady=15)
        self.form_window = self.form_canvas.create_window(0, 0, anchor="nw", window=left)
        self.form_canvas.bind("<Configure>", self._form_width)
        left.bind("<Configure>", lambda event: self.form_canvas.configure(scrollregion=self.form_canvas.bbox("all")))
        self.root.bind("<MouseWheel>", self._scroll_form, add="+")
        left.columnconfigure(0, weight=1)
        right = tk.Frame(body, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)
        self._form(left)
        actions = tk.Frame(sidebar, bg="white", padx=18, pady=10)
        actions.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.run_button = ttk.Button(actions, text="Run measured design", style="Run.TButton", command=self.run)
        self.run_button.pack(fill="x", pady=(0, 6))
        self.progress = ttk.Progressbar(actions, mode="indeterminate")
        self.progress.pack(fill="x")
        self.badge = tk.Label(right, textvariable=self.status, bg="#e1edf5", fg=INK,
                              font=("Segoe UI", 12, "bold"), anchor="w", padx=14, pady=10)
        self.badge.grid(row=0, column=0, sticky="ew")
        self.details_label = tk.Label(right, textvariable=self.details, bg=BG, fg=MUTED, justify="left", anchor="w",
                                      wraplength=600, font=("Segoe UI", 10))
        self.details_label.grid(row=1, column=0, sticky="ew", pady=(8, 12))
        metrics = tk.Frame(right, bg=BG)
        metrics.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        self.metrics = {}
        for index, (key, title) in enumerate((("cutoff", "MEASURED CUTOFF"), ("error", "ERROR VS TARGET"), ("calls", "SIMULATOR CALLS"))):
            metrics.columnconfigure(index, weight=1)
            card = tk.Frame(metrics, bg="white", padx=13, pady=10)
            card.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 8, 0))
            tk.Label(card, text=title, bg="white", fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
            value = tk.StringVar(root, value="—")
            tk.Label(card, textvariable=value, bg="white", fg=INK, font=("Segoe UI", 19, "bold")).pack(anchor="w", pady=(3, 0))
            self.metrics[key] = value
        self.chart = tk.Frame(right, bg="white")
        self.chart.grid(row=3, column=0, sticky="nsew")
        self.figure = Figure(figsize=(7.2, 5), dpi=100, facecolor="white", layout="constrained")
        self.axes = self.figure.subplots(2, 1, sharex=True)
        self.canvas = EmbeddedFigureCanvas(self.figure, master=self.chart)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.tradeoff_canvas = None
        self._empty_plot()
        foot = tk.Frame(right, bg=BG)
        foot.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        foot.columnconfigure(0, weight=1)
        self.saved_label = tk.Label(foot, textvariable=self.saved, bg=BG, fg=MUTED, font=("Segoe UI", 9),
                                    anchor="w", justify="left", wraplength=420)
        self.saved_label.grid(row=0, column=0, sticky="ew")
        result_actions = tk.Frame(foot, bg=BG)
        result_actions.grid(row=0, column=1, sticky="e")
        self.reuse_request_button = ttk.Button(result_actions, text="Use measured request",
                                               command=self.use_measured_request, state="disabled")
        self.reuse_request_button.pack(side="left", padx=(10, 0))
        self.open_button = ttk.Button(result_actions, text="Open results folder",
                                      command=self.open_results, state="disabled")
        self.open_button.pack(side="left", padx=(10, 0))
        self.comparison_label = tk.Label(
            foot, textvariable=self.comparison_notice, bg=BG, fg=MUTED,
            font=("Segoe UI", 9), anchor="w", justify="left", wraplength=420,
        )
        self.open_report_button = ttk.Button(
            foot, text="Open last report", command=self.open_comparison, state="disabled",
        )
        self._build_tolerance_panel(foot)
        self.response_save_label = tk.Label(foot, bg=BG, fg=MUTED, anchor="w", justify="left",
                                            wraplength=420, font=("Segoe UI", 9))
        self.response_save_label.grid(row=4, column=0, sticky="ew", pady=(4, 0))
        self.response_save_label.grid_remove()
        self.response_compare_button = ttk.Menubutton(foot, text="Compare response")
        self.response_compare_button.grid(row=4, column=1, sticky="e", pady=(4, 0))
        self.response_compare_menu = tk.Menu(self.response_compare_button, tearoff=False)
        self.response_compare_menu.add_command(label="Compare with design folder…",
                                               state="disabled", command=self.compare_response)
        self.response_compare_menu.add_command(label="Compare with design ZIP…",
                                               state="disabled", command=lambda: self.compare_response(archive=True))
        self.response_compare_menu.add_command(label="Plot differences with design folder…", state="disabled",
                                               command=lambda: self.compare_response(difference_plot=True))
        self.response_compare_menu.add_command(label="Plot differences with design ZIP…", state="disabled",
                                               command=lambda: self.compare_response(archive=True, difference_plot=True))
        self.apply_difference_limits = tk.BooleanVar(root, value=False)
        self.response_compare_menu.add_checkbutton(label="Apply difference limits", state="disabled",
                                                    variable=self.apply_difference_limits,
                                                    command=lambda: self._toggle_response_option(
                                                        self.apply_difference_limits, self.difference_limits_panel,
                                                        self.difference_limit_entries[0]))
        self.limit_to_frequency_band = tk.BooleanVar(root, value=False)
        self.response_compare_menu.add_checkbutton(label="Limit to frequency band", state="disabled",
                                                    variable=self.limit_to_frequency_band,
                                                    command=lambda: self._toggle_response_option(
                                                        self.limit_to_frequency_band, self.frequency_band_panel,
                                                        self.frequency_band_entries[0]))
        self.response_compare_menu.add_command(label="Verify report with design folder…", state="disabled",
                                               command=self.verify_response)
        self.response_compare_menu.add_command(label="Verify report with design ZIP…", state="disabled",
                                               command=lambda: self.verify_response(archive=True))
        self.response_recompute_menu = tk.Menu(self.response_compare_menu, tearoff=False)
        self.response_recompute_menu.add_command(label="With design folder…",
                                                  command=lambda: self.verify_response(recompute=True))
        self.response_recompute_menu.add_command(label="With design ZIP…",
                                                  command=lambda: self.verify_response(archive=True, recompute=True))
        self.response_recompute_menu.add_separator()
        self.response_recompute_menu.add_command(label="Save copy with design folder…",
                                                 command=lambda: self.verify_response(save_copy=True))
        self.response_recompute_menu.add_command(label="Save copy with design ZIP…",
                                                 command=lambda: self.verify_response(archive=True, save_copy=True))
        self.response_compare_menu.add_cascade(label="Recompute report results", state="disabled",
                                               menu=self.response_recompute_menu)
        self.response_compare_menu.add_separator()
        self.response_compare_menu.add_command(label=CREATE_RESPONSE_BUNDLE, command=self.create_response_bundle)
        self.response_compare_menu.add_command(label=VERIFY_RESPONSE_BUNDLE, command=self.verify_response_bundle)
        self.response_compare_menu.add_command(label=INSPECT_RESPONSE_BUNDLE,
                                               command=lambda: self.verify_response_bundle(mode="inspect"))
        self.response_compare_menu.add_command(label=PLOT_RESPONSE_BUNDLE,
                                               command=lambda: self.verify_response_bundle(mode="plot"))
        self.response_bundle_design_menu = tk.Menu(self.response_compare_menu, tearoff=False)
        self.response_bundle_design_menu.add_command(label="Design A…",
                                                     command=lambda: self.open_response_bundle_design("A"))
        self.response_bundle_design_menu.add_command(label="Design B…",
                                                     command=lambda: self.open_response_bundle_design("B"))
        self.response_compare_menu.add_cascade(label=OPEN_RESPONSE_BUNDLE_DESIGN, menu=self.response_bundle_design_menu)
        self.response_bundle_save_menu = tk.Menu(self.response_compare_menu, tearoff=False)
        self.response_bundle_save_menu.add_command(label="Design A…",
                                                   command=lambda: self.save_response_bundle_design("A"))
        self.response_bundle_save_menu.add_command(label="Design B…",
                                                   command=lambda: self.save_response_bundle_design("B"))
        self.response_compare_menu.add_cascade(label=SAVE_RESPONSE_BUNDLE_DESIGN, menu=self.response_bundle_save_menu)
        self.response_bundle_comparison_menu = tk.Menu(self.response_compare_menu, tearoff=False)
        for label, output_format in (("Response overlay (PNG)…", "png"), ("Difference table (CSV)…", "csv"),
                                     ("Difference chart (PNG)…", "difference-png"), ("Original report (JSON)…", "json"),
                                     ("Shareable report (HTML)…", "html")):
            self.response_bundle_comparison_menu.add_command(
                label=label, command=lambda fmt=output_format: self.export_response_from_bundle(fmt),
            )
        self.response_compare_menu.add_cascade(label=EXPORT_RESPONSE_BUNDLE_COMPARISON,
                                               menu=self.response_bundle_comparison_menu)
        self.response_compare_menu.add_command(label="Open last response comparison", state="disabled",
                                               command=self.open_response_comparison)
        self.response_compare_button.configure(menu=self.response_compare_menu)
        self.difference_limits_panel, fields, self.difference_limit_entries = (
            self._build_response_option_panel(foot, 5, ("Gain limit (dB)", "Phase limit (°)"),
                                              "Leave either field blank to skip that check.")
        )
        self.gain_difference_limit, self.phase_difference_limit = fields
        self.frequency_band_panel, fields, self.frequency_band_entries = (
            self._build_response_option_panel(foot, 6, ("Band start (Hz)", "Band end (Hz)"),
                                              "Both saved responses must cover the entire band.")
        )
        self.band_min_hz, self.band_max_hz = fields
        right.bind("<Configure>", self._right_width)
        for variable in self.variables.values():
            variable.trace_add("write", self._form_changed)
        for variable in (self.output_root, self.executable):
            variable.trace_add("write", self._changed)
        self._poll_id = self.root.after(80, self._poll)
        self.root.bind("<Destroy>", self._cancel_poll, add="+")
        self._schedule_backup_check(3)
        self.apply_theme()

    def _build_response_option_panel(self, foot, row, labels, hint):
        panel = tk.Frame(foot, bg=BG)
        panel.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(5, 0))
        panel.grid_remove()
        variables = []
        entries = []
        for column, label in enumerate(labels):
            variable = tk.StringVar(self.root)
            tk.Label(panel, text=label, bg=BG, fg=INK).grid(row=0, column=2 * column, sticky="w")
            entry = ttk.Entry(panel, textvariable=variable, width=9, state="disabled")
            entry.grid(row=0, column=2 * column + 1, sticky="w", padx=(5, 14))
            variables.append(variable)
            entries.append(entry)
        tk.Label(panel, text=hint, bg=BG, fg=MUTED, font=("Segoe UI", 9)).grid(row=1, column=0, columnspan=4, sticky="w")
        return panel, variables, entries

    def _toggle_response_option(self, enabled, panel, first_entry):
        if enabled.get():
            panel.grid()
            first_entry.focus_set()
        else:
            panel.grid_remove()

    def _build_tolerance_panel(self, foot):
        toggles = tk.Frame(foot, bg=BG)
        toggles.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.tolerance_button = ttk.Button(toggles, text="Show component tolerances",
                                           command=self._toggle_tolerances, state="disabled")
        self.tolerance_button.pack(side="left")
        self.response_save_button = ttk.Button(toggles, text="Save response…",
                                               command=self._save_response, state="disabled")
        self.response_save_button.pack(side="right", padx=(8, 0))
        self.tradeoff_button = ttk.Button(toggles, text="Show tolerance tradeoff",
                                          command=self._toggle_tradeoff, state="disabled")
        self.tradeoff_save_button = ttk.Button(toggles, text="Save tradeoff CSV…",
                                               command=self._save_tradeoff_csv, state="disabled")
        self._tradeoff_points: list[tuple[float, float]] | None = None
        self.tolerance_panel = tk.Frame(foot, bg=BG)
        self.tolerance_panel.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(5, 0))
        self.tolerance_panel.grid_remove()
        self.tolerance_r = tk.StringVar(self.root, value="1")
        self.tolerance_c = tk.StringVar(self.root, value="5")
        self.tolerance_notice = tk.StringVar(self.root)
        self._tolerance_report: dict | None = None
        self._tolerance_bands = []
        self._setting_tradeoff_pair = False
        self.tolerance_inputs = []
        fields = (("R tolerance (%)", self.tolerance_r), ("C tolerance (%)", self.tolerance_c))
        for index, (label, variable) in enumerate(fields):
            column = 2 * index
            tk.Label(self.tolerance_panel, text=label, bg=BG, fg=INK).grid(row=0, column=column, sticky="w")
            entry = ttk.Entry(self.tolerance_panel, textvariable=variable, width=6)
            entry.grid(row=0, column=column + 1, sticky="w", padx=(5, 14))
            self.tolerance_inputs.append(entry)
            variable.trace_add("write", self._refresh_tolerances)
        self.tolerance_save_button = ttk.Button(self.tolerance_panel, text="Save tolerance JSON…",
                                                command=self._save_tolerance_report, state="disabled")
        self.tolerance_save_button.grid(row=0, column=4, sticky="w")
        self.tolerance_label = tk.Label(self.tolerance_panel, textvariable=self.tolerance_notice, bg=BG, fg=MUTED,
                                        justify="left", anchor="w", wraplength=420, font=("Segoe UI", 9))
        self.tolerance_label.grid(row=1, column=0, columnspan=5, sticky="w", pady=(4, 0))
        self.tolerance_save_label = tk.Label(self.tolerance_panel, bg=BG, fg=MUTED, justify="left",
                                             anchor="w", wraplength=420, font=("Segoe UI", 9))
        self.tolerance_save_label.grid(row=2, column=0, columnspan=5, sticky="w", pady=(4, 0))
        self.tolerance_save_label.grid_remove()

    def _toggle_tolerances(self):
        if self.tolerance_panel.winfo_manager():
            self._hide_tolerances()
        else:
            self.tolerance_panel.grid()
            self.tolerance_button.configure(text="Hide component tolerances")
            self.tradeoff_button.pack(side="left", padx=(8, 0))
            self._refresh_tolerances()

    def _hide_tolerances(self):
        self._hide_tradeoff()
        self.tradeoff_button.pack_forget()
        self.tolerance_panel.grid_remove()
        self.tolerance_button.configure(text="Show component tolerances")
        self.tolerance_notice.set("")
        self._clear_tolerance_export()
        self._draw_tolerance_bands()

    def _clear_tolerance_export(self):
        self._tolerance_report = None
        self.tolerance_save_button.configure(state="disabled")
        self.tolerance_save_label.grid_remove()

    def _refresh_tolerances(self, *args, keep_tradeoff_limits=False):
        if (self._setting_tradeoff_pair or not self.tolerance_panel.winfo_manager()
                or self.result is None or self.controller.busy):
            return
        self._clear_tolerance_export()
        try:
            tolerances = ComponentTolerances(resistance_fraction=float(self.tolerance_r.get()) / 100,
                                            capacitance_fraction=float(self.tolerance_c.get()) / 100)
        except ValueError:
            self.tolerance_notice.set("Enter an R and C tolerance from 0% to 20%.")
            self._draw_tolerance_bands()
            self._draw_tradeoff()
            return
        report = tolerance_summary(self.result, tolerances)
        predicted = report["predicted_cutoff_range_hz"]
        target = report["target_range_hz"]
        coverage = TARGET_COVERAGE[report["target_coverage"]]
        error = report["worst_case_relative_error"] * 100
        spec, candidate = self.result.request.spec, self.result.best.candidate
        c_limit = maximum_capacitance_tolerance(spec, candidate, tolerances.resistance_fraction)
        r_limit = maximum_resistance_tolerance(spec, candidate, tolerances.capacitance_fraction)
        c_text = ("Even 0% C tolerance exceeds the target range at this R tolerance."
                  if c_limit is None else f"C tolerance limit at this R: about ±{c_limit * 100:.5g}%")
        if r_limit is None:
            r_text = "Even 0% R tolerance exceeds the target range at this C tolerance."
        elif r_limit == MAX_COMPONENT_TOLERANCE:
            r_text = f"R tolerance at this C: ±{MAX_COMPONENT_TOLERANCE * 100:g}% fits (input limit)"
        else:
            r_text = f"R tolerance limit at this C: about ±{r_limit * 100:.5g}%"
        equal_limit = maximum_equal_component_tolerance(spec, candidate)
        equal_text = ("No equal R/C tolerance fits the target, even at 0%."
                      if equal_limit is None else f"Equal R and C tolerance limit: about ±{equal_limit * 100:.5g}% each")
        self.tolerance_notice.set(
            f"Predicted cutoff: {predicted['minimum']:,.6g}–{predicted['maximum']:,.6g} Hz\n"
            f"Saved target: {target['minimum']:,.6g}–{target['maximum']:,.6g} Hz\n"
            f"{coverage} · Worst-case error {error:.4g}% · No new simulator calls\n"
            f"{c_text}\n{r_text}\n{equal_text}"
        )
        self._tolerance_report = report
        self.tolerance_save_button.configure(state="normal")
        self._draw_tolerance_bands(report)
        self._draw_tradeoff(keep_limits=keep_tradeoff_limits)

    def _toggle_tradeoff(self):
        if self.tradeoff_canvas is None:
            from matplotlib.figure import Figure

            from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas

            figure = Figure(figsize=(7.2, 5), dpi=100, facecolor="white", layout="constrained")
            figure.add_subplot()
            self.tradeoff_canvas = EmbeddedFigureCanvas(figure, master=self.chart)
            self.tradeoff_canvas.mpl_connect("button_press_event", self._pick_tradeoff_pair)
        widget = self.tradeoff_canvas.get_tk_widget()
        if widget.winfo_manager():
            self._hide_tradeoff()
        else:
            self.canvas.get_tk_widget().pack_forget()
            widget.pack(fill="both", expand=True)
            self.tradeoff_button.configure(text="Show frequency response")
            self.tradeoff_save_button.pack(side="left", padx=(8, 0))
            self._draw_tradeoff()

    def _pick_tradeoff_pair(self, event):
        from matplotlib.backend_bases import MouseButton

        if self.controller.busy or not self.tradeoff_canvas.get_tk_widget().winfo_manager():
            return
        axis = self.tradeoff_canvas.figure.axes[0]
        if event.button != MouseButton.LEFT or event.inaxes is not axis:
            return
        legend = axis.get_legend()
        if legend is not None and legend.contains(event)[0]:
            return
        resistance, capacitance = event.xdata, event.ydata
        limit = MAX_COMPONENT_TOLERANCE * 100
        if (resistance is None or capacitance is None
                or not (0 <= resistance <= limit and 0 <= capacitance <= limit)):
            return
        self._setting_tradeoff_pair = True
        try:
            self.tolerance_r.set(f"{resistance:.6g}")
            self.tolerance_c.set(f"{capacitance:.6g}")
        finally:
            self._setting_tradeoff_pair = False
        self._refresh_tolerances(keep_tradeoff_limits=True)

    def _hide_tradeoff(self):
        if self.tradeoff_canvas is not None and self.tradeoff_canvas.get_tk_widget().winfo_manager():
            self.tradeoff_canvas.get_tk_widget().pack_forget()
            self.canvas.get_tk_widget().pack(fill="both", expand=True)
            self.tradeoff_button.configure(text="Show tolerance tradeoff")
            self.tradeoff_save_button.pack_forget()
            self.tradeoff_save_button.configure(state="disabled")
            self._tradeoff_points = None
            self.canvas.draw_idle()

    def _draw_tradeoff(self, *, keep_limits=False):
        if self.tradeoff_canvas is None or not self.tradeoff_canvas.get_tk_widget().winfo_manager():
            return
        axis = self.tradeoff_canvas.figure.axes[0]
        x_limits, y_limits = axis.get_xlim(), axis.get_ylim()
        axis.clear()
        spec = self.result.request.spec
        points = component_tolerance_tradeoff(spec, self.result.best.candidate, 51)
        self._tradeoff_points = points
        self.tradeoff_save_button.configure(state="normal" if not self.controller.busy else "disabled")
        if points:
            resistance, capacitance = zip(*((100 * r, 100 * c) for r, c in points))
            if len(points) == 1:
                axis.scatter(resistance, capacitance, color=TEAL, label="Feasible pair", zorder=2, clip_on=False)
            else:
                axis.fill_between(resistance, capacitance, color=TEAL, alpha=.14)
                axis.plot(resistance, capacitance, color=TEAL, linewidth=1.8, label="Feasible boundary")
        else:
            axis.text(.5, .92, "Nominal cutoff falls outside the target",
                      transform=axis.transAxes, ha="center", va="top", color=MUTED)
        report = self._tolerance_report
        if report is not None:
            fits = report["target_coverage"] == "fully_within_target"
            axis.scatter(100 * report["resistance_fraction"], 100 * report["capacitance_fraction"],
                         label="Selected pair fits" if fits else "Selected pair exceeds target",
                         color=TEAL if fits else "#a83229", edgecolors="white", marker="D", s=64, zorder=3,
                         clip_on=False)
        axis.set_xlabel("Resistor tolerance · %", color=MUTED)
        axis.set_ylabel("Capacitor tolerance · %", color=MUTED)
        axis.set_title("Click to set R and C tolerances", color=MUTED, fontsize=9)
        axis.set_xlim(x_limits if keep_limits else (0, axis.get_xlim()[1]))
        axis.set_ylim(y_limits if keep_limits else (0, axis.get_ylim()[1]))
        axis.grid(True, alpha=.18)
        if points or report is not None:
            axis.legend(loc="best", frameon=False, fontsize=8)
        self.theme.paint_plot(self.tradeoff_canvas)

    def _draw_tolerance_bands(self, report=None):
        if report is None and not self._tolerance_bands:
            return
        for artist in self._tolerance_bands:
            if artist.axes is not None and artist in artist.axes.get_children():
                artist.remove()
        self._tolerance_bands.clear()
        if report is not None:
            from matplotlib.lines import Line2D
            from matplotlib.patches import Rectangle

            intervals = (
                ("target_range_hz", "Target interval", "#475569", ":"),
                ("predicted_cutoff_range_hz", "Predicted cutoff range", "#2563eb", "-."),
            )
            for axis in self.axes:
                transform = axis.get_xaxis_transform()
                for key, label, color, style in intervals:
                    low, high = report[key]["minimum"], report[key]["maximum"]
                    if low == high:
                        artist = Line2D([low, low], [0, 1], transform=transform, label=label,
                                        color=color, linestyle=style, zorder=2.2)
                    else:
                        artist = Rectangle((low, 0), high - low, 1, transform=transform, label=label,
                                           facecolor=color, edgecolor=color, linestyle=style, alpha=.22,
                                           zorder=1.1)
                    # A tolerance interval is context for the sweep and must not affect its limits.
                    axis.add_artist(artist)
                    self._tolerance_bands.append(artist)
        self.axes[0].legend(fontsize=8, loc="best", frameon=False)
        if self.canvas.get_tk_widget().winfo_manager():
            self.theme.paint_plot(self.canvas)

    def _save_tolerance_report(self):
        report = self._tolerance_report
        if self.controller.busy or report is None:
            return
        self._save_tolerance_output(
            "tolerance report", "component-tolerance-report.json",
            json.dumps(report, indent=2, allow_nan=False) + "\n",
        )

    def _save_response(self):
        result = self.result
        if self.controller.busy or result is None or self.response_save_button.instate(["disabled"]):
            return
        chosen = filedialog.asksaveasfilename(
            parent=self.root, title="Save measured frequency response",
            initialfile="response.csv", defaultextension=".csv",
            confirmoverwrite=False, filetypes=(("CSV samples", "*.csv"), ("PNG chart", "*.png")),
        )
        if not chosen:
            return
        path = Path(chosen)
        suffix = path.suffix.lower()
        try:
            if not suffix:
                path = path.with_suffix(".csv")
            elif suffix not in {".csv", ".png"}:
                raise ValueError("Use a .csv or .png filename.")
            count = save_measured_response(result, path, output_format="png" if suffix == ".png" else "csv")
        except FileExistsError:
            message = f"{path.name} already exists. Choose a new filename."
        except (ValueError, OSError) as exc:
            message = f"Could not save measured response. {exc}"
        else:
            message = (f"Saved response chart to {path.name}" if suffix == ".png" else
                       f"Saved {count} samples to {path.name}")
        self._response_message(message)

    def _response_message(self, message):
        self.response_save_label.configure(text=message)
        self.response_save_label.grid()

    def _save_tradeoff_csv(self):
        if self.controller.busy or self._tradeoff_points is None:
            return
        self._save_tolerance_output("tolerance tradeoff", "component-tolerance-tradeoff.csv",
                                    format_tradeoff_csv(self._tradeoff_points))

    def _save_tolerance_output(self, description, filename, content):
        extension = Path(filename).suffix
        chosen = filedialog.asksaveasfilename(
            parent=self.root, title=f"Save component {description}",
            initialfile=filename, defaultextension=extension,
            confirmoverwrite=False, filetypes=((description.capitalize(), f"*{extension}"),),
        )
        if not chosen:
            return
        path = Path(chosen)
        try:
            write_new_text(path, content, temporary_prefix=".circuforge-tolerances-")
        except FileExistsError:
            message = f"{path.name} already exists. Choose a new filename."
        except (ValueError, OSError) as exc:
            message = f"Could not save {description}. {exc}"
        else:
            message = f"Saved {path.name}"
        self.tolerance_save_label.configure(text=message)
        self.tolerance_save_label.grid()

    def toggle_theme(self, _event=None):
        self.theme.toggle()
        self.apply_theme()
        return "break"

    def apply_theme(self):
        p = self.theme.colors
        self.root.configure(bg=p.page)
        for area in (self.header, self.home, self.filter_page):
            self.theme.apply(area)
        self.home.paint_symbols(p)
        self._diagram(self.diagram_candidate)
        self.theme.paint_plot(self.canvas)
        if self.tradeoff_canvas is not None:
            self.theme.paint_plot(self.tradeoff_canvas)
        for editor in self._board_editors:
            if editor.winfo_exists() and hasattr(editor, "apply_theme"):
                editor.apply_theme()

    def show_home(self):
        self.filter_page.pack_forget()
        self.nav.pack_forget()
        self.home.pack(fill="x", expand=True, padx=20, pady=16)
        self.filter_button.configure(text="Return to filter" if self.result else "Open filter designer")
        self.guide_button.pack(side="right")

    def show_filter(self):
        self.home.pack_forget()
        self.filter_page.pack(fill="both", expand=True, padx=20, pady=14)
        self.nav.pack(side="left")
        self.guide_button.pack_forget()

    def _styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background="white")
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(5, 5), font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", TEAL)], foreground=[("selected", "white")])
        style.configure("TLabel", background="white", foreground=INK, font=("Segoe UI", 10))
        style.configure("TEntry", padding=5, font=("Segoe UI", 10))
        style.configure("TCombobox", padding=4, font=("Segoe UI", 10))
        style.configure("TButton", padding=(10, 7), font=("Segoe UI", 10))
        style.configure("Task.TButton", background=TEAL, foreground="white", font=("Segoe UI", 10, "bold"))
        style.map("Task.TButton", background=[("disabled", "#698f92"), ("active", "#056d68")])
        style.configure("Run.TButton", background=TEAL, foreground="white", font=("Segoe UI", 11, "bold"), padding=(12, 11))
        style.map("Run.TButton", background=[("disabled", "#96b7b5"), ("active", "#056d68")])

    def _form_width(self, event):
        self.form_canvas.itemconfigure(self.form_window, width=event.width)

    def _scroll_form(self, event):
        canvas = self.form_canvas
        if (canvas.winfo_rootx() <= event.x_root < canvas.winfo_rootx() + canvas.winfo_width() and
                canvas.winfo_rooty() <= event.y_root < canvas.winfo_rooty() + canvas.winfo_height() and event.delta):
            units = -int(event.delta / 120) or (-1 if event.delta > 0 else 1)
            canvas.yview_scroll(units, "units")
            return "break"

    def _right_width(self, event):
        self.details_label.configure(wraplength=max(200, event.width - 12))
        result_width = self.reuse_request_button.winfo_reqwidth() + self.open_button.winfo_reqwidth() + 20
        action_width = max(result_width, self.open_report_button.winfo_reqwidth())
        footer_width = max(200, event.width - action_width - 20)
        self.saved_label.configure(wraplength=footer_width)
        self.comparison_label.configure(wraplength=footer_width)
        self.tolerance_label.configure(wraplength=max(200, event.width - 12))
        self.tolerance_save_label.configure(wraplength=max(200, event.width - 12))
        self.response_save_label.configure(wraplength=max(200, event.width - self.response_compare_button.winfo_reqwidth() - 20))

    def _entry(self, frame, key, label, row, column=0):
        ttk.Label(frame, text=label).grid(row=row, column=column, sticky="w", pady=(5, 3))
        entry = ttk.Entry(frame, textvariable=self.variables[key], width=13)
        entry.grid(row=row + 1, column=column, sticky="ew", padx=(0, 7) if column == 0 else (0, 0))
        self.controls.append((entry, "normal"))
        return entry

    def _form(self, left):
        ttk.Label(left, text="Design a filter", font=("Segoe UI", 16, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 8))
        choices = tk.Frame(left, bg="white")
        choices.grid(row=1, column=0, sticky="ew")
        choices.columnconfigure((0, 1), weight=1)
        for column, (key, title, values) in enumerate((("topology", "Filter", tuple(TOPOLOGIES)), ("mode", "Mode", MODES))):
            ttk.Label(choices, text=title).grid(row=0, column=column, sticky="w")
            control = ttk.Combobox(choices, textvariable=self.variables[key], values=values, state="readonly", width=17)
            control.grid(row=1, column=column, sticky="ew", pady=(3, 0), padx=(0, 7) if column == 0 else (0, 0))
            self.controls.append((control, "readonly"))
        self.load_request_button = ttk.Button(choices, text="Load request…", command=self.load_request)
        self.save_request_button = ttk.Button(choices, text="Save request…", command=self.save_request)
        for column, button in enumerate((self.load_request_button, self.save_request_button)):
            button.grid(row=2, column=column, sticky="ew", padx=(0, 7) if column == 0 else (0, 0), pady=(7, 0))
            self.controls.append((button, "normal"))
        self.request_label = tk.Label(choices, textvariable=self.request_notice, bg="white", fg=MUTED,
                                      anchor="w", justify="left", wraplength=280, font=("Segoe UI", 9))
        target = tk.Frame(left, bg="white")
        target.grid(row=2, column=0, sticky="ew", pady=8)
        target.columnconfigure((0, 1), weight=1)
        self._entry(target, "target_hz", "Target cutoff · Hz", 0)
        self._entry(target, "tolerance_pct", "Allowed error · %", 0, 1)
        ttk.Label(target, text="Component values").grid(row=2, column=0, sticky="w", pady=(5, 3))
        self.value_policy_control = ttk.Combobox(target, textvariable=self.variables["value_policy"],
                                                 values=tuple(VALUE_POLICIES), state="readonly", width=17)
        self.value_policy_control.grid(row=3, column=0, columnspan=2, sticky="ew")
        self.controls.append((self.value_policy_control, "readonly"))
        self._entry(target, "source_impedance_ohm", "Source R · Ω", 4)
        self._entry(target, "load_ohm", "Load R · Ω", 4, 1)
        ttk.Label(target, text="Blank load = infinite").grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(5, 0))
        self.ranges = tk.Frame(left, bg="white")
        self.ranges.grid(row=3, column=0, sticky="ew")
        self.ranges.columnconfigure((0, 1), weight=1)
        self._entry(self.ranges, "r_min_ohm", "R min · Ω", 0)
        self._entry(self.ranges, "r_max_ohm", "R max · Ω", 0, 1)
        self._entry(self.ranges, "c_min_nf", "C min · nF", 2)
        self._entry(self.ranges, "c_max_nf", "C max · nF", 2, 1)
        self.components = tk.Frame(left, bg="white")
        self.components.columnconfigure((0, 1), weight=1)
        self._entry(self.components, "resistance_ohm", "Resistance · Ω", 0)
        self._entry(self.components, "capacitance_nf", "Capacitance · nF", 0, 1)
        tk.Label(left, text="RC stage", bg="white", fg=MUTED,
                 justify="left", font=("Segoe UI", 9)).grid(row=4, column=0, sticky="w", pady=(12, 6))
        self.diagram = tk.Canvas(left, width=295, height=125, bg="#f4f8fb", highlightthickness=0)
        self.diagram.grid(row=5, column=0, sticky="ew", pady=(5, 10))
        self._diagram()
        storage = tk.Frame(left, bg="white")
        storage.grid(row=6, column=0, sticky="ew")
        storage.columnconfigure(0, weight=1)
        ttk.Label(storage, text="Save results in").grid(row=0, column=0, sticky="w")
        entry = ttk.Entry(storage, textvariable=self.output_root, width=26)
        self.output_entry = entry
        entry.grid(row=1, column=0, sticky="ew", pady=3)
        browse = ttk.Button(storage, text="Browse…", command=self._browse_output)
        browse.grid(row=1, column=1, padx=(5, 0))
        self.controls.extend(((entry, "normal"), (browse, "normal")))
        ttk.Label(storage, text="ngspice executable · optional").grid(row=2, column=0, columnspan=2, sticky="w", pady=(7, 0))
        spice = ttk.Entry(storage, textvariable=self.executable, width=26)
        self.executable_entry = spice
        spice.grid(row=3, column=0, sticky="ew", pady=3)
        choose = ttk.Button(storage, text="Choose…", command=self._browse_executable)
        choose.grid(row=3, column=1, padx=(5, 0))
        self.controls.extend(((spice, "normal"), (choose, "normal")))
        tk.Label(storage, text="Blank uses CIRCUFORGE_NGSPICE / PATH", bg="white", fg=MUTED,
                 font=("Segoe UI", 8)).grid(row=4, column=0, columnspan=2, sticky="w")

    def _diagram(self, candidate=None):
        self.diagram_candidate = candidate
        p = self.theme.colors
        canvas = self.diagram
        canvas.configure(bg=p.field)
        canvas.delete("all")
        color = p.text
        low = self.variables["topology"].get() == "Low-pass"
        if candidate is not None:
            low = candidate.topology == "rc_lowpass"
        canvas.create_text(17, 26, text="IN", fill=p.muted, anchor="w", font=("Segoe UI", 8, "bold"))
        canvas.create_text(254, 26, text="OUT", fill=p.muted, anchor="w", font=("Segoe UI", 8, "bold"))
        canvas.create_line(20, 51, 78, 51, fill=color, width=2)
        if low:
            canvas.create_line(78, 51, 84, 43, 94, 59, 104, 43, 114, 59, 124, 43, 134, 59, 140, 51, fill=color, width=2)
        else:
            canvas.create_line(78, 51, 104, 51, fill=color, width=2)
            canvas.create_line(104, 38, 104, 64, fill=color, width=2)
            canvas.create_line(114, 38, 114, 64, fill=color, width=2)
            canvas.create_line(114, 51, 140, 51, fill=color, width=2)
        canvas.create_line(140, 51, 275, 51, fill=color, width=2)
        canvas.create_oval(216, 48, 222, 54, fill=p.accent, outline=p.accent)
        if low:
            canvas.create_line(219, 51, 219, 74, fill=color, width=2)
            canvas.create_line(206, 74, 232, 74, fill=color, width=2)
            canvas.create_line(206, 82, 232, 82, fill=color, width=2)
            canvas.create_line(219, 82, 219, 104, fill=color, width=2)
        else:
            canvas.create_line(219, 51, 219, 64, 212, 69, 226, 75, 212, 81, 226, 87, 219, 92, 219, 104, fill=color, width=2)
        for y, span in ((104, 14), (109, 9), (114, 4)):
            canvas.create_line(219 - span, y, 219 + span, y, fill=color, width=2)
        r = f"{candidate.resistance_ohm:.5g} Ω" if candidate else "R"
        c = f"{candidate.capacitance_f * 1e9:.5g} nF" if candidate else "C"
        canvas.create_text(109, 25, text=r if low else c, fill=p.accent, font=("Segoe UI", 9, "bold"))
        canvas.create_text(150, 84, text=c if low else r, fill=p.accent, font=("Segoe UI", 9, "bold"))

    def _clear_response(self):
        # The axes share frequency. Clear both before restoring log scale,
        # since Matplotlib resets a cleared axis to a range starting at zero.
        self.axes[0].set_xscale("linear")
        for axis in self.axes:
            axis.clear()

    def _empty_plot(self):
        self._clear_response()
        for axis, label in zip(self.axes, ("Gain · dB", "Phase · degrees")):
            axis.set_xscale("log")
            axis.set_xlim(10, 1e5)
            axis.set_ylabel(label, color=MUTED)
            axis.grid(True, which="both", alpha=.12)
            axis.spines[["top", "right"]].set_visible(False)
        self.axes[0].text(.5, .5, "Your measured frequency response appears here", transform=self.axes[0].transAxes,
                          ha="center", va="center", color=MUTED, fontsize=11)
        self.axes[1].set_xlabel("Frequency · Hz", color=MUTED)
        self.theme.paint_plot(self.canvas)

    def _changed(self, *args, mark_stale=True):
        manual = self.variables["mode"].get() == "Simulate R/C"
        (self.ranges if manual else self.components).grid_remove()
        (self.components if manual else self.ranges).grid(row=3, column=0, sticky="ew")
        if not self.controller.busy:
            if self.result is None:
                self._diagram()
            elif mark_stale:
                self.status.set("Settings changed — run to update")
                self.badge.configure(bg="#fff1d6", fg="#885400")
                self.details.set("The chart and metrics below belong to the last saved run, not the edited settings.")
                self._diagram(self.result.best.candidate if self.result.best else None)

    def _form_changed(self, *args):
        if self._applying_request:
            return
        if self.loaded_request is not None:
            self.loaded_request = None
            self._request_message("Circuit settings edited. Using the form's sweep and defaults.")
        self._changed()

    def _request_message(self, message):
        self.request_notice.set(message)
        self.request_label.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(5, 0))

    def _request_error(self, heading, error):
        if isinstance(error, ValidationError):
            issue = error.errors(include_url=False, include_input=False)[0]
            location = ".".join(map(str, issue["loc"]))
            message = " ".join(part for part in (location, issue["msg"]) if part)
        else:
            message = str(error)
        self._request_message(f"{heading}. {' '.join(message.split())[:240]}")

    def _active_request(self) -> DesignRequest:
        if self.loaded_request is not None:
            return self.loaded_request
        return build_request(FormValues(**{key: value.get() for key, value in self.variables.items()}))

    def load_request(self):
        if self.controller.busy:
            return
        chosen = filedialog.askopenfilename(parent=self.root, title="Load a design request",
                                             filetypes=(("Design request", "*.json"),))
        if not chosen:
            return
        try:
            request, values = load_form_request(Path(chosen))
        except (ValueError, OSError) as exc:
            self._request_error("Could not load request", exc)
            return
        self._apply_request(request, values)
        self._request_message(f"Loaded {Path(chosen).name}\nUsing the full request until a circuit field is edited.")

    def use_measured_request(self):
        if self.controller.busy or self.result is None or self.result.waveform is None:
            return
        try:
            request, values = prepare_form_request(self.result.request)
        except ValueError as exc:
            self._request_error("Could not use measured request", exc)
            return
        self._apply_request(request, values, matching_result=True)
        self._show_result(self.result, redraw=False)
        self._request_message("Using the measured request until a circuit field is edited. "
                              "Run measured design to measure again.")

    def _apply_request(self, request: DesignRequest, values: FormValues, *, matching_result=False):
        self._applying_request = True
        try:
            for key, value in asdict(values).items():
                self.variables[key].set(value)
        finally:
            self._applying_request = False
        self.loaded_request = request
        self._changed(mark_stale=not matching_result)

    def save_request(self):
        if self.controller.busy:
            return
        try:
            request = self._active_request()
            chosen = filedialog.asksaveasfilename(parent=self.root, title="Save a design request",
                                                  initialfile="request.json", defaultextension=".json",
                                                  confirmoverwrite=False, filetypes=(("Design request", "*.json"),))
            if chosen:
                save_form_request(request, Path(chosen))
                self._request_message(f"Saved {Path(chosen).name}")
        except (ValueError, OSError) as exc:
            self._request_error("Could not save request", exc)

    def _browse_output(self):
        value = filedialog.askdirectory(parent=self.root, title="Choose a results directory")
        if value:
            self.output_root.set(value)

    def _browse_executable(self):
        value = filedialog.askopenfilename(parent=self.root, title="Choose the ngspice console executable",
                                            filetypes=(("Executable", "*.exe"), ("All files", "*")))
        if value:
            self.executable.set(value)

    def _enable(self, enabled):
        for widget, normal in self.controls:
            widget.configure(state=normal if enabled else "disabled")
        self.run_button.configure(state="normal" if enabled else "disabled")
        self.comparison_button.configure(state="normal" if enabled else "disabled")
        self.saved_design_button.configure(state="normal" if enabled else "disabled")
        self.saved_zip_button.configure(state="normal" if enabled else "disabled")
        measured = self.result is not None and self.result.waveform is not None
        complete = measured and self.result.status != "simulation_failed"
        self.response_save_button.configure(state="normal" if enabled and complete else "disabled")
        can_compare = enabled and complete
        can_open = enabled and self.response_comparison_output is not None
        self.response_compare_button.configure(state="normal" if enabled else "disabled")
        for index in range(9):
            self.response_compare_menu.entryconfigure(index, state="normal" if can_compare else "disabled")
        for action in (CREATE_RESPONSE_BUNDLE, VERIFY_RESPONSE_BUNDLE, INSPECT_RESPONSE_BUNDLE, PLOT_RESPONSE_BUNDLE,
                       OPEN_RESPONSE_BUNDLE_DESIGN,
                       SAVE_RESPONSE_BUNDLE_DESIGN, EXPORT_RESPONSE_BUNDLE_COMPARISON):
            self.response_compare_menu.entryconfigure(action, state="normal" if enabled else "disabled")
        self.response_compare_menu.entryconfigure("end", state="normal" if can_open else "disabled")
        for entry in (*self.difference_limit_entries, *self.frequency_band_entries):
            entry.configure(state="normal" if can_compare else "disabled")
        self.reuse_request_button.configure(state="normal" if enabled and measured else "disabled")
        self.open_report_button.configure(state="normal" if enabled and self.comparison_output else "disabled")
        self.tolerance_button.configure(state="normal" if enabled and measured else "disabled")
        self.tradeoff_button.configure(state="normal" if enabled and measured else "disabled")
        self.tradeoff_save_button.configure(state="normal" if enabled and self._tradeoff_points is not None
                                            else "disabled")
        for entry in self.tolerance_inputs:
            entry.configure(state="normal" if enabled and measured else "disabled")
        if enabled and measured:
            self._refresh_tolerances()
        else:
            self._clear_tolerance_export()

    def _comparison_message(self, text):
        self.comparison_notice.set(text)
        self.comparison_label.grid(row=1, column=0, sticky="ew", pady=(5, 0))

    def export_comparison(self):
        if self.controller.busy:
            return
        source = filedialog.askdirectory(parent=self.root, mustexist=True,
                                         title="Choose a folder created by compare")
        if not source:
            return
        output = filedialog.asksaveasfilename(
            parent=self.root, title="Save audited comparison", initialdir=source,
            initialfile="comparison.html", defaultextension=".html", confirmoverwrite=False,
            filetypes=(("HTML report", "*.html"),),
        )
        if not output:
            return
        try:
            self.show_filter()
            self.controller.start_comparison(Path(source), Path(output))
        except (ValueError, OSError, RuntimeError) as exc:
            self._comparison_message(f"Comparison export could not start: {exc}")
            return
        self._comparison_message("Checking saved comparison evidence…")
        self._enable(False)
        self.progress.start(12)

    def compare_response(self, *, archive=False, difference_plot=False):
        displayed = self.result
        if self.controller.busy or displayed is None or displayed.status == "simulation_failed" or displayed.waveform is None:
            return
        gain_limit = phase_limit = None
        frequency_band_hz = None
        if self.limit_to_frequency_band.get():
            from circuforge.evaluation.response_comparison import validate_frequency_band

            try:
                frequency_band_hz = (float(self.band_min_hz.get()), float(self.band_max_hz.get()))
                validate_frequency_band(frequency_band_hz)
            except ValueError:
                self._response_message("Enter a band start and end in Hz with 0 < start < end. Use finite numbers.")
                return
        if self.apply_difference_limits.get():
            from circuforge.evaluation.response_comparison import validate_difference_limits

            gain = self.gain_difference_limit.get().strip()
            phase = self.phase_difference_limit.get().strip()
            try:
                gain_limit = float(gain) if gain else None
                phase_limit = float(phase) if phase else None
                validate_difference_limits(gain_limit, phase_limit)
            except ValueError:
                self._response_message("Enter a finite, nonnegative number for each difference limit you want to check.")
                return
        source = self._choose_comparison_design(archive)
        if not source:
            return
        png = ("PNG chart", "*.png")
        chosen = filedialog.asksaveasfilename(
            parent=self.root, title="Save response differences" if difference_plot else "Save response comparison",
            initialfile="response-differences.png" if difference_plot else "response-comparison.png",
            defaultextension=".png", confirmoverwrite=False,
            filetypes=(png,) if difference_plot else (png, ("CSV differences", "*.csv"), ("JSON report", "*.json")),
        )
        if not chosen:
            return
        try:
            output = Path(chosen)
            suffix = output.suffix.lower()
            if difference_plot:
                if suffix != ".png":
                    raise ValueError("Use a .png filename for the difference chart.")
                output_format = "difference-png"
            else:
                if suffix not in {".png", ".csv", ".json"}:
                    raise ValueError("Use a .png, .csv or .json filename.")
                output_format = suffix[1:]
            self.controller.start_response_comparison(
                displayed, Path(source), output, output_format=output_format,
                max_gain_difference_db=gain_limit, max_phase_difference_deg=phase_limit,
                frequency_band_hz=frequency_band_hz,
            )
        except (ValueError, OSError, RuntimeError) as exc:
            self._response_message(f"Could not start comparison. {exc}")
            return
        self._response_message("Checking design B and preparing the comparison…")
        self._enable(False)
        self.progress.start(12)

    def _choose_comparison_design(self, archive):
        if archive:
            return filedialog.askopenfilename(parent=self.root, title="Choose design B ZIP",
                                              filetypes=(("Design ZIP", "*.zip"),))
        return filedialog.askdirectory(parent=self.root, title="Choose design B folder", mustexist=True)

    def _choose_comparison_report(self):
        return filedialog.askopenfilename(parent=self.root, title="Choose the comparison report",
                                          filetypes=(("JSON comparison report", "*.json"),))

    def verify_response(self, *, archive=False, recompute=False, save_copy=False):
        displayed = self.result
        if self.controller.busy or displayed is None or displayed.status == "simulation_failed" or displayed.waveform is None:
            return
        report = self._choose_comparison_report()
        if not report:
            return
        source = self._choose_comparison_design(archive)
        if not source:
            return
        output = None
        if save_copy:
            chosen = filedialog.asksaveasfilename(
                parent=self.root, title="Save recomputed comparison", initialdir=str(Path(report).parent),
                initialfile="recomputed-comparison.json", defaultextension=".json", confirmoverwrite=False,
                filetypes=(("JSON report", "*.json"),),
            )
            if not chosen:
                return
            output = Path(chosen)
            if output.suffix.lower() != ".json":
                self._response_message("Choose a .json filename for the recomputed report.")
                return
        recompute = recompute or save_copy
        try:
            self.controller.start_response_verification(displayed, Path(report), Path(source), recompute=recompute,
                                                        recomputed_output=output)
        except (ValueError, OSError, RuntimeError) as exc:
            self._response_message(f"Could not start verification. {exc}")
            return
        self._response_message("Recalculating the saved comparison…" if recompute
                               else "Checking the report’s response fingerprints…")
        self._enable(False)
        self.progress.start(12)

    def create_response_bundle(self):
        if self.controller.busy:
            return
        report = self._choose_comparison_report()
        if not report:
            return
        designs = []
        for label in ("A", "B"):
            design = filedialog.askopenfilename(parent=self.root, title=f"Choose design {label} ZIP",
                                                filetypes=(("Design ZIP", "*.zip"),))
            if not design:
                return
            designs.append(Path(design))
        chosen = filedialog.asksaveasfilename(
            parent=self.root, title="Save comparison bundle", initialdir=str(Path(report).parent),
            initialfile="comparison-bundle.zip", defaultextension=".zip", confirmoverwrite=False,
            filetypes=(("Comparison ZIP", "*.zip"),),
        )
        if not chosen:
            return
        output = Path(chosen)
        if output.suffix.lower() != ".zip":
            self._response_message("Choose a .zip filename for the comparison bundle.")
            return
        try:
            design_a, design_b = designs
            self.controller.start_response_bundle_export(Path(report), design_a, design_b, output)
        except (ValueError, OSError, RuntimeError) as exc:
            self._response_message(f"Could not start bundle creation. {exc}")
            return
        self._response_message("Checking both designs and the report…")
        self._enable(False)
        self.progress.start(12)

    def _choose_response_bundle(self):
        return filedialog.askopenfilename(parent=self.root, title="Choose a comparison bundle",
                                          filetypes=(("Comparison ZIP", "*.zip"),))

    def verify_response_bundle(self, *, mode="verify"):
        if self.controller.busy:
            return
        bundle = self._choose_response_bundle()
        if not bundle:
            return
        try:
            self.controller.start_response_bundle_verification(Path(bundle), mode=mode)
        except (ValueError, OSError, RuntimeError) as exc:
            self._response_message(f"Could not start bundle verification. {exc}")
            return
        self._response_message("Checking the archived comparison…")
        self._enable(False)
        self.progress.start(12)

    def _show_bundle_summary(self, bundle: Path, comparison: dict):
        if self.bundle_summary_window is not None and self.bundle_summary_window.winfo_exists():
            self.bundle_summary_window.destroy()
        window = tk.Toplevel(self.root)
        window.withdraw()
        self.bundle_summary_window = window
        window.title(f"Verified comparison · {bundle.name}")
        window.transient(self.root)
        window.configure(bg=BG)
        window.minsize(400, 250)
        summary = ScrolledText(window, wrap="word", width=68, height=17, padx=12, pady=10,
                               background="white", foreground=INK, font=("Segoe UI", 10))
        summary.insert("1.0", _verified_comparison_summary(comparison))
        summary.configure(state="disabled")
        summary.pack(fill="both", expand=True, padx=14, pady=(14, 8))
        ttk.Button(window, text="Close", command=window.destroy).pack(anchor="e", padx=14, pady=(0, 14))
        window.bind("<Escape>", lambda event: window.destroy())
        window.deiconify()

    def _show_bundle_plot(self, bundle, plot):
        from circuforge.desktop.comparison_plot import build_bundle_plot

        if self.bundle_plot_window is not None and self.bundle_plot_window.winfo_exists():
            self.bundle_plot_window.destroy()
        window = tk.Toplevel(self.root)
        window.withdraw()
        self.bundle_plot_window = window
        window.title(f"Comparison plots · {bundle.name}")
        window.transient(self.root)
        window.geometry("820x590")
        window.minsize(500, 350)
        build_bundle_plot(window, plot)
        window.bind("<Escape>", lambda event: window.destroy())
        window.deiconify()

    def open_response_bundle_design(self, design):
        if self.controller.busy:
            return
        bundle = self._choose_response_bundle()
        if not bundle:
            return
        try:
            self.controller.start_response_bundle_design(Path(bundle), design)
        except (ValueError, OSError, RuntimeError) as exc:
            self.details.set(f"Could not open design {design} from the comparison bundle. {exc}")
            return
        self.details.set(f"Checking the comparison bundle before opening design {design}…")
        self._enable(False)
        self.progress.start(12)

    def save_response_bundle_design(self, design):
        if self.controller.busy:
            return
        bundle = self._choose_response_bundle()
        if not bundle:
            return
        chosen = filedialog.asksaveasfilename(
            parent=self.root, title=f"Save measured design {design} ZIP", initialdir=str(Path(bundle).parent),
            initialfile=f"design-{design.lower()}.zip", defaultextension=".zip", confirmoverwrite=False,
            filetypes=(("Design ZIP", "*.zip"),),
        )
        if not chosen:
            return
        output = Path(chosen)
        if output.suffix.lower() != ".zip":
            self._response_message("Choose a .zip filename for the measured design.")
            return
        try:
            self.controller.start_response_bundle_design_export(Path(bundle), design, output)
        except (ValueError, OSError, RuntimeError) as exc:
            self._response_message(f"Could not start design extraction. {exc}")
            return
        self._response_message(f"Checking the comparison bundle before saving design {design}…")
        self._enable(False)
        self.progress.start(12)

    def export_response_from_bundle(self, output_format):
        if self.controller.busy:
            return
        bundle = self._choose_response_bundle()
        if not bundle:
            return
        filename, filetype = {
            "png": ("response-comparison.png", "PNG chart"),
            "csv": ("response-differences.csv", "CSV differences"),
            "difference-png": ("response-differences.png", "PNG chart"),
            "json": ("comparison.json", "JSON report"),
            "html": ("comparison.html", "HTML report"),
        }[output_format]
        suffix = Path(filename).suffix
        chosen = filedialog.asksaveasfilename(
            parent=self.root, title="Save archived comparison", initialdir=str(Path(bundle).parent),
            initialfile=filename, defaultextension=suffix, confirmoverwrite=False,
            filetypes=((filetype, f"*{suffix}"),),
        )
        if not chosen:
            return
        output = Path(chosen)
        if output.suffix.lower() != suffix:
            self._response_message(f"Choose a {suffix} filename for the comparison export.")
            return
        try:
            self.controller.start_response_bundle_comparison_export(Path(bundle), output, output_format)
        except (ValueError, OSError, RuntimeError) as exc:
            self._response_message(f"Could not start comparison export. {exc}")
            return
        self._response_message("Checking the comparison bundle before exporting…")
        self._enable(False)
        self.progress.start(12)

    def run(self):
        if self.controller.busy:
            return
        self.show_filter()
        try:
            request = self._active_request()
            if not self.output_root.get().strip():
                raise ValueError("Choose a directory in which to save results")
            output = self.controller.start(request, Path(self.output_root.get()), self.executable.get().strip() or None)
        except (ValueError, OSError, RuntimeError) as exc:
            if isinstance(exc, ValidationError):
                message = "; ".join(error["msg"].removeprefix("Value error, ") for error in exc.errors(include_url=False))
            else:
                message = str(exc)
            if self.result is not None:
                message += "\nChart and metrics belong to the last saved run."
            self.status.set("Check your inputs")
            self.details.set(message)
            self.badge.configure(bg="#fff1d6", fg="#885400")
            return
        self.result, self.output = None, output
        self._hide_tolerances()
        self.response_save_label.grid_remove()
        self.open_button.configure(state="disabled")
        for variable in self.metrics.values():
            variable.set("—")
        self._empty_plot()
        self._diagram()
        self.status.set("Running ngspice…")
        self.badge.configure(bg="#e1edf5", fg=INK)
        self.details.set("Measuring the AC response and checking the cutoff against the target and ideal RC reference.")
        self.saved.set(f"Saving a new run in {output}")
        self._enable(False)
        self.progress.start(12)

    def open_saved_design(self, *, archive=False):
        if self.controller.busy:
            return
        if archive:
            chosen = filedialog.askopenfilename(parent=self.root, title="Choose a measured design ZIP",
                                                 filetypes=(("Design ZIP", "*.zip"),))
        else:
            chosen = filedialog.askdirectory(parent=self.root, mustexist=True, title="Choose a measured design folder")
        if not chosen:
            return
        try:
            self.show_filter()
            self.controller.start_saved_design(Path(chosen), archive=archive)
        except (ValueError, OSError, RuntimeError) as exc:
            self.details.set(f"Could not open the saved design. {exc}")
            return
        self.details.set("Checking saved design evidence…")
        self._enable(False)
        self.progress.start(12)

    def _poll(self):
        self._poll_id = None
        event = self.controller.poll()
        if event is not None:
            self.progress.stop()
            if self.closing:
                self.closing = False
                if self._confirm_board_edits():
                    self.root.destroy()
                    return
                self.status.set("Close cancelled.")
            if event.kind == "schematic":
                editor, self._running_sheet = self._running_sheet, None
                if editor is not None and editor.winfo_exists():
                    editor.finish_run(event, _open_path)
                else:
                    message = ("Preview finished" if editor is not None and editor.run_preview
                               else f"Schematic data saved in {event.output}")
                    self.details.set(event.error or message)
            elif event.kind == "comparison":
                if event.error:
                    message = " ".join(event.error.split())
                    if len(message) > 320:
                        message = message[:319] + "…"
                    self._comparison_message(f"Comparison export failed: {message}")
                else:
                    self.comparison_output = event.output
                    self.open_report_button.grid(row=1, column=1, padx=(10, 0), pady=(5, 0))
                    self._comparison_message(f"Comparison saved to {event.output}")
            elif event.kind == "response_comparison":
                if event.error:
                    message = " ".join(event.error.split())[:320]
                    self._response_message(f"Could not save comparison. {message}")
                else:
                    self.response_comparison_output = event.output
                    self._response_message(_response_comparison_export_message(
                        event.output, event.frequency_band_hz, event.difference_assessment,
                    ))
            elif event.kind in {"response_verification", "response_bundle_verification", "response_bundle_export",
                                "response_bundle_design_export", "response_bundle_comparison_export"}:
                is_bundle = event.kind != "response_verification"
                is_export = event.kind == "response_bundle_export"
                is_design_export = event.kind == "response_bundle_design_export"
                if event.error:
                    message = " ".join(event.error.split())[:320]
                    action = {
                        "response_verification": "verify the report",
                        "response_bundle_verification": "verify the comparison bundle",
                        "response_bundle_export": "create the comparison bundle",
                        "response_bundle_design_export": "save a design from the comparison bundle",
                        "response_bundle_comparison_export": "export comparison results from the bundle",
                    }[event.kind]
                    self._response_message(f"Could not {action}. {message}")
                else:
                    verification = event.response_verification
                    heading = event.output.name
                    if is_export:
                        if verification["status"] == "comparison_matches":
                            self.response_comparison_output = event.output
                            heading = f"Saved comparison bundle to {event.output.name}"
                        else:
                            heading = "A bundle requires matching designs and report results."
                    elif is_design_export:
                        if verification["status"] == "comparison_matches":
                            heading = f"Saved design {event.bundle_design} to {event.output}"
                        else:
                            heading = f"Could not save design {event.bundle_design} from this comparison bundle."
                    elif event.kind == "response_bundle_comparison_export":
                        if exported := verification.get("export"):
                            self.response_comparison_output = event.output
                            bounds = exported.get("comparison_band_hz")
                            band = (bounds["minimum"], bounds["maximum"]) if bounds else None
                            heading = _response_comparison_export_message(
                                event.output, band, exported.get("difference_assessment"),
                            )
                        else:
                            heading = "Could not export results from this comparison bundle."
                    elif saved_report := verification.get("recomputed_report"):
                        self.response_comparison_output = Path(saved_report)
                        heading = f"Saved recomputed report to {self.response_comparison_output.name}"
                    message = _response_verification_message(verification, displayed_a=not is_bundle)
                    self._response_message(f"{heading}\n{message}")
                    if event.response_plot is not None:
                        self._show_bundle_plot(event.output, event.response_plot)
                    elif comparison := verification.get("comparison"):
                        self._show_bundle_summary(event.output, comparison)
            elif event.kind in {"saved_design", "saved_zip", "saved_bundle_design"}:
                if event.error:
                    message = " ".join(event.error.split())[:320]
                    if self.result is not None:
                        message += "\nThe chart and metrics show the previous design."
                    self.details.set(f"Could not open the saved design. {message}")
                else:
                    self._finish_design(event)
                    self.details.set(self.details.get() + "\nShowing saved measurements. No new simulator calls.")
                    if event.kind in {"saved_zip", "saved_bundle_design"}:
                        label = (f"Opened design {event.bundle_design} from comparison ZIP"
                                 if event.kind == "saved_bundle_design" else "Opened design ZIP")
                        self.saved.set(f"{label}\n{event.output}")
                        self.open_button.configure(text="Open ZIP folder", state="normal" if event.output.is_file() else "disabled")
                    else:
                        self.saved.set(f"Opened saved design\n{event.output}")
            else:
                self._finish_design(event)
            self._enable(True)
        self._poll_id = self.root.after(80, self._poll)

    def _schedule_backup_check(self, seconds):
        self.next_backup_check = time.monotonic() + seconds
        self._backup_id = self.root.after(seconds * 1000, self._backup_tick)

    def _backup_tick(self):
        try:
            self.backups.schedule()
        except OSError as exc:
            self.backups.notice = f"Backup unavailable. {exc}"
        self._schedule_backup_check(60)

    def _cancel_poll(self, event):
        if event.widget is self.root and self._backup_id is not None:
            self.root.after_cancel(self._backup_id)
            self._backup_id = None
        if event.widget is self.root and self._poll_id is not None:
            self.root.after_cancel(self._poll_id)
            self._poll_id = None

    def _finish_design(self, event):
        self.output, self.result = event.output, event.result
        self.response_save_label.grid_remove()
        if event.error:
            self.status.set("Run could not complete")
            self.details.set(event.error)
            self.badge.configure(bg="#fee8e7", fg="#a83229")
            self.saved.set(f"Partial output: {event.output}" if event.output.exists() else "No result was produced. Check ngspice and the output directory.")
        else:
            self._show_result(event.result)
            formats = "diagnostic JSON / ZIP" if event.result.waveform is None else "JSON / CSV / PNG / ZIP"
            self.saved.set(f"Saved {formats}\n{event.output}")
        self.open_button.configure(text="Open results folder", state="normal" if event.output.is_dir() else "disabled")

    def _show_result(self, result, *, redraw=True):
        labels = {"passed": ("PASSED — measured target met", "#ddf3ec", "#08705c"),
                  "target_missed": ("TARGET MISSED — measurement completed", "#fff1d6", "#885400"),
                  "simulation_failed": ("SIMULATION FAILED — no accepted result", "#fee8e7", "#a83229")}
        title, background, foreground = labels[result.status]
        self.status.set(title)
        self.badge.configure(bg=background, fg=foreground)
        self.metrics["calls"].set(str(result.simulator_calls))
        best = result.best
        if best is None:
            reasons = [entry.reason or entry.status for entry in result.history if not entry.verified]
            self.details.set("; ".join(reasons) or "No verified measurement is available.")
            return
        self.metrics["cutoff"].set(f"{best.measured_cutoff_hz:,.5g} Hz")
        self.metrics["error"].set(f"{best.relative_error * 100:.5g}%")
        spec = result.request.spec
        self.details.set(f"Target {spec.cutoff_hz:g} Hz  ·  Allowed error {spec.relative_error_tolerance * 100:g}%  ·  "
                         f"Independent RC reference checked: {'yes' if best.verified else 'no'}"
                         + ("  ·  Nominal E24 R/C" if spec.value_policy == "e24" else ""))
        if spec.has_external_resistance:
            source, load = spec.boundary_assumptions
            gain_db = 20 * math.log10(passband_gain(best.candidate, spec))
            self.details.set(f"{self.details.get()}\n{source} · {load} · reference passband {gain_db:.3g} dB")
        if not redraw:
            return
        self._diagram(best.candidate)
        waveform = result.waveform
        if waveform is None:
            return
        self._clear_response()
        for axis, samples, label in zip(self.axes, (waveform.gain_db, waveform.phase_deg), ("Gain · dB", "Phase · degrees")):
            axis.semilogx(waveform.frequency_hz, samples, color=TEAL, linewidth=1.8, label="Measured ngspice")
            axis.axvline(spec.cutoff_hz, color="#64748b", linestyle=":", label="Target cutoff")
            axis.axvline(best.measured_cutoff_hz, color="#d28b22", linestyle="--", label="Measured cutoff")
            axis.set_ylabel(label, color=MUTED)
            axis.grid(True, which="both", alpha=.15)
            axis.spines[["top", "right"]].set_visible(False)
        self.axes[0].legend(fontsize=8, loc="best", frameon=False)
        self.axes[1].set_xlabel("Frequency · Hz", color=MUTED)
        self.theme.paint_plot(self.canvas)

    def open_results(self):
        if self.output:
            folder = self.output.parent if self.output.is_file() else self.output
            if not folder.is_dir():
                return
            try:
                _open_path(folder)
            except OSError as exc:
                self.details.set(f"Could not open the folder: {exc}. Saved results remain at {self.output}")

    def open_comparison(self):
        report = self.comparison_output
        if self.controller.busy or report is None:
            return
        try:
            if not report.is_file():
                self.comparison_output = None
                self.open_report_button.configure(state="disabled")
                self.open_report_button.grid_remove()
                self._comparison_message(f"The last saved report is no longer available. {report}")
                return
            _open_path(report)
        except OSError as exc:
            self._comparison_message(f"Could not open {report}.\n{exc}")
        else:
            self._comparison_message(f"Opening {report}")

    def open_response_comparison(self):
        output = self.response_comparison_output
        if self.controller.busy or output is None:
            return
        try:
            if not output.is_file():
                self.response_comparison_output = None
                self._enable(True)
                self._response_message(f"The last response comparison is no longer available. {output.name}")
                return
            _open_path(output)
        except OSError as exc:
            self._response_message(f"Could not open {output.name}. {exc}")

    def close(self):
        if self.controller.busy:
            if self._running_sheet is not None and self._running_sheet.run_stream is not None:
                self._running_sheet.run_stream.stopped.set()
            self.closing = True
            self._enable(False)
            self.status.set("Finishing the current job before closing…")
        elif self._confirm_board_edits():
            self.root.destroy()

    def _confirm_board_edits(self):
        return all(editor.confirm_leave() for editor in self._board_editors if editor.winfo_exists())

    def open_projects(self):
        from circuforge.desktop.project_browser import ProjectBrowser
        return ProjectBrowser(tk.Toplevel(self.root), self)

    def open_portable(self, path, report):
        from circuforge.portable import load_project
        from circuforge.desktop.portable_files import restore
        try:
            project = load_project(path)
        except (OSError, ValueError, RuntimeError, ArithmeticError, KeyError, TypeError) as exc:
            report("Cannot open project. " + str(exc).splitlines()[0][:100])
            return False
        editor = self.open_schematic()
        import sqlite3
        try:
            restore(editor, project, path.stem)
        except (sqlite3.Error, OSError, ValueError) as exc:
            editor.close()
            report("Cannot restore project history. " + str(exc)[:100])
            return False
        return True

    def open_schematic(self, example=None, mode="Draw", *, revision=None, drawing=None, board=None):
        from circuforge.desktop.project_store import ProjectSession
        from circuforge.desktop.schematic_editor import build_schematic_editor

        self._board_editors = [editor for editor in self._board_editors if editor.winfo_exists()]
        editor = build_schematic_editor(tk.Toplevel(self.root), self._run_schematic,
                                        persian=self.persian.get(), theme=self.theme)
        editor.window.bind("<F7>", self.toggle_theme)
        self._board_editors.append(editor)
        if drawing is not None:
            editor.replace(drawing)
        editor.session = ProjectSession(self.projects, editor.sheet, revision=revision, board=board)
        if board:
            editor.routing_options = board.options
            editor.copper_route = board.route
            editor.routed_sheet = editor.sheet if board.route else None
            editor.refresh()
        if revision is not None:
            editor.recover_history(revision.number)
            editor.recover_instruments(revision.number)
            editor.recover_bench(revision.number)
        editor.view.menu.insert_command(0, label="Projects & recovery…", command=self.open_projects)
        editor.view.menu.insert_command(1, label="Save project version…", accelerator="Ctrl+S",
                                        command=editor.checkpoint)
        editor.view.menu.insert_separator(2)
        from circuforge.desktop import portable_files
        editor.open_portable = self.open_portable
        portable_files.setup(editor, self)
        editor.title()
        if example:
            editor.examples.invoke(example)
            editor.show_mode(mode)
        return editor

    def _run_schematic(self, editor):
        executable = self.executable.get().strip() or None
        if editor.run_stream is not None:
            self.controller.start_continuous(editor.run_stream, executable)
        else:
            if not self.output_root.get().strip():
                raise ValueError("Choose a results directory in the main window")
            self.controller.start_schematic(editor.run_sheet, Path(self.output_root.get()),
                                            executable, drive=editor.run_drive,
                                            meter=editor.run_meter, preview=editor.run_preview)
        self._running_sheet = editor
        self._enable(False)
        self.progress.start(12)

    def open_reference_board(self):
        from circuforge.desktop.board_editor import build_editor

        self._board_editors = [editor for editor in self._board_editors if editor.winfo_exists()]
        self._board_editors.append(build_editor(tk.Toplevel(self.root)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ngspice", help="trusted ngspice console executable; otherwise environment/PATH")
    parser.add_argument("--output-root", type=Path, default=Path.home() / "CircuForge-Runs")
    args = parser.parse_args(argv)
    if tk is None:
        print("Desktop unavailable: install Python Tk support. The CLI remains usable.", file=sys.stderr)
        return 2
    root = None
    try:
        root = tk.Tk()
        library = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "CircuForge" / "Projects"
        DesktopApp(root, output_root=args.output_root, executable=args.ngspice, projects_root=library)
    except (tk.TclError, ImportError) as exc:
        if root is not None:
            root.destroy()
        print(f"Desktop unavailable: {exc}. Install the gui extra and Python Tk support; the CLI remains usable.", file=sys.stderr)
        return 2
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
