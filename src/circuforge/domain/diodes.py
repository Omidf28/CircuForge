"""Illustrative two-terminal junctions at 27 °C, independent of vendor data."""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class DiodeModel:
    spice_id: str
    saturation_a: float
    ideality: float
    color: str | None = None
    breakdown_v: float | None = None


DIODES = MappingProxyType({
    "Silicon": DiodeModel("CFSI", 1e-14, 1),
    "Schottky": DiodeModel("CFSCH", 1e-7, 1.1),
    "Red LED": DiodeModel("CFRED", 1e-18, 2, "#ff4141"),
    "Orange LED": DiodeModel("CFORANGE", 1e-19, 2, "#ff8a26"),
    "Yellow LED": DiodeModel("CFYELLOW", 1e-20, 2, "#ffe245"),
    "Green LED": DiodeModel("CFGREEN", 1e-21, 2, "#4af080"),
    "Blue LED": DiodeModel("CFBLUE", 1e-27, 2, "#469aff"),
    "White LED": DiodeModel("CFWHITE", 1e-28, 2, "#f6fbff"),
    "Zener 3.3V": DiodeModel("CFZ33", 1e-14, 1, breakdown_v=3.3),
    "Zener 5.1V": DiodeModel("CFZ51", 1e-14, 1, breakdown_v=5.1),
})


def led_refs(sheet):
    return tuple(sorted(p.ref for p in sheet.parts
                        if p.ref.startswith("D") and DIODES[p.value].color))
