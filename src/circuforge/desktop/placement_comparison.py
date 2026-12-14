"""Read-only desktop comparison of two reference board placement snapshots."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from circuforge.domain.board_placement import (
    DEFAULT_SIZE, BoardLayout, BoardSize, Placement, courtyard, placed_pads,
)
from circuforge.evaluation.placement_comparison import (
    PlacementChange, compare_geometry, compare_placements, export_placement_comparison,
)


def _pose(part: Placement) -> str:
    x = str(part.x_mm).removesuffix(".0")
    y = str(part.y_mm).removesuffix(".0")
    return f"{x}, {y}, {part.rotation_deg}°"


def _draw_overlay(
    canvas: tk.Canvas, changes: tuple[PlacementChange, ...], width: int, height: int,
    size: BoardSize = DEFAULT_SIZE, previous: BoardSize = DEFAULT_SIZE,
) -> None:
    board = (0.0, 0.0, size.width_mm, size.height_mm)
    shapes = [(item.baseline, "baseline", courtyard(item.baseline))
              for item in changes if item.baseline != item.current]
    shapes.extend((item.current, "current", courtyard(item.current)) for item in changes)
    bounds = [board, (0, 0, previous.width_mm, previous.height_mm), *(box for _, _, box in shapes)]
    left = min(box[0] for box in bounds)
    top = min(box[1] for box in bounds)
    span_x = max(box[2] for box in bounds) - left
    span_y = max(box[3] for box in bounds) - top
    scale = min(max(width - 44, 1) / span_x, max(height - 44, 1) / span_y)
    offset_x, offset_y = (width - span_x * scale) / 2, (height - span_y * scale) / 2

    def xy(x, y):
        return offset_x + (x - left) * scale, offset_y + (y - top) * scale

    canvas.delete("all")
    if size.vertices:
        canvas.create_polygon(*(xy(*p) for p in size.vertices), fill="#ffffff", outline="#64748b", tags=("board",))
    else:
        canvas.create_rectangle(*xy(*board[:2]), *xy(*board[2:]), fill="#ffffff", outline="#64748b", tags=("board",))
    if previous != size:
        canvas.create_polygon(*(xy(*p) for p in previous.perimeter), fill="",
                              outline="#9a3412", dash=(4, 3), tags=("previous-board",))
    for item in changes:
        before, after = item.baseline, item.current
        if item.dx_mm or item.dy_mm:
            canvas.create_line(
                *xy(before.x_mm, before.y_mm), *xy(after.x_mm, after.y_mm),
                arrow=tk.LAST, fill="#475569", tags=(f"movement:{after.ref}",),
            )

    for part, kind, (x1, y1, x2, y2) in shapes:
        baseline = kind == "baseline"
        color = "#9a3412" if baseline else "#0e7490"
        canvas.create_rectangle(
            *xy(x1, y1), *xy(x2, y2), outline=color,
            dash=(4, 3) if baseline else (), width=2, tags=(f"{kind}:{part.ref}",),
        )
        pin_one = placed_pads(part)[0]
        x, y = xy(pin_one.x_mm, pin_one.y_mm)
        radius = 4 if baseline else 2.5
        canvas.create_oval(
            x - radius, y - radius, x + radius, y + radius,
            outline=color, fill="" if baseline else color, tags=(f"{kind}-pin1:{part.ref}",),
        )
        if not baseline:
            x, y = xy((x1 + x2) / 2, y1)
            canvas.create_text(x, y - 4, text=part.ref, anchor="s", fill="#0f172a")


def show_placement_comparison(parent, baseline_name: str, baseline: BoardLayout, current: BoardLayout):
    changes = compare_placements(baseline, current)
    changed = sum(item.baseline != item.current for item in changes)
    window = tk.Toplevel(parent)
    window.title("CircuForge · Placement comparison")
    frame = ttk.Frame(window, padding=12)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=f"Baseline: {baseline_name}", wraplength=520).pack(anchor="w")
    ttk.Label(frame, text=f"{changed} of {len(changes)} footprints changed").pack(anchor="w", pady=(3, 8))

    overlay = tk.Canvas(frame, width=600, height=236, background="#f1f5f9", highlightthickness=0)
    overlay.pack(fill="x")
    _draw_overlay(overlay, changes, overlay.winfo_reqwidth(), overlay.winfo_reqheight(), current.size, baseline.size)
    overlay.bind("<Configure>", lambda event: _draw_overlay(
        overlay, changes, event.width, event.height, current.size, baseline.size))
    if baseline.size != current.size:
        ttk.Label(frame, text=f"Board (mm)  {baseline.size} → {current.size}").pack(anchor="w")
    ttk.Label(frame, text="Dashed baseline for changed parts · Solid snapshot · Pad 1 markers",
              wraplength=520).pack(anchor="w", pady=(4, 8))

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

    findings = ttk.LabelFrame(frame, text="Placement geometry", padding=(8, 4), name="geometry")
    findings.pack(fill="x", pady=(8, 0))
    issues = compare_geometry(baseline, current)
    summary = "\n".join(f"{issue.status.capitalize()} — {issue.finding.message}" for issue in issues)
    ttk.Label(findings, text=summary or "Both placements fit without courtyard overlaps.",
              wraplength=560, justify="left").pack(anchor="w")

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
