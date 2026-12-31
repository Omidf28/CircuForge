"""Virtual 30-column solderless board. Every strip has five common sockets."""
from dataclasses import dataclass
from itertools import chain

from circuforge.domain.board_placement import PackagePlacement
from circuforge.domain.schematic import Schematic

PITCH = 2.54
COLUMNS = 30
ROWS = "ABCDEFGHIJ"


@dataclass(frozen=True)
class Hole:
    column: int
    row: int

    def __post_init__(self):
        if not (1 <= self.column <= COLUMNS and 0 <= self.row < len(ROWS)):
            raise ValueError("Socket outside breadboard")

    @property
    def strip(self):
        return self.column, self.row // 5

    @property
    def xy(self):
        return self.column * PITCH, (self.row + (2 if self.row >= 5 else 0)) * PITCH

    def __str__(self):
        return f"{ROWS[self.row]}{self.column}"


Link = tuple[Hole, Hole]


@dataclass(frozen=True)
class Mount:
    ref: str
    body: PackagePlacement
    holes: tuple[Hole, ...]


def mounts(sheet: Schematic):
    """Reserve the central gap for one timer, fit other parts in two banks."""
    if not sheet.parts:
        raise ValueError("Add components to the schematic first")
    timers = [p for p in sheet.parts if p.ref.startswith("T")]
    if len(timers) > 1:
        raise ValueError("This breadboard fits one NE555")
    groups = ((1, 12), (19, 30)) if timers else ((1, 30),)
    bins = [[a, b, side] for a, b in groups for side in (0, 1)]
    result = {}
    # Each adapter reserves space around its leads, independent of PCB poses.
    widths = {"R1": 3, "C1": 3, "W1": 5, "S1": 5, "B1": 3, "J1": 3,
              "P1": 2, "LED1": 4, "D1": 6}
    for part in sorted(sheet.parts, key=lambda p: -widths.get(p.footprint.ref, 0)):
        key = part.footprint.ref
        if key == "T1":
            holes = tuple(Hole(c, 5) for c in range(14, 18)) + tuple(Hole(c, 4) for c in range(17, 13, -1))
            x, y, angle = 15.5 * PITCH, 5.5 * PITCH, 270
        else:
            if key not in widths:
                raise ValueError(f"No breadboard adapter for {part.ref}")
            slot = max(bins, key=lambda item: item[1] - item[0])
            first, last, side = slot
            width = widths[key]
            if first + width - 1 > last:
                raise ValueError("No free strips left for this layout")
            slot[0] += width
            step = {"S1": 2, "B1": 2, "D1": 3}.get(key, 1)
            span = step * (len(part.pins) - 1)
            start = first + (width - 1 - span)//2
            holes = tuple(Hole(start + i*step, 6 if side else 3) for i in range(len(part.pins)))
            x = (start + span/2) * PITCH
            y = holes[0].xy[1]
            angle = 270 if key == "J1" else 0
            if key == "J1":
                x = holes[0].xy[0]
        body = PackagePlacement(ref=key, x_mm=round(x, 3), y_mm=round(y, 3), rotation_deg=angle)
        result[part.ref] = Mount(part.ref, body, holes)
    return tuple(result[part.ref] for part in sheet.parts)


class Breadboard:
    """Stage socket edits independently of schematic history and routed copper."""

    def __init__(self, sheet: Schematic):
        self.source = sheet
        self.mounts = mounts(sheet)
        self.pins = {pin: hole for part, mount in zip(sheet.parts, self.mounts, strict=True)
                     for pin, hole in zip(part.pins, mount.holes, strict=True)}
        self.strips = {hole.strip: pin for pin, hole in self.pins.items()}
        if len(self.strips) != len(self.pins):
            raise ValueError("Two leads share a terminal strip")
        self.covered = set(self.pins.values())
        for mount in self.mounts:
            if mount.body.ref in ("B1", "S1", "W1", "LED1"):
                for lead in mount.holes:
                    self.covered.update(Hole(lead.column, lead.row + d) for d in (-1, 1))
        free = {pin: list(self.sockets(pin)) for pin in self.pins}
        initial = []
        for a, b in sheet.wires:
            if not free[a] or not free[b]:
                raise ValueError(f"No free socket at {a if not free[a] else b}. Split this junction.")
            initial.append((free[a].pop(0), free[b].pop(0)))
        self.links = tuple(initial)
        self.undo = []
        self.redo = []

    def sockets(self, pin):
        lead = self.pins[pin]
        rows = range(5) if lead.row < 5 else range(9, 4, -1)
        return tuple(h for r in rows if (h := Hole(lead.column, r)) not in self.covered)

    def pin(self, hole):
        if hole.strip not in self.strips:
            raise ValueError("Choose a strip containing a component lead")
        return self.strips[hole.strip]

    def drawing(self, links=None):
        """Recover original order and labels for unchanged electrical connections."""
        pairs = [(self.pin(a), self.pin(b)) for a, b in (self.links if links is None else links)]
        keys = {frozenset(pair) for pair in pairs}
        original = [wire for wire in self.source.wires if frozenset(wire) in keys]
        if len(original) == len(pairs) == len(self.source.wires):
            return self.source
        keep = {frozenset(wire) for wire in original}
        wires = original + [pair for pair in pairs if frozenset(pair) not in keep]
        styles = tuple(style for style in self.source.styles or () if style.wire in original)
        return Schematic(parts=self.source.parts, wires=tuple(wires), styles=styles or None,
                         bias_mv=self.source.bias_mv)

    def _replace(self, links):
        if self.links != links:
            self.undo.append(self.links)
            del self.undo[:-100]
            self.links = links
            self.redo.clear()

    def insert(self, a: Hole, b: Hole):
        occupied = set(chain.from_iterable(self.links)) | self.covered
        if a in occupied or b in occupied:
            raise ValueError("Socket occupied. Choose a free hole in the same strip")
        if a.strip == b.strip:
            raise ValueError("These sockets are already connected inside one strip")
        self.drawing().check_connection(self.pin(a), self.pin(b))
        self._replace((*self.links, (a, b)))

    def unplug(self, link: Link):
        self._replace(tuple(item for item in self.links if item != link))

    def clear(self):
        self._replace(())

    def step(self, *, redo=False):
        source, target = (self.redo, self.undo) if redo else (self.undo, self.redo)
        if source:
            target.append(self.links)
            self.links = source.pop()
