"""Read fresh RC exports with Gerbonara. Run with pytest and gerbonara==1.6.3."""

from collections import Counter
from pathlib import Path

from gerbonara import LayerStack
import pytest

from circuforge.domain.board_outline import edges
from circuforge.domain.board_placement import MountingHole, Placement, load_layout, reference_layout
from circuforge.domain.gerber import open_artwork
from circuforge.domain.rc_router import route_layout
from circuforge.synthesis.fabrication import export_fabrication


@pytest.mark.parametrize("sample", ["default", "plane", "mechanical", "rotated"])
def test_independent_cam_reader(tmp_path, sample):
    board = reference_layout()
    if sample == "plane":
        board = load_layout(Path(__file__).resolve().parents[1] / "examples" / "rc-ground-plane.json")
    if sample == "mechanical":
        board = board.with_holes((MountingHole(x_mm=36, y_mm=21, diameter_mm=2.2),))
    if sample == "rotated":
        board = board.place(Placement(ref="J1", x_mm=12.25, y_mm=11.5, rotation_deg=90))
    path = tmp_path / "board.zip"
    export_fabrication(board, path)
    stack = LayerStack.open(path)
    layers = stack.graphic_layers
    assert set(layers) == {
        ("top", "copper"), ("bottom", "copper"), ("mechanical", "outline"),
        ("top", "mask"), ("bottom", "mask"), ("top", "paste"), ("top", "silk"),
    }
    assert all(layer.objects for layer in layers.values())
    films = open_artwork(path)
    mapping = {"F.Cu": ("top", "copper"), "B.Cu": ("bottom", "copper"),
               "F.Mask": ("top", "mask"), "B.Mask": ("bottom", "mask"),
               "F.Paste": ("top", "paste"), "F.SilkS": ("top", "silk"),
               "Edge.Cuts": ("mechanical", "outline")}
    for key, layer in mapping.items():
        for mark, obj in zip(films[f"rc-{key}.gbr"], layers[layer].objects, strict=True):
            if mark.shape == "line":
                assert mark.bounds == pytest.approx((obj.x1, -obj.y1, obj.x2, -obj.y2), abs=1e-6)
                assert mark.width == obj.aperture.diameter
            else:
                (left, bottom), (right, top) = obj.bounding_box()
                assert mark.bounds == pytest.approx((left, -top, right, -bottom), abs=1e-6)
                assert mark.shape == ("C" if hasattr(obj.aperture, "diameter") else "R")
    # C1 is rotated 90 degrees. Its land pair and R1's must retain their
    # actual extents after the rounded pads are split into flashes.
    paste = layers["top", "paste"].objects
    assert len(paste) == 24
    for i, expected_box in enumerate(((25.275, -14.55, 26.725, -13.55), (25.275, -16.45, 26.725, -15.45),
                                      (17.575, -9.7, 18.6, -8.3), (19.4, -9.7, 20.425, -8.3))):
        corners = [p for flash in paste[i*6:i*6+6] for p in flash.bounding_box()]
        xs, ys = zip(*corners)
        assert (min(xs), min(ys), max(xs), max(ys)) == pytest.approx(expected_box, abs=1e-6)
    assert [(o.x1, -o.y1, o.x2, -o.y2) for o in layers["mechanical", "outline"].objects] == [
        (*a, *b) for a, b in edges(board.size.perimeter)]
    route = route_layout(board)
    for side, layer in (("top", "F.Cu"), ("bottom", "B.Cu")):
        lines = [o for o in layers[side, "copper"].objects if hasattr(o, "x1")]
        assert Counter((o.x1, -o.y1, o.x2, -o.y2, o.aperture.diameter) for o in lines) == Counter(
            tuple(round(n, 6) for n in (*t.start, *t.end, t.width_mm)) for t in route.traces if t.layer == layer)
    expected = [(7, 9, 1), (7, 11.54, 1), (7, 14.08, 1)]
    if sample == "rotated":
        expected = [(12.25, 11.5, 1), (9.71, 11.5, 1), (7.17, 11.5, 1)]
    if sample == "plane":
        expected.extend([(11, 18, .4), (23, 18, .4)])
        assert layers["bottom", "copper"].bounding_box() == ((.5, -24.5), (39.5, -.5))
    assert Counter((o.x, -o.y, o.aperture.diameter) for o in stack.drill_pth.objects) == Counter(expected)
    if sample == "mechanical":
        hole, = stack.drill_npth.objects
        assert (hole.x, -hole.y, hole.aperture.diameter) == (36, 21, 2.2)
    else:
        assert stack.drill_npth is None
