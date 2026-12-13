"""Spacing and solid interference for the illustrative RC preview packages."""

from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations, product
from math import dist

import numpy as np
from scipy.spatial import ConvexHull

from circuforge.desktop.package_mesh import Point, package_surfaces
from circuforge.domain.board_placement import BoardLayout, Placement, placed_pads

_EPS_MM = 1e-8


@dataclass(frozen=True)
class Measurement:
    refs: tuple[str, str]
    centres: tuple[tuple[float, float], tuple[float, float]]
    gap_mm: float
    collision: bool

    @property
    def centre_mm(self) -> float:
        return dist(*self.centres)


@dataclass(frozen=True)
class _Solid:
    vertices: tuple[Point, ...]
    centre: np.ndarray
    half_size: np.ndarray


@lru_cache(maxsize=64)
def _solids(part: Placement) -> tuple[_Solid, ...]:
    # Keep the individual convex pieces separate, including the notches
    # between insulators. Only J1 has rear geometry on this fixed board.
    result = []
    for surface in package_surfaces(part):
        points = np.unique([p for face in surface.faces for p in face], axis=0)
        low, high = points.min(axis=0), points.max(axis=0)
        centre = (low + high) / 2
        # Remove translation noise so moves can reuse the same shape pair.
        vertices = tuple(map(tuple, np.round(points - centre, 10)))
        result.append(_Solid(vertices, centre, (high - low) / 2))
    return tuple(result)


@lru_cache(maxsize=128)
def _difference(first: tuple[Point, ...], second: tuple[Point, ...]):
    """A and B intersect exactly when the displacement lies inside A minus B."""
    points = (np.asarray(first)[:, None, :] - np.asarray(second)).reshape(-1, 3)
    hull = ConvexHull(points)
    indices = hull.simplices
    starts = points[indices.ravel()]
    vectors = points[np.roll(indices, 1, axis=1).ravel()] - starts
    return hull.equations, starts, vectors, (vectors * vectors).sum(axis=1)


def _separation(a: _Solid, b: _Solid) -> float:
    planes, starts, vectors, lengths_sq = _difference(a.vertices, b.vertices)
    point = b.centre - a.centre
    normals, offsets = planes[:, :3], planes[:, 3]
    signed = normals @ point + offsets
    face = signed.argmax()
    distance = signed[face]
    if distance <= _EPS_MM:
        return float(distance)
    # An interior face projection is the nearest point. Otherwise the
    # minimum is on an edge or vertex of the triangulated hull.
    projection = point - distance * normals[face]
    if (normals @ projection + offsets).max() <= _EPS_MM:
        return float(distance)
    delta = point - starts
    t = np.clip((delta * vectors).sum(axis=1) / lengths_sq, 0, 1)
    return float(np.linalg.norm(delta - t[:, None] * vectors, axis=1).min())


def _centre(part: Placement) -> tuple[float, float]:
    pads = placed_pads(part)
    return (sum(p.x_mm for p in pads) / len(pads), sum(p.y_mm for p in pads) / len(pads))


@lru_cache(maxsize=128)
def measure_pair(first: Placement, second: Placement) -> Measurement:
    """Return planar centre spacing, minimum 3D gap and strict volume overlap."""
    if first.ref == second.ref:
        raise ValueError("Choose two different components")
    pairs = []
    for a, b in product(_solids(first), _solids(second)):
        gaps = np.abs(a.centre - b.centre) - a.half_size - b.half_size
        pairs.append((float(np.linalg.norm(np.maximum(gaps, 0))), a, b))
    best = float("inf")
    for lower, a, b in sorted(pairs, key=lambda item: item[0]):
        if lower > best + _EPS_MM:
            break
        best = min(best, _separation(a, b))
        if best < -_EPS_MM:
            break
    return Measurement((first.ref, second.ref), (_centre(first), _centre(second)),
                       best if best > _EPS_MM else 0., best < -_EPS_MM)


def measurements(layout: BoardLayout) -> tuple[Measurement, ...]:
    return tuple(measure_pair(a, b) for a, b in combinations(layout.placements, 2))
