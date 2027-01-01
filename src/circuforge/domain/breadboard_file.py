"""Bounded, independent breadboard draft and reversible edits for CFORGE/1."""
from itertools import chain

from pydantic import Field, model_validator

from circuforge.domain.breadboard import (
    Breadboard, Hole, Layout, PALETTE, Rail, ROWS, adapter, check_space,
)
from circuforge.domain.schematic import Schematic
from circuforge.domain.specs import Model


def socket(name):
    if len(name) not in (2, 3) or not name[1:].isascii() or not name[1:].isdigit():
        raise ValueError("Invalid socket")
    column = int(name[1:])
    if str(column) != name[1:]:
        raise ValueError("Invalid socket number")
    if name[0] in "+-":
        return Rail(column, name[0] == "+")
    if name[0] not in ROWS:
        raise ValueError("Invalid terminal row")
    return Hole(column, ROWS.index(name[0]))


class Frame(Model):
    source: Schematic
    anchors: tuple[str, ...] = Field(max_length=32)
    wires: tuple[tuple[str, str, str], ...] = Field(max_length=64)

    @classmethod
    def capture(cls, state):
        return cls(source=state.source, anchors=tuple(str(m.holes[0]) for m in state.mounts),
                   wires=tuple((str(a), str(b), color) for (a, b), color
                               in zip(state.links, state.colors, strict=True)))

    def layout(self):
        if sum(p.ref.startswith("T") for p in self.source.parts) > 1:
            raise ValueError("Only one NE555 fits the breadboard")
        mounts = tuple(adapter(p, socket(h)) for p, h in
                       zip(self.source.parts, self.anchors, strict=True))
        for i, m in enumerate(mounts):
            check_space(m, mounts[:i])
        links = tuple((socket(a), socket(b)) for a, b, _ in self.wires)
        colors = tuple(c for _, _, c in self.wires)
        if any(c != "Auto" and c not in PALETTE for c in colors):
            raise ValueError("Unknown jumper color")
        state = Layout(mounts, links, colors, self.source)
        board = Breadboard.blank()
        board._restore(state)
        ends = set(chain.from_iterable(links))
        if len(ends) != 2*len(links) or ends & board.covered:
            raise ValueError("Occupied jumper socket")
        pins = [frozenset((board.pin(a), board.pin(b))) for a, b in links]
        if len(set(pins)) != len(pins) or any(len(pair) != 2 for pair in pins):
            raise ValueError("Duplicate or redundant jumper")
        board.drawing().validate_draft()
        return state


class BreadboardFile(Model):
    origin: Schematic | None = None
    frames: tuple[Frame, ...] = Field(min_length=1, max_length=101)
    cursor: int = Field(strict=True, ge=0, le=100)
    positive: str | None = None
    negative: str = "-1"
    current: bool = False
    color: str = "Auto"
    elevation: float = Field(default=65, ge=-360, le=360)
    azimuth: float = Field(default=-90, ge=-360, le=360)

    @classmethod
    def capture(cls, board, **settings):
        states = (*board.undo, board.snapshot(), *reversed(board.redo))
        return cls(frames=tuple(Frame.capture(s) for s in states), cursor=len(board.undo), **settings)

    def restore(self):
        if self.cursor >= len(self.frames):
            raise ValueError("Invalid breadboard history position")
        states = [frame.layout() for frame in self.frames]
        board = Breadboard.blank()
        board._restore(states[self.cursor])
        board.undo = states[:self.cursor]
        board.redo = list(reversed(states[self.cursor+1:]))
        return board

    @model_validator(mode="after")
    def validate_board(self):
        board = self.restore()
        if self.color != "Auto" and self.color not in PALETTE:
            raise ValueError("Invalid wire color")
        if self.positive is not None:
            board.pin(socket(self.positive))
        if self.negative != "-1":
            board.pin(socket(self.negative))
        return self
