"""Orthographic breadboard renderer with socket picking on the top plane."""
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from circuforge.desktop.board_preview import _draw_package, _prism
from circuforge.desktop.package_mesh import hit_height
from circuforge.domain.breadboard import COLUMNS, Hole, PALETTE, PITCH, ROWS, Rail
from circuforge.domain.diodes import DIODES

SOCKETS = (tuple(Hole(col, row) for col in range(1, COLUMNS+1) for row in range(10))
           + tuple(Rail(col, pos) for col in range(1, COLUMNS+1) for pos in (True, False)))
COLORS = ("#217abc", "#e18a12", "#07856c", "#8748bd", "#c53d70")


def _projection(axes):
    matrix = axes.get_proj()
    return axes.transData.get_affine().get_matrix()[:2] @ matrix[[0, 1, 3]] / matrix[3, 3]


def pick_mount(axes, board, x, y):
    if not 10 <= axes.elev <= 170:
        return None
    proj = _projection(axes)
    origin = np.linalg.solve(proj[:, :2], np.array([x, y]) - proj[:, 3])
    slope = -np.linalg.solve(proj[:, :2], proj[:, 2])
    best, picked = 0., None
    for mount, part in zip(board.mounts, board.source.parts, strict=True):
        height = hit_height(mount.body, origin, slope, state=part.value)
        if height > best:
            best, picked = height, mount
    if picked is None:
        hole = socket_at(axes, x, y)
        picked = next((m for m in board.mounts if hole in m.holes), None)
    return picked


def drop_anchor(axes, anchor, dx, dy):
    proj = _projection(axes)
    delta = np.linalg.solve(proj[:, :2], (dx, dy))
    x, y = anchor.xy + delta
    row = round(y/PITCH)
    if row in (5, 6):
        raise ValueError("Drop on a strip beside the central gap")
    return Hole(round(x/PITCH), row if row < 5 else row-2)


def socket_at(axes, x, y):
    """Undo the orthographic XY projection at the socket plane."""
    if axes.elev < 10 or axes.elev > 170:
        return None
    proj = _projection(axes)
    px, py = np.linalg.solve(proj[:, :2], np.array([x, y]) - proj[:, 3]) / PITCH
    col, row = round(px), round(py)
    if (1 <= col <= COLUMNS and row in (-2, 0, 1, 2, 3, 4, 7, 8, 9, 10, 11, 13)
            and max(abs(col-px), abs(row-py)) < .49):
        if row in (-2, 13):
            return Rail(col, row == -2)
        return Hole(col, row if row <= 4 else row-2)
    return None


def _wires(ax, board, selected):
    for i, link in enumerate(board.links):
        a, b = link
        pins = {board.pin(a), board.pin(b)}
        color = COLORS[i % len(COLORS)]
        if "J1.3" in pins:
            color = "#253748"
        elif "P1.1" in pins:
            color = "#d74038"
        color = PALETTE.get(board.colors[i], color)
        active = selected == link
        t = np.linspace(0, 1, 36)
        x, y = (np.array(a.xy)[:, None]*(1-t) + np.array(b.xy)[:, None]*t)
        z = (3.5+i%4) * np.sin(np.pi*t)**.6
        ax.plot(x, y, z, color=color, linewidth=3.4 if active else 1.7,
                alpha=.18 if selected and not active else .92, zorder=7 if active else 3)
        ax.scatter(x[[0, -1]], y[[0, -1]], [0, 0], s=30, color=color, edgecolors="white",
                   linewidths=.6, depthshade=False, zorder=6)


def draw_breadboard(ax, board, *, selected=None, pending=None, probes=(), controls=None):
    angle = ax.elev, ax.azim
    ax.clear()
    ax.computed_zorder = False
    ax.set_axis_off()
    ax.set_proj_type("ortho")
    ax.set(xlim=(-3, 82), ylim=(39, -11), zlim=(-4, 11))
    fit(ax)
    ax.view_init(*angle)
    _prism(ax, (-1.5, -7.5, 80, 35.5), -3.5, -.6, "#94a7b3")
    for lo, hi in ((-7.5, 12.3), (15.65, 35.5)):
        _prism(ax, (-1.5, lo, 80, hi), -.6, -.03, "#f5f6f3")
    for pos, pin, label, color in ((True, "P1.1", "+5 V", "#d74038"),
                                    (False, "J1.3", "GND", "#175aa5")):
        y = Rail(1, pos).xy[1]
        if pin not in board.pins:
            color, label = "#aab7be", "NC"
        ax.plot([1.5, 77], [y, y], [0, 0], color=color, lw=2, zorder=1.5)
        ax.text(0, y, 0, label, color=color, ha="center", va="center", fontsize=8, weight="bold")
    faces, colors = [], []
    for hole in SOCKETS:
        x, y = hole.xy
        faces.append([(x+dx, y+dy, 0) for dx, dy in ((-.6,-.6), (.6,-.6), (.6,.6), (-.6,.6))])
        used = hole.strip in board.strips
        if isinstance(hole, Rail):
            used = ("P1.1" if hole.positive else "J1.3") in board.pins
        colors.append("#ef8a17" if pending and pending.strip == hole.strip else
                      "#264665" if used else "#aab7be")
    ax.add_collection3d(Poly3DCollection(faces, facecolors=colors, zorder=2))
    for col in range(1, COLUMNS+1):
        for y in (-2.1, 30.1):
            ax.text(col*PITCH, y, 0, str(col), fontsize=7, ha="center", va="center", color="#465f71")
    for row, letter in enumerate(ROWS):
        ax.text(0, Hole(1, row).xy[1], 0, letter, ha="center", va="center", fontsize=8)
    _wires(ax, board, selected)
    lamps = {}
    for mount, part in zip(board.mounts, board.source.parts, strict=True):
        body = mount.body
        x = sum(h.xy[0] for h in mount.holes)/len(mount.holes)
        y = body.y_mm
        if body.ref in ("R1", "C1"):
            _prism(ax, (x-2, y-.92, x+2, y+.92), 0, .05, "#c4aa6a")
            ax.collections[-1].set_zorder(4)
        color = DIODES[part.value].color if body.ref == "LED1" else None
        artist = _draw_package(ax, body, False, ref=part.ref, led_color=color,
                               state=part.value, front_only=True)
        artist.set_zorder(5)
        if controls is not None and part.ref[0] in "WSB":
            controls[part.ref] = artist
        if color:
            lamps[part.ref] = artist
        height = {"T1": 4.5, "W1": 7.3, "B1": 6.4, "S1": 6.8, "LED1": 8.6}.get(body.ref, 1.6)
        ax.text(x, y, height, part.ref, ha="center", va="center", fontsize=8, zorder=8,
                color="#18344c", bbox=dict(facecolor="#ffffff", alpha=.86, edgecolor="none", pad=1))
    if pending:
        ax.scatter(*pending.xy, 0, s=90, facecolors="none", edgecolors="#e95c11", linewidths=2, zorder=10)
    for hole, color in zip(probes, ("#ef2046", "#092838")):
        if hole:
            ax.scatter(*hole.xy, 0, s=110, facecolors="none", edgecolors=color, linewidths=2, zorder=10)
    # A wide breadboard uses the margins on both sides of the square 3D axes.
    for artist in (*ax.collections, *ax.lines):
        artist.set_clip_on(False)
    return lamps


def fit(ax):
    width, height = ax.figure.get_size_inches()
    ax.set_box_aspect((85, 50, 15), zoom=min(1.68, 1.02 * width/height))
