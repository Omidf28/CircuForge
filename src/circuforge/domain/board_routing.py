"""Copper geometry and the original reference route, in mm."""

from dataclasses import dataclass
from typing import Literal

from circuforge.domain.board_placement import BoardLayout, placed_pads, reference_layout

Point = tuple[float, float]
TRACK_WIDTHS = (.20, .25, .30, .40, .50)
CLEARANCES = (.20, .25, .30, .40)
VIA_DIAMETERS = (.80, 1.00, 1.20)


@dataclass(frozen=True)
class RoutingRules:
    """Supported RC geometry in millimetres. Keep the drill and board edge fixed."""

    width_mm: float = .25
    clearance_mm: float = .25
    via_mm: float = .8
    allow_via: bool = True

    def __post_init__(self):
        for name, value, choices in (
            ("Track width", self.width_mm, TRACK_WIDTHS),
            ("Copper clearance", self.clearance_mm, CLEARANCES),
            ("Via diameter", self.via_mm, VIA_DIAMETERS),
        ):
            if type(value) not in (int, float) or value not in choices:
                raise ValueError(f"{name} must be one of {choices} mm")
        if type(self.allow_via) is not bool:
            raise ValueError("Via permission must be a boolean")


DEFAULT_RULES = RoutingRules()


@dataclass(frozen=True)
class Trace:
    key: str
    net: str
    start: Point
    end: Point
    width_mm: float = 0.25
    layer: Literal["F.Cu", "B.Cu"] = "F.Cu"


@dataclass(frozen=True)
class Via:
    net: str
    centre: Point
    diameter_mm: float = 0.8
    drill_mm: float = 0.4


# Each path connects numbered pads through zero or more fixed bends.
_REFERENCE_PATHS = (
    (("J1", 1), (), ("R1", 1)),
    (("J1", 2), ((17.3725, 11.54),), ("R1", 2)),
    (("R1", 2), ((20.95, 9.0),), ("C1", 1)),
    (("J1", 3), ((8.87, 15.95),), ("C1", 2)),
)


def supports_reference_route(layout: BoardLayout) -> bool:
    return set(layout.placements) == set(reference_layout().placements)


def reference_traces(layout: BoardLayout) -> tuple[Trace, ...]:
    if not supports_reference_route(layout):
        raise ValueError("Routed export requires the default reference footprint positions and angles")
    pads = {(part.ref, number): pad for part in layout.placements
            for number, pad in enumerate(placed_pads(part), 1)}
    traces = []
    for start_pin, bends, end_pin in _REFERENCE_PATHS:
        start, end = pads[start_pin], pads[end_pin]
        points = ((start.x_mm, start.y_mm), *bends, (end.x_mm, end.y_mm))
        for index, (a, b) in enumerate(zip(points, points[1:])):
            traces.append(Trace(f"track:{start_pin}:{end_pin}:{index}", start.net, a, b))
    return tuple(traces)
