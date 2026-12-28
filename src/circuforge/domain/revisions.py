"""Compare two schematic snapshots and restore explicit fields into a new draft."""
from dataclasses import dataclass
from typing import Iterable

from pydantic import ValidationError

from circuforge.domain.schematic import Schematic, Symbol, Wire, WireStyle


def wire_key(wire: Wire) -> Wire:
    a, b = wire
    return (a, b) if a < b else (b, a)


@dataclass(frozen=True)
class Change:
    key: str | Wire
    field: str
    current: str
    source: str

    @property
    def action(self) -> str:
        if self.field in ("Part", "Wire") and self.current == "Absent":
            return "Add"
        if self.field in ("Part", "Wire") and self.source == "Absent":
            return "Remove"
        return "Change"

    @property
    def item(self) -> str:
        return " — ".join(self.key) if isinstance(self.key, tuple) else self.key


def _part_fields(part: Symbol) -> dict[str, str]:
    pose = part.pcb
    return {
        "Value": part.value,
        "Cell": f"{part.col + 1}, {part.row + 1}",
        "Rotation": f"{90 * (part.turns or 0)}°",
        "PCB": (f"{pose.x_mm:g}, {pose.y_mm:g} mm · {pose.rotation_deg}°" if pose else "Automatic"),
    }


def _describe(part: Symbol | None) -> str:
    if part is None:
        return "Absent"
    return f"{part.value} · cell {part.col + 1}, {part.row + 1}"


def _styles(sheet: Schematic) -> dict[Wire, WireStyle]:
    return {wire_key(item.wire): item for item in sheet.styles or ()}


def _wires(sheet: Schematic) -> dict[Wire, Wire]:
    return {wire_key(w): w for w in sheet.wires}


def _wire_fields(style: WireStyle) -> dict[str, str]:
    return {"Net label": style.label or "—", "Lane": str(style.lane) if style.lane is not None else "Auto"}


def _connection(style: WireStyle) -> str:
    return "Connected" + (f" · {style.label}" if style.label else "") + (
        f" · lane {style.lane}" if style.lane is not None else "")


def compare(current: Schematic, source: Schematic) -> tuple[Change, ...]:
    """The direction is always current → source. Wire endpoints are unordered."""
    changes = []
    left = {p.ref: p for p in current.parts}
    right = {p.ref: p for p in source.parts}
    for ref in sorted(left.keys() | right.keys()):
        if ref not in left or ref not in right:
            changes.append(Change(ref, "Part", _describe(left.get(ref)), _describe(right.get(ref))))
            continue
        a, b = _part_fields(left[ref]), _part_fields(right[ref])
        changes.extend(Change(ref, k, a[k], b[k]) for k in a if a[k] != b[k])

    wires, other = _wires(current), _wires(source)
    styles, target = _styles(current), _styles(source)
    for key in sorted(wires.keys() | other.keys()):
        old = styles.get(key, WireStyle(wire=key))
        new = target.get(key, WireStyle(wire=key))
        if key not in wires or key not in other:
            changes.append(Change(key, "Wire", _connection(old) if key in wires else "Absent",
                                  _connection(new) if key in other else "Absent"))
            continue
        a, b = _wire_fields(old), _wire_fields(new)
        changes.extend(Change(key, k, a[k], b[k]) for k in a if a[k] != b[k])
    if current.bias_mv != source.bias_mv:
        def bias(value):
            return "Off" if value is None else f"{value} mV"
        changes.append(Change("VIN", "Bias", bias(current.bias_mv), bias(source.bias_mv)))
    return tuple(changes)


def restore(current: Schematic, source: Schematic, selected: Iterable[Change]) -> Schematic:
    """Apply the whole selection or reject it. Never silently drop dependent wires."""
    chosen = set(selected)
    if not chosen:
        return current
    available = set(compare(current, source))
    if not chosen <= available:
        raise ValueError("Selection is out of date. Compare the versions again.")
    if chosen == available:
        return source.validate_draft()

    fields = {(change.key, change.field) for change in chosen}
    parts = {p.ref: p for p in current.parts}
    incoming = {p.ref: p for p in source.parts}
    for ref in list(parts):
        if (ref, "Part") in fields:
            del parts[ref]
    for ref, part in incoming.items():
        if (ref, "Part") in fields:
            parts[ref] = part
        elif ref in parts:
            values = parts[ref].model_dump()
            for label, attrs in (("Value", ("value",)), ("Cell", ("col", "row")),
                                 ("Rotation", ("turns",)), ("PCB", ("pcb",))):
                if (ref, label) in fields:
                    values.update({attr: getattr(part, attr) for attr in attrs})
            parts[ref] = Symbol(**values)

    wires, other = _wires(current), _wires(source)
    styles, target = _styles(current), _styles(source)
    for key in list(wires):
        if (key, "Wire") in fields:
            del wires[key]
    for key, wire in other.items():
        if (key, "Wire") in fields:
            wires[key] = wire
            if key in target:
                styles[key] = target[key]
        elif key in wires and ((key, "Net label") in fields or (key, "Lane") in fields):
            old = styles.get(key, WireStyle(wire=wire))
            new = target.get(key, WireStyle(wire=wire))
            styles[key] = WireStyle(wire=wires[key],
                                    label=(new if (key, "Net label") in fields else old).label,
                                    lane=(new if (key, "Lane") in fields else old).lane)
    for a, b in wires.values():
        for pin in (a, b):
            ref = pin.split(".")[0]
            if ref not in parts:
                raise ValueError(f"Select both {ref} and wire {a} — {b} to keep the endpoints valid.")
    bias = source.bias_mv if ("VIN", "Bias") in fields else current.bias_mv
    if any(ref[0] in "DQ" for ref in parts) != (bias is not None):
        raise ValueError("Select the VIN bias together with the diode or transistor change.")
    kept = tuple(style for key, style in styles.items()
                 if key in wires and (style.label or style.lane is not None))
    try:
        draft = Schematic(parts=tuple(parts.values()), wires=tuple(wires.values()),
                          styles=kept or None, bias_mv=bias)
    except ValidationError as exc:
        raise ValueError(exc.errors()[0]["msg"].removeprefix("Value error, ")) from exc
    return draft.validate_draft()
