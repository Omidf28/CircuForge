"""Deterministic RS-274X, metric Excellon and assembly data for the RC board."""

import csv
from dataclasses import dataclass
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from circuforge.artifacts import require_new_path, write_new_bytes
from circuforge.domain.board_placement import (
    PACKAGES, BoardLayout, Placement, courtyard, geometry_issues, pin_one_mark, placed_pads,
)
from circuforge.domain.ground_plane import fill
from circuforge.domain.dfm import review, review_schematic
from circuforge.domain.schematic import BOARD, Schematic
from circuforge.domain.schematic_router import RoutingOptions, route_schematic
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import DEFAULT_RULES, RoutingRules
from circuforge.synthesis.kicad_board import REFERENCE_VALUES


class _Film:
    """Positive dark artwork in mm, with the KiCad origin and Y pointing up."""

    def __init__(self):
        self.apertures = {}
        self.commands = []

    def select(self, shape, *dimensions):
        spec = shape + "," + "X".join(f"{d:.6f}" for d in dimensions)
        code = self.apertures.setdefault(spec, 10 + len(self.apertures))
        self.commands.append(f"D{code}*")

    def point(self, x, y, op):
        self.commands.append(f"X{round(x*1e6)}Y{round(-y*1e6)}D0{op}*")

    def line(self, points, width):
        self.select("C", width)
        for i, point in enumerate(points):
            self.point(*point, 1 if i else 2)

    def flash(self, x, y, width, height=None):
        if height is None:
            self.select("C", width)
        else:
            self.select("R", width, height)
        self.point(x, y, 3)

    def smd(self, pad, ratio):
        # The union of two bars and four circular flashes is a roundrect.
        x, y, w, h = pad.x_mm, pad.y_mm, pad.width_mm, pad.height_mm
        r = round(min(w, h)*ratio, 6)
        self.flash(x, y, w-2*r, h)
        self.flash(x, y, w, h-2*r)
        for dx in (r-w/2, w/2-r):
            for dy in (r-h/2, h/2-r):
                self.flash(x+dx, y+dy, 2*r)

    def encode(self):
        lines = ["G04 CircuForge RC*", "%FSLAX46Y46*%", "%MOMM*%", "%LPD*%"]
        lines.extend(f"%ADD{code}{spec}*%" for spec, code in self.apertures.items())
        return ("\n".join([*lines, "G01*", *self.commands, "M02*", ""])).encode("ascii")


def _drill(holes, plated):
    tools = sorted({diameter for diameter, _, _ in holes})
    lines = ["M48", ";TYPE=" + ("PLATED" if plated else "NON_PLATED"), "METRIC,TZ"]
    lines.extend(f"T{i:02d}C{d:.6f}" for i, d in enumerate(tools, 1))
    lines.extend(("G90", "%", "G05"))
    for i, diameter in enumerate(tools, 1):
        lines.append(f"T{i:02d}")
        lines.extend(f"X{x:.6f}Y{-y:.6f}" for d, x, y in sorted(holes) if d == diameter)
    return ("\n".join([*lines, "M30", ""])).encode("ascii")


@dataclass(frozen=True)
class _Part:
    ref: str
    value: str
    placement: Placement

    @property
    def footprint(self):
        return PACKAGES[self.placement.ref]


def _reference_parts(layout):
    return tuple(_Part(p.ref, REFERENCE_VALUES[p.ref], p)
                 for p in sorted(layout.placements, key=lambda p: p.ref))


def _bom(parts):
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("Reference", "Quantity", "Value", "Footprint", "Mount"))
    for part in parts:
        writer.writerow((part.ref, 1, part.value, part.footprint.library_id,
                         "THT" if part.footprint.pads[0].drill_mm else "SMD"))
    return output.getvalue().encode("ascii")


def pick_place(layout: BoardLayout) -> bytes:
    return _positions(_reference_parts(layout))


def _positions(parts):
    """Pad centroid in the Gerber frame, counterclockwise from library orientation."""
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("Reference", "Value", "Footprint", "X_mm", "Y_mm", "Rotation_CCW_deg", "Side", "Mount"))
    for part in parts:
        pads = placed_pads(part.placement)
        x = sum(p.x_mm for p in pads)/len(pads)
        y = -sum(p.y_mm for p in pads)/len(pads)
        writer.writerow((part.ref, part.value, part.footprint.library_id,
                         f"{x:.6f}", f"{y:.6f}", (-part.placement.rotation_deg) % 360, "Top",
                         "THT" if pads[0].drill_mm else "SMD"))
    return output.getvalue().encode("ascii")


def _legend(parts, size, exclusions):
    """Place small vector references outside courtyards, skipping crowded sites."""
    glyphs = {
        "B": ((0, .5), (.45, .5), (.6, .35), (.6, .15), (.45, 0), (0, 0),
              (0, 1), (.45, 1), (.6, .85), (.6, .65), (.45, .5)),
        "S": ((.6, 0), (.15, 0), (0, .15), (0, .35), (.15, .5),
              (.45, .5), (.6, .65), (.6, .85), (.45, 1), (0, 1)),
        "T": ((0, 0), (.6, 0), (.3, 0), (.3, 1)),
        "W": ((0, 0), (.1, 1), (.3, .52), (.5, 1), (.6, 0)),
        "U": ((0, 0), (0, .8), (.2, 1), (.4, 1), (.6, .8), (.6, 0)),
        "L": ((0, 0), (0, 1), (.6, 1)),
        "D": ((0, 0), (.35, 0), (.6, .25), (.6, .75), (.35, 1), (0, 1), (0, 0)),
        "P": ((0, 1), (0, 0), (.45, 0), (.6, .15), (.6, .35), (.45, .5), (0, .5)),
        "Q": ((.6, 1), (.32, .65), (.5, .88), (0, .88), (0, 0), (.6, 0), (.6, .88), (.5, .88)),
        "M": ((0, 1), (0, 0), (.3, .55), (.6, 0), (.6, 1)),
        "J": ((0, 0), (.6, 0), (.6, .8), (.4, 1), (.2, 1), (0, .8)),
        "C": ((.6, 0), (.15, 0), (0, .15), (0, .85), (.15, 1), (.6, 1)),
        "R": ((0, 1), (0, 0), (.45, 0), (.6, .15), (.6, .35), (.45, .5), (0, .5), (.6, 1)),
        "0": ((0, 0), (.6, 0), (.6, 1), (0, 1), (0, 0)),
        "2": ((0, .2), (.2, 0), (.5, 0), (.6, .1), (.6, .35), (0, 1), (.6, 1)),
        "3": ((0, 0), (.6, 0), (.6, .5), (.2, .5), (.6, .5), (.6, 1), (0, 1)),
        "4": ((.5, 1), (.5, 0), (0, .65), (.6, .65)),
        "5": ((.6, 0), (0, 0), (0, .5), (.6, .5), (.6, 1), (0, 1)),
        "6": ((.6, 0), (0, 0), (0, 1), (.6, 1), (.6, .5), (0, .5)),
        "7": ((0, 0), (.6, 0), (.15, 1)),
        "8": ((0, .5), (0, 0), (.6, 0), (.6, 1), (0, 1), (0, .5), (.6, .5)),
        "9": ((0, 1), (.6, 1), (.6, 0), (0, 0), (0, .5), (.6, .5)),
        "1": ((0, .25), (.3, 0), (.3, 1)),
    }
    film = _Film()
    occupied = [courtyard(p.placement) for p in parts]
    occupied.extend((*a.corners[0], *a.corners[2]) for a in exclusions)
    for part in parts:
        if mark := pin_one_mark(part.placement):
            film.flash(*mark, .32)
        l, t, r, b = courtyard(part.placement)
        cx, cy = (l+r)/2, (t+b)/2
        extra = len(part.ref)-2
        centre = cx-.7-extra/2
        for x, y in ((centre, t-1.4), (centre, b+.4), (r+.4, cy-.5), (l-1.8-extra, cy-.5)):
            box = (x-.3, y-.3, x+1.9+extra, y+1.3)
            if not size.contains(box, .5) or any(
                    box[0] < u and box[2] > a and box[1] < v and box[3] > h
                    for a, h, u, v in occupied):
                continue
            occupied.append(box)
            for i, char in enumerate(part.ref):
                film.line([(x+i+dx, y+dy) for dx, dy in glyphs[char]], .15)
            break
    return film


def fabrication_files(layout: BoardLayout, rules: RoutingRules = DEFAULT_RULES) -> dict[str, bytes]:
    """Build the exact files used by both the viewer and ZIP writer."""
    if issues := geometry_issues(layout):
        raise ValueError("Resolve placement geometry. " + " ".join(issues))
    route = route_layout(layout, rules=rules)
    plane = fill(layout, route, rules) if layout.ground_plane else ()
    return _files(_reference_parts(layout), layout.size, layout.exclusions, layout.holes,
                  route, plane, review(layout, rules))


def schematic_files(sheet: Schematic, options: RoutingOptions = RoutingOptions(), route=None) -> dict[str, bytes]:
    """Build all layers and assembly data from one validated drawing and routing profile."""
    sheet = Schematic.model_validate(sheet.model_dump())
    from circuforge.domain.pcb_revisions import validate_copper
    route = route_schematic(sheet, options) if route is None else validate_copper(sheet, options, route)
    parts = tuple(_Part(p.ref, p.value, p.footprint) for p in sorted(sheet.parts, key=lambda p: p.ref))
    return _files(parts, BOARD, (), (), route, route.plane, review_schematic(sheet, options, route))


def _files(parts, size, exclusions, holes, route, plane, checks):
    traces = route.require_traces()
    films = {name: _Film() for name in ("F.Cu", "B.Cu", "F.Mask", "B.Mask", "F.Paste", "Edge.Cuts")}
    films["F.SilkS"] = _legend(parts, size, exclusions)
    outline = size.perimeter
    films["Edge.Cuts"].line((*outline, outline[0]), .05)
    plated = []
    mechanical = []
    for part in parts:
        for number, pad in enumerate(placed_pads(part.placement), 1):
            x, y = pad.x_mm, pad.y_mm
            if pad.drill_mm:
                plated.append((pad.drill_mm, x, y))
                for layer in ("F.Cu", "B.Cu", "F.Mask", "B.Mask"):
                    films[layer].flash(x, y, pad.width_mm, pad.height_mm if number == 1 else None)
            else:
                for layer in ("F.Cu", "F.Mask", "F.Paste"):
                    films[layer].smd(pad, .243902 if part.placement.ref == "R1" else .25)
    for hole in holes:
        mechanical.append((hole.diameter_mm, hole.x_mm, hole.y_mm))
        for layer in ("F.Mask", "B.Mask"):
            films[layer].flash(hole.x_mm, hole.y_mm, hole.diameter_mm)
    for trace in traces:
        films[trace.layer].line((trace.start, trace.end), trace.width_mm)
    for via in route.vias:
        plated.append((via.drill_mm, *via.centre))
        for layer in ("F.Cu", "B.Cu"):
            films[layer].flash(*via.centre, via.diameter_mm)
    for x, y, u, v in plane:
        films["B.Cu"].flash((x+u)/2, (y+v)/2, u-x, v-y)

    data = {f"rc-{name}.gbr": film.encode() for name, film in films.items() if film.commands}
    data["rc-PTH.drl"] = _drill(plated, True)
    if mechanical:
        data["rc-NPTH.drl"] = _drill(mechanical, False)
    data["BOM.csv"] = _bom(parts)
    data["PickPlace.csv"] = _positions(parts)
    report = StringIO(newline="")
    writer = csv.writer(report)
    writer.writerow(("Check", "Status", "Local RC profile"))
    for check in checks:
        if not check.passed:
            raise ValueError(f"DFM failed: {check.name} — {check.detail}")
        writer.writerow((check.name, "PASS", check.detail))
    data["DFM.csv"] = report.getvalue().encode("utf-8")
    return data


def export_fabrication(layout: BoardLayout, output: Path, *, rules: RoutingRules = DEFAULT_RULES):
    """Publish one new ZIP only after complete routing and geometry checks."""
    if output.suffix.lower() != ".zip":
        raise ValueError("Choose a .zip filename")
    require_new_path(output)
    _write_archive(output, fabrication_files(layout, rules))


def export_schematic_fabrication(sheet: Schematic, output: Path, *,
                                 options: RoutingOptions = RoutingOptions(), route=None) -> None:
    """Write a new ZIP only if every drawing and local DFM check passed."""
    if output.suffix.lower() != ".zip":
        raise ValueError("Choose a .zip filename")
    require_new_path(output)
    _write_archive(output, schematic_files(sheet, options, route))


def _write_archive(output, data):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, content in sorted(data.items()):
            entry = ZipInfo(name)
            entry.create_system = 0
            archive.writestr(entry, content)
    write_new_bytes(output, buffer.getvalue(), temporary_prefix=".circuforge-fab-")
