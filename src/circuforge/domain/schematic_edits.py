"""Atomic operations on schematic symbols. PCB poses are never copied."""
from collections.abc import Collection

from circuforge.domain.schematic import Cell, Schematic, Symbol


def _selected(sheet: Schematic, refs: Collection[str]) -> tuple[Symbol, ...]:
    parts = tuple(p for p in sheet.parts if p.ref in refs)
    if not parts or len(parts) != len(set(refs)):
        raise ValueError("Select existing parts first")
    return parts


def transform(sheet: Schematic, refs: Collection[str], *, delta: Cell = (0, 0),
              rotate: bool = False) -> Schematic:
    """Validate the final arrangement once, allowing moves through vacated cells."""
    _selected(sheet, refs)
    parts = []
    for part in sheet.parts:
        if part.ref in refs:
            part = part.moved((part.col+delta[0], part.row+delta[1]))
            if rotate:
                part = Symbol(**{**part.model_dump(), "turns": ((part.turns or 0)+1) % 4 or None})
        parts.append(part)
    return Schematic(styles=sheet.styles, parts=tuple(parts), wires=sheet.wires, bias_mv=sheet.bias_mv)


def fragment(sheet: Schematic, refs: Collection[str]) -> Schematic:
    parts = _selected(sheet, refs)
    pins = {pin for part in parts for pin in part.pins}
    wires = tuple((a, b) for a, b in sheet.wires if a in pins and b in pins)
    x, y = min(p.col for p in parts), min(p.row for p in parts)
    return Schematic(parts=tuple(Symbol(ref=p.ref, value=p.value, col=p.col-x, row=p.row-y,
                                        turns=p.turns) for p in parts), wires=wires)


def paste(sheet: Schematic, clip: Schematic, anchor: Cell) -> Schematic:
    """Allocate references using the same limits as individual placement."""
    refs = {}
    result = sheet
    for p in clip.parts:
        result = result.add(p.ref[0], (anchor[0]+p.col, anchor[1]+p.row))
        refs[p.ref] = result.parts[-1].ref
    parts = tuple(Symbol(ref=refs[p.ref], col=anchor[0]+p.col, row=anchor[1]+p.row,
                         value=p.value, turns=p.turns) for p in clip.parts)
    pins = {old: new for p, q in zip(clip.parts, parts) for old, new in zip(p.pins, q.pins)}
    wires = tuple((pins[a], pins[b]) for a, b in clip.wires)
    return Schematic(styles=sheet.styles, parts=sheet.parts+parts, wires=sheet.wires+wires, bias_mv=result.bias_mv)


def delete_parts(sheet: Schematic, refs: Collection[str]) -> Schematic:
    for part in _selected(sheet, refs):
        sheet = sheet.remove(part.ref)
    return sheet
