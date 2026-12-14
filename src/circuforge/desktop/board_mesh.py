"""Planar faces and unplated bores for the rectangular RC substrate."""

from math import cos, pi, sin

from circuforge.domain.board_outline import clip_panel, edges
from circuforge.domain.board_placement import BoardLayout, Bounds


def _subtract(box: Bounds, cut: Bounds):
    """Partition a rectangle outside a square without overlapping faces."""
    l, t, r, b = box
    x1, y1, x2, y2 = max(l, cut[0]), max(t, cut[1]), min(r, cut[2]), min(b, cut[3])
    if x1 >= x2 or y1 >= y2:
        yield box
        return
    for rect in ((l, t, x1, b), (x2, t, r, b), (x1, t, x2, y1), (x1, y2, x2, b)):
        if rect[0] < rect[2] and rect[1] < rect[3]:
            yield rect


def drilled_faces(layout: BoardLayout, thickness: float):
    """Tile both skins around disjoint drill reservations and connect the rims."""
    width, height = layout.size.width_mm, layout.size.height_mm
    panels = [(0., 0., width, height)]
    skins, bores = [], []
    for hole in layout.holes:
        area = hole.reservation
        box = area.left, area.top, area.right, area.bottom
        panels = [piece for panel in panels for piece in _subtract(panel, box)]
        inner, outer = [], []
        # Include the four diagonal directions so the outer loop hits every corner.
        for i in range(48):
            x, y = cos(i*pi/24), sin(i*pi/24)
            for loop, radius in ((inner, hole.diameter_mm / 2),
                                 (outer, (area.right - area.left) / (2 * max(abs(x), abs(y))))):
                loop.append((hole.x_mm + x*radius, hole.y_mm + y*radius))
        for i, p in enumerate(inner):
            skins.append((inner[i-1], outer[i-1], outer[i], p))
            bores.append((inner[i-1], p))
    for l, t, r, b in panels:
        if layout.size.vertices:
            skins.extend(clip_panel(layout.size.vertices, (l, t, r, b)))
        else:
            skins.append(((l, t), (r, t), (r, b), (l, b)))
    for face in skins:
        for z in (0., -thickness):
            yield [(x, y, z) for x, y in face], "#21604b"
    for segments, color in ((edges(layout.size.perimeter), "#173e34"), (bores, "#b18c58")):
        for (x, y), (u, v) in segments:
            yield [(x, y, 0.), (u, v, 0.), (u, v, -thickness), (x, y, -thickness)], color
