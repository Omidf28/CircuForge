"""Export an editable KiCad board from the typed RC placement."""

from collections.abc import Mapping
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from circuforge.artifacts import write_new_text
from circuforge.domain.board_outline import edges
from circuforge.domain.board_placement import (
    FOOTPRINTS, PACKAGES, BoardLayout, BoardSize, Bounds, Keepout, MountingHole, Placement, Ref, geometry_issues,
)
from circuforge.domain.board_routing import DEFAULT_RULES, RoutingRules
from circuforge.domain.rc_router import Route, route_layout
from circuforge.domain.schematic_router import RoutingOptions, route_schematic
from circuforge.domain.ground_plane import contour, fill
from circuforge.domain.schematic import BOARD, Schematic

_NET_IDS = {"VIN": 1, "VOUT": 2, "GND": 3}
REFERENCE_VALUES = {"R1": "1k", "C1": "100n", "J1": "Signal ports"}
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


def reference_pad_uuid(ref: str, number: int) -> str:
    return _uuid(f"{ref}.{number}")


def _mm(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _footprint(part: Placement, net_prefix: str, symbol_id: UUID | None) -> str:
    nets = tuple((_NET_IDS[p.net], net_prefix + p.net) for p in FOOTPRINTS[part.ref].pads)
    return _render_footprint(part, part.ref, REFERENCE_VALUES[part.ref], nets, symbol_id)


def _render_footprint(part: Placement, ref: str, value: str, nets: tuple[tuple[int, str], ...],
                      symbol_id: UUID | None) -> str:
    footprint = PACKAGES[part.ref]
    x1, y1, x2, y2 = footprint.courtyard
    # The placement model uses clockwise angles. KiCad uses counterclockwise
    # angles for footprints and absolute angles for pad orientation.
    angle = -part.rotation_deg
    text_angle = angle % 180
    through = bool(footprint.pads[0].drill_mm)
    attribute = "through_hole" if through else "smd"
    lines = [
        f'  (footprint "{footprint.library_id}"',
        f'    (layer "F.Cu") (uuid "{_uuid(ref)}")',
        f'    (at {_mm(part.x_mm)} {_mm(part.y_mm)} {angle})',
        f'    (property "Reference" "{ref}" (at 0 {_mm(y1 - .8)} {text_angle})',
        f'      (layer "F.SilkS") (uuid "{_uuid(ref + ".reference")}")',
        '      (effects (font (size 1 1) (thickness 0.15))))',
        f'    (property "Value" "{value}" (at 0 {_mm(y2 + .8)} {text_angle})',
        f'      (layer "F.Fab") (uuid "{_uuid(ref + ".value")}")',
        '      (effects (font (size 1 1) (thickness 0.15))))',
        f'    (attr {attribute})',
        f'    (fp_rect (start {_mm(x1)} {_mm(y1)}) (end {_mm(x2)} {_mm(y2)})',
        '      (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd")',
        f'      (uuid "{_uuid(ref + ".courtyard")}"))',
    ]
    if footprint.pin_one_mark:
        x, y = footprint.pin_one_mark
        lines.extend((
            f'    (fp_circle (center {_mm(x)} {_mm(y)}) (end {_mm(x+.11)} {_mm(y)})',
            '      (stroke (width 0.1) (type default)) (fill solid) (layer "F.SilkS")',
            f'      (uuid "{_uuid(ref + ".pin1")}"))',
        ))
    if symbol_id is not None:
        lines.append(f'    (path "/{symbol_id}")')
    for number, pad in enumerate(footprint.pads, 1):
        if through:
            shape = "rect" if number == 1 else "oval"
            style = f'thru_hole {shape}'
            layers = f'(drill {_mm(pad.drill_mm)}) (layers "*.Cu" "*.Mask")'
        else:
            style = "smd roundrect"
            ratio = .243902 if part.ref == "R1" else .25
            layers = f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio {ratio:g})'
        net_id, name = nets[number - 1]
        connection = f'(net {net_id} "{name}") ' if net_id else ""
        lines.extend((
            f'    (pad "{number}" {style} (at {_mm(pad.x_mm)} {_mm(pad.y_mm)} {angle})',
            f'      (size {_mm(pad.width_mm)} {_mm(pad.height_mm)}) {layers}',
            f'      {connection}(uuid "{reference_pad_uuid(ref, number)}"))',
        ))
    return "\n".join((*lines, "  )"))


def export_schematic_board(sheet: Schematic, path: Path, *, routed: bool = False,
                           options: RoutingOptions = RoutingOptions(), route=None) -> None:
    """Generate a two-layer board, deriving any requested copper from this sheet."""
    if path.suffix.lower() != ".kicad_pcb":
        raise ValueError("Choose a .kicad_pcb filename")
    sheet = Schematic.model_validate(sheet.model_dump())
    nets = sheet.nets()
    if issues := sheet.placement_errors():
        raise ValueError("Resolve PCB placement: " + ". ".join(issues))
    ids = {name: i for i, name in enumerate(sorted(set(nets.values())), 1)}
    lines = [
        '(kicad_pcb (version 20240108) (generator "circuforge")',
        '  (general (thickness 1.6))', '  (paper "A4")', _LAYER_TABLE,
        '  (setup (pad_to_mask_clearance 0))',
        *(f'  (net {number} "{name}")' for name, number in ids.items()),
    ]
    for part in sorted(sheet.parts, key=lambda p: p.ref):
        pads = tuple((ids[nets[pin]], nets[pin]) if pin else (0, "") for pin in part.pad_pins)
        lines.append(_render_footprint(part.footprint, part.ref, part.value, pads, None))
    if routed:
        from circuforge.domain.pcb_revisions import validate_copper
        route = route_schematic(sheet, options) if route is None else validate_copper(sheet, options, route)
        lines.extend(_tracks(route, ids))
        if options.ground_plane:
            lines.extend(_ground_zone(BOARD, route.plane, DEFAULT_RULES, ids["GND"]))
    lines.extend((
        f'  (gr_rect (start 0 0) (end {_mm(BOARD.width_mm)} {_mm(BOARD.height_mm)})',
        '    (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts")',
        f'    (uuid "{_uuid("sheet-outline")}"))', ')',
    ))
    write_new_text(path, "\n".join(lines) + "\n", temporary_prefix=".cf-sheet-pcb-")


def _mounting_hole(index: int, hole: MountingHole) -> str:
    ref = f"H{index}"
    diameter = _mm(hole.diameter_mm)
    half = _mm(hole.x_mm - hole.reservation.left)
    return "\n".join((
        '  (footprint "CircuForge:MountingHole_NPTH"',
        f'    (layer "F.Cu") (uuid "{_uuid(ref)}") (at {_mm(hole.x_mm)} {_mm(hole.y_mm)})',
        f'    (property "Reference" "{ref}" (at 0 0) (layer "F.SilkS") (hide yes)',
        f'      (uuid "{_uuid(ref + ".reference")}") (effects (font (size 1 1) (thickness 0.15))))',
        f'    (property "Value" "NPTH" (at 0 0) (layer "F.Fab") (hide yes)',
        f'      (uuid "{_uuid(ref + ".value")}") (effects (font (size 1 1) (thickness 0.15))))',
        '    (attr board_only exclude_from_pos_files exclude_from_bom)',
        f'    (fp_rect (start -{half} -{half}) (end {half} {half})',
        '      (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd")',
        f'      (uuid "{_uuid(ref + ".courtyard")}"))',
        f'    (pad "" np_thru_hole circle (at 0 0) (size {diameter} {diameter}) (drill {diameter})',
        f'      (layers "*.Cu" "*.Mask") (uuid "{_uuid(ref + ".drill")}"))',
        '  )',
    ))


def _rule_area(index: int, area: Keepout) -> str:
    points = " ".join(f"(xy {_mm(x)} {_mm(y)})" for x, y in area.corners)
    return "\n".join((
        '  (zone (net 0) (net_name "") (layers "F.Cu" "B.Cu")',
        f'    (uuid "{_uuid(f"keepout:{index}")}") (name "CircuForge keep-out {index}")',
        '    (hatch edge 0.5) (connect_pads (clearance 0)) (min_thickness 0.25)',
        '    (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed)',
        '      (copperpour not_allowed) (footprints not_allowed))',
        f'    (polygon (pts {points})))',
    ))


def _ground_zone(size: BoardSize, rectangles: tuple[Bounds, ...], rules: RoutingRules,
                 net_id: int, prefix: str = "") -> list[str]:
    """Export an editable B.Cu zone and the connected copper for its initial fill."""
    if not rectangles:
        raise ValueError("No connected B.Cu ground pour. Check J1.3 and the board margins.")

    def points(vertices):
        return " ".join(f"(xy {_mm(x)} {_mm(y)})" for x, y in vertices)

    lines = [
        f'  (zone (net {net_id}) (net_name "{prefix}GND") (layer "B.Cu")',
        f'    (uuid "{_uuid("ground-plane")}") (name "CircuForge GND")',
        f'    (hatch edge 0.5) (connect_pads yes (clearance {_mm(rules.clearance_mm)}))',
        # Cached points are copper boundaries. Legacy stroked fills add 0.125 mm per side.
        '    (min_thickness 0.25) (filled_areas_thickness no)',
        '    (fill yes (thermal_gap 0.3) (thermal_bridge_width 0.3))',
        f'    (polygon (pts {points(size.perimeter)}))',
    ]
    polygon = points(contour(rectangles))
    lines.append(f'    (filled_polygon (layer "B.Cu") (pts {polygon}))')
    return lines + ["  )"]


def _tracks(route: Route, ids: Mapping[str, int]) -> list[str]:
    lines = [
        f'  (segment (start {_mm(trace.start[0])} {_mm(trace.start[1])})'
        f' (end {_mm(trace.end[0])} {_mm(trace.end[1])})'
        f' (width {_mm(trace.width_mm)}) (layer "{trace.layer}")'
        f' (net {ids[trace.net]}) (uuid "{_uuid(trace.key)}"))'
        for trace in route.require_traces()
    ]
    for via in route.vias:
        identifier = _uuid(f"via:{via.net}:{via.centre}")
        lines.append(
            f'  (via (at {_mm(via.centre[0])} {_mm(via.centre[1])})'
            f' (size {_mm(via.diameter_mm)}) (drill {_mm(via.drill_mm)})'
            f' (layers "F.Cu" "B.Cu") (net {ids[via.net]}) (uuid "{identifier}"))'
        )
    return lines


def _outline(layout: BoardLayout):
    if not layout.size.vertices:
        yield f'  (gr_rect (start 0 0) (end {_mm(layout.size.width_mm)} {_mm(layout.size.height_mm)})'
        yield '    (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts")'
        yield f'    (uuid "{_uuid("outline")}"))'
        return
    for i, ((x, y), (u, v)) in enumerate(edges(layout.size.vertices)):
        yield f'  (gr_line (start {_mm(x)} {_mm(y)}) (end {_mm(u)} {_mm(v)})'
        yield '    (stroke (width 0.05) (type default)) (layer "Edge.Cuts")'
        yield f'    (uuid "{_uuid(f"outline:{i}")}"))'


def export_reference_board(layout: BoardLayout, path: Path, *,
                           symbol_ids: Mapping[Ref, UUID] | None = None, routed: bool = False,
                           rules: RoutingRules = DEFAULT_RULES) -> None:
    """Write a new .kicad_pcb at one nanometre coordinate resolution."""
    if path.suffix.lower() != ".kicad_pcb":
        raise ValueError("Choose a .kicad_pcb filename")
    if issues := geometry_issues(layout):
        raise ValueError("Resolve placement geometry before export. " + ". ".join(issues))
    # KiCad qualifies local labels on the schematic's root sheet with "/".
    net_prefix = "/" if symbol_ids is not None else ""
    lines = [
        '(kicad_pcb (version 20240108) (generator "circuforge")',
        '  (general (thickness 1.6))',
        '  (paper "A4")',
        _LAYER_TABLE,
        '  (setup (pad_to_mask_clearance 0))',
        *(f'  (net {number} "{net_prefix}{name}")' for name, number in _NET_IDS.items()),
        *(_footprint(part, net_prefix, None if symbol_ids is None else symbol_ids[part.ref])
          for part in sorted(layout.placements, key=lambda part: part.ref)),
        *_outline(layout),
        *(_mounting_hole(i, h) for i, h in enumerate(layout.holes, 1)),
        *(_rule_area(i, k) for i, k in enumerate(layout.keepouts, 1)),
    ]
    if routed:
        route = route_layout(layout, rules=rules)
        lines.extend(_tracks(route, _NET_IDS))
        if layout.ground_plane:
            rectangles = fill(layout, route, rules)
            lines.extend(_ground_zone(layout.size, rectangles, rules, _NET_IDS["GND"], net_prefix))
    lines.append(')')
    write_new_text(path.parent.resolve() / path.name, "\n".join(lines) + "\n",
                   temporary_prefix=".circuforge-pcb-")
