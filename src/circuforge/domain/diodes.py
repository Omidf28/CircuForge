"""Illustrative two-terminal junctions at 27 °C, independent of vendor data."""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class DiodeModel:
    spice_id: str
    saturation_a: float
    ideality: float


DIODES = MappingProxyType({
    "Silicon": DiodeModel("CFSI", 1e-14, 1),
    "Schottky": DiodeModel("CFSCH", 1e-7, 1.1),
    "Red LED": DiodeModel("CFRED", 1e-18, 2),
})
