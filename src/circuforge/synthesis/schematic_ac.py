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


def can_sweep(sheet: Schematic) -> bool:
    """AC assumes the amplifier is in its linear region and its rails are fixed."""
    if any(p.ref[0] in "MTWSB" for p in sheet.parts):
        return False
    if not any(p.ref == "P1" for p in sheet.parts):
        return True
    # P1 may feed the op-amp supply pins only. Other DC-powered circuits
    # still need the nonlinear Transient or Meter templates.
    allowed = {p.pins[4] for p in sheet.parts if p.powered_amp}
    if not allowed:
        return False
    nets = sheet.nets()
    return {pin for pin, net in nets.items() if net == nets["P1.1"]} == allowed | {"P1.1"}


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
        if part.ref[0] in "TWSB":
            if not transient:
                raise ValueError("Use Transient or Meter for timers and controls")
            if part.ref.startswith("W"):
                value = float(part.value[:-1])/100
            else:
                value = 1. if part.value in ("Closed", "Pressed") else 1e9
            elements.append(Branch(part.ref, nodes, value))
            continue
        if part.ref == "P1" and not transient:
            if not can_sweep(sheet):
                raise ValueError("Use Transient for the +5 V supply")
            # All rail terminals are supply-only, so their AC perturbation
            # vanishes. Omit them from both SPICE and the independent solver.
            continue
        if part.powered_amp and not transient:
            nodes = nodes[:3]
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


def _timer(part: Branch, *, continuous: bool = False) -> tuple[str, ...]:
    """Ideal 555 divider, reset-dominant latch, output and discharge switch."""
    ref = part.ref
    gnd, trig, out, reset, cv, threshold, dis, vcc = part.nodes
    latch, state = f"cmp{ref}", f"q{ref}"
    # During a live reset ramp the 1000x comparator gain can amplify
    # roundoff enough to stall Newton iteration. Express the isolated
    # comparator output and its switch hysteresis on the same mV scale.
    # Pin thresholds and solver tolerances are unchanged.
    scale, hysteresis = ("0.001*", "0.0005") if continuous else ("", "0.5")
    # Control voltage sets the upper threshold. The lower is half of CV.
    # Hysteretic switch retains its state when neither comparator asserts.
    return (
        f"R{ref}top {vcc} {cv} 5k",
        f"R{ref}bot {cv} {gnd} 10k",
        f"B{ref}cmp {latch} 0 V={scale}min(1,max(-1,min(1000*(v({reset},{gnd})-0.7),"
        f"min(1e5*time-2,1000*(max(0,0.5*v({cv},{gnd})-v({trig},{gnd}))"
        f"-max(0,v({threshold},{cv})))))))",
        f".model latch{ref} SW(Ron=1 Roff=1e12 Vt=0 Vh={hysteresis})",
        f"S{ref}set {vcc} {state} {latch} 0 latch{ref} OFF",
        f"R{ref}pull {state} {gnd} 1Meg",
        f".model drive{ref} SW(Ron=5 Roff=1e10 Vt=2.5 Vh=0.1)",
        f"S{ref}high {vcc} {out} {state} {gnd} drive{ref}",
        f"S{ref}low {out} {gnd} {vcc} {state} drive{ref}",
        f"S{ref}dis {dis} {gnd} {vcc} {state} drive{ref}",
    )


def _powered_amplifier(part: Branch) -> tuple[str, ...]:
    """Single-pole op amp with rail clamps and an ideal class-B output stage."""
    ref = part.ref
    plus, minus, out, low, high = part.nodes
    pole = f"p{ref}"
    limit = f"min(max(v({pole}),v({low})),v({high}))"
    # The pole only drives controlled sources. A pF-scale compensation
    # capacitor avoids excessive charge-driven steps in long LED captures,
    # with the same 10 Hz pole and unchanged solver tolerances.
    resistance = 1e10
    capacitance = 1 / (2 * math.pi * 10 * resistance)
    # Feedback of the clipping error keeps the pole from winding up when
    # overdriven. Within the rails the gain and pole match the AC template.
    # The output returns to V−. Sourced current is drawn from V+ instead,
    # with no quiescent draw, finite output impedance or current limiting.
    return (
        f"B{ref}gain g{ref} 0 V=100000*(v({plus},{minus})+({limit}-v({pole})))",
        f"R{ref}p g{ref} {pole} {resistance:.17g}",
        f"C{ref}p {pole} 0 {capacitance:.17g}",
        f"B{ref}out x{ref} {low} V={limit}-v({low})",
        f"V{ref}s x{ref} {out} 0",
        f"B{ref}rail {high} {low} I=max(0,i(V{ref}s))",
    )


def track_resistances(fraction: float) -> tuple[float, float]:
    """100 kΩ linear track with finite contacts at both stops."""
    left = max(1., min(99999., 100000*fraction))
    return left, 100000-left


def component_lines(elements: tuple[Branch, ...], *, contact_ramp: float | None = None) -> list[str]:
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
        if part.kind == "T":
            lines.extend(_timer(part, continuous=contact_ramp is not None))
        elif part.kind == "W":
            a, w, b = part.nodes
            left, right = track_resistances(part.value)
            lines.extend((f"R{ref}a {a} {w} {left:.12g}", f"R{ref}b {w} {b} {right:.12g}"))
        elif part.kind in "SB" and contact_ramp is not None:
            # An ideal resistance jump at a paused solution can abort the
            # comparator's next timestep. Slew log(R) between 1 Ω and 1 GΩ.
            # The command and timestamp sources have no galvanic connection
            # to the measured circuit. Consecutive updates are a frame apart.
            command, stamp = f"cmd{ref}", f"stamp{ref}"
            remaining = f"min(1,max(0,1-(time-v({stamp}))/{contact_ramp:.15g}))"
            state = f"v({command})+(1-2*v({command}))*{remaining}"
            lines.extend((f"Vc{ref} {command} 0 {int(part.value > 1)}",
                          f"Vt{ref} {stamp} 0 -1",
                          f"R{ref} {nodes} R=exp({math.log(1e9):.16g}*({state}))"))
        elif part.kind in "SB":
            lines.append(f"R{ref} {nodes} {part.value:.12g}")
        elif part.kind == "P":
            lines.append(f"Vrail {nodes} 0 DC 5")
        elif part.kind == "U" and len(part.nodes) == 5:
            lines.extend(_powered_amplifier(part))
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
