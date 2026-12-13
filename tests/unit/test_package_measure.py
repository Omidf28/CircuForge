"""Analytic checks for the RC preview ruler and contact classification."""

from dataclasses import replace
from math import hypot, sqrt

import numpy as np
import pytest

from circuforge.desktop.package_measure import _separation, _solids, measure_pair, measurements
from circuforge.domain.board_placement import Placement, reference_layout


def test_reference_distances_use_header_centre_instead_of_pin_one():
    header, resistor, capacitor = reference_layout().placements
    result = measure_pair(header, resistor)
    assert result.centre_mm == pytest.approx(hypot(12, 2.54))
    assert result.gap_mm == pytest.approx(12 - 1.27 - 1)
    assert measure_pair(header, capacitor).gap_mm == pytest.approx(19 - 1.27 - .625)
    assert len(measurements(reference_layout())) == 3
    with pytest.raises(ValueError):
        measure_pair(header, header)


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
@pytest.mark.parametrize("gap", [1.0, .00001, 0, -.00001, -.4])
def test_rotated_terminals_distinguish_gaps_contact_and_overlap(angle, gap):
    radius = 1 if angle in (0, 180) else .625
    resistor = Placement(ref="R1", x_mm=10, y_mm=10, rotation_deg=angle)
    # Place the capacitor opposite the metal termination, including after rotation.
    capacitor = Placement(ref="C1", x_mm=10 + radius + 1 + gap, y_mm=10 if radius == 1 else 10.85)
    for a, b in ((resistor, capacitor), (capacitor, resistor)):
        result = measure_pair(a, b)
        assert result.gap_mm == pytest.approx(max(0, gap))
        assert result.collision == (gap < 0)


def test_ceramic_body_is_recessed_between_the_terminations():
    resistor = Placement(ref="R1", x_mm=10, y_mm=10, rotation_deg=90)
    capacitor = Placement(ref="C1", x_mm=11.625, y_mm=10)
    assert measure_pair(resistor, capacitor).gap_mm == pytest.approx(.025)


def test_chamfer_gap_despite_overlapping_bounding_boxes():
    resistor = Placement(ref="R1", x_mm=10, y_mm=10)
    capacitor = Placement(ref="C1", x_mm=11.98, y_mm=11.23)
    result = measure_pair(resistor, capacitor)
    assert result.gap_mm == pytest.approx((2 * .045 - .04) / sqrt(2))
    assert not result.collision


def test_solid_separation_in_z_and_diagonal_vertex_distance():
    body = _solids(Placement(ref="R1", x_mm=0, y_mm=0))[0]
    height = 2 * body.half_size[2]
    for dz in (.35, 0, -.05):
        other = replace(body, centre=body.centre + [0, 0, height + dz])
        assert _separation(body, other) == pytest.approx(dz)
    # Translation along a vertex normal cone gives a known closest vertex pair.
    direction = np.array([3., 2., 1.])
    vertices = np.array(body.vertices)
    indices = vertices @ direction
    delta = vertices[indices.argmax()] - vertices[indices.argmin()] + direction
    other = replace(body, centre=body.centre + delta)
    assert _separation(body, other) == pytest.approx(sqrt(14))


def test_all_three_overlapping_and_rotated_header():
    layout = reference_layout()
    for part in layout.placements:
        layout = layout.place(Placement(ref=part.ref, x_mm=12, y_mm=10, rotation_deg=90))
    assert all(m.collision and m.gap_mm == 0 for m in measurements(layout))
    assert measurements(layout)[0].centres[0] == pytest.approx((9.46, 10))
