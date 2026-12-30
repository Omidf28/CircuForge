"""Board-space geometry checks independent of Tk and Matplotlib."""

import numpy as np
import pytest

from circuforge.desktop.package_mesh import BOARD_THICKNESS_MM, PIN_BOTTOM, PIN_TOP, hit_height, package_surfaces
from circuforge.domain.board_placement import PackagePlacement, Placement, courtyard, placed_pads


def extents(surface):
    points = np.array([p for face in surface.faces for p in face])
    return points.min(axis=0), points.max(axis=0)


def test_dial_pointer_visible_and_moves_in_oblique_render():
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from circuforge.desktop.board_preview import _draw_package

    fig = Figure(figsize=(2, 2), dpi=100)
    canvas = FigureCanvasAgg(fig)
    axes = fig.add_axes((0, 0, 1, 1), projection="3d")
    part = PackagePlacement(ref="W1", x_mm=10., y_mm=10., rotation_deg=0)
    centres = []
    for value in ("0%", "40%", "100%"):
        axes.clear()
        axes.set_axis_off()
        axes.set_proj_type("ortho")
        axes.set(xlim=(4, 16), ylim=(16, 4), zlim=(-2, 10))
        axes.view_init(57, -68)
        _draw_package(axes, part, False, state=value)
        canvas.draw()
        r, g, b = np.asarray(canvas.buffer_rgba())[:, :, :3].transpose(2, 0, 1)
        gold = (r > 160) & (g > 130) & (b < 145)
        assert gold.sum() > 25
        centres.append(np.argwhere(gold).mean(axis=0))
    assert all(np.linalg.norm(a-b) > 5 for i, a in enumerate(centres) for b in centres[:i])


def test_radial_turns_clear_core_and_sort_in_short_bands():
    from circuforge.domain.schematic_examples import rl_lowpass

    part = next(p.footprint for p in rl_lowpass().parts if p.ref == "L1")
    surfaces = {s.name: s for s in package_surfaces(part)}
    turns = surfaces["copper winding"]
    low, high = extents(turns)
    assert 1.8 < low[2] < high[2] < 6.9
    winding = np.array([p[:2] for face in turns.faces for p in face])
    radii = np.linalg.norm(winding - [part.x_mm, part.y_mm], axis=1)
    walls = [np.array(f) for f in surfaces["ferrite"].faces if any(low[2] < z < high[2] for _, _, z in f)]
    assert walls and max(np.ptp(f[:, 2]) for f in walls) < .62
    core = np.vstack(walls)[:, :2] - [part.x_mm, part.y_mm]
    assert np.linalg.norm(core, axis=1).max() < radii.min() < radii.max() < 4


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
@pytest.mark.parametrize("ref,top", [("DIP8", 4.25), ("SOIC8", 1.7), ("T1", 4.25)])
def test_ic_pin_one_leads_and_rear_solder(ref, top, angle):
    part = PackagePlacement(ref=ref, x_mm=21.25, y_mm=18., rotation_deg=angle)
    front = {s.name: s for s in package_surfaces(part)}
    rear = {s.name: s for s in package_surfaces(part, rear=True)}
    left, upper, right, lower = courtyard(part)
    for surface in (*front.values(), *rear.values()):
        low, high = extents(surface)
        assert left <= low[0] < high[0] <= right and upper <= low[1] < high[1] <= lower
        assert high[2] <= top
    pads = placed_pads(part)
    assert len(pads) == 8
    lo, hi = extents(front["pin one"])
    marker = (hi[:2]+lo[:2])/2
    # The dot shares the top plane with the surrounding lid panels. A single
    # unsplit cap beneath it can hide the mark under oblique projection.
    assert lo[2] == hi[2] == extents(front["mould"])[1][2] == top
    assert np.argmin([np.linalg.norm(marker - [p.x_mm, p.y_mm]) for p in pads]) == 0
    assert hit_height(part, marker, np.zeros(2)) == pytest.approx(top)
    assert len(rear) == (0 if ref == "SOIC8" else 16)
    for i, pad in enumerate(pads, 1):
        centre = np.array([pad.x_mm, pad.y_mm])
        lead = front[f"lead {i}"]
        feet = np.array([(x, y) for face in lead.faces for x, y, z in face if z == .04])
        assert np.all(centre > feet.min(axis=0)) and np.all(centre < feet.max(axis=0))
        assert np.all(np.abs(feet-centre) <= np.array([pad.width_mm, pad.height_mm])/2)
        assert hit_height(part, centre, np.zeros(2)) > .04
        if ref != "SOIC8":
            for name in ("solder", "tail"):
                low, high = extents(rear[f"{name} {i}"])
                assert (low[:2]+high[:2])/2 == pytest.approx(centre)
                assert high[2] <= -BOARD_THICKNESS_MM


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
@pytest.mark.parametrize("ref,name,states,count", [
    ("W1", "pointer", ("0%", "50%", "100%"), 3),
    ("S1", "slider", ("Open", "Closed"), 2),
    ("B1", "plunger", ("Pressed", "Released"), 2),
])
def test_moving_control_parts(angle, ref, name, states, count):
    part = PackagePlacement(ref=ref, x_mm=21., y_mm=21., rotation_deg=angle)
    left, upper, right, lower = courtyard(part)
    pads = placed_pads(part)
    assert len(pads) == count
    assert len(package_surfaces(part, rear=True)) == 2 * count
    positions = set()
    for state in states:
        front = {s.name: s for s in package_surfaces(part, state=state)}
        for surface in front.values():
            lo, hi = extents(surface)
            assert left <= lo[0] < hi[0] <= right and upper <= lo[1] < hi[1] <= lower
        for i, pad in enumerate(pads, 1):
            lo, hi = extents(front[f"lead {i}"])
            assert (lo[:2] + hi[:2])/2 == pytest.approx((pad.x_mm, pad.y_mm))
        positions.add(tuple(extents(front[name])[1]))
    assert len(positions) == len(states)


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
@pytest.mark.parametrize("ref", ["J1", "C1", "R1"])
def test_packages_follow_rotated_pads(ref, angle):
    part = Placement(ref=ref, x_mm=12.25, y_mm=11.5, rotation_deg=angle)
    front = {s.name: s for s in package_surfaces(part)}
    rear = {s.name: s for s in package_surfaces(part, rear=True)}
    left, top, right, bottom = courtyard(part)
    for surface in front.values():
        low, high = extents(surface)
        assert left <= low[0] < high[0] <= right and top <= low[1] < high[1] <= bottom
        assert .04 <= low[2] < high[2]
    for i, pad in enumerate(placed_pads(part), 1):
        xy = np.array([pad.x_mm, pad.y_mm])
        if ref == "J1":
            for surface in (front[f"post {i}"], front[f"insulator {i}"], rear[f"tail {i}"], rear[f"solder {i}"]):
                low, high = extents(surface)
                assert (low[:2] + high[:2]) / 2 == pytest.approx(xy)
            assert extents(rear[f"solder {i}"])[1][2] < -BOARD_THICKNESS_MM
            assert extents(rear[f"tail {i}"])[0][2] == PIN_BOTTOM
            assert hit_height(part, xy, np.zeros(2)) == pytest.approx(PIN_TOP)
        else:
            assert not rear
            low, high = extents(front[f"termination {i}"])
            assert np.all(low[:2] < xy) and np.all(xy < high[:2])
            assert low[2] == .04
            assert hit_height(part, xy, np.zeros(2)) == pytest.approx(.65 if ref == "R1" else 1.)
    # A courtyard corner is empty, even though a box-based hit test would accept it.
    assert hit_height(part, np.array([left + .05, top + .05]), np.zeros(2)) == 0


def test_oblique_pick_header_post_above_insulator():
    part = Placement(ref="J1", x_mm=7, y_mm=9)
    assert hit_height(part, np.array([12., 9.]), np.array([-1., 0.])) == pytest.approx(5.32)
    assert hit_height(part, np.array([8., 9.]), np.zeros(2)) == pytest.approx(2.5)
