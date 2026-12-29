"""Fixed AC template for a validated component drawing. No SPICE text inputs."""
from dataclasses import dataclass
import math

from circuforge.domain.schematic import Schematic
from circuforge.domain.diodes import DIODES
from circuforge.domain.specs import Sweep


SWEEP = Sweep(points_per_decade=200)
_SCALE = {"k": 1e3, "M": 1e6, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12}


@dataclass(frozen=True)
class Branch:
    ref: str
    nodes: tuple[str, ...]
    value: float | None = None
    diode: str = "Silicon"
    p_type: bool = False

    @property
    def kind(self) -> str:
        return self.ref[0]


def branches(sheet: Schematic, *, transient: bool = False) -> tuple[Branch, ...]:
    # Revalidate even if a caller bypassed Pydantic via model_copy/update.
    sheet = Schematic.model_validate(sheet.model_dump())
    nets = sheet.nets()
    names = {"VIN": "in", "VOUT": "out", "GND": "0"}
    elements = []
    for part in sorted(sheet.parts, key=lambda p: p.ref):
        if part.ref == "J1":
            continue
        nodes = tuple(names.get(nets[pin], nets[pin]) for pin in part.pins)
        if part.ref == "P1" and not transient:
            raise ValueError("Use Transient for the +5 V supply")
        if part.ref[0] == "D":
            elements.append(Branch(part.ref, nodes, diode=part.value))
            continue
        if part.ref[0] == "M" and not transient:
            raise ValueError("Use Transient or Meter for MOSFET circuits")
        if part.ref[0] in "QM":
            elements.append(Branch(part.ref, nodes, p_type=part.value in ("PNP", "PMOS")))
            continue
        if part.ref[0] in "UP":
            elements.append(Branch(part.ref, nodes))
            continue
        suffix = part.value[-1]
        value = (float(part.value[:-1]) * _SCALE[suffix]
                 if suffix in _SCALE else float(part.value))
        if part.ref.startswith("R") and not 1e-3 <= value <= 1e12:
            raise ValueError(f"{part.ref} must be between 1 mΩ and 1 TΩ")
        if part.ref.startswith("C") and not 1e-15 <= value <= 1:
            raise ValueError(f"{part.ref} must be between 1 fF and 1 F")
        if part.ref.startswith("L") and not 1e-9 <= value <= 100:
            raise ValueError(f"{part.ref} must be between 1 nH and 100 H")
        elements.append(Branch(part.ref, nodes, value))

    # Ground is a fixed potential, never a signal path from VIN to VOUT.
    fixed = {"0"} | {e.nodes[0] for e in elements if e.kind == "P"}
    reached = {"in"}
    for _ in elements:
        for item in elements:
            if reached.intersection(item.nodes):
                reached.update(set(item.nodes) - fixed)
    if "out" not in reached:
        raise ValueError("No signal path from VIN to VOUT without passing through GND")
    return tuple(elements)


def component_lines(elements: tuple[Branch, ...]) -> list[str]:
    lines = []
    kinds = {part.kind for part in elements}
    used = {part.diode for part in elements if part.kind == "D"}
    for name, model in DIODES.items():
        if name in used:
            bv = f" BV={model.breakdown_v:g} IBV=1m" if model.breakdown_v else ""
            lines.append(f".model {model.spice_id} D(IS={model.saturation_a:g} N={model.ideality:g}{bv})")
    devices = {(p.kind, p.p_type) for p in elements}
    for positive in (False, True):
        if ("Q", positive) in devices:
            name = "PNP" if positive else "NPN"
            lines.append(f".model CF{name} {name}(IS=1e-14 BF=100 BR=1)")
        if ("M", positive) in devices:
            name = "PMOS" if positive else "NMOS"
            threshold = -1.5 if positive else 1.5
            lines.append(f".model CF{name} {name}(LEVEL=1 VTO={threshold} KP=20m LAMBDA=0.01)")
    for part in elements:
        ref = part.ref
        nodes = " ".join(part.nodes)
        if part.kind == "P":
            lines.append(f"Vrail {nodes} 0 DC 5")
        elif part.kind == "U":
            plus, minus, out = part.nodes
            # 100 dB open loop, 10 Hz pole, ideal output buffer.
            lines.extend((f"E{ref}gain g{ref} 0 {plus} {minus} 100000",
                          f"R{ref}p g{ref} p{ref} 1000",
                          f"C{ref}p p{ref} 0 {1 / (20000 * math.pi):.17g}",
                          f"E{ref}out {out} 0 p{ref} 0 1"))
        elif part.kind == "D":
            lines.append(f"{ref} {nodes} {DIODES[part.diode].spice_id}")
        elif part.kind == "Q":
            lines.append(f"{ref} {nodes} {'CFPNP' if part.p_type else 'CFNPN'}")
        elif part.kind == "M":
            # Bulk is tied to source, including on the instrumented path.
            name = "CFPMOS" if part.p_type else "CFNMOS"
            lines.append(f"{ref} {nodes} {part.nodes[2]} {name} W=10u L=1u")
        else:
            lines.append(f"{ref} {nodes} {part.value:.17g}")
    if kinds.intersection({'D', 'Q', 'M'}):
        lines.append(".options temp=27 tnom=27 reltol=1e-9 abstol=1e-15 vntol=1e-10")
    return lines


def schematic_netlist(sheet: Schematic) -> str:
    elements = branches(sheet)
    lines = ["CircuForge schematic AC", f"V1 in 0 DC {sheet.bias_v:g} AC 1"]
    lines.extend(component_lines(elements))
    lines.extend((".options numdgt=15 width=200",
                  f".ac dec {SWEEP.points_per_decade} {SWEEP.start_hz:g} {SWEEP.stop_hz:g}",
                  ".print ac vr(out) vi(out)", ".end"))
    return "\n".join(lines) + "\n"
