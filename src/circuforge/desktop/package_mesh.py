"""Illustrative component surfaces in board millimetres for the PCB preview."""

from dataclasses import dataclass
from functools import lru_cache
from math import ceil, cos, hypot, pi, sin

import numpy as np

from circuforge.domain.board_placement import PACKAGES, Placement, _point, placed_pads

BOARD_THICKNESS_MM = 1.6
PIN_BOTTOM = -BOARD_THICKNESS_MM - 1.6
PIN_TOP = 8.5
Point = tuple[float, float, float]
Face = tuple[Point, ...]


@dataclass(frozen=True)
class Surface:
    name: str
    color: str
    faces: tuple[Face, ...]


def _body(name, color, centre, size, bottom, top, corner, bevel, *, taper=0., steps=1) -> Surface:
    """Loft chamfered rectangular rings with sloping shoulders or a tapered tip."""
    cx, cy = centre
    width, depth = size

    def ring(z, inset):
        x, y = width / 2 - inset, depth / 2 - inset
        c = min(corner, x / 2, y / 2)
        offsets = ((-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c),
                   (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c))
        if steps == 1:
            return tuple((cx + dx, cy + dy, z) for dx, dy in offsets)
        points = []
        for i, (u, v) in enumerate(offsets):
            a, b = offsets[(i+1) % 8]
            # Preserve the short corner bevels and subdivide the long walls.
            for j in range(steps if i % 2 == 0 else 1):
                points.append((cx+u+(a-u)*j/steps, cy+v+(b-v)*j/steps, z))
        return tuple(points)

    rings = (ring(bottom, bevel), ring(bottom + bevel, 0),
             ring(top - (taper or bevel), 0), ring(top, bevel))
    faces = [rings[0][::-1], rings[-1]]
    for lower, upper in zip(rings, rings[1:]):
        for i in range(len(lower)):
            faces.append((lower[i - 1], lower[i], upper[i], upper[i - 1]))
    return Surface(name, color, tuple(faces))


def _solder(centre, index):
    """A curved fillet between the rear annular pad and the square pin."""
    cx, cy = centre
    angles = [i * pi / 8 for i in range(16)]
    rings = [tuple((cx + radius * cos(a), cy + radius * sin(a), -BOARD_THICKNESS_MM - depth)
                   for a in angles)
             for radius, depth in ((.78, .05), (.56, .2), (.46, .39), (.4, .62))]
    faces = [rings[-1][::-1]]
    for upper, lower in zip(rings, rings[1:]):
        for i in range(16):
            faces.append((lower[i - 1], lower[i], upper[i], upper[i - 1]))
    return Surface(f"solder {index}", "#bcc9ce", tuple(faces))


def _round(name, color, profile, *, flat=None, axial=False):
    """Loft radius/height rings. The LED flat faces the cathode."""
    def vertex(radius, z, angle):
        x, y = radius*cos(angle), radius*sin(angle)
        if axial:
            return z, y, 1.45-x
        return (min(flat, x) if flat is not None else x), y, z

    rings = [tuple(vertex(r, z, i*pi/12) for i in range(24)) for r, z in profile]
    faces = [rings[0][::-1], rings[-1]]
    for lo, hi in zip(rings, rings[1:]):
        faces.extend((lo[i-1], lo[i], hi[i], hi[i-1]) for i in range(24))
    return Surface(name, color, tuple(faces))


def _winding():
    """Illustrative enamelled wire rising around the radial ferrite core."""
    turns, steps, sides = 7, 24, 6
    rings = []
    for i in range(turns * steps + 1):
        angle = 2*pi*i/steps
        z = 2.15 + .62*i/steps
        ring = []
        for j in range(sides):
            phase = 2*pi*j/sides
            radius = 3.24 + .265*cos(phase)
            ring.append((radius*cos(angle), radius*sin(angle), z+.265*sin(phase)))
        rings.append(tuple(ring))
    faces = [rings[0], rings[-1][::-1]]
    for a, b in zip(rings, rings[1:]):
        faces.extend((a[j-1], b[j-1], b[j], a[j]) for j in range(sides))
    return Surface("copper winding", "#db7839", tuple(faces))


def _chip_lead(index, pad):
    """Loft a bent strip from the body to the pad, in local package coordinates."""
    x, y = abs(pad.x_mm), pad.y_mm
    # Each station specifies the inner and outer XZ edges plus the strip width.
    if pad.drill_mm:
        stations = (
            (3.07, 2.28, 3.07, 2.56, 1.14),
            (x-.28, 2.28, x-.28, 2.56, 1.14),
            (x-.14, 2.14, x+.14, 2.35, 1.14),
            (x-.14, 1.05, x+.14, 1.05, 1.14),
            (x-.14, .73, x+.14, .73, .48),
            (x-.14, .04, x+.14, .04, .48),
        )
    else:
        stations = (
            (1.89, .82, 1.89, .99, .42),
            (2.10, .82, 2.16, .99, .42),
            (2.21, .73, 2.36, .82, .42),
            (x-.27, .16, x-.12, .26, .42),
            (x-.11, .04, x-.05, .21, .42),
            (x+.43, .04, x+.43, .21, .42),
        )
    side = -1 if pad.x_mm < 0 else 1
    rings = [((side*a, y-width/2, z), (side*a, y+width/2, z),
              (side*b, y+width/2, h), (side*b, y-width/2, h))
             for a, z, b, h, width in stations]
    faces = [rings[0][::-1], rings[-1]]
    for a, b in zip(rings, rings[1:]):
        faces.extend((a[i-1], a[i], b[i], b[i-1]) for i in range(4))
    if side < 0:
        faces = [face[::-1] for face in faces]
    return Surface(f"lead {index}", "#cdd7df", tuple(faces))


def _chip_case(size, bottom, top, bevel, cx, cy, radius):
    """Inlay pin one in the cap. A single large lid can hide a raised dot
    when the renderer sorts faces by their mean depth at an oblique angle.
    """
    case = _body("mould", "#353e4e", (0, 0), size, bottom, top, bevel, bevel,
                 steps=ceil(max(size)/radius))
    base, cap, *walls = case.faces
    dot = []
    for x, y, _ in cap:
        scale = radius/hypot(x-cx, y-cy)
        dot.append((cx+(x-cx)*scale, cy+(y-cy)*scale, top))
    lid = [(cap[i-1], cap[i], dot[i], dot[i-1]) for i in range(len(cap))]
    yield Surface(case.name, case.color, (base, *walls, *lid))
    yield Surface("pin one", "#ecdfb9", (tuple(dot),))


def _chip(key):
    if key in ("DIP8", "T1"):
        width, depth, bottom, top, bevel = 6.35, 9.6, .85, 4.25, .25
        cx, cy, radius = -2.1, -3.75, .45
    else:
        width, depth, bottom, top, bevel = 3.9, 4.9, .18, 1.7, .14
        cx, cy, radius = -1.25, -1.8, .28
    yield from _chip_case((width, depth), bottom, top, bevel, cx, cy, radius)
    for index, pad in enumerate(PACKAGES[key].pads, 1):
        yield _chip_lead(index, pad)


def _mould(key, state):
    if key in ("DIP8", "SOIC8", "T1"):
        yield from _chip(key)
    elif key == "W1":
        yield _body("trimmer", "#1866aa", (0, 0), (9, 9), .8, 4.5, .7, .25)
        yield _round("bezel", "#d4e3ee", ((3.9, 4.5), (3.9, 4.9), (3.65, 5.1)))
        dial = _round("dial", "#143558", ((3.4, 5.1), (3.4, 6.8), (3.1, 7.1)))
        # Inlay two adjacent sectors. A single solid lid can sort in front
        # of a raised pointer when the dial points away from the camera.
        base, cap, *walls = dial.faces
        sectors = [(cap[i-1], cap[i], (0., 0., 7.1)) for i in range(len(cap))]
        yield Surface("dial", dial.color, (base, *walls, *sectors[:18], *sectors[20:]))
        yield Surface("pointer", "#ffdf77", tuple(sectors[18:20]))
    elif key == "S1":
        yield _body("housing", "#a1adbc", (0, 0), (9, 5), .7, 3.9, .35, .15)
        yield _body("slide slot", "#202b36", (0, 0), (7.4, 3), 3.9, 4., .3, .02)
        x = -2 if state == "Open" else 2
        yield _body("slider", "#f3ba55", (x, 0), (2.7, 2.6), 4., 6.6, .22, .12)
    elif key == "B1":
        yield _body("switch base", "#242f3c", (0, 0), (6.4, 6), .7, 3.4, .42, .16)
        yield _body("plate", "#c5cbd0", (0, 0), (6.3, 5.9), 3.4, 3.8, .4, .08)
        z = 4.4 if state == "Pressed" else 6.2
        yield _round("plunger", "#e7483b", ((2, 3.8), (2, z-.2), (1.8, z)))
    elif key == "L1":
        # Keep axial facets shorter than one turn. Matplotlib sorts faces by
        # mean depth, so a single tall wall can occlude the near-side wire.
        core = tuple((2.97, 1.8 + i*.425) for i in range(13))
        yield _round("ferrite", "#434859", ((3.8, .6), (4, .8), (4, 1.75),
                                           *core, (4, 6.95), (4, 8), (3.8, 8.2)))
        yield _winding()
    elif key == "LED1":
        yield _round("rim", "#4a5264", ((2.9, .9), (2.9, 1.9)), flat=2.42)
        dome = tuple((2.5*cos(i*pi/12), 6+2.5*sin(i*pi/12)) for i in range(6))
        yield _round("lens", "#263a48", ((2.5, 1.9), *dome, (.18, 8.49)))
    elif key == "D1":
        yield _body("axial wire", "#bcc9ce", (0, 0), (7.65, .48), 1.21, 1.69, .06, .04)
        yield _round("glass", "#ba5627", ((.88, -2.3), (1, -2.1), (1, 2.1), (.88, 2.3)), axial=True)
        yield _round("cathode band", "#202735", ((1.04, 1.25), (1.04, 1.87)), axial=True)
    elif key == "Q1":
        yield _round("mould", "#384355", ((2.82, 2), (2.95, 2.2), (2.95, 6.6), (2.8, 6.8)))
    else:
        yield _body("power body", "#303a49", (0, 0), (10, 4), 2, 7.9, .32, .24)
        yield _body("tab", "#b8c2cb", (0, -1.94), (9.7, .62), 2.2, 10, .1, .1)
    if key in ("Q1", "M1"):
        top = 6.8 if key == "Q1" else 7.9
        yield _body("pin one", "#ece6cd", (-2, 0), (.55, .55), top, top+.08, .17, .02)


def _device(part, rear, state):
    for i, pad in enumerate(placed_pads(part), 1):
        if not pad.drill_mm:
            continue
        centre = pad.x_mm, pad.y_mm
        if rear:
            yield _solder(centre, i)
            yield _body(f"tail {i}", "#b3bec8", centre, (.5, .5), PIN_BOTTOM, -BOARD_THICKNESS_MM, .04, .1)
        elif part.ref not in ("DIP8", "T1"):
            height = {"D1": 1.56, "LED1": 1.1, "L1": .8}.get(part.ref, 2.3)
            yield _body(f"lead {i}", "#cdd7df", centre, (.5, .5), .02, height, .05, .04)
    if rear:
        return
    for surface in _mould(part.ref, state):
        def transform(x, y, z):
            if surface.name in ("pointer", "dial"):
                angle = (int((state or "40%")[:-1]) - 50) * pi / 60
                x, y = x*cos(angle)-y*sin(angle), x*sin(angle)+y*cos(angle)
            if part.ref == "Q1":
                y = min(y*.68, 1.2)
            return (*_point(part, x, y), z)
        yield Surface(surface.name, surface.color,
                      tuple(tuple(transform(*p) for p in face) for face in surface.faces))


@lru_cache(maxsize=64)
def package_surfaces(part: Placement, *, rear: bool = False, state=None) -> tuple[Surface, ...]:
    """Return separate front and rear geometry so the substrate hides the far side."""
    pads = placed_pads(part)
    surfaces = []
    if part.ref not in ("R1", "C1", "J1", "P1"):
        return tuple(_device(part, rear, state))
    if part.ref in ("J1", "P1"):
        for index, pad in enumerate(pads, 1):
            centre = (pad.x_mm, pad.y_mm)
            if rear:
                surfaces.append(_solder(centre, index))
                surfaces.append(_body(f"tail {index}", "#eab55a", centre, (.64, .64),
                                      PIN_BOTTOM, -BOARD_THICKNESS_MM, .035, .13))
                continue
            surfaces.append(_body(f"insulator {index}", "#354050", centre, (2.54, 2.54),
                                  .05, 2.5, .35, .12))
            surfaces.append(_body(f"post {index}", "#ffca58", centre, (.64, .64),
                                  2.5, PIN_TOP, .035, .18, taper=.38))
    elif not rear:
        resistor = part.ref == "R1"
        centre = (part.x_mm, part.y_mm)
        vertical = part.rotation_deg in (90, 270)

        def size(length, width):
            return (width, length) if vertical else (length, width)

        if resistor:
            surfaces.append(_body("ceramic", "#e9e6d9", centre, size(1.44, 1.2), .07, .51, .04, .035))
            surfaces.append(_body("resistive coating", "#30343f", centre, size(1.42, 1.18),
                                  .51, .64, .055, .035))
        else:
            surfaces.append(_body("dielectric", "#da9753", centre, size(1.44, 1.23), .065, .98, .08, .075))
        for index, pad in enumerate(pads, 1):
            # The 2 mm package ends sit inward from the longer solder lands.
            scale = .85 / abs((pad.y_mm - part.y_mm) if vertical else (pad.x_mm - part.x_mm))
            contact = (part.x_mm + (pad.x_mm - part.x_mm) * scale,
                       part.y_mm + (pad.y_mm - part.y_mm) * scale)
            surfaces.append(_body(f"termination {index}", "#d4dee8", contact, size(.3, 1.25),
                                  .04, .65 if resistor else 1., .045, .045))
    return tuple(surfaces)


def hit_height(part: Placement, origin: np.ndarray, slope: np.ndarray, *, state=None) -> float:
    """Highest intersection with the actual convex faces on a ray XY = origin + slope * Z."""
    # Shear along the ray so picking reduces to a 2D point-in-triangle test.
    triangles = np.array([(face[0], face[i], face[i + 1])
                          for surface in package_surfaces(part, state=state) for face in surface.faces
                          for i in range(1, len(face) - 1)])
    xy = triangles[:, :, :2] - triangles[:, :, 2:] * slope - origin
    a, b, c = xy.transpose(1, 2, 0)
    weights = np.array([b[0] * c[1] - b[1] * c[0], c[0] * a[1] - c[1] * a[0], a[0] * b[1] - a[1] * b[0]])
    area = weights.sum(axis=0)
    inside = (area > 1e-12) & (weights.min(axis=0) >= -1e-12)
    if not inside.any():
        return 0.
    heights = (triangles[inside, :, 2] * weights[:, inside].T).sum(axis=1) / area[inside]
    return float(heights.max())
