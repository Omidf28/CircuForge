"""Recover placement JSON from a KiCad-edited reference RC board."""

import argparse
from pathlib import Path
import sys

from circuforge.domain.board_placement import (
    BOARD_HEIGHT_MM, BOARD_LAYERS, BOARD_WIDTH_MM, FOOTPRINTS, BoardLayout, Placement,
    geometry_issues, placed_pads, reference_layout, save_layout,
)
from circuforge.synthesis.kicad_board import REFERENCE_VALUES


MAX_PCB_BYTES = 1024 * 1024


def coordinates(vector):
    return vector.x, vector.y


def check_outline(pcbnew, board):
    outline = [item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts]
    if (
        len(outline) != 1
        or outline[0].GetShape() != pcbnew.SHAPE_T_RECT
        or {coordinates(outline[0].GetStart()), coordinates(outline[0].GetEnd())}
        != {(0, 0), (pcbnew.FromMM(BOARD_WIDTH_MM), pcbnew.FromMM(BOARD_HEIGHT_MM))}
    ):
        raise ValueError("Expected the reference 40 × 25 mm rectangular board outline at the origin")


def read_footprint(pcbnew, footprint, ref):
    identity = footprint.GetFPID()
    library_id = f"{identity.GetLibNickname()}:{identity.GetLibItemName()}"
    if (
        library_id != FOOTPRINTS[ref].library_id
        or footprint.GetValue() != REFERENCE_VALUES[ref]
        or footprint.GetLayer() != pcbnew.F_Cu
    ):
        raise ValueError(f"{ref} does not match the reference top-side footprint and value")
    orientation = -footprint.GetOrientationDegrees() % 360
    if orientation not in (0, 90, 180, 270):
        raise ValueError(f"{ref} must use a 0°, 90°, 180° or 270° rotation")
    x, y = coordinates(footprint.GetPosition())
    return Placement(ref=ref, x_mm=pcbnew.ToMM(x), y_mm=pcbnew.ToMM(y), rotation_deg=int(orientation))


def check_pads(pcbnew, footprint, part, net_prefix):
    pads = sorted(footprint.Pads(), key=lambda pad: pad.GetNumber())
    expected = placed_pads(part)
    if [pad.GetNumber() for pad in pads] != [str(i) for i in range(1, len(expected) + 1)]:
        raise ValueError(f"{part.ref} pad numbers do not match the reference footprint")
    angle = -part.rotation_deg % 360
    units_per_mm = pcbnew.FromMM(1)
    for pad, model in zip(pads, expected, strict=True):
        pin = f"{part.ref}.{pad.GetNumber()}"
        if pad.GetNetname() != net_prefix + model.net:
            raise ValueError(f"{pin} must be on {net_prefix + model.net}")
        size = coordinates(pad.GetSize())
        if angle in (90, 270):
            size = size[::-1]
        plated = bool(model.drill_mm)
        # Allow one nanometre of rounding in KiCad's transformed pad coordinates.
        x, y = coordinates(pad.GetPosition())
        if (
            abs(x - round(model.x_mm * units_per_mm)) > 1
            or abs(y - round(model.y_mm * units_per_mm)) > 1
            or size != (round(model.width_mm * units_per_mm), round(model.height_mm * units_per_mm))
            or coordinates(pad.GetDrillSize()) != (round(model.drill_mm * units_per_mm),) * 2
            or pad.GetOrientationDegrees() % 360 != angle
            or not pad.IsOnLayer(pcbnew.F_Cu)
            or not pad.IsOnLayer(pcbnew.F_Mask)
            or pad.IsOnLayer(pcbnew.F_Paste) == plated
            or pad.IsOnLayer(pcbnew.B_Cu) != plated
            or pad.IsOnLayer(pcbnew.B_Mask) != plated
        ):
            raise ValueError(f"{pin} pad position, size, drill, angle or layers differ from the reference")


def import_placement(pcbnew, source: Path) -> BoardLayout:
    if source.suffix.lower() != ".kicad_pcb" or not source.is_file():
        raise ValueError("Choose an existing .kicad_pcb file")
    if source.stat().st_size > MAX_PCB_BYTES:
        raise ValueError("The PCB file exceeds the reference board size limit")
    try:
        board = pcbnew.LoadBoard(str(source.resolve()))
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"KiCad could not read the PCB: {exc}") from exc
    if board is None:
        raise ValueError("KiCad could not read the PCB")
    if board.GetCopperLayerCount() != BOARD_LAYERS or list(board.GetTracks()) or list(board.Zones()):
        raise ValueError("Expected an unrouted two-layer reference board without copper zones")
    check_outline(pcbnew, board)
    footprints = list(board.GetFootprints())
    by_ref = {footprint.GetReference(): footprint for footprint in footprints}
    if len(footprints) != len(FOOTPRINTS) or by_ref.keys() != FOOTPRINTS.keys():
        raise ValueError("Expected exactly the J1, R1 and C1 reference footprints")

    # A linked project uses root-sheet net names with a leading slash.
    linked = any(pad.GetNetname().startswith("/") for footprint in footprints for pad in footprint.Pads())
    prefix = "/" if linked else ""
    placements = []
    for original in reference_layout().placements:
        ref = original.ref
        footprint = by_ref[ref]
        part = read_footprint(pcbnew, footprint, ref)
        check_pads(pcbnew, footprint, part, prefix)
        placements.append(part)
    layout = BoardLayout(placements=tuple(placements))
    if issues := geometry_issues(layout):
        raise ValueError("Resolve placement geometry before import. " + ". ".join(issues))
    return layout


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pcb", required=True, type=Path, help="reference .kicad_pcb saved by KiCad")
    parser.add_argument("--output", required=True, type=Path, help="new placement JSON path")
    args = parser.parse_args(argv)
    try:
        import pcbnew
    except ImportError:
        print("KiCad's pcbnew Python module is required. Use an environment that can import pcbnew.", file=sys.stderr)
        return 2
    try:
        if args.output.suffix.lower() != ".json":
            raise ValueError("Choose a .json filename for the imported layout")
        save_layout(import_placement(pcbnew, args.pcb), args.output)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
