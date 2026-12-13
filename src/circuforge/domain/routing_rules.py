"""Supported RC routing dimensions and built-in profiles."""

from dataclasses import dataclass
from types import MappingProxyType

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

PROFILES = MappingProxyType({
    "Default": DEFAULT_RULES,
    "Wide front only": RoutingRules(width_mm=.50, clearance_mm=.40, allow_via=False),
    "Narrow with via": RoutingRules(width_mm=.20, via_mm=1.20),
})
