import pytest

from circuforge.domain.board_placement import placed_pads
from circuforge.domain.breadboard import Breadboard, Hole
from circuforge.domain.schematic import Schematic, two_stage
from circuforge.domain.schematic_examples import led_flasher


def test_gap_and_through_hole_centres():
    board = Breadboard(led_flasher())
    assert len(board.strips) == 37
    assert board.pin(Hole(14, 0)) == board.pin(Hole(14, 4)) == "T1.8"
    assert board.pin(Hole(14, 9)) == board.pin(Hole(14, 5)) == "T1.1"
    for mount in board.mounts:
        for pad, hole in zip(placed_pads(mount.body), mount.holes, strict=True):
            if pad.drill_mm:
                assert (pad.x_mm, pad.y_mm) == pytest.approx(hole.xy)


@pytest.mark.parametrize("example", [led_flasher, two_stage])
def test_rebuild_reversing_order_and_using_other_sockets(example):
    sheet = example()
    board = Breadboard(sheet)
    old = board.links
    board.clear()
    assert board.drawing().wires == ()
    free = {pin: list(board.sockets(pin)) for pin in board.pins}
    for a, b in reversed(old):
        board.insert(free[board.pin(b)].pop(), free[board.pin(a)].pop())
    assert board.drawing() == sheet
    assert board.links != old
    board.step()
    assert len(board.links) == len(old)-1
    board.step(redo=True)
    assert board.drawing() == sheet


def test_reject_shorts_covered_and_occupied_sockets_without_edits():
    board = Breadboard(led_flasher())
    board.clear()
    a, b = board.sockets("D1.1")
    ground = board.sockets("J1.3")[0]
    positive = board.sockets("P1.1")[0]
    for pair in ((a, b), (a, Hole(20, 2)), (a, board.pins["D1.2"]),
                 (ground, positive), (a, Hole(13, 0)), (a, board.sockets("D1.2")[0])):
        with pytest.raises(ValueError):
            board.insert(*pair)
    assert not board.links
    board.insert(a, ground)
    with pytest.raises(ValueError, match="occupied"):
        board.insert(a, positive)
    assert board.links == ((a, ground),)


@pytest.mark.parametrize("column,row", [(0, 1), (31, 1), (2, -1), (7, 10)])
def test_bounds(column, row):
    with pytest.raises(ValueError):
        Hole(column, row)


def test_capacity_and_empty():
    with pytest.raises(ValueError, match="Add components"):
        Breadboard(Schematic())
    with pytest.raises(ValueError, match="one NE555"):
        Breadboard(Schematic().add("T", (0, 0)).add("T", (1, 0)))
