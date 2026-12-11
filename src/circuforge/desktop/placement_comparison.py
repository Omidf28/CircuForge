"""Read-only desktop table for two reference board placement snapshots."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from circuforge.domain.board_placement import BoardLayout, Placement
from circuforge.evaluation.placement_comparison import compare_placements, export_placement_comparison


def _pose(part: Placement) -> str:
    x = str(part.x_mm).removesuffix(".0")
    y = str(part.y_mm).removesuffix(".0")
    return f"{x}, {y}, {part.rotation_deg}°"


def show_placement_comparison(parent, baseline_name: str, baseline: BoardLayout, current: BoardLayout):
    changes = compare_placements(baseline, current)
    changed = sum(item.baseline != item.current for item in changes)
    window = tk.Toplevel(parent)
    window.title("CircuForge · Placement comparison")
    frame = ttk.Frame(window, padding=12)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=f"Baseline: {baseline_name}", wraplength=520).pack(anchor="w")
    ttk.Label(frame, text=f"{changed} of {len(changes)} footprints changed").pack(anchor="w", pady=(3, 8))

    table = ttk.Treeview(frame, columns=("part", "baseline", "current", "delta"), show="headings",
                         height=len(changes), selectmode="none")
    for column, label, width in (
        ("part", "Part", 54), ("baseline", "Baseline (X, Y, °)", 170),
        ("current", "Current snapshot (X, Y, °)", 200), ("delta", "Change (ΔX, ΔY, Δ°)", 180),
    ):
        table.heading(column, text=label)
        table.column(column, width=width, anchor="center")
    table.tag_configure("changed", background="#e0f2fe", foreground="#0c4a6e")
    for item in changes:
        dx, dy = (f"{delta.normalize():+g}" if delta else "0" for delta in (item.dx_mm, item.dy_mm))
        angle = f"{item.rotation_deg:+d}°" if item.rotation_deg else "0°"
        table.insert("", "end", iid=item.current.ref, tags=("changed",) if item.baseline != item.current else (),
                     values=(item.current.ref, _pose(item.baseline), _pose(item.current), f"{dx}, {dy}, {angle}"))
    table.pack(fill="both", expand=True)
    ttk.Label(frame, text="Coordinates in mm. Positive turns are clockwise.").pack(anchor="w", pady=(6, 0))

    notice = tk.StringVar(frame)

    def save_csv():
        destination = filedialog.asksaveasfilename(
            parent=window, defaultextension=".csv", confirmoverwrite=False,
            initialfile="rc-lowpass-placement-comparison.csv", filetypes=(("CSV", "*.csv"),),
        )
        if not destination:
            return
        path = Path(destination)
        try:
            export_placement_comparison(changes, path)
        except (OSError, ValueError) as exc:
            notice.set(f"Could not save CSV: {exc}")
        else:
            notice.set(f"Saved {path.name}")

    ttk.Button(frame, text="Save CSV…", command=save_csv).pack(anchor="w", pady=(6, 0))
    ttk.Label(frame, textvariable=notice, wraplength=520).pack(anchor="w")
