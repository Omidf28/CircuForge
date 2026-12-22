"""Small passive schematics. Only explicit pin pairs create connections."""
from pathlib import Path
import re
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from circuforge.artifacts import write_new_text
from circuforge.domain.board_placement import BoardSize, Placement, Rotation, courtyard
from circuforge.domain.specs import Model

COLS, ROWS, PITCH_MM = 5, 4, 14
BOARD = BoardSize(width_mm=COLS * PITCH_MM, height_mm=ROWS * PITCH_MM)
PORTS = {"J1.1": "VIN", "J1.2": "VOUT", "J1.3": "GND"}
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
    ref: Annotated[str, Field(pattern=r"^(J1|[RC]([1-9]|1[0-9]))$")]
    value: Annotated[str, Field(max_length=16)]
    col: Annotated[int, Field(strict=True, ge=0, lt=COLS)]
    row: Annotated[int, Field(strict=True, ge=0, lt=ROWS)]
    pcb: Pose | None = None

    @model_validator(mode="after")
    def check_value(self) -> Self:
        if self.ref == "J1":
            if self.value != "Signal ports":
                raise ValueError("J1 must be the signal header")
        else:
            suffix = r"[kM]?" if self.ref.startswith("R") else r"[pnum]?"
            if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?" + suffix, self.value) or not re.search("[1-9]", self.value):
                raise ValueError("Use positive values in ohms (1k, 2.2M) or farads (100n, 4.7u)")
        return self

    @property
    def pins(self) -> tuple[str, ...]:
        return tuple(PORTS) if self.ref == "J1" else (self.ref + ".1", self.ref + ".2")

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

    @property
    def footprint(self) -> Placement:
        """Geometry template only. Electrical identity comes from ref and pins."""
        x, y = self.position_mm
        return Placement(ref=self.ref[0] + "1", x_mm=x, y_mm=y,
                         rotation_deg=self.pcb.rotation_deg if self.pcb else 0)


class Schematic(Model):
    schema_version: Literal["circuforge-passive-v1"] = "circuforge-passive-v1"
    parts: tuple[Symbol, ...] = Field(default=(), max_length=COLS * ROWS)
    wires: tuple[Wire, ...] = Field(default=(), max_length=64)

    @model_validator(mode="after")
    def check_drawing(self) -> Self:
        if len({p.ref for p in self.parts}) != len(self.parts):
            raise ValueError("Duplicate reference. Use a single J1 header.")
        if len({p.cell for p in self.parts}) != len(self.parts):
            raise ValueError("That position is occupied")
        pins = {pin for p in self.parts for pin in p.pins}
        seen = set()
        for a, b in self.wires:
            if a not in pins or b not in pins or a == b:
                raise ValueError("Choose two distinct existing pins")
            key = frozenset((a, b))
            if key in seen:
                raise ValueError("These pins already have a wire")
            seen.add(key)
        return self

    def add(self, kind: str, cell: Cell) -> Self:
        if kind not in ("R", "C", "J"):
            raise ValueError("Choose R, C or J")
        used = {p.ref for p in self.parts}
        ref = next((f"{kind}{i}" for i in range(1, 2 if kind == "J" else 20)
                    if f"{kind}{i}" not in used), None)
        if not ref:
            raise ValueError("Only one J1 and up to 19 parts per passive type are supported")
        part = Symbol(ref=ref, value={"R": "1k", "C": "100n", "J": "Signal ports"}[kind],
                      col=cell[0], row=cell[1])
        return type(self)(parts=(*self.parts, part), wires=self.wires)

    def edit(self, ref: str, *, cell: Cell | None = None, value: str | None = None) -> Self:
        original = next((p for p in self.parts if p.ref == ref), None)
        if original is None:
            raise ValueError("Select an existing component")
        col, row = cell or original.cell
        part = Symbol(ref=ref, value=original.value if value is None else value,
                      col=col, row=row, pcb=original.pcb)
        return type(self)(parts=tuple(part if p.ref == ref else p for p in self.parts), wires=self.wires)

    def placement_errors(self, only: str | None = None) -> tuple[str, ...]:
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
        updated = type(self)(parts=parts, wires=self.wires)
        if errors := updated.placement_errors(ref):
            raise ValueError(errors[0])
        return updated

    def connect(self, a: str, b: str) -> Self:
        return type(self)(parts=self.parts, wires=(*self.wires, (a, b)))

    def remove(self, item: str | Wire) -> Self:
        parts = tuple(p for p in self.parts if p.ref != item)
        pins = {pin for p in parts for pin in p.pins}
        return type(self)(parts=parts, wires=tuple(w for w in self.wires if w != item and pins.issuperset(w)))

    def nets(self) -> dict[str, str]:
        """Resolve transitive connections and reject unsafe or incomplete boards."""
        pins = {pin for part in self.parts for pin in part.pins}
        if not pins.issuperset(PORTS):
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
            if len(group) == 1:
                raise ValueError(f"Connect {pin} before exporting")
            if not ports:
                count += 1
            name = PORTS[ports[0]] if ports else f"N{count}"
            result.update(dict.fromkeys(group, name))
        for part in self.parts:
            if len({result[p] for p in part.pins}) != len(part.pins):
                raise ValueError(f"{part.ref} is shorted")
            if part.ref != "J1":
                for pin in part.pins:
                    links[pin].update(part.pins)
        if pins - _reachable(links, "J1.1"):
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
