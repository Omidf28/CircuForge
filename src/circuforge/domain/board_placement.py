"""Geometry and persistence for the two-layer reference RC placement."""

from dataclasses import asdict, dataclass
from itertools import combinations
import json
from pathlib import Path
from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import Field, model_validator

from circuforge.artifacts import write_new_text
from circuforge.domain.routing_rules import DEFAULT_RULES, RoutingRules
from circuforge.domain.specs import Model

BOARD_WIDTH_MM, BOARD_HEIGHT_MM = 40.0, 25.0
BOARD_LAYERS = 2
MAX_LAYOUT_BYTES = 16 * 1024
Ref = Literal["R1", "C1", "J1"]
Rotation = Literal[0, 90, 180, 270]
Coordinate = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1000, le=1000)]
Bounds = tuple[float, float, float, float]


@dataclass(frozen=True)
class Pad:
    net: str
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    drill_mm: float = 0.0


@dataclass(frozen=True)
class Footprint:
    library_id: str
    courtyard: Bounds
    pads: tuple[Pad, ...]


@dataclass(frozen=True)
class GeometryFinding:
    refs: tuple[Ref, ...]
    message: str
    overlap: Bounds | None = None


# Courtyard extents and pad coordinates from the pinned KiCad library in docs/BOARD_PLACEMENT.md.
FOOTPRINTS = MappingProxyType({
    "R1": Footprint("Resistor_SMD:R_0805_2012Metric", (-1.68, -.95, 1.68, .95),
                    (Pad("VIN", -.9125, 0, 1.025, 1.4), Pad("VOUT", .9125, 0, 1.025, 1.4))),
    "C1": Footprint("Capacitor_SMD:C_0805_2012Metric", (-1.7, -.98, 1.7, .98),
                    (Pad("VOUT", -.95, 0, 1, 1.45), Pad("GND", .95, 0, 1, 1.45))),
    "J1": Footprint("Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", (-1.8, -1.8, 1.8, 6.85),
                    (Pad("VIN", 0, 0, 1.7, 1.7, 1), Pad("VOUT", 0, 2.54, 1.7, 1.7, 1),
                     Pad("GND", 0, 5.08, 1.7, 1.7, 1))),
})


class Placement(Model):
    ref: Ref
    x_mm: Coordinate
    y_mm: Coordinate
    rotation_deg: Rotation = 0

    @model_validator(mode="before")
    @classmethod
    def integer_rotation(cls, data):
        if isinstance(data, dict) and "rotation_deg" in data and type(data["rotation_deg"]) is not int:
            raise ValueError("Rotation must be an integer number of degrees")
        return data


class BoardLayout(Model):
    schema_version: Literal["circuforge-rc-board-v1"] = "circuforge-rc-board-v1"
    design: Literal["reference-rc-lowpass"] = "reference-rc-lowpass"
    placements: Annotated[tuple[Placement, ...], Field(min_length=3, max_length=3)]

    @model_validator(mode="after")
    def complete_design(self):
        if {placement.ref for placement in self.placements} != FOOTPRINTS.keys():
            raise ValueError("The reference board requires exactly one R1, C1 and J1")
        return self

    def place(self, replacement: Placement) -> "BoardLayout":
        return BoardLayout(placements=tuple(
            replacement if part.ref == replacement.ref else part for part in self.placements
        ))


def reference_layout() -> BoardLayout:
    return BoardLayout(placements=(
        Placement(ref="J1", x_mm=7, y_mm=9),
        Placement(ref="R1", x_mm=19, y_mm=9),
        Placement(ref="C1", x_mm=26, y_mm=15, rotation_deg=90),
    ))


@dataclass(frozen=True)
class BoardDocument:
    layout: BoardLayout
    rules: RoutingRules = DEFAULT_RULES


def _unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field in board layout")
    return result


def load_board_document(path: Path) -> BoardDocument:
    """Read placement-only v1 or a v2 layout with all four explicit routing values."""
    with path.open("rb") as stream:
        data = stream.read(MAX_LAYOUT_BYTES + 1)
    if len(data) > MAX_LAYOUT_BYTES:
        raise ValueError("Board layout exceeds the input size limit")
    try:
        raw = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_fields)
    except RecursionError as exc:
        raise ValueError("Board layout is nested too deeply") from exc
    rules = DEFAULT_RULES
    if isinstance(raw, dict) and raw.get("schema_version") == "circuforge-rc-board-v2":
        values = raw.pop("routing", None)
        if not isinstance(values, dict) or values.keys() != asdict(DEFAULT_RULES).keys():
            raise ValueError("Expected exactly four routing settings in the v2 layout")
        rules = RoutingRules(**values)
        raw["schema_version"] = "circuforge-rc-board-v1"
    return BoardDocument(BoardLayout.model_validate(raw), rules)


def load_layout(path: Path) -> BoardLayout:
    return load_board_document(path).layout


def save_layout(layout: BoardLayout, path: Path, *, rules: RoutingRules = DEFAULT_RULES) -> None:
    destination = path.parent.resolve() / path.name
    if rules == DEFAULT_RULES:
        content = layout.model_dump_json(indent=2)
    else:
        document = layout.model_dump(mode="json")
        document.update(schema_version="circuforge-rc-board-v2", routing=asdict(rules))
        content = json.dumps(document, indent=2, allow_nan=False)
    write_new_text(destination, content + "\n", temporary_prefix=".circuforge-placement-")


def _point(part: Placement, x: float, y: float) -> tuple[float, float]:
    # Screen/board Y increases downwards, so positive rotation is clockwise.
    dx, dy = ((x, y), (-y, x), (-x, -y), (y, -x))[part.rotation_deg // 90]
    return part.x_mm + dx, part.y_mm + dy


def courtyard(part: Placement) -> Bounds:
    x1, y1, x2, y2 = FOOTPRINTS[part.ref].courtyard
    a, b = _point(part, x1, y1), _point(part, x2, y2)
    return min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])


def placed_pads(part: Placement) -> tuple[Pad, ...]:
    pads = []
    for pad in FOOTPRINTS[part.ref].pads:
        width, height = pad.width_mm, pad.height_mm
        if part.rotation_deg in (90, 270):
            width, height = height, width
        pads.append(Pad(pad.net, *_point(part, pad.x_mm, pad.y_mm), width, height, pad.drill_mm))
    return tuple(pads)


def geometry_findings(layout: BoardLayout) -> tuple[GeometryFinding, ...]:
    boxes = [(part.ref, courtyard(part)) for part in layout.placements]
    findings = [
        GeometryFinding((ref,), f"{ref} extends outside the board")
        for ref, (x1, y1, x2, y2) in boxes
        if not (0 <= x1 <= x2 <= BOARD_WIDTH_MM and 0 <= y1 <= y2 <= BOARD_HEIGHT_MM)
    ]
    for (left, a), (right, b) in combinations(boxes, 2):
        x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
        if x1 < x2 and y1 < y2:
            findings.append(GeometryFinding((left, right), f"{left} overlaps {right}", (x1, y1, x2, y2)))
    return tuple(findings)


def geometry_issues(layout: BoardLayout) -> tuple[str, ...]:
    return tuple(finding.message for finding in geometry_findings(layout))
