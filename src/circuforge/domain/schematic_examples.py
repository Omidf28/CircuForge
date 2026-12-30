"""Small editable circuits for the generic AC models."""
from circuforge.domain.schematic import Schematic, two_stage


def diode_clamp() -> Schematic:
    sheet = Schematic().add("J", (0, 1)).add("R", (2, 0)).add("D", (3, 2))
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "R1.1"), ("R1.2", "J1.2"), ("J1.2", "D1.1"), ("D1.2", "J1.3")))


def rl_lowpass() -> Schematic:
    sheet = Schematic().add("J", (0, 1)).add("L", (2, 0)).add("R", (3, 2))
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "L1.1"), ("L1.2", "J1.2"), ("J1.2", "R1.1"), ("R1.2", "J1.3")))


def emitter_follower() -> Schematic:
    sheet = Schematic().add("J", (0, 1)).add("R", (1, 1)).add("Q", (3, 1)).add("R", (3, 3))
    sheet = sheet.edit("R1", value="10k")
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "R1.1"), ("R1.1", "Q1.1"), ("R1.2", "Q1.2"),
        ("Q1.3", "J1.2"), ("Q1.3", "R2.1"), ("R2.2", "J1.3")))


def noninverting_amp() -> Schematic:
    sheet = Schematic().add("J", (0, 1)).add("U", (2, 1)).add("R", (1, 3)).add("R", (3, 3))
    sheet = sheet.edit("R2", value="9k")
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "U1.1"), ("U1.3", "J1.2"), ("U1.3", "R2.2"),
        ("R2.1", "U1.2"), ("U1.2", "R1.2"), ("R1.1", "J1.3")))


def powered_amp(package: str = "Op amp DIP-8") -> Schematic:
    """Unity-gain single-supply buffer with a 10 kΩ load."""
    sheet = Schematic().add("J", (0, 1)).add("U", (2, 1)).add("P", (2, 0)).add("R", (3, 2))
    sheet = sheet.edit("U1", value=package).edit("R1", value="10k")
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "U1.1"), ("U1.2", "U1.3"), ("U1.3", "J1.2"),
        ("J1.2", "R1.1"), ("R1.2", "J1.3"), ("U1.4", "J1.3"), ("U1.5", "P1.1")))


def half_wave() -> Schematic:
    sheet = Schematic().add("J", (0, 1)).add("D", (2, 0)).add("R", (3, 2))
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "D1.1"), ("D1.2", "J1.2"), ("J1.2", "R1.1"), ("J1.3", "R1.2")))


def npn_switch() -> Schematic:
    sheet = emitter_follower().add("P", (1, 0))
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "R1.1"), ("R1.2", "Q1.2"), ("Q1.3", "J1.3"),
        ("P1.1", "R2.1"), ("R2.2", "Q1.1"), ("Q1.1", "J1.2")))


def zener_clamp() -> Schematic:
    sheet = diode_clamp().edit("D1", value="Zener 3.3V")
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "R1.1"), ("R1.2", "J1.2"), ("J1.2", "D1.2"), ("D1.1", "J1.3")))


def alternating_leds() -> Schematic:
    sheet = diode_clamp().edit("D1", value="Red LED").add("D", (1, 2))
    sheet = sheet.edit("D2", value="Blue LED")
    return sheet.connect("D2.1", "J1.3").connect("D2.2", "J1.2")


def pnp_switch() -> Schematic:
    sheet = npn_switch().edit("Q1", value="PNP")
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "R1.1"), ("R1.2", "Q1.2"), ("Q1.3", "P1.1"),
        ("J1.3", "R2.1"), ("R2.2", "Q1.1"), ("Q1.1", "J1.2")))


def mos_switch(p_channel=False) -> Schematic:
    sheet = Schematic().add("J", (0, 1)).add("M", (2, 1)).add("P", (1, 0)).add("R", (3, 2))
    source, load = ("P1.1", "J1.3") if p_channel else ("J1.3", "P1.1")
    if p_channel:
        sheet = sheet.edit("M1", value="PMOS")
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "M1.2"), ("M1.3", source), ("M1.1", "J1.2"),
        ("M1.1", "R1.1"), ("R1.2", load)))


def resistor_overload() -> Schematic:
    sheet = Schematic().add("J", (0, 1)).add("R", (1, 0)).add("R", (3, 0))
    sheet = sheet.edit("R1", value="10").edit("R2", value="10")
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "R1.1"), ("R1.2", "R2.1"), ("J1.2", "R2.1"), ("J1.3", "R2.2")))


def led_flasher() -> Schematic:
    """5 V astable. The switch enables RESET, the push button pulls it low."""
    s = Schematic()
    for kind, col, row in (("J",0,2), ("P",0,0), ("T",2,2), ("R",3,0), ("R",4,1),
                           ("W",3,1), ("C",3,3), ("C",1,3), ("R",4,2), ("D",4,3),
                           ("S",1,0), ("B",1,2), ("R",1,1), ("R",2,3), ("R",0,3)):
        s = s.add(kind, (col, row))
    for ref, value in (("R1","10k"), ("R2","10k"), ("C1","10u"), ("C2","10n"),
                       ("D1","Red LED"), ("R5","10k"), ("R6","100M")):
        s = s.edit(ref, value=value)
    groups = (("P1.1","T1.8","R1.1","S1.1"), ("R1.2","T1.7","R2.1"),
              ("R2.2","W1.1"), ("W1.2","W1.3","T1.2","T1.6","C1.1"),
              ("T1.5","C2.1"), ("T1.3","J1.2","R3.1"), ("R3.2","D1.1"),
              ("S1.2","R4.1"), ("R4.2","T1.4","B1.1","R5.1","R6.2"),
              ("J1.1","R6.1"), ("J1.3","T1.1","C1.2","C2.2","D1.2","B1.2","R5.2"))
    wires = tuple((a, b) for group in groups for a, b in zip(group, group[1:]))
    return Schematic(parts=s.parts, wires=wires)


EXAMPLES = {"Two-stage RC": two_stage, "NE555 LED flasher": led_flasher,
            "Diode clamp": diode_clamp, "RL low-pass": rl_lowpass,
            "NPN follower": emitter_follower, "Op amp ×10": noninverting_amp, "5 V buffer": powered_amp,
            "Half-wave rectifier": half_wave, "NPN switch": npn_switch,
            "Resistor overload": resistor_overload, "Zener clamp": zener_clamp,
            "Alternating LEDs": alternating_leds, "PNP switch": pnp_switch,
            "NMOS switch": mos_switch, "PMOS switch": lambda: mos_switch(True)}
