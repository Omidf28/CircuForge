"""Simple board contours in millimetres, clockwise in screen coordinates."""

from functools import lru_cache
from math import cos, dist, pi, sin
from typing import Annotated

from pydantic import Field


Axis = Annotated[float, Field(strict=True, ge=0, le=100, multiple_of=.001, allow_inf_nan=False)]
Point = tuple[Axis, Axis]
Contour = tuple[Point, ...]
MAX_VERTICES = 64


def edges(points):
    return zip(points, points[1:] + points[:1])


def _cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _touch(a, b, c, d):
    for i in (0, 1):
        if max(min(a[i], b[i]), min(c[i], d[i])) > min(max(a[i], b[i]), max(c[i], d[i])):
            return False
    return _cross(a, b, c)*_cross(a, b, d) <= 0 and _cross(c, d, a)*_cross(c, d, b) <= 0


def validate_contour(points: Contour, width: float, height: float) -> Contour:
    if not points:
        return ()
    if not 3 <= len(points) <= MAX_VERTICES:
        raise ValueError("Use 3–64 outline vertices")
    xs, ys = zip(*points)
    if (min(xs), min(ys), max(xs), max(ys)) != (0, 0, width, height):
        raise ValueError("The outline must span the board dimensions at the origin")
    # Integer micrometres keep collinearity exact at millimetre input precision.
    scaled = tuple((round(x*1000), round(y*1000)) for x, y in points)
    lines = list(edges(scaled))
    for i, (a, b) in enumerate(lines):
        if dist(a, b) < 50 or not _cross(scaled[i-1], a, b):
            raise ValueError("Use distinct corners and edges at least 0.05 mm long")
        for j in range(i+2, len(lines)):
            if i == 0 and j == len(lines)-1:
                continue
            if _touch(a, b, *lines[j]):
                raise ValueError("The outline must not cross or touch itself")
    if sum(x*v-y*u for (x, y), (u, v) in lines) < 0:
        points = points[::-1]
    start = points.index(min(points))
    return points[start:] + points[:start]


def rounded(width, height, radius):
    if not .5 <= radius < min(width, height)/2:
        raise ValueError("Radius must be at least 0.5 mm and less than half the shorter side")
    points = []
    for k, (cx, cy) in enumerate(((radius, radius), (width-radius, radius),
                                  (width-radius, height-radius), (radius, height-radius))):
        for j in range(13):
            angle = pi + k*pi/2 + j*pi/24
            points.append((round(cx+radius*cos(angle), 3), round(cy+radius*sin(angle), 3)))
    return tuple(points)


def l_shape(width, height, cut_width, cut_height, corner="Bottom right"):
    if not (0 < cut_width < width and 0 < cut_height < height):
        raise ValueError("The cut must be smaller than the board")
    x, y = width-cut_width, height-cut_height
    points = ((0, 0), (width, 0), (width, y), (x, y), (x, height), (0, height))
    return tuple((round(width-u if corner.endswith("left") else u, 3),
                  round(height-v if corner.startswith("Top") else v, 3)) for u, v in points)


def _x(line, y):
    (x1, y1), (x2, y2) = line
    return x1 + (x2-x1)*(y-y1)/(y2-y1)


@lru_cache(maxsize=64)
def bands(points: Contour):
    """Split the interior into trapezoids at each vertex Y, including concavities."""
    levels = sorted({y for _, y in points})
    result = []
    for top, bottom in zip(levels, levels[1:]):
        mid = (top+bottom)/2
        lines = [line for line in edges(points) if (line[0][1] < mid) != (line[1][1] < mid)]
        lines.sort(key=lambda line: _x(line, mid))
        result.append((top, bottom, tuple(zip(lines[::2], lines[1::2]))))
    return tuple(result)


def spans(points, top, bottom):
    """X intervals that remain inside the contour for the full vertical range."""
    allowed = [(0., 100.)]
    for low, high, pairs in bands(points):
        a, b = max(low, top), min(high, bottom)
        if a >= b:
            continue
        intervals = [(max(_x(l, a), _x(l, b)), min(_x(r, a), _x(r, b))) for l, r in pairs]
        allowed = [(max(l, x), min(r, u)) for l, r in allowed for x, u in intervals
                   if max(l, x) <= min(r, u) + 1e-9]
    return allowed


def clip_panel(points, box):
    """Intersect a rectangular substrate tile with the board, without filling notches."""
    left, top, right, bottom = box
    for low, high, pairs in bands(points):
        a, b = max(low, top), min(high, bottom)
        if a >= b:
            continue
        for l, r in pairs:
            levels = {a, b}
            for (x1, y1), (x2, y2) in (l, r):
                if x1 != x2:
                    for x in (left, right):
                        y = y1 + (x-x1)*(y2-y1)/(x2-x1)
                        if a < y < b:
                            levels.add(y)
            levels = sorted(levels)
            for y, v in zip(levels, levels[1:]):
                mid = (y+v)/2
                if max(left, _x(l, mid)) >= min(right, _x(r, mid)):
                    continue
                yield ((max(left, _x(l, y)), y), (min(right, _x(r, y)), y),
                       (min(right, _x(r, v)), v), (max(left, _x(l, v)), v))
