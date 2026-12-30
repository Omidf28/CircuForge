"""Geometry and persistence for the two-layer reference RC placement."""

from dataclasses import asdict, dataclass
from itertools import combinations
import json
from pathlib import Path
from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_serializer, model_validator

from circuforge.artifacts import write_new_text
from circuforge.domain.board_outline import MAX_VERTICES, Contour, spans, validate_contour
from circuforge.domain.routing_rules import DEFAULT_RULES, RoutingRules
from circuforge.domain.specs import Model

BOARD_WIDTH_MM, BOARD_HEIGHT_MM = 40.0, 25.0
BOARD_LAYERS = 2
MAX_LAYOUT_BYTES = 16 * 1024
Ref = Literal["R1", "C1", "J1"]
Rotation = Literal[0, 90, 180, 270]
Coordinate = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1000, le=1000)]
Bounds = tuple[float, float, float, float]


@dataclass(frozen=True)
class Pad:
    net: str
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    drill_mm: float = 0.0


@dataclass(frozen=True)
class Footprint:
    library_id: str
    courtyard: Bounds
    pads: tuple[Pad, ...]
    pin_one_mark: tuple[float, float] | None = None


@dataclass(frozen=True)
class GeometryFinding:
    refs: tuple[Ref, ...]
    message: str
    overlap: Bounds | None = None
    keepout_bounds: Bounds | None = None


# Courtyard extents and pad coordinates from the pinned KiCad library in docs/BOARD_PLACEMENT.md.
FOOTPRINTS = MappingProxyType({
    "R1": Footprint("Resistor_SMD:R_0805_2012Metric", (-1.68, -.95, 1.68, .95),
                    (Pad("VIN", -.9125, 0, 1.025, 1.4), Pad("VOUT", .9125, 0, 1.025, 1.4))),
    "C1": Footprint("Capacitor_SMD:C_0805_2012Metric", (-1.7, -.98, 1.7, .98),
                    (Pad("VOUT", -.95, 0, 1, 1.45), Pad("GND", .95, 0, 1, 1.45))),
    "J1": Footprint("Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", (-1.8, -1.8, 1.8, 6.85),
                    (Pad("VIN", 0, 0, 1.7, 1.7, 1), Pad("VOUT", 0, 2.54, 1.7, 1.7, 1),
                     Pad("GND", 0, 5.08, 1.7, 1.7, 1))),
})


def _inline(names: str, pitch: float = 2.54) -> tuple[Pad, ...]:
    return tuple(Pad(name, (i - (len(names)-1)/2)*pitch, 0, 1.7, 1.7, 1)
                 for i, name in enumerate(names))


def _dual_inline(pitch: float, span: float, width: float, height: float,
                 drill: float = 0., *, timer=False) -> tuple[Pad, ...]:
    """Counterclockwise top view, pad 1 at the upper left."""
    labels = ("NC", "IN-", "IN+", "V-", "NC", "OUT", "V+", "NC")
    if timer:
        labels = ("GND", "TRIG", "OUT", "RESET", "CV", "THR", "DIS", "VCC")
    return tuple(Pad(name, -span/2 if i < 4 else span/2,
                     (i - 1.5 if i < 4 else 5.5 - i)*pitch, width, height, drill)
                 for i, name in enumerate(labels))


PACKAGES = MappingProxyType({
    **FOOTPRINTS,
    "T1": Footprint("CircuForge:NE555_DIP8_W7.62", (-5.1, -5.6, 5.1, 5.6),
                    _dual_inline(2.54, 7.62, 1.7, 1.7, 1, timer=True), (-3.81, -5.15)),
    "W1": Footprint("CircuForge:Trimmer_100k_P2.54", (-5, -5, 5, 5),
                    _inline("AWB", 2.54), (-3.9, 0)),
    "S1": Footprint("CircuForge:Slide_SPST_P5.08", (-5, -3, 5, 3), _inline("12", 5.08)),
    "B1": Footprint("CircuForge:Push_NO_P5.08", (-3.9, -3.5, 3.9, 3.5), _inline("12", 5.08)),
    "DIP8": Footprint("CircuForge:OpAmp_DIP8_W7.62", (-5.1, -5.6, 5.1, 5.6),
                      _dual_inline(2.54, 7.62, 1.7, 1.7, 1), (-3.81, -5.15)),
    "SOIC8": Footprint("CircuForge:OpAmp_SOIC8_P1.27", (-3.8, -2.85, 3.8, 2.85),
                       _dual_inline(1.27, 5.4, 1.5, .6), (-2.7, -2.65)),
    "L1": Footprint("CircuForge:Radial_8mm_P5.08", (-4.5, -4.5, 4.5, 4.5), _inline("12", 5.08)),
    "D1": Footprint("CircuForge:Axial_AK_P7.62", (-5, -1.6, 5, 1.6), _inline("AK", 7.62)),
    "LED1": Footprint("CircuForge:LED_5mm_AK", (-3.2, -3.2, 3.2, 3.2), _inline("AK")),
    "Q1": Footprint("CircuForge:TO92_CBE_P2.54", (-3.8, -2.4, 3.8, 2.4), _inline("CBE")),
    "M1": Footprint("CircuForge:Power_DGS_P2.54", (-5.6, -3, 5.6, 3), _inline("DGS")),
    "P1": Footprint("CircuForge:Supply_1x01", (-1.8, -1.8, 1.8, 1.8), _inline("+")),
})


class Placement(Model):
    ref: Ref
    x_mm: Coordinate
    y_mm: Coordinate
    rotation_deg: Rotation = 0

    @model_validator(mode="before")
    @classmethod
    def integer_rotation(cls, data):
        if isinstance(data, dict) and "rotation_deg" in data and type(data["rotation_deg"]) is not int:
            raise ValueError("Rotation must be an integer number of degrees")
        return data


class PackagePlacement(Placement):
    ref: Literal["R1", "C1", "J1", "L1", "D1", "LED1", "Q1", "M1", "P1", "DIP8", "SOIC8",
                 "T1", "W1", "S1", "B1"]


Dimension = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=10, le=100, multiple_of=.001)]


class BoardSize(Model):
    width_mm: Dimension
    height_mm: Dimension
    vertices: Annotated[Contour, Field(max_length=MAX_VERTICES)] = ()

    @field_validator("vertices")
    @classmethod
    def check_shape(cls, points, info):
        if "width_mm" not in info.data or "height_mm" not in info.data:
            return points
        return validate_contour(points, info.data["width_mm"], info.data["height_mm"])

    @model_serializer(mode="wrap")
    def serialize(self, handler):
        data = handler(self)
        if not self.vertices:
            data.pop("vertices", None)
        return data

    @property
    def perimeter(self) -> Contour:
        return self.vertices or ((0., 0.), (self.width_mm, 0.), (self.width_mm, self.height_mm), (0., self.height_mm))

    def contains(self, box: Bounds, margin: float = 0.) -> bool:
        left, top, right, bottom = box
        if not (margin <= left <= right <= self.width_mm-margin
                and margin <= top <= bottom <= self.height_mm-margin):
            return False
        return not self.vertices or any(
            x <= left-margin+1e-9 and right+margin <= u+1e-9
            for x, u in spans(self.vertices, top-margin, bottom+margin))

    def __str__(self):
        return f"{self.width_mm:g} × {self.height_mm:g}"

    @classmethod
    def from_corners(cls, corners: set[tuple[float, float]]) -> "BoardSize":
        if len(corners) != 2 or (0, 0) not in corners:
            raise ValueError("Expected a rectangular board outline at the origin")
        (width, height), = corners - {(0, 0)}
        try:
            return cls(width_mm=width, height_mm=height)
        except ValueError as exc:
            raise ValueError("Expected a board outline of 10–100 mm per side with up to three decimals") from exc


DEFAULT_SIZE = BoardSize(width_mm=BOARD_WIDTH_MM, height_mm=BOARD_HEIGHT_MM)
MAX_KEEPOUTS = 8
Edge = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=100, multiple_of=.001)]


class Keepout(Model):
    """Axis-aligned exclusion on both faces, measured from the board origin."""

    left: Edge
    top: Edge
    right: Edge
    bottom: Edge

    @model_validator(mode="after")
    def positive_area(self):
        if self.right <= self.left or self.bottom <= self.top:
            raise ValueError("Keep-out needs positive width and height")
        return self

    @property
    def corners(self):
        return ((self.left, self.top), (self.right, self.top),
                (self.right, self.bottom), (self.left, self.bottom))


MAX_HOLES = 8
HOLE_MARGIN_MM = .75


class MountingHole(Model):
    """Unplated drill with a fixed square mechanical reservation."""

    x_mm: Edge
    y_mm: Edge
    diameter_mm: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1, le=8, multiple_of=.01)]

    @property
    def reservation(self) -> Keepout:
        r = self.diameter_mm / 2 + HOLE_MARGIN_MM
        return Keepout(left=round(self.x_mm-r, 3), top=round(self.y_mm-r, 3),
                       right=round(self.x_mm+r, 3), bottom=round(self.y_mm+r, 3))


Net = Literal["VIN", "VOUT", "GND"]
CopperAxis = Annotated[float, Field(strict=True, ge=0, le=100, multiple_of=.000001, allow_inf_nan=False)]
CopperPoint = tuple[CopperAxis, CopperAxis]
MAX_TRACKS = 64
MAX_VIAS = 8


class Track(Model):
    net: Net
    start: CopperPoint
    end: CopperPoint
    layer: Literal["F.Cu", "B.Cu"] = "F.Cu"


class ManualCopper(Model):
    """A complete snapshot, possibly still in progress. Widths come from the board rules."""

    tracks: Annotated[tuple[Track, ...], Field(max_length=MAX_TRACKS)] = ()
    vias: Annotated[tuple[tuple[Net, CopperPoint], ...], Field(max_length=MAX_VIAS)] = ()
    locked_nets: tuple[Net, ...] = ()

    @model_validator(mode="after")
    def validate_locks(self):
        nets = {track.net for track in self.tracks}
        if len(set(self.locked_nets)) != len(self.locked_nets) or not nets.issuperset(self.locked_nets):
            raise ValueError("Lock each routed net at most once")
        return self

    @model_validator(mode="before")
    @classmethod
    def legacy_via(cls, data):
        if isinstance(data, dict) and "via" in data:
            if "vias" in data:
                raise ValueError("Mixed via formats")
            data = data.copy()
            via = data.pop("via")
            data["vias"] = () if via is None else (via,)
        return data

    @property
    def via(self):
        """Single-via compatibility for older callers."""
        return self.vias[0] if self.vias else None

    @model_serializer(mode="wrap")
    def serialize(self, handler):
        data = handler(self)
        if not self.locked_nets:
            data.pop("locked_nets", None)
        if len(self.vias) <= 1 and not self.locked_nets:
            values = data.pop("vias")
            data["via"] = values[0] if values else None
        return data

    def without(self, net: Net) -> "ManualCopper":
        if net in self.locked_nets:
            raise ValueError(f"Unlock {net} before editing")
        return ManualCopper(tracks=tuple(t for t in self.tracks if t.net != net),
                            locked_nets=self.locked_nets,
                            vias=tuple(v for v in self.vias if v[0] != net))


class BoardLayout(Model):
    schema_version: Literal["circuforge-rc-board-v1"] = "circuforge-rc-board-v1"
    design: Literal["reference-rc-lowpass"] = "reference-rc-lowpass"
    placements: Annotated[tuple[Placement, ...], Field(min_length=3, max_length=3)]
    size: BoardSize = DEFAULT_SIZE
    locked: Annotated[tuple[Ref, ...], Field(max_length=3)] = ()
    keepouts: Annotated[tuple[Keepout, ...], Field(max_length=MAX_KEEPOUTS)] = ()
    holes: Annotated[tuple[MountingHole, ...], Field(max_length=MAX_HOLES)] = ()
    copper: ManualCopper | None = None
    ground_plane: Annotated[bool, Field(strict=True)] = False

    @property
    def exclusions(self) -> tuple[Keepout, ...]:
        return self.keepouts + tuple(h.reservation for h in self.holes)

    @field_validator("locked")
    @classmethod
    def unique_locks(cls, refs: tuple[Ref, ...]) -> tuple[Ref, ...]:
        if len(set(refs)) != len(refs):
            raise ValueError("Duplicate locked component")
        return tuple(sorted(refs))

    @model_serializer(mode="wrap")
    def serialize(self, handler):
        data = handler(self)
        if self.size == DEFAULT_SIZE:
            data.pop("size", None)
        if not self.locked:
            data.pop("locked", None)
        if not self.keepouts:
            data.pop("keepouts", None)
        if not self.holes:
            data.pop("holes", None)
        if self.copper is None:
            data.pop("copper", None)
        if not self.ground_plane:
            data.pop("ground_plane", None)
        return data

    @model_validator(mode="after")
    def complete_design(self):
        if {placement.ref for placement in self.placements} != FOOTPRINTS.keys():
            raise ValueError("The reference board requires exactly one R1, C1 and J1")
        if len(set(self.keepouts)) != len(self.keepouts):
            raise ValueError("Duplicate keep-out")
        if any(not self.size.contains((*k.corners[0], *k.corners[2])) for k in self.keepouts):
            raise ValueError("Keep-outs must fit inside the board")
        zones = [h.reservation for h in self.holes]
        if any(not self.size.contains((*z.corners[0], *z.corners[2])) for z in zones):
            raise ValueError("Mounting holes and margins must fit inside the board")
        for a, b in combinations(zones, 2):
            if max(a.left, b.left) < min(a.right, b.right) and max(a.top, b.top) < min(a.bottom, b.bottom):
                raise ValueError("Mounting hole margins overlap")
        return self

    def _updated(self, **changes) -> "BoardLayout":
        # model_copy(update=...) bypasses validation of the new board geometry.
        return BoardLayout.model_validate(dict(self) | changes)

    def with_placements(self, parts: tuple[Placement, ...]) -> "BoardLayout":
        return self._updated(placements=parts)

    def with_holes(self, holes: tuple[MountingHole, ...]) -> "BoardLayout":
        return self._updated(holes=holes)

    def with_copper(self, copper: ManualCopper | None) -> "BoardLayout":
        return self._updated(copper=copper)

    def with_ground_plane(self, enabled: bool) -> "BoardLayout":
        return self._updated(ground_plane=enabled)

    def with_keepouts(self, areas: tuple[Keepout, ...]) -> "BoardLayout":
        return self._updated(keepouts=areas)

    def with_locks(self, refs: tuple[Ref, ...]) -> "BoardLayout":
        return self._updated(locked=refs)

    def place(self, replacement: Placement) -> "BoardLayout":
        return self.with_placements(tuple(
            replacement if part.ref == replacement.ref else part for part in self.placements
        ))

    def resized(self, size: BoardSize, *, scale_centres: bool = False) -> "BoardLayout":
        if size == self.size or not scale_centres:
            return self._updated(size=size)
        parts = []
        for part in self.placements:
            if part.ref in self.locked:
                parts.append(part)
                continue
            pads = placed_pads(part)
            cx = sum(p.x_mm for p in pads) / len(pads)
            cy = sum(p.y_mm for p in pads) / len(pads)
            x1, y1, x2, y2 = courtyard(part)
            # Keep the footprint intact and leave room for edge clearance.
            dx = min(max(cx * (size.width_mm / self.size.width_mm - 1), .5 - x1), size.width_mm - .5 - x2)
            dy = min(max(cy * (size.height_mm / self.size.height_mm - 1), .5 - y1), size.height_mm - .5 - y2)
            parts.append(Placement(ref=part.ref, x_mm=round(part.x_mm + dx, 6),
                                   y_mm=round(part.y_mm + dy, 6), rotation_deg=part.rotation_deg))
        return self._updated(size=size, placements=tuple(parts))


def reference_layout() -> BoardLayout:
    return BoardLayout(placements=(
        Placement(ref="J1", x_mm=7, y_mm=9),
        Placement(ref="R1", x_mm=19, y_mm=9),
        Placement(ref="C1", x_mm=26, y_mm=15, rotation_deg=90),
    ))


@dataclass(frozen=True)
class BoardDocument:
    layout: BoardLayout
    rules: RoutingRules = DEFAULT_RULES


def _unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field in board layout")
    return result


def load_board_document(path: Path) -> BoardDocument:
    """Read v1–v11 layouts, requiring an explicit version for each extension."""
    with path.open("rb") as stream:
        data = stream.read(MAX_LAYOUT_BYTES + 1)
    if len(data) > MAX_LAYOUT_BYTES:
        raise ValueError("Board layout exceeds the input size limit")
    try:
        raw = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_fields)
    except RecursionError as exc:
        raise ValueError("Board layout is nested too deeply") from exc
    rules = DEFAULT_RULES
    version = raw.get("schema_version") if isinstance(raw, dict) else None
    if version == "circuforge-rc-board-v11":
        version = raw.pop("base_version", None)
        if raw.get("ground_plane") is not True or version not in {
                f"circuforge-rc-board-v{i}" for i in range(1, 11)}:
            raise ValueError("Expected a ground plane and base version in the v11 layout")
        raw["schema_version"] = version
    elif isinstance(raw, dict) and "ground_plane" in raw:
        raise ValueError("Ground planes require a v11 layout")
    size = raw.get("size") if isinstance(raw, dict) else None
    copper = raw.get("copper") if isinstance(raw, dict) else None
    if version == "circuforge-rc-board-v10":
        if (not isinstance(copper, dict) or not isinstance(copper.get("locked_nets"), list)
                or not copper["locked_nets"] or not isinstance(copper.get("vias"), list) or "via" in copper):
            raise ValueError("Expected locked nets and vias in the v10 layout")
        version = "circuforge-rc-board-v8"
    elif isinstance(copper, dict) and "locked_nets" in copper:
        raise ValueError("Route locks require a v10 layout")
    elif version == "circuforge-rc-board-v9":
        copper = raw.get("copper")
        if (not isinstance(copper, dict) or not isinstance(copper.get("vias"), list)
                or len(copper["vias"]) < 2 or "via" in copper):
            raise ValueError("Expected a list of multiple vias in the v9 layout")
        version = "circuforge-rc-board-v8"
    elif isinstance(raw, dict) and isinstance(raw.get("copper"), dict) and "vias" in raw["copper"]:
        raise ValueError("Multiple vias require a v9 layout")
    if version == "circuforge-rc-board-v8":
        if not isinstance(raw.get("copper"), dict) or not isinstance(raw["copper"].get("tracks"), list):
            raise ValueError("Expected manual tracks in the v8 layout")
        if not isinstance(size, dict):
            raise ValueError("Expected board dimensions in the v8 layout")
        version = next((f"circuforge-rc-board-v{n}" for key, n in
                        (("holes", 6), ("keepouts", 5), ("locked", 4)) if key in raw), "circuforge-rc-board-v3")
        if "vertices" in size:
            version = "circuforge-rc-board-v7"
    elif isinstance(raw, dict) and "copper" in raw:
        raise ValueError("Manual tracks require a v8 layout")
    if version == "circuforge-rc-board-v7":
        if not isinstance(size, dict) or not isinstance(size.get("vertices"), list) or not size["vertices"]:
            raise ValueError("Expected a board outline in the v7 layout")
        version = next((f"circuforge-rc-board-v{n}" for key, n in
                        (("holes", 6), ("keepouts", 5), ("locked", 4)) if key in raw), "circuforge-rc-board-v3")
    elif isinstance(size, dict) and "vertices" in size:
        raise ValueError("Custom outlines require a v7 layout")
    if version == "circuforge-rc-board-v6":
        if not isinstance(raw.get("holes"), list) or not raw["holes"]:
            raise ValueError("Expected a nonempty list of mounting holes")
        version = "circuforge-rc-board-v5" if "keepouts" in raw else (
            "circuforge-rc-board-v4" if "locked" in raw else "circuforge-rc-board-v3")
    elif isinstance(raw, dict) and "holes" in raw:
        raise ValueError("Mounting holes require a v6 layout")
    if version == "circuforge-rc-board-v5":
        if not isinstance(raw.get("keepouts"), list) or not raw["keepouts"]:
            raise ValueError("Expected a nonempty list of keep-outs")
        version = "circuforge-rc-board-v4" if "locked" in raw else "circuforge-rc-board-v3"
    elif isinstance(raw, dict) and "keepouts" in raw:
        raise ValueError("Keep-outs require a v5 layout")
    if version == "circuforge-rc-board-v4":
        if not isinstance(raw.get("locked"), list) or not raw["locked"]:
            raise ValueError("Expected a nonempty list of locked components")
    elif isinstance(raw, dict) and "locked" in raw:
        raise ValueError("Placement locks require a v4 layout")
    if version in ("circuforge-rc-board-v3", "circuforge-rc-board-v4"):
        if not isinstance(raw.get("size"), dict):
            raise ValueError("Expected board dimensions in the v3 or v4 layout")
    elif isinstance(raw, dict) and "size" in raw:
        raise ValueError("Custom board dimensions require a v3 layout")
    if version in ("circuforge-rc-board-v2", "circuforge-rc-board-v3", "circuforge-rc-board-v4"):
        values = raw.pop("routing", None)
        if not isinstance(values, dict) or values.keys() != asdict(DEFAULT_RULES).keys():
            raise ValueError("Expected exactly four routing settings in the v2, v3 or v4 layout")
        rules = RoutingRules(**values)
        raw["schema_version"] = "circuforge-rc-board-v1"
    return BoardDocument(BoardLayout.model_validate(raw), rules)


def load_layout(path: Path) -> BoardLayout:
    return load_board_document(path).layout


def save_layout(layout: BoardLayout, path: Path, *, rules: RoutingRules = DEFAULT_RULES) -> None:
    destination = path.parent.resolve() / path.name
    if layout.copper is not None:
        document = layout.model_dump(mode="json")
        version = "v9" if len(layout.copper.vias) > 1 else "v8"
        if layout.copper.locked_nets:
            version = "v10"
        document.update(schema_version=f"circuforge-rc-board-{version}", size=layout.size.model_dump(), routing=asdict(rules))
        content = json.dumps(document, separators=(",", ":"), allow_nan=False)
    elif rules == DEFAULT_RULES and layout.size == DEFAULT_SIZE and not layout.locked and not layout.exclusions:
        content = layout.model_dump_json(indent=2)
    else:
        document = layout.model_dump(mode="json")
        version = "v2" if layout.size == DEFAULT_SIZE else "v3"
        if layout.locked or layout.exclusions:
            version = "v6" if layout.holes else "v5" if layout.keepouts else "v4"
            document["size"] = layout.size.model_dump()
        if layout.size.vertices:
            version = "v7"
        document.update(schema_version=f"circuforge-rc-board-{version}", routing=asdict(rules))
        content = json.dumps(document, indent=2, allow_nan=False)
    if layout.ground_plane:
        document = json.loads(content)
        document.update(base_version=document["schema_version"], schema_version="circuforge-rc-board-v11")
        content = json.dumps(document, separators=(",", ":"), allow_nan=False)
    if len(content.encode("utf-8")) + 1 > MAX_LAYOUT_BYTES:
        raise ValueError("Board layout exceeds the input size limit")
    write_new_text(destination, content + "\n", temporary_prefix=".circuforge-placement-")


def _point(part: Placement, x: float, y: float) -> tuple[float, float]:
    # Screen/board Y increases downwards, so positive rotation is clockwise.
    dx, dy = ((x, y), (-y, x), (-x, -y), (y, -x))[part.rotation_deg // 90]
    return part.x_mm + dx, part.y_mm + dy


def courtyard(part: Placement) -> Bounds:
    x1, y1, x2, y2 = PACKAGES[part.ref].courtyard
    a, b = _point(part, x1, y1), _point(part, x2, y2)
    return min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])


def pin_one_mark(part: Placement) -> tuple[float, float] | None:
    mark = PACKAGES[part.ref].pin_one_mark
    return _point(part, *mark) if mark else None


def placed_pads(part: Placement) -> tuple[Pad, ...]:
    pads = []
    for pad in PACKAGES[part.ref].pads:
        width, height = pad.width_mm, pad.height_mm
        if part.rotation_deg in (90, 270):
            width, height = height, width
        pads.append(Pad(pad.net, *_point(part, pad.x_mm, pad.y_mm), width, height, pad.drill_mm))
    return tuple(pads)


def geometry_findings(layout: BoardLayout) -> tuple[GeometryFinding, ...]:
    boxes = [(part.ref, courtyard(part)) for part in layout.placements]
    findings = [
        GeometryFinding((ref,), f"{ref} extends outside the board")
        for ref, box in boxes if not layout.size.contains(box)
    ]
    for index, area in enumerate(layout.exclusions, 1):
        hole = index - len(layout.keepouts)
        name = f"mounting hole H{hole} margin" if hole > 0 else f"keep-out {index}"
        for ref, (left, top, right, bottom) in boxes:
            x1, y1 = max(left, area.left), max(top, area.top)
            x2, y2 = min(right, area.right), min(bottom, area.bottom)
            if x1 < x2 and y1 < y2:
                findings.append(GeometryFinding((ref,), f"{ref} overlaps {name}", (x1, y1, x2, y2),
                                                (area.left, area.top, area.right, area.bottom)))
    for (left, a), (right, b) in combinations(boxes, 2):
        x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
        if x1 < x2 and y1 < y2:
            findings.append(GeometryFinding((left, right), f"{left} overlaps {right}", (x1, y1, x2, y2)))
    return tuple(findings)


def geometry_issues(layout: BoardLayout) -> tuple[str, ...]:
    return tuple(finding.message for finding in geometry_findings(layout))
