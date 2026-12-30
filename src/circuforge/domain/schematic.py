"""Small typed schematics. Only explicit pin pairs create connections."""
from pathlib import Path
import re
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from circuforge.artifacts import write_new_text
from circuforge.domain.board_placement import BoardSize, PackagePlacement, Placement, Rotation, courtyard
from circuforge.domain.specs import Model
from circuforge.domain.diodes import DIODES

COLS, ROWS, PITCH_MM = 5, 4, 14
DRAW_COLS, DRAW_ROWS, MAX_PARTS = 10, 8, 32
BOARD_CAPACITY = COLS * ROWS
BOARD = BoardSize(width_mm=COLS * PITCH_MM, height_mm=ROWS * PITCH_MM)
PCB_KINDS = "JRCLDQMP"
OP_AMPS = ("Op amp", "Op amp DIP-8", "Op amp SOIC-8")
AMP_PACKAGES = {"Op amp DIP-8": "DIP8", "Op amp SOIC-8": "SOIC8"}
PORTS = {"J1.1": "VIN", "J1.2": "VOUT", "J1.3": "GND"}
DEFAULTS = {"J": "Signal ports", "R": "1k", "C": "100n", "L": "10m",
            "D": "Silicon", "Q": "NPN", "M": "NMOS", "U": "Op amp", "P": "+5 V",
            "T": "NE555", "W": "40%", "S": "Closed", "B": "Released"}
CONTROLS = {"S": ("Open", "Closed"), "B": ("Released", "Pressed"),
            "W": tuple(f"{i}%" for i in range(101))}
TRANSISTORS = {"Q": ("NPN", "PNP"), "M": ("NMOS", "PMOS")}
TERMINALS = {"P": ("+5 V",), "D": ("A", "K"), "Q": ("C", "B", "E"),
             "M": ("D", "G", "S"), "U": ("+", "−", "OUT"),
             "T": ("GND", "TRIG", "OUT", "RST", "CV", "THR", "DIS", "VCC"),
             "W": ("A", "W", "B")}
Wire = tuple[str, str]
Cell = tuple[int, int]


class Pose(Model):
    """Front-side anchor, in millimetres. Angles run clockwise from the top."""
    x_mm: float = Field(strict=True, ge=0, le=BOARD.width_mm, multiple_of=.001)
    y_mm: float = Field(strict=True, ge=0, le=BOARD.height_mm, multiple_of=.001)
    rotation_deg: Rotation = 0

    @field_validator("rotation_deg", mode="before")
    @classmethod
    def integer_angle(cls, value):
        if type(value) is not int:
            raise ValueError("Rotation requires a whole number of degrees")
        return value


class Symbol(Model):
    ref: Annotated[str, Field(pattern=r"^(J1|P1|[RCLDQMUTWSB]([1-9]|1[0-9]))$")]
    value: Annotated[str, Field(max_length=16)]
    col: Annotated[int, Field(strict=True, ge=0, lt=DRAW_COLS)]
    row: Annotated[int, Field(strict=True, ge=0, lt=DRAW_ROWS)]
    pcb: Pose | None = None
    # Clockwise quarter turns on the drawing only. Omit unrotated symbols on disk.
    turns: Annotated[int, Field(strict=True, ge=1, le=3)] | None = None

    @model_validator(mode="after")
    def check_value(self) -> Self:
        kind = self.ref[0]
        if not self.supports_pcb and self.pcb is not None:
            raise ValueError("Simulation models have no PCB footprint")
        if kind == "D":
            if self.value not in DIODES:
                raise ValueError("Choose a built-in diode model")
        elif kind in TRANSISTORS:
            if self.value not in TRANSISTORS[kind]:
                raise ValueError("Choose a built-in transistor model")
        elif kind == "U":
            if self.value not in OP_AMPS:
                raise ValueError("Choose a built-in op amp model")
        elif kind in CONTROLS:
            if self.value not in CONTROLS[kind]:
                raise ValueError("Select a valid wiper position or contact state")
        elif kind in "JPT":
            if self.value != DEFAULTS[kind]:
                raise ValueError(f"{self.ref} requires the built-in {DEFAULTS[kind]} model")
        else:
            suffix = r"[kM]?" if self.ref.startswith("R") else r"[pnum]?"
            if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?" + suffix, self.value) or not re.search("[1-9]", self.value):
                raise ValueError("Use positive values in ohms (1k, 2.2M) farads (100n) or henries (10m)")
        return self

    @property
    def powered_amp(self) -> bool:
        return self.ref.startswith("U") and self.value in AMP_PACKAGES

    @property
    def supports_pcb(self) -> bool:
        return self.ref[0] in PCB_KINDS or self.powered_amp

    @property
    def terminals(self) -> tuple[str, ...]:
        if self.ref == "J1":
            return tuple(PORTS.values())
        if self.powered_amp:
            return (*TERMINALS["U"], "V−", "V+")
        return TERMINALS.get(self.ref[0], ("1", "2"))

    @property
    def pins(self) -> tuple[str, ...]:
        return tuple(f"{self.ref}.{i+1}" for i in range(len(self.terminals)))

    @property
    def pad_pins(self) -> tuple[str | None, ...]:
        """Logical node per physical pad, including isolated pads on single op amps."""
        if self.powered_amp:
            plus, minus, out, low, high = self.pins
            return None, minus, plus, low, None, out, high, None
        return self.pins

    @property
    def cell(self) -> Cell:
        return self.col, self.row

    @property
    def position_mm(self) -> tuple[float, float]:
        if self.pcb is not None:
            return self.pcb.x_mm, self.pcb.y_mm
        # One 14 mm cell per footprint, with the header centred on pad 2.
        return ((self.col + .5) * PITCH_MM,
                (self.row + .5) * PITCH_MM - (2.54 if self.ref == "J1" else 0))

    def moved(self, cell: Cell) -> Self:
        pose = self.pcb
        if (not pose and self.supports_pcb and self.col < COLS and self.row < ROWS
                and (cell[0] >= COLS or cell[1] >= ROWS)):
            x, y = self.position_mm
            pose = Pose(x_mm=x, y_mm=y)
        return Symbol(ref=self.ref, value=self.value, turns=self.turns, pcb=pose,
                      col=cell[0], row=cell[1])

    @property
    def footprint(self) -> Placement:
        """Geometry template only. Electrical identity comes from ref and pins."""
        if not self.supports_pcb:
            raise ValueError(f"{self.ref} is simulation only")
        x, y = self.position_mm
        key = self.ref[0] + "1"
        if self.powered_amp:
            key = AMP_PACKAGES[self.value]
        elif key == "D1" and DIODES[self.value].color:
            key = "LED1"
        cls = Placement if key in ("J1", "R1", "C1") else PackagePlacement
        return cls(ref=key, x_mm=x, y_mm=y,
                   rotation_deg=self.pcb.rotation_deg if self.pcb else 0)


class WireStyle(Model):
    wire: Wire
    lane: int | None = Field(default=None, strict=True, ge=0, le=DRAW_ROWS)
    label: str | None = Field(default=None, pattern=r"^[\p{L}_][\p{L}\p{N}_-]{0,15}$")


class Schematic(Model):
    styles: tuple[WireStyle, ...] | None = Field(default=None, max_length=64)

    def connected_wires(self, wire: Wire) -> set[Wire]:
        pins = set(wire)
        while True:
            previous = len(pins)
            for a, b in self.wires:
                if a in pins or b in pins:
                    pins.update((a, b))
            if len(pins) == previous:
                return {edge for edge in self.wires if edge[0] in pins}

    def layout(self, *, wire=None, lane=None, label=None, tidy=False) -> Self:
        styles = {item.wire: item for item in self.styles or ()}
        if tidy:
            styles = {key: WireStyle(wire=key, label=item.label)
                      for key, item in styles.items() if item.label}
        else:
            if wire not in self.wires:
                raise ValueError("Select a wire first")
            old = styles.get(wire, WireStyle(wire=wire))
            if label is not None:
                for key in self.connected_wires(wire):
                    if key in styles:
                        styles[key] = WireStyle(wire=key, lane=styles[key].lane)
                styles[wire] = WireStyle(wire=wire, lane=old.lane, label=label or None)
            else:
                styles[wire] = WireStyle(wire=wire, lane=lane, label=old.label)
        items = tuple(v for v in styles.values() if v.label or v.lane is not None)
        return type(self)(parts=self.parts, wires=self.wires, bias_mv=self.bias_mv, styles=items or None)

    schema_version: Literal["circuforge-passive-v1", "circuforge-models-v2"] = "circuforge-passive-v1"
    parts: tuple[Symbol, ...] = Field(default=(), max_length=MAX_PARTS)
    wires: tuple[Wire, ...] = Field(default=(), max_length=64)

    bias_mv: int | None = Field(default=None, strict=True, ge=0, le=1000, multiple_of=100)

    @property
    def supports_pcb(self) -> bool:
        return len(self.parts) <= BOARD_CAPACITY and all(p.supports_pcb for p in self.parts)

    @property
    def bias_v(self) -> float:
        """VIN operating point for small-signal AC analysis."""
        return (self.bias_mv or 0) / 1000

    def with_bias(self, millivolts: int) -> Self:
        if self.bias_mv is None:
            raise ValueError("DC bias requires a diode or transistor")
        return type(self)(styles=self.styles, parts=self.parts, wires=self.wires, bias_mv=millivolts)

    @model_validator(mode="after")
    def check_drawing(self) -> Self:
        if len({p.ref for p in self.parts}) != len(self.parts):
            raise ValueError("Duplicate reference. Use a single J1 header.")
        if len({p.cell for p in self.parts}) != len(self.parts):
            raise ValueError("That position is occupied")
        if self.supports_pcb and any(
                p.pcb is None and (p.col >= COLS or p.row >= ROWS) for p in self.parts):
            object.__setattr__(self, "parts", _assign_board_slots(self.parts))
        pins = {pin for p in self.parts for pin in p.pins}
        seen = set()
        for a, b in self.wires:
            if a not in pins or b not in pins or a == b:
                raise ValueError("Choose two distinct existing pins")
            key = frozenset((a, b))
            if key in seen:
                raise ValueError("These pins already have a wire")
            seen.add(key)
        if self.styles:
            marked = set()
            named = set()
            used = set()
            for style in self.styles:
                if style.wire not in self.wires or style.wire in marked:
                    raise ValueError("Unknown or duplicate wire style")
                marked.add(style.wire)
                if style.label:
                    if style.wire in named or style.label.casefold() in used:
                        raise ValueError("Use one unique label per network. Clear a label before merging.")
                    named.update(self.connected_wires(style.wire))
                    used.add(style.label.casefold())
        if any(p.ref[0] in "DQ" for p in self.parts):
            if self.bias_mv is None:
                object.__setattr__(self, "bias_mv", 1000)
        elif self.bias_mv is not None:
            raise ValueError("DC bias requires a diode or transistor")
        # Store the minimal format, retaining compatibility for all R/C drawings.
        passive = self.supports_pcb and all(p.ref[0] in "JRC" for p in self.parts)
        version = "circuforge-passive-v1" if passive else "circuforge-models-v2"
        object.__setattr__(self, "schema_version", version)
        return self

    def add(self, kind: str, cell: Cell) -> Self:
        if kind not in DEFAULTS:
            raise ValueError("Choose a component from the library")
        used = {p.ref for p in self.parts}
        ref = next((f"{kind}{i}" for i in range(1, 2 if kind in ("J", "P") else 20)
                    if f"{kind}{i}" not in used), None)
        if not ref:
            raise ValueError("Only one J1, one P1 and up to 19 parts per component type are supported")
        part = Symbol(ref=ref, value=DEFAULTS[kind],
                      col=cell[0], row=cell[1])
        return type(self)(styles=self.styles, parts=(*self.parts, part), wires=self.wires, bias_mv=self.bias_mv)

    def edit(self, ref: str, *, cell: Cell | None = None, value: str | None = None) -> Self:
        original = next((p for p in self.parts if p.ref == ref), None)
        if original is None:
            raise ValueError("Select an existing component")
        col, row = cell or original.cell
        part = original.moved((col, row))
        if value is not None:
            if original.powered_amp and value == OP_AMPS[0]:
                if any(set(wire).intersection(original.pins[3:]) for wire in self.wires):
                    raise ValueError("Disconnect both op amp supply pins before switching to the three-pin model")
                if original.pcb is not None:
                    raise ValueError("Use Follow schematic before removing the op amp package")
            part = Symbol(**{**part.model_dump(), "value": value})
        parts = tuple(part if p.ref == ref else p for p in self.parts)
        return type(self)(styles=self.styles, parts=parts, wires=self.wires, bias_mv=self.bias_mv)

    def placement_errors(self, only: str | None = None) -> tuple[str, ...]:
        if len(self.parts) > BOARD_CAPACITY:
            return ("Simulation only. This board supports up to 20 parts.",)
        if any(p.ref[0] in "TWSB" for p in self.parts):
            return ("Simulation only. Timer and controls are available in Test → Live controls.",)
        if not self.supports_pcb:
            return ("Simulation only. Select a DIP-8 or SOIC-8 op amp and wire V− to GND and V+ to P1.",)
        boxes = [(part.ref, courtyard(part.footprint)) for part in self.parts]
        issues = []
        for i, (ref, box) in enumerate(boxes):
            if only in (None, ref) and not BOARD.contains(box):
                issues.append(f"{ref} extends outside the board")
            x, y, right, bottom = box
            for other, (u, v, end, lower) in boxes[:i]:
                if only in (None, ref, other) and min(right, end) > max(x, u) + 1e-9 and (
                        min(bottom, lower) > max(y, v) + 1e-9):
                    issues.append(f"{ref} overlaps {other}")
        return tuple(issues)

    def place(self, ref: str, pose: Pose | None) -> Self:
        if not any(p.ref == ref for p in self.parts):
            raise ValueError("Unknown board component")
        parts = tuple(Symbol(**{**p.model_dump(), "pcb": pose}) if p.ref == ref else p for p in self.parts)
        updated = type(self)(styles=self.styles, parts=parts, wires=self.wires, bias_mv=self.bias_mv)
        if errors := updated.placement_errors(ref):
            raise ValueError(errors[0])
        return updated

    def connect(self, a: str, b: str) -> Self:
        return type(self)(styles=self.styles, parts=self.parts, wires=(*self.wires, (a, b)), bias_mv=self.bias_mv)

    def remove(self, item: str | Wire) -> Self:
        parts = tuple(p for p in self.parts if p.ref != item)
        pins = {pin for p in parts for pin in p.pins}
        wires = tuple(w for w in self.wires if w != item and pins.issuperset(w))
        bias = self.bias_mv if any(p.ref[0] in "DQ" for p in parts) else None
        styles = tuple(s for s in self.styles or () if s.wire in wires)
        return type(self)(styles=styles or None, parts=parts, wires=wires, bias_mv=bias)

    def nets(self) -> dict[str, str]:
        """Resolve transitive connections and reject unsafe or incomplete boards."""
        return self._resolve(partial=False)

    def check_connection(self, a: str, b: str) -> Self:
        """Reject hard conflicts even when other terminals are still unwired."""
        return self.connect(a, b).validate_draft()

    def validate_draft(self) -> Self:
        """Allow unfinished drawings but reject shorts and conflicting drivers."""
        self._resolve(partial=True)
        return self

    def _resolve(self, *, partial: bool) -> dict[str, str]:
        pins = {pin for part in self.parts for pin in part.pins}
        if not partial and not pins.issuperset(PORTS):
            raise ValueError("Add the J1 signal header")
        links = {pin: set() for pin in pins}
        for a, b in self.wires:
            links[a].add(b)
            links[b].add(a)
        result = {}
        count = 0
        for pin in sorted(pins):
            if pin in result:
                continue
            group = _reachable(links, pin)
            ports = sorted(group.intersection(PORTS))
            if len(ports) > 1:
                raise ValueError("Short between " + " and ".join(PORTS[p] for p in ports))
            if not partial and len(group) == 1:
                if any(p.powered_amp and pin in p.pins[3:] for p in self.parts):
                    raise ValueError("Connect op amp V− to J1.3 (GND) and V+ to P1 (+5 V)")
                raise ValueError(f"Connect {pin} before exporting")
            if not ports:
                count += 1
            name = PORTS[ports[0]] if ports else f"N{count}"
            result.update(dict.fromkeys(group, name))
        outputs = set()
        if "P1.1" in result:
            supply = result["P1.1"]
            if supply in PORTS.values():
                raise ValueError("Do not connect the +5 V supply directly to a signal port")
            outputs.add(supply)
        for part in self.parts:
            nodes = tuple(result[p] for p in part.pins)
            if part.ref.startswith("T"):
                ground, trigger, output, reset, control, threshold, discharge, high = nodes
                if (ground == high or high in PORTS.values() or ground == result.get("P1.1")
                        or (not partial and (ground != "GND" or high != result.get("P1.1")))):
                    raise ValueError("Connect timer GND to J1.3 and VCC to P1")
                if output in {"VIN", "GND", ground, high, discharge} or output in outputs:
                    raise ValueError("Conflicting timer output")
                if discharge == high:
                    raise ValueError("Add a resistor between DIS and VCC")
                outputs.add(output)
            elif part.ref.startswith("W"):
                if nodes[0] == nodes[2]:
                    raise ValueError("Potentiometer ends are shorted")
            elif part.ref.startswith("U"):
                plus, minus, output = nodes[:3]
                if part.powered_amp:
                    low, high = nodes[3:]
                    if (low == high or low in {"VIN", "VOUT", result.get("P1.1")}
                            or high in PORTS.values() or output in (low, high)
                            or (not partial and (low != "GND" or high != result.get("P1.1")))):
                        raise ValueError(f"Connect {part.ref} V− to J1.3 (GND) and V+ to P1 (+5 V)")
                if output in {"GND", "VIN"} or output in outputs:
                    raise ValueError(f"{part.ref} has a conflicting output driver")
                outputs.add(output)
                # Permit direct negative feedback for a voltage follower.
                if plus in (minus, output):
                    raise ValueError(f"{part.ref} is shorted")
            elif len(set(nodes)) != len(nodes):
                raise ValueError(f"{part.ref} is shorted")
            if part.ref != "J1":
                for pin in part.pins:
                    links[pin].update(part.pins)
        if not partial and pins - _reachable(links, "J1.1"):
            raise ValueError("A group of components is isolated from VIN")
        return result

    def save(self, path: Path):
        write_new_text(path, self.model_dump_json(indent=2, exclude_none=True) + "\n", temporary_prefix=".cf-sheet-")

    @classmethod
    def load(cls, path: Path) -> Self:
        with path.open("rb") as stream:
            data = stream.read(65537)
        if len(data) > 65536:
            raise ValueError("Schematic exceeds 64 KiB")
        return cls.model_validate_json(data)


def _assign_board_slots(parts: tuple[Symbol, ...]) -> tuple[Symbol, ...]:
    """Seed extended symbols on the fixed PCB without moving existing footprints."""
    free = [(x, y) for y in range(ROWS) for x in range(COLS)]
    for part in parts:
        if part.pcb or (part.col < COLS and part.row < ROWS):
            x, y = part.position_mm
            cell = (int(x // PITCH_MM), int(y // PITCH_MM))
            if cell in free:
                free.remove(cell)
    result = []
    for part in parts:
        if part.pcb is None and (part.col >= COLS or part.row >= ROWS):
            col, row = free.pop(0)
            pose = Pose(x_mm=(col+.5)*PITCH_MM,
                        y_mm=(row+.5)*PITCH_MM - (2.54 if part.ref == "J1" else 0))
            part = Symbol(**{**part.model_dump(), "pcb": pose})
        result.append(part)
    return tuple(result)


def _reachable(links: dict[str, set[str]], start: str) -> set[str]:
    reached, pending = set(), [start]
    while pending:
        pin = pending.pop()
        if pin not in reached:
            reached.add(pin)
            pending.extend(links[pin] - reached)
    return reached


def two_stage() -> Schematic:
    sheet = Schematic()
    for kind, cell in (("J", (0, 1)), ("R", (1, 0)), ("R", (3, 0)), ("C", (2, 2)), ("C", (4, 2))):
        sheet = sheet.add(kind, cell)
    return Schematic(parts=sheet.parts, wires=(
        ("J1.1", "R1.1"), ("R1.2", "R2.1"), ("R1.2", "C1.1"),
        ("R2.2", "C2.1"), ("J1.2", "R2.2"), ("J1.3", "C1.2"), ("C1.2", "C2.2")))
