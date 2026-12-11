"""Editable KiCad schematic for the Phase 8 reference RC low-pass."""

from collections.abc import Mapping
import json
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from circuforge.artifacts import write_new_text
from circuforge.domain.board_placement import FOOTPRINTS, Ref
from circuforge.domain.component_registry import PassiveRegistry

_REFERENCE_PARTS = (
    ("ideal-r-05", "resistor", 1000.0),
    ("ideal-c-04", "capacitor", 1e-7),
)
_SYMBOLS = (
    ("Resistor", "R", "(rectangle (start -2.54 1.016) (end 2.54 -1.016) "
     "(stroke (width 0.254) (type default)) (fill (type none)))",
     ((-3.81, 0, 0, 1.27), (3.81, 0, 180, 1.27))),
    ("Capacitor", "C", "(polyline (pts (xy -2.54 0.635) (xy 2.54 0.635)) "
     "(stroke (width 0.254) (type default)) (fill (type none))) "
     "(polyline (pts (xy -2.54 -0.635) (xy 2.54 -0.635)) "
     "(stroke (width 0.254) (type default)) (fill (type none)))",
     ((0, 3.81, 270, 3.175), (0, -3.81, 90, 3.175))),
    ("Ports", "J", "(rectangle (start -2.54 3.81) (end 2.54 -3.81) "
     "(stroke (width 0.254) (type default)) (fill (type background)))",
     ((5.08, 2.54, 180, 2.54), (5.08, 0, 180, 2.54), (5.08, -2.54, 180, 2.54))),
)
_FONT = "(font (size 1.27 1.27))"


def _property(name: str, value: str, x: float, y: float) -> str:
    return f'(property "{name}" {json.dumps(value, ensure_ascii=False)} (at {x:.4f} {y:.4f} 0) (effects {_FONT}))'


def _library_symbol(name: str, reference: str, drawing: str, pins: tuple) -> str:
    definitions = " ".join(
        f'(pin passive line (at {x} {y} {angle}) (length {length}) '
        f'(name "~" (effects {_FONT})) (number "{index}" (effects {_FONT})))'
        for index, (x, y, angle, length) in enumerate(pins, 1)
    )
    return (
        f'(symbol "CircuForge:{name}" (pin_numbers (hide yes)) (pin_names (offset 0) (hide yes)) '
        f'(in_bom yes) (on_board yes) {_property("Reference", reference, 0, 4)} '
        f'{_property("Value", name, 0, -4)} '
        f'(symbol "{name}_0_1" {drawing}) (symbol "{name}_1_1" {definitions}))'
    )


def _instance(name: str, reference: Ref, value: str, position: tuple[float, float],
              project: str, root: UUID, pins: int, field_position: tuple[float, float],
              symbol_ids: Mapping[Ref, UUID] | None) -> str:
    x, y = position
    field_x, field_y = field_position
    identifier = uuid5(root, f"symbol:{reference}") if symbol_ids is None else symbol_ids[reference]
    pin_instances = " ".join(
        f'(pin "{pin}" (uuid "{uuid5(identifier, f"pin:{pin}")}"))' for pin in range(1, pins + 1)
    )
    footprint_field = ""
    if symbol_ids is not None:
        footprint_field = (
            f'(property "Footprint" "{FOOTPRINTS[reference].library_id}" '
            f'(at {x} {y} 0) (effects {_FONT} (hide yes))) '
        )
    return (
        f'(symbol (lib_id "CircuForge:{name}") (at {x} {y} 0) (unit 1) '
        f'(in_bom yes) (on_board yes) (dnp no) (uuid "{identifier}") '
        f'{_property("Reference", reference, field_x, field_y)} '
        f'{_property("Value", value, field_x, field_y + 2.54)} {footprint_field}{pin_instances} '
        f'(instances (project {project} (path "/{root}" (reference "{reference}") (unit 1)))))'
    )


def _wire(root: UUID, x1: float, y1: float, x2: float, y2: float) -> str:
    identifier = uuid5(root, f"wire:{x1},{y1}:{x2},{y2}")
    return (f'(wire (pts (xy {x1} {y1}) (xy {x2} {y2})) '
            f'(stroke (width 0) (type default)) (uuid "{identifier}"))')


def _label(root: UUID, name: str, x: float, y: float) -> str:
    identifier = uuid5(root, f"label:{name}:{x},{y}")
    return f'(label "{name}" (at {x} {y} 0) (effects {_FONT} (justify left bottom)) (uuid "{identifier}"))'


def export_reference_rc(registry: PassiveRegistry, output: Path, *,
                        symbol_ids: Mapping[Ref, UUID] | None = None) -> None:
    """Write the fixed 1 kΩ / 100 nF low-pass as a self-contained schematic."""
    if output.suffix.lower() != ".kicad_sch":
        raise ValueError("Choose a .kicad_sch output filename")
    revision_one = {part.id: part for part in registry.components if part.revision == 1}
    for identifier, kind, value in _REFERENCE_PARTS:
        part = revision_one.get(identifier)
        if (part is None or part.kind != kind or part.nominal != value
                or (part.pin_map.pin_1, part.pin_map.pin_2) != ("terminal_a", "terminal_b")):
            raise ValueError(f"{identifier} revision 1 must match the reference value and pin mapping")

    root = uuid4() if symbol_ids is None else uuid5(
        NAMESPACE_URL, f"circuforge:reference-rc-lowpass:schematic:{output.stem}"
    )
    project = json.dumps(output.stem, ensure_ascii=False)
    lines = [
        '(kicad_sch (version 20250114) (generator "circuforge")',
        f'(uuid "{root}") (paper "A4")',
        '(title_block (title "CircuForge reference RC low-pass"))',
        "(lib_symbols " + "\n".join(_library_symbol(*symbol) for symbol in _SYMBOLS) + ")",
        _instance("Resistor", "R1", "1k", (88.9, 62.23), project, root, 2, (88.9, 55.88), symbol_ids),
        _instance("Capacitor", "C1", "100n", (105.41, 72.39), project, root, 2, (111.76, 71.12), symbol_ids),
        _instance("Ports", "J1", "Signal ports", (57.15, 62.23), project, root, 3, (57.15, 53.34), symbol_ids),
        _wire(root, 78.74, 62.23, 85.09, 62.23),
        _wire(root, 92.71, 62.23, 105.41, 62.23),
        _wire(root, 105.41, 62.23, 105.41, 68.58),
        _wire(root, 105.41, 76.2, 105.41, 82.55),
        _label(root, "VIN", 78.74, 62.23),
        _label(root, "VOUT", 105.41, 62.23),
        _label(root, "GND", 105.41, 82.55),
    ]
    for name, y in (("VIN", 59.69), ("VOUT", 62.23), ("GND", 64.77)):
        lines.extend((_wire(root, 62.23, y, 69.85, y), _label(root, name, 69.85, y)))
    lines.extend(('(sheet_instances (path "/" (page "1")))', ")"))
    destination = output.parent.resolve() / output.name
    write_new_text(destination, "\n".join(lines) + "\n", temporary_prefix=".circuforge-kicad-")
