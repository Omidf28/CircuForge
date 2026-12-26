"""Verify the connected passive-board pour independently from KiCad refill."""

from dataclasses import replace
from itertools import combinations
from math import dist, fsum
from pathlib import Path

import pytest

from circuforge.domain.board_placement import Pad, placed_pads
from circuforge.domain.board_routing import Trace, Via
from circuforge.domain.ground_plane import contour
from circuforge.domain.manual_routing import _box_gap, _corners, point_gap
from circuforge.domain.rc_router import Route
from circuforge.domain.schematic import Schematic
from circuforge.domain.schematic_plane import add_plane, covers_via
from circuforge.domain.schematic_router import route_schematic


HEADER = Pad("GND", 5., 5., 1.7, 1.7, 1.)


def test_stitching_splits_compact_ground_without_length_change():
    sheet = Schematic.load(Path(__file__).parents[2] / "examples/passive-placement.json")
    nets = sheet.nets()
    pads = {pin: replace(p, net=nets[pin]) for part in sheet.parts
            for pin, p in zip(part.pins, placed_pads(part.footprint), strict=True)}
    route = route_schematic(sheet)
    traces, vias, plane = add_plane(route, pads, stitch=False)
    assert (traces, vias) == (route.traces, route.vias)
    assert sum((u-x)*(v-y) for x, y, u, v in plane) == 3782.5
    split, stitches, ground = add_plane(route, pads, stitch=True)
    assert ground == plane
    assert len(stitches) == 2 and len(split) == len(traces)+2
    assert len(set(t.key for t in split)) == len(split)
    assert fsum(dist(t.start, t.end) for t in split) == pytest.approx(
        fsum(dist(t.start, t.end) for t in traces))
    for via in stitches:
        p = via.centre
        assert via.net == "GND" and covers_via(ground, via)
        assert sum(t.layer == "F.Cu" and t.net == "GND" and p in (t.start, t.end)
                   for t in split) == 2
        assert all(_box_gap(p, p, _corners(pad)) >= .65 for pad in pads.values())
        assert all(point_gap(p, t.start, t.end) >= .65+t.width_mm/2
                   for t in split if t.net != "GND")


def test_plane_follows_actual_rear_copper_and_discards_islands():
    # The wide back track cuts the plane in two. The rightmost GND pad
    # cannot be stitched to the disconnected island below its front trace.
    pads = {"J1.3": HEADER, "C1.2": Pad("GND", 48, 5, 1.4, 1)}
    rear = Trace("back", "N2", (30, .75), (30, 55.25), .5, "B.Cu")
    front = Trace("front", "GND", (5, 5), (48, 5), .4)
    route = Route((rear, front))
    tracks, vias, plane = add_plane(route, pads, stitch=True)
    assert tracks == route.traces and not vias
    assert plane == ((.5, .5, 29.5, 55.5),)


def test_preserves_existing_via_and_clears_diagonal_back_trace():
    via = Via("VOUT", (17, 10))
    rear = Trace("t", "VOUT", via.centre, (32, 25), .5, "B.Cu")
    route = Route((rear,), vias=(via,))
    tracks, vias, plane = add_plane(route, {"J1.3": HEADER}, stitch=True)
    assert (tracks, vias) == (route.traces, route.vias)
    assert contour(plane)
    for x, y, u, v in plane:
        box = ((x, y), (u, y), (u, v), (x, v))
        assert _box_gap(rear.start, rear.end, box) >= .5
        assert _box_gap(via.centre, via.centre, box) >= .65


def test_single_diagonal_can_host_multiple_bounded_stitches():
    pads = {"J1.3": HEADER}
    pads.update({f"C{i}.2": Pad("GND", i*4., i*4., 1., 1.) for i in range(2, 13)})
    diagonal = Trace("ground", "GND", (48., 48.), (5., 5.), .5)
    traces, vias, _ = add_plane(Route((diagonal,)), pads, stitch=True)
    assert len(vias) == 8 and len(traces) == 9
    assert traces[0].start == diagonal.start and traces[-1].end == diagonal.end
    assert all(a.end == b.start for a, b in zip(traces, traces[1:]))
    assert all(t.width_mm == .5 and t.start[0] > t.end[0] for t in traces)
    assert all(dist(a.centre, b.centre) >= 2.5 for a, b in combinations(vias, 2))


def test_stitch_cannot_touch_nearby_front_trace():
    pads = {"J1.3": HEADER, "R1.2": Pad("GND", 20., 5., 1., 1.)}
    front = Trace("ground", "GND", (5., 5.), (20., 5.))
    # The foreign trace itself is clear, but adding a via would violate spacing.
    signal = Trace("signal", "VIN", (14., 5.875), (18.75, 5.875), .5)
    _, vias, _ = add_plane(Route((front, signal)), pads, stitch=True)
    assert not vias


def test_full_via_land_must_be_covered_across_strips():
    via = Via("GND", (10., 10.))
    assert covers_via(((8, 8, 11, 10), (8, 10, 14, 12)), via)
    assert not covers_via(((8, 8, 11, 10), (8, 10, 10.25, 12)), via)
    assert not covers_via((), via)


@pytest.mark.parametrize("pads", [{}, {"J1.3": replace(HEADER, net="VIN")},
                                  {"J1.3": replace(HEADER, drill_mm=0)}])
def test_ground_anchor_must_be_plated_and_correctly_assigned(pads):
    with pytest.raises(ValueError, match="J1.3"):
        add_plane(Route(), pads, stitch=True)


def test_plane_cannot_mask_a_route_error():
    with pytest.raises(ValueError, match="incomplete"):
        add_plane(Route(error="incomplete"), {"J1.3": HEADER}, stitch=True)
