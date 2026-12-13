"""Compare placements and geometry findings on the reference board."""

import csv
from dataclasses import dataclass
from decimal import Decimal
from io import StringIO
from pathlib import Path
from typing import Literal

from circuforge.artifacts import write_new_text
from circuforge.domain.board_placement import BoardLayout, GeometryFinding, Placement, geometry_findings


@dataclass(frozen=True)
class PlacementChange:
    baseline: Placement
    current: Placement

    @property
    def dx_mm(self) -> Decimal:
        return Decimal(str(self.current.x_mm)) - Decimal(str(self.baseline.x_mm))

    @property
    def dy_mm(self) -> Decimal:
        return Decimal(str(self.current.y_mm)) - Decimal(str(self.baseline.y_mm))

    @property
    def rotation_deg(self) -> int:
        clockwise = (self.current.rotation_deg - self.baseline.rotation_deg) % 360
        return clockwise if clockwise <= 180 else clockwise - 360


def compare_placements(baseline: BoardLayout, current: BoardLayout) -> tuple[PlacementChange, ...]:
    """Match the fixed reference parts by ID regardless of file order."""
    saved = {part.ref: part for part in baseline.placements}
    return tuple(PlacementChange(saved[part.ref], part) for part in current.placements)


@dataclass(frozen=True)
class GeometryChange:
    status: Literal["new", "resolved", "still present"]
    finding: GeometryFinding


def compare_geometry(baseline: BoardLayout, current: BoardLayout) -> tuple[GeometryChange, ...]:
    """Match findings by footprint IDs. A pair can still overlap after moving."""
    def index(layout):
        return {(tuple(sorted(f.refs)), f.keepout_bounds or ()): f
                for f in geometry_findings(layout)}

    before, after = index(baseline), index(current)
    return (
        *(GeometryChange("new", after[key]) for key in sorted(after.keys() - before.keys())),
        *(GeometryChange("resolved", before[key]) for key in sorted(before.keys() - after.keys())),
        *(GeometryChange("still present", after[key]) for key in sorted(before.keys() & after.keys())),
    )


def export_placement_comparison(changes: tuple[PlacementChange, ...], output: Path) -> None:
    """Write the comparison snapshot as a new UTF-8 CSV."""
    if output.suffix.lower() != ".csv":
        raise ValueError("Choose a destination with a .csv extension.")

    with StringIO(newline="") as buffer:
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow((
            "ref", "baseline_x_mm", "baseline_y_mm", "baseline_rotation_deg",
            "current_x_mm", "current_y_mm", "current_rotation_deg",
            "dx_mm", "dy_mm", "delta_rotation_deg",
        ))
        for change in changes:
            baseline, current = change.baseline, change.current
            writer.writerow((
                current.ref, baseline.x_mm, baseline.y_mm, baseline.rotation_deg,
                current.x_mm, current.y_mm, current.rotation_deg,
                format(change.dx_mm.normalize(), "f"), format(change.dy_mm.normalize(), "f"),
                change.rotation_deg,
            ))
        output = output.parent.resolve() / output.name
        write_new_text(output, buffer.getvalue(), temporary_prefix=".placement-comparison-")
