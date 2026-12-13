"""Illustrative component surfaces in board millimetres for the RC preview."""

from dataclasses import dataclass
from functools import lru_cache
from math import cos, pi, sin

import numpy as np

from circuforge.domain.board_placement import Placement, placed_pads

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


def _body(name, color, centre, size, bottom, top, corner, bevel, *, taper=0.) -> Surface:
    """Loft chamfered rectangular rings with sloping shoulders or a tapered tip."""
    cx, cy = centre
    width, depth = size

    def ring(z, inset):
        x, y = width / 2 - inset, depth / 2 - inset
        c = min(corner, x / 2, y / 2)
        offsets = ((-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c),
                   (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c))
        return tuple((cx + dx, cy + dy, z) for dx, dy in offsets)

    rings = (ring(bottom, bevel), ring(bottom + bevel, 0),
             ring(top - (taper or bevel), 0), ring(top, bevel))
    faces = [rings[0][::-1], rings[-1]]
    for lower, upper in zip(rings, rings[1:]):
        for i in range(8):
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


@lru_cache(maxsize=64)
def package_surfaces(part: Placement, *, rear: bool = False) -> tuple[Surface, ...]:
    """Return separate front and rear geometry so the substrate hides the far side."""
    pads = placed_pads(part)
    surfaces = []
    if part.ref == "J1":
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


def hit_height(part: Placement, origin: np.ndarray, slope: np.ndarray) -> float:
    """Highest intersection with the actual convex faces on a ray XY = origin + slope * Z."""
    # Shear along the ray so picking reduces to a 2D point-in-triangle test.
    triangles = np.array([(face[0], face[i], face[i + 1])
                          for surface in package_surfaces(part) for face in surface.faces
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
