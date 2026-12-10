"""Export an editable, unrouted KiCad board from the typed RC placement."""

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from circuforge.artifacts import write_new_text
from circuforge.domain.board_placement import (
    BOARD_HEIGHT_MM, BOARD_WIDTH_MM, FOOTPRINTS, BoardLayout, Placement, Ref, geometry_issues,
)

_NET_IDS = {"VIN": 1, "VOUT": 2, "GND": 3}
_VALUES = {"R1": "1k", "C1": "100n", "J1": "Signal ports"}
_LAYER_TABLE = """  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (35 "F.Paste" user "f.paste")
    (37 "F.SilkS" user "f.silkscreen")
    (38 "B.Mask" user "b.mask")
    (39 "F.Mask" user "f.mask")
    (44 "Edge.Cuts" user)
    (47 "F.CrtYd" user "f.courtyard")
    (49 "F.Fab" user "f.fabrication")
  )"""


def _uuid(item: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"circuforge:reference-rc-lowpass:pcb:{item}"))


def reference_pad_uuid(ref: Ref, number: int) -> str:
    return _uuid(f"{ref}.{number}")


def _mm(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _footprint(part: Placement) -> str:
    footprint = FOOTPRINTS[part.ref]
    x1, y1, x2, y2 = footprint.courtyard
    # The placement model uses clockwise angles. KiCad uses counterclockwise
    # angles for footprints and absolute angles for pad orientation.
    angle = -part.rotation_deg
    text_angle = angle % 180
    header = part.ref == "J1"
    attribute = "through_hole" if header else "smd"
    lines = [
        f'  (footprint "{footprint.library_id}"',
        f'    (layer "F.Cu") (uuid "{_uuid(part.ref)}")',
        f'    (at {_mm(part.x_mm)} {_mm(part.y_mm)} {angle})',
        f'    (property "Reference" "{part.ref}" (at 0 {_mm(y1 - .8)} {text_angle})',
        f'      (layer "F.SilkS") (uuid "{_uuid(part.ref + ".reference")}")',
        '      (effects (font (size 1 1) (thickness 0.15))))',
        f'    (property "Value" "{_VALUES[part.ref]}" (at 0 {_mm(y2 + .8)} {text_angle})',
        f'      (layer "F.Fab") (uuid "{_uuid(part.ref + ".value")}")',
        '      (effects (font (size 1 1) (thickness 0.15))))',
        f'    (attr {attribute})',
        f'    (fp_rect (start {_mm(x1)} {_mm(y1)}) (end {_mm(x2)} {_mm(y2)})',
        '      (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd")',
        f'      (uuid "{_uuid(part.ref + ".courtyard")}"))',
    ]
    for number, pad in enumerate(footprint.pads, 1):
        if header:
            shape = "rect" if number == 1 else "oval"
            style = f'thru_hole {shape}'
            layers = f'(drill {_mm(pad.drill_mm)}) (layers "*.Cu" "*.Mask")'
        else:
            style = "smd roundrect"
            ratio = .243902 if part.ref == "R1" else .25
            layers = f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio {ratio:g})'
        lines.extend((
            f'    (pad "{number}" {style} (at {_mm(pad.x_mm)} {_mm(pad.y_mm)} {angle})',
            f'      (size {_mm(pad.width_mm)} {_mm(pad.height_mm)}) {layers}',
            f'      (net {_NET_IDS[pad.net]} "{pad.net}") (uuid "{reference_pad_uuid(part.ref, number)}"))',
        ))
    return "\n".join((*lines, "  )"))


def export_reference_board(layout: BoardLayout, path: Path) -> None:
    """Write a new .kicad_pcb at one nanometre coordinate resolution."""
    if path.suffix.lower() != ".kicad_pcb":
        raise ValueError("Choose a .kicad_pcb filename")
    if issues := geometry_issues(layout):
        raise ValueError("Resolve placement geometry before export. " + ". ".join(issues))
    lines = [
        '(kicad_pcb (version 20240108) (generator "circuforge")',
        '  (general (thickness 1.6))',
        '  (paper "A4")',
        _LAYER_TABLE,
        '  (setup (pad_to_mask_clearance 0))',
        *(f'  (net {number} "{name}")' for name, number in _NET_IDS.items()),
        *(_footprint(part) for part in sorted(layout.placements, key=lambda part: part.ref)),
        f'  (gr_rect (start 0 0) (end {_mm(BOARD_WIDTH_MM)} {_mm(BOARD_HEIGHT_MM)})',
        '    (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts")',
        f'    (uuid "{_uuid("outline")}"))',
        ')',
    ]
    write_new_text(path.parent.resolve() / path.name, "\n".join(lines) + "\n",
                   temporary_prefix=".circuforge-pcb-")
