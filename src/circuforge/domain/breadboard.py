"""Virtual 30-column solderless board. Every strip has five common sockets."""
from copy import copy
from dataclasses import dataclass, replace
from itertools import chain

from circuforge.domain.board_placement import PackagePlacement, courtyard
from circuforge.domain.schematic import COLS, ROWS as PCB_ROWS, DRAW_COLS, DRAW_ROWS, Schematic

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
    source: Schematic


WIDTHS = {"R1": 3, "C1": 3, "W1": 5, "S1": 5, "B1": 3, "J1": 3,
          "P1": 2, "LED1": 4, "D1": 6}
STEPS = {"S1": 2, "B1": 2, "D1": 3}


def adapter(part, anchor: Hole) -> Mount:
    """Rebuild geometry from a typed part and its first lead."""
    if not isinstance(anchor, Hole):
        raise ValueError("Use a terminal socket, not a supply rail")
    key = part.footprint.ref
    if key == "T1":
        if anchor.row != 5:
            raise ValueError("Place pin 1 on row F across the central gap")
        cols = range(anchor.column, anchor.column + 4)
        holes = tuple(Hole(c, 5) for c in cols) + tuple(Hole(c, 4) for c in reversed(cols))
        x, y, angle = (anchor.column + 1.5) * PITCH, 5.5 * PITCH, 270
    else:
        if key not in WIDTHS:
            raise ValueError(f"No breadboard adapter for {part.ref}")
        step = STEPS.get(key, 1)
        holes = tuple(Hole(anchor.column + i*step, anchor.row) for i in range(len(part.pins)))
        x, y = anchor.xy
        if key != "J1":
            x += (len(holes)-1) * step * PITCH / 2
        angle = 270 if key == "J1" else 0
    body = PackagePlacement(ref=key, x_mm=round(x, 3), y_mm=round(y, 3), rotation_deg=angle)
    return Mount(part.ref, body, holes)


def check_space(mount, others):
    left, top, right, bottom = courtyard(mount.body)
    if left < -1.5 or right > 80 or top < -3.8 or bottom > 31.7:
        raise ValueError("Body extends past the terminal area")
    for other in others:
        if other.ref == mount.ref:
            continue
        a, b, c, d = courtyard(other.body)
        if left < c and right > a and top < d and bottom > b:
            raise ValueError(f"Overlaps {other.ref}")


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
    for part in sorted(sheet.parts, key=lambda p: -WIDTHS.get(p.footprint.ref, 0)):
        key = part.footprint.ref
        if key == "T1":
            anchor = Hole(14, 5)
        else:
            if key not in WIDTHS:
                raise ValueError(f"No breadboard adapter for {part.ref}")
            slot = max(bins, key=lambda item: item[1] - item[0])
            first, last, side = slot
            width = WIDTHS[key]
            if first + width - 1 > last:
                raise ValueError("No free strips left for this layout")
            slot[0] += width
            span = STEPS.get(key, 1) * (len(part.pins) - 1)
            start = first + (width - 1 - span)//2
            anchor = Hole(start + int(key == "P1"), 6 if side else 3)
        result[part.ref] = adapter(part, anchor)
        check_space(result[part.ref], result.values())
    return tuple(result[part.ref] for part in sheet.parts)


class Breadboard:
    """Stage socket edits independently of schematic history and routed copper."""

    def __init__(self, sheet: Schematic, *, empty=False):
        self.source = sheet
        self._index(() if empty and not sheet.parts else mounts(sheet))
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
        return Layout(self.mounts, self.links, self.colors, self.source)

    def _restore(self, state):
        self.source = state.source
        self._index(state.mounts)
        self.links, self.colors = state.links, state.colors

    def _replace(self, links, colors, positions=None, source=None):
        state = Layout(self.mounts if positions is None else positions, links, colors, source or self.source)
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
        part = next(p for p in self.source.parts if p.ref == ref)
        moved = adapter(part, anchor)
        check_space(moved, self.mounts)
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
        return Layout(positions, links, self.colors, self.source)

    @classmethod
    def blank(cls):
        return cls(Schematic(), empty=True)

    def start_over(self):
        self._replace((), (), (), Schematic())

    def _parts(self, sheet, positions, pairs):
        candidate = copy(self)
        candidate.source = sheet
        candidate._index(positions)
        links, colors = [], []
        for link, color in pairs:
            if candidate.covered.intersection(link):
                raise ValueError("Adapter would cover a jumper")
            links.append(link)
            colors.append(color)
        candidate.drawing(links).validate_draft()
        self._replace(tuple(links), tuple(colors), positions, sheet)

    def add_part(self, kind, anchor, value=None):
        if kind not in ("J", "P", "T", "R", "C", "W", "D", "S", "B"):
            raise ValueError("Choose a breadboard component")
        if kind == "T" and any(p.ref.startswith("T") for p in self.source.parts):
            raise ValueError("This breadboard fits one NE555")
        occupied = {p.cell for p in self.source.parts}
        cells = sorted(((x, y) for y in range(DRAW_ROWS) for x in range(DRAW_COLS)),
                       key=lambda c: c[0] >= COLS or c[1] >= PCB_ROWS)
        sheet = self.source.add(kind, next(c for c in cells if c not in occupied))
        ref = sheet.parts[-1].ref
        if value is not None:
            sheet = sheet.edit(ref, value=value)
        mount = adapter(sheet.parts[-1], anchor)
        check_space(mount, self.mounts)
        self._parts(sheet, (*self.mounts, mount), zip(self.links, self.colors))
        return ref

    def set_value(self, ref, value):
        sheet = self.source.edit(ref, value=value)
        part = next(p for p in sheet.parts if p.ref == ref)
        if adapter(part, self.pins[ref + ".1"]) != next(m for m in self.mounts if m.ref == ref):
            raise ValueError("Remove and place the part again to change its adapter")
        self._parts(sheet, self.mounts, zip(self.links, self.colors))

    def remove_part(self, ref):
        if ref + ".1" not in self.pins:
            raise ValueError("Choose a placed component")
        remaining = tuple(m for m in self.mounts if m.ref != ref)
        pairs = ((link, color) for link, color in zip(self.links, self.colors)
                 if all(not self.pin(h).startswith(ref + ".") for h in link))
        self._parts(self.source.remove(ref), remaining, pairs)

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
