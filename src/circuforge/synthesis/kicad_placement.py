"""Read placement from the CircuForge reference board and its KiCad 9 saves."""

from pathlib import Path
import re

from circuforge.domain.board_outline import MAX_VERTICES

from circuforge.domain.board_placement import (
    FOOTPRINTS, MAX_HOLES, BoardLayout, BoardSize, Keepout, MountingHole, Placement,
    geometry_issues, reference_layout,
)
from circuforge.synthesis.kicad_board import REFERENCE_VALUES


MAX_PCB_BYTES = 1024 * 1024
_TOKEN = re.compile(r'\s+|(?P<delimiter>[()])|(?P<quoted>"(?:[^"\\]|\\.)*")|(?P<atom>[^\s()"\\]+)')
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)")
_NET_ID = re.compile(r"0|[1-9][0-9]{0,8}")
_FORMATS = {"20240108", "20241229"}
_NET_NAMES = {"VIN", "VOUT", "GND"}


def _parse(text):
    roots = []
    stack = [roots]
    position = 0
    for token in _TOKEN.finditer(text):
        if token.start() != position:
            raise ValueError("Malformed KiCad PCB")
        position = token.end()
        delimiter = token["delimiter"]
        if delimiter == "(":
            if len(stack) >= 64:
                raise ValueError("KiCad PCB nesting is too deep")
            node = []
            stack[-1].append(node)
            stack.append(node)
        elif delimiter == ")":
            if len(stack) == 1 or not stack[-1] or not isinstance(stack[-1][0], str):
                raise ValueError("Malformed KiCad PCB")
            stack.pop()
        elif token["quoted"] is not None:
            stack[-1].append(re.sub(r'\\(["\\])', r"\1", token["quoted"][1:-1]))
        elif token["atom"] is not None:
            stack[-1].append(token["atom"])
    if position != len(text) or len(stack) != 1 or len(roots) != 1:
        raise ValueError("Malformed KiCad PCB")
    board = roots[0]
    if not isinstance(board, list) or board[0] != "kicad_pcb":
        raise ValueError("Expected a KiCad PCB")
    return board


def _children(node, name=None):
    return [item for item in node[1:] if isinstance(item, list) and (name is None or item[0] == name)]


def _atoms(node):
    return tuple(item for item in node[1:] if isinstance(item, str))


def _field(node, name, count, *, optional=False):
    matches = _children(node, name)
    if not matches and optional:
        return ()
    if len(matches) != 1 or len(matches[0]) != count + 1 or _children(matches[0]):
        raise ValueError(f"Expected a single KiCad {name} field")
    return _atoms(matches[0])


def _number(atom):
    if len(atom) > 24 or not _NUMBER.fullmatch(atom):
        raise ValueError("Invalid coordinate, size or angle in KiCad PCB")
    return float(atom)


def _at(node):
    matches = _children(node, "at")
    if len(matches) != 1 or len(matches[0]) not in (3, 4) or _children(matches[0]):
        raise ValueError("Expected a single KiCad placement")
    x, y, *angle = map(_number, _atoms(matches[0]))
    return x, y, angle[0] % 360 if angle else 0


def _board_nets(board):
    nets = {}
    for net in _children(board, "net"):
        atoms = _atoms(net)
        if len(net) != 3 or len(atoms) != 2 or atoms[0] in nets:
            raise ValueError("Invalid KiCad board net table")
        number, name = atoms
        if not _NET_ID.fullmatch(number) or (number == "0") != (name == ""):
            raise ValueError("Invalid KiCad board net table")
        nets[number] = name
    names = [name for number, name in nets.items() if number != "0"]
    if len(names) != 3 or set(names) not in (_NET_NAMES, {"/" + name for name in _NET_NAMES}):
        raise ValueError("KiCad PCB requires the three reference nets")
    return nets


def _check_board(board):
    if _field(board, "version", 1)[0] not in _FORMATS:
        raise ValueError("Use a CircuForge PCB export or a board saved in KiCad 9")
    if any(item[0] in {"segment", "arc", "via"} for item in _children(board)):
        raise ValueError("Expected an unrouted reference board without copper zones")
    layers = _one(board, "layers")
    layer_names = [values[0] for item in _children(layers) if (values := _atoms(item))]
    copper = [name for name in layer_names if name.endswith(".Cu")]
    if sorted(copper) != ["B.Cu", "F.Cu"]:
        raise ValueError("Expected two copper layers on the reference board")
    outlines = [
        item for item in _children(board)
        if any(_atoms(layer) == ("Edge.Cuts",) for layer in _children(item, "layer"))
    ]
    if 3 <= len(outlines) <= MAX_VERTICES and all(item[0] == "gr_line" for item in outlines):
        return _polygon(outlines)
    if len(outlines) != 1 or outlines[0][0] != "gr_rect":
        raise ValueError("Expected the reference rectangular board outline")
    corners = {tuple(map(_number, _field(outlines[0], end, 2))) for end in ("start", "end")}
    return BoardSize.from_corners(corners)


def _polygon(lines):
    # KiCad may reorder drawings and reverse individual edges on save.
    adjacent = {}
    for line in lines:
        a, b = (tuple(map(_number, _field(line, field, 2))) for field in ("start", "end"))
        adjacent.setdefault(a, set()).add(b)
        adjacent.setdefault(b, set()).add(a)
    if len(adjacent) != len(lines) or any(len(neighbours) != 2 for neighbours in adjacent.values()):
        raise ValueError("Expected a closed outline with two edges per corner")
    vertices = [min(adjacent)]
    while len(vertices) < len(lines):
        choices = adjacent[vertices[-1]].difference(vertices)
        if not choices:
            raise ValueError("Expected one connected board outline")
        vertices.append(min(choices))
    xs, ys = zip(*vertices)
    return BoardSize(width_mm=max(xs), height_mm=max(ys), vertices=tuple(vertices))


def _one(node, name):
    matches = _children(node, name)
    if len(matches) != 1:
        raise ValueError(f"Expected a single KiCad {name} field")
    return matches[0]


def _read_keepout(zone):
    """Accept only full two-face prohibitions with one rectangular outline."""
    if (_field(zone, "net", 1) != ("0",) or _children(zone, "layer")
            or _field(zone, "layers", 2) not in (("F.Cu", "B.Cu"), ("B.Cu", "F.Cu"))
            or _children(zone, "filled_polygon")):
        raise ValueError("Expected a two-layer keep-out without copper zones")
    rules = _one(zone, "keepout")
    for kind in ("tracks", "vias", "pads", "copperpour", "footprints"):
        if _field(rules, kind, 1) != ("not_allowed",):
            raise ValueError("Partial keep-outs are unsupported")
    pts = _one(_one(zone, "polygon"), "pts")
    if len(pts) != 5 or any(len(p) != 3 or p[0] != "xy" or len(_atoms(p)) != 2 for p in pts[1:]):
        raise ValueError("Expected four keep-out corners")
    points = [tuple(map(_number, _atoms(p))) for p in pts[1:]]
    xs, ys = zip(*points)
    area = Keepout(left=min(xs), top=min(ys), right=max(xs), bottom=max(ys))
    if set(points) != set(area.corners) or any(
            x != u and y != v for (x, y), (u, v) in zip(points, points[1:] + points[:1])):
        raise ValueError("Expected an axis-aligned rectangular keep-out")
    return area


def _property(footprint, name):
    matches = [_atoms(item) for item in _children(footprint, "property") if _atoms(item)[:1] == (name,)]
    if len(matches) != 1 or len(matches[0]) != 2:
        raise ValueError(f"Expected a single footprint {name} property")
    return matches[0][1]


def _read_hole(footprint):
    x, y, angle = _at(footprint)
    pad = _one(footprint, "pad")
    diameter, = map(_number, _field(pad, "drill", 1))
    if (angle or _field(footprint, "layer", 1) != ("F.Cu",)
            or _property(footprint, "Value") != "NPTH"
            or "board_only" not in _atoms(_one(footprint, "attr"))
            or _children(footprint, "zone") or _children(pad, "net")
            or _atoms(pad) != ("", "np_thru_hole", "circle")
            or _at(pad) != (0, 0, 0)
            or tuple(map(_number, _field(pad, "size", 2))) != (diameter, diameter)
            or set(_field(pad, "layers", 2)) != {"*.Cu", "*.Mask"}):
        raise ValueError("Expected a circular, unconnected CircuForge mounting hole")
    return MountingHole(x_mm=x, y_mm=y, diameter_mm=diameter)


def _check_pads(footprint, part, nets, angle):
    models = FOOTPRINTS[part.ref].pads
    pads = _children(footprint, "pad")
    if len(pads) != len(models) or len({_atoms(pad)[:1] for pad in pads}) != len(models):
        raise ValueError(f"{part.ref} pad numbers do not match the reference")
    for number, (pad, model) in enumerate(zip(sorted(pads, key=_atoms), models, strict=True), 1):
        pin = f"{part.ref}.{number}"
        header = bool(model.drill_mm)
        style = ("thru_hole", "rect" if number == 1 else "oval") if header else ("smd", "roundrect")
        net_id, net_name = _field(pad, "net", 2)
        if nets.get(net_id) != net_name or net_name.removeprefix("/") != model.net:
            raise ValueError(f"{pin} must be on {model.net}")
        drill = tuple(map(_number, _field(pad, "drill", 1, optional=not header)))
        layers = set(_field(pad, "layers", 2 if header else 3))
        if (
            _atoms(pad) != (str(number), *style)
            or _at(pad) != (model.x_mm, model.y_mm, angle)
            or tuple(map(_number, _field(pad, "size", 2))) != (model.width_mm, model.height_mm)
            or drill != ((model.drill_mm,) if header else ())
            or layers != ({"*.Cu", "*.Mask"} if header else {"F.Cu", "F.Paste", "F.Mask"})
            or _field(pad, "remove_unused_layers", 1, optional=True) not in ((), ("no",))
        ):
            raise ValueError(f"{pin} pad position, shape, size, drill, angle or layers differ from the reference")


def load_kicad_placement(source: Path) -> BoardLayout:
    """Read the validated placement of the three fixed reference footprints."""
    if source.suffix.lower() != ".kicad_pcb" or not source.is_file():
        raise ValueError("Choose an existing .kicad_pcb file")
    with source.open("rb") as stream:
        data = stream.read(MAX_PCB_BYTES + 1)
    return read_kicad_placement(data)


def read_kicad_placement(data: bytes) -> BoardLayout:
    """Validate reference PCB bytes from a board file or linked project."""
    if len(data) > MAX_PCB_BYTES:
        raise ValueError("The PCB file exceeds the reference board size limit")
    board = _parse(data.decode("utf-8-sig"))
    size = _check_board(board)
    nets = _board_nets(board)
    placements = {}
    holes = {}
    for footprint in _children(board, "footprint"):
        ref = _property(footprint, "Reference")
        if _atoms(footprint) == ("CircuForge:MountingHole_NPTH",):
            if ref in holes or ref not in {f"H{i+1}" for i in range(MAX_HOLES)}:
                raise ValueError("Expected unique mounting hole references")
            holes[ref] = _read_hole(footprint)
            continue
        if ref not in FOOTPRINTS or ref in placements:
            raise ValueError("Expected exactly the J1, R1 and C1 reference footprints")
        if (
            _atoms(footprint) != (FOOTPRINTS[ref].library_id,)
            or _field(footprint, "layer", 1) != ("F.Cu",)
            or _property(footprint, "Value") != REFERENCE_VALUES[ref]
            or _children(footprint, "zone")
        ):
            raise ValueError(f"{ref} does not match the reference top-side footprint and value")
        x, y, angle = _at(footprint)
        if angle not in (0, 90, 180, 270):
            raise ValueError(f"{ref} must use a 0°, 90°, 180° or 270° rotation")
        part = Placement(ref=ref, x_mm=x, y_mm=y, rotation_deg=int(-angle % 360))
        _check_pads(footprint, part, nets, angle)
        placements[ref] = part
    if placements.keys() != FOOTPRINTS.keys():
        raise ValueError("Expected exactly the J1, R1 and C1 reference footprints")
    if set(holes) != {f"H{i+1}" for i in range(len(holes))}:
        raise ValueError("Expected consecutive mounting hole references from H1")
    layout = BoardLayout(size=size, holes=tuple(holes[key] for key in sorted(holes)),
                         keepouts=tuple(map(_read_keepout, _children(board, "zone"))),
                         placements=tuple(placements[part.ref] for part in reference_layout().placements))
    if issues := geometry_issues(layout):
        raise ValueError("Resolve placement geometry before import. " + " ".join(issues))
    return layout
