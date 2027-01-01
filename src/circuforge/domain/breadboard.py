"""Virtual 30-column solderless board. Every strip has five common sockets."""
from copy import copy
from dataclasses import dataclass, replace
from itertools import chain

from circuforge.domain.board_placement import PackagePlacement, courtyard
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


@dataclass(frozen=True)
class Rail:
    """An ideal bus extending the existing supply or ground terminal."""
    column: int
    positive: bool

    def __post_init__(self):
        if not 1 <= self.column <= COLUMNS:
            raise ValueError("Socket outside rail")

    @property
    def strip(self):
        return 0, int(self.positive)

    @property
    def xy(self):
        return self.column * PITCH, (-2 if self.positive else 13) * PITCH

    def __str__(self):
        return ("+" if self.positive else "-") + str(self.column)


Socket = Hole | Rail
Link = tuple[Socket, Socket]
PALETTE = {"Red": "#d74038", "Blue": "#217abc", "Green": "#07856c",
           "Gold": "#e18a12", "Purple": "#8748bd", "Black": "#253748"}


@dataclass(frozen=True)
class Mount:
    ref: str
    body: PackagePlacement
    holes: tuple[Hole, ...]


@dataclass(frozen=True)
class Layout:
    mounts: tuple[Mount, ...]
    links: tuple[Link, ...]
    colors: tuple[str, ...]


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
        self._index(mounts(sheet))
        free = {pin: list(self.sockets(pin)) for pin in self.pins}
        for pin in ("P1.1", "J1.3"):
            if pin in free:
                free[pin].extend(Rail(i, pin == "P1.1") for i in range(1, COLUMNS+1))
        initial = []
        for a, b in sheet.wires:
            if not free[a] or not free[b]:
                raise ValueError(f"No free socket at {a if not free[a] else b}. Split this junction.")
            initial.append((free[a].pop(0), free[b].pop(0)))
        self.links = tuple(initial)
        self.colors = ("Auto",) * len(initial)
        self.undo = []
        self.redo = []

    def _index(self, positions):
        self.mounts = positions
        sheet = self.source
        self.pins = {pin: hole for part, mount in zip(sheet.parts, self.mounts, strict=True)
                     for pin, hole in zip(part.pins, mount.holes, strict=True)}
        self.strips = {hole.strip: pin for pin, hole in self.pins.items()}
        if len(self.strips) != len(self.pins):
            raise ValueError("Two leads share a terminal strip")
        self.covered = set(self.pins.values())
        for mount in self.mounts:
            if mount.body.ref in ("B1", "S1", "W1", "LED1"):
                for lead in mount.holes:
                    self.covered.update(Hole(lead.column, lead.row + d) for d in (-1, 1)
                                        if 0 <= lead.row+d < len(ROWS))

    def sockets(self, pin):
        lead = self.pins[pin]
        rows = range(5) if lead.row < 5 else range(9, 4, -1)
        return tuple(h for r in rows if (h := Hole(lead.column, r)) not in self.covered)

    def pin(self, hole):
        if isinstance(hole, Rail):
            pin = "P1.1" if hole.positive else "J1.3"
            if pin not in self.pins:
                raise ValueError("Add P1 for the +5 V rail" if hole.positive else "Add J1 for ground")
            return pin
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

    def snapshot(self):
        return Layout(self.mounts, self.links, self.colors)

    def _restore(self, state):
        self._index(state.mounts)
        self.links, self.colors = state.links, state.colors

    def _replace(self, links, colors, positions=None):
        state = Layout(self.mounts if positions is None else positions, links, colors)
        if state != self.snapshot():
            self.undo.append(self.snapshot())
            del self.undo[:-100]
            self._restore(state)
            self.redo.clear()

    def insert(self, a: Socket, b: Socket, color="Auto"):
        if color != "Auto" and color not in PALETTE:
            raise ValueError("Unknown jumper color")
        occupied = set(chain.from_iterable(self.links)) | self.covered
        if a in occupied or b in occupied:
            raise ValueError("Socket occupied. Choose a free hole in the same strip")
        if a.strip == b.strip:
            raise ValueError("These sockets are already connected inside one strip")
        self.drawing().check_connection(self.pin(a), self.pin(b))
        self._replace((*self.links, (a, b)), (*self.colors, color))

    def recolor(self, link, color):
        if color != "Auto" and color not in PALETTE:
            raise ValueError("Unknown jumper color")
        colors = list(self.colors)
        colors[self.links.index(link)] = color
        self._replace(self.links, tuple(colors))

    def move(self, ref: str, anchor: Hole):
        """Snap the first pin and move connected jumpers as one reversible edit."""
        state = self.proposed_move(ref, anchor)
        self._replace(state.links, state.colors, state.mounts)

    def proposed_move(self, ref: str, anchor: Hole) -> Layout:
        """Use the same collision and socket rules for preview and drop."""
        mount = next((m for m in self.mounts if m.ref == ref), None)
        if not mount or not isinstance(anchor, Hole):
            raise ValueError("Choose a component and a terminal socket")
        first = mount.holes[0]
        if first == anchor:
            return self.snapshot()
        if mount.body.ref == "T1" and anchor.row != 5:
            raise ValueError("Keep the timer across the central gap")
        dc = anchor.column - first.column
        dr = anchor.row - first.row
        holes = tuple(Hole(h.column + dc, h.row + dr) for h in mount.holes)
        dx, dy = (a-b for a, b in zip(anchor.xy, first.xy))
        body = PackagePlacement(ref=mount.body.ref, x_mm=round(mount.body.x_mm+dx, 3),
                                y_mm=round(mount.body.y_mm+dy, 3),
                                rotation_deg=mount.body.rotation_deg)
        left, top, right, bottom = courtyard(body)
        if left < -1.5 or right > 80 or top < -3.8 or bottom > 31.7:
            raise ValueError("Body extends past the terminal area")
        for other in self.mounts:
            if other != mount:
                a, b, c, d = courtyard(other.body)
                if left < c and right > a and top < d and bottom > b:
                    raise ValueError(f"Overlaps {other.ref}")
        moved = replace(mount, body=body, holes=holes)
        positions = tuple(moved if m == mount else m for m in self.mounts)
        candidate = copy(self)
        candidate._index(positions)
        taken = set(candidate.covered)

        def relocate(h):
            if isinstance(h, Rail):
                return h
            pin = self.pin(h)
            sockets = candidate.sockets(pin)
            target = next((s for s in sockets if s == h and s not in taken), None)
            if target is None:
                target = next((s for s in sockets if s not in taken), None)
            if target is None:
                raise ValueError(f"No free socket for {pin}")
            taken.add(target)
            return target

        links = tuple((relocate(a), relocate(b)) for a, b in self.links)
        return Layout(positions, links, self.colors)

    def unplug(self, link: Link):
        index = self.links.index(link)
        self._replace(self.links[:index] + self.links[index+1:],
                      self.colors[:index] + self.colors[index+1:])

    def clear(self):
        self._replace((), ())

    def step(self, *, redo=False):
        source, target = (self.redo, self.undo) if redo else (self.undo, self.redo)
        if source:
            target.append(self.snapshot())
            self._restore(source.pop())
