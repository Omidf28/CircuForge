"""Fixed AC template for a validated passive drawing. No SPICE text inputs."""
from dataclasses import dataclass

from circuforge.domain.schematic import Schematic
from circuforge.domain.specs import Sweep


SWEEP = Sweep(points_per_decade=200)
_SCALE = {"k": 1e3, "M": 1e6, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12}


@dataclass(frozen=True)
class Branch:
    ref: str
    a: str
    b: str
    value: float


def branches(sheet: Schematic) -> tuple[Branch, ...]:
    # Revalidate even if a caller bypassed Pydantic via model_copy/update.
    sheet = Schematic.model_validate(sheet.model_dump())
    nets = sheet.nets()
    names = {"VIN": "in", "VOUT": "out", "GND": "0"}
    elements = []
    for part in sorted(sheet.parts, key=lambda p: p.ref):
        if part.ref == "J1":
            continue
        suffix = part.value[-1]
        value = (float(part.value[:-1]) * _SCALE[suffix]
                 if suffix in _SCALE else float(part.value))
        if part.ref.startswith("R") and not 1e-3 <= value <= 1e12:
            raise ValueError(f"{part.ref} must be between 1 mΩ and 1 TΩ")
        if part.ref.startswith("C") and not 1e-15 <= value <= 1:
            raise ValueError(f"{part.ref} must be between 1 fF and 1 F")
        a, b = (names.get(nets[pin], nets[pin]) for pin in part.pins)
        elements.append(Branch(part.ref, a, b, value))

    # Ground is a fixed potential, never a signal path from VIN to VOUT.
    reached = {"in"}
    for _ in elements:
        for item in elements:
            if item.a in reached or item.b in reached:
                reached.update({item.a, item.b} - {"0"})
    if "out" not in reached:
        raise ValueError("No signal path from VIN to VOUT without passing through GND")
    return tuple(elements)


def schematic_netlist(sheet: Schematic) -> str:
    lines = ["CircuForge passive schematic AC", "V1 in 0 DC 0 AC 1"]
    lines.extend(f"{e.ref} {e.a} {e.b} {e.value:.17g}" for e in branches(sheet))
    lines.extend((".options numdgt=15 width=200",
                  f".ac dec {SWEEP.points_per_decade} {SWEEP.start_hz:g} {SWEEP.stop_hz:g}",
                  ".print ac vr(out) vi(out)", ".end"))
    return "\n".join(lines) + "\n"
