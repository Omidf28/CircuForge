"""Orthogonal schematic display paths, independent of electrical connectivity."""
from collections import defaultdict

from circuforge.domain.schematic import DRAW_COLS, DRAW_ROWS


def junctions(paths):
    """Mark tees and branches, never an incidental crossing."""
    segments = [(a, b) for path in paths for a, b in zip(path, path[1:]) if a != b]
    for x, y in {point for path in paths for point in path}:
        directions = set()
        for (a, b), (u, v) in segments:
            if a == u == x and min(b, v) <= y <= max(b, v):
                directions.update((0, z > y) for z in (b, v) if z != y)
            if b == v == y and min(a, u) <= x <= max(a, u):
                directions.update((1, z > x) for z in (a, u) if z != x)
        if len(directions) >= 3:
            yield x, y


def channel_path(a, b, w, h, track, lane):
    """Share a row channel among branches of a net. Escape pins into gutters."""
    shift = (track % 3 - 1)*5

    def escape(point):
        x, y = point
        dx, dy = x % w - w//2, y % h - h//2
        if abs(dx) > abs(dy):
            return [point, (x + (11 + shift if dx > 0 else -11 + shift), y)]
        edge = (y//h + int(dy > 0))*h
        edge = min(max(2, edge), DRAW_ROWS*h-2)
        return [point, (x, edge), (x//w*w + (w-11 if dx > 0 else 11)+shift, edge)]

    left, right = escape(a), escape(b)
    if lane is None:
        lane = max(a[1]//h, b[1]//h)
    y = lane*h + shift
    if lane == 0:
        y = 6 + shift
    if lane == DRAW_ROWS:
        y -= 6
    return [*left, (left[-1][0], y), (right[-1][0], y), *reversed(right)]


def draw_wires(canvas, sheet, pins, w, h, selection, palette, preview):
    styles = {s.wire: s for s in sheet.styles or ()}
    groups = {}
    paths = defaultdict(list)
    labels = []
    for i, wire in enumerate(sheet.wires):
        if wire not in groups:
            group = len(paths)
            groups.update(dict.fromkeys(sheet.connected_wires(wire), group))
        group = groups[wire]
        style = styles.get(wire)
        lane = style.lane if style else None
        if preview and preview[0] == wire:
            lane = preview[1]
        path = channel_path(pins[wire[0]], pins[wire[1]], w, h, group, lane)
        paths[group].append(path)
        color = (palette.accent, palette.blue, palette.text)[group % 3]
        canvas.create_line(*path, fill=palette.warning if wire == selection else color,
                           width=4 if wire == selection else 2, tags=f"wire:{i}")
        if style and style.label:
            labels.append((i, style.label, path, color))
    for group, branches in paths.items():
        color = (palette.accent, palette.blue, palette.text)[group % 3]
        for x, y in junctions(branches):
            canvas.create_oval(x-4, y-4, x+4, y+4, fill=color, outline="", tags="junction")
    for i, label, path, color in labels:
        a, b = max(zip(path, path[1:]), key=lambda pair: abs(pair[0][0]-pair[1][0]))
        tag = (f"wire:{i}", "netlabel")
        x = max(70, min(DRAW_COLS*w-70, (a[0]+b[0])/2))
        text = canvas.create_text(x, max(11, min(DRAW_ROWS*h-11, a[1])),
                                  text=label, fill=color, tags=tag)
        rect = canvas.create_rectangle(*canvas.bbox(text), fill=palette.panel,
                                       outline=color, tags=tag)
        canvas.tag_lower(rect, text)
