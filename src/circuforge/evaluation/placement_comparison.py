"""Compare component origins and orientations on the reference board."""

from dataclasses import dataclass
from decimal import Decimal

from circuforge.domain.board_placement import BoardLayout, Placement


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
