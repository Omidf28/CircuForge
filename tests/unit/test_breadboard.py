import pytest

from circuforge.domain.board_placement import placed_pads
from circuforge.domain.breadboard import Breadboard, Hole, Rail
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


def test_power_rails_use_existing_ports_and_reject_shorts():
    board = Breadboard(led_flasher())
    assert board.pin(Rail(30, True)) == "P1.1"
    assert board.pin(Rail(1, False)) == "J1.3"
    with pytest.raises(ValueError):
        board.insert(Rail(2, True), Rail(3, False))
    with pytest.raises(ValueError, match="same|strip"):
        board.insert(Rail(1, False), Rail(30, False))
    with pytest.raises(ValueError, match="P1"):
        Breadboard(two_stage()).pin(Rail(2, True))
    # Route the timer's positive terminal via the bank instead of the header.
    link = next(w for w in board.links if board.pin(w[0]) == "P1.1")
    board.unplug(link)
    board.insert(Rail(17, True), link[1], "Red")
    assert board.drawing() == board.source
    assert board.colors[-1] == "Red"
    with pytest.raises(ValueError, match="occupied"):
        board.insert(Rail(17, True), Rail(12, False))


@pytest.mark.parametrize("ref,hole", [
    ("R1", Hole(22, 7)), ("T1", Hole(13, 5)), ("D1", Hole(20, 2)), ("W1", Hole(1, 3)),
])
def test_move_tracks_jumpers_and_undo_redo(ref, hole):
    board = Breadboard(led_flasher())
    before = board.snapshot()
    board.recolor(board.links[0], "Green")
    board.move(ref, hole)
    after = board.snapshot()
    assert board.pins[ref + ".1"] == hole
    assert board.drawing() == board.source and after.colors[0] == "Green"
    ends = [h for link in board.links for h in link]
    assert not set(ends) & board.covered
    assert len(ends) == len(set(ends))
    board.step()
    board.step()
    assert board.snapshot() == before
    board.step(redo=True)
    board.step(redo=True)
    assert board.snapshot() == after


def test_move_and_color_failures_are_atomic():
    board = Breadboard(led_flasher())
    before = board.snapshot()
    for ref, hole in (("T1", Hole(14, 4)), ("T1", Hole(15, 5)), ("R1", Hole(30, 7)),
                      ("W1", Hole(3, 3)), ("R1", Hole(25, 9))):
        with pytest.raises(ValueError):
            board.move(ref, hole)
    with pytest.raises(ValueError):
        board.recolor(board.links[0], "unknown")
    assert board.snapshot() == before and not board.undo


def test_build_on_blank_board_and_reject_invalid_edits():
    board = Breadboard.blank()
    board.add_part("J", Hole(3, 3))
    board.add_part("P", Hole(12, 3))
    board.add_part("R", Hole(15, 3), "4.7k")
    board.insert(Rail(5, True), Hole(15, 1), "Red")
    before = board.snapshot()
    for kind, anchor in (("J", Hole(8, 0)), ("R", Hole(15, 0)), ("P", Hole(20, 8)),
                         ("T", Hole(18, 4)), ("C", Rail(1, False)), ("U", Hole(7, 3))):
        with pytest.raises(ValueError):
            board.add_part(kind, anchor)
    with pytest.raises(ValueError):
        board.set_value("R1", ".control")
    assert board.snapshot() == before
    board.remove_part("P1")
    assert not board.links and not board.colors
    board.step()
    assert board.snapshot() == before
    board.start_over()
    assert not board.pins and not board.source.parts
    board.step()
    assert board.snapshot() == before


def test_breadboard_history_is_bounded_and_validated_even_off_cursor():
    from circuforge.domain.breadboard_file import BreadboardFile

    board = Breadboard(led_flasher())
    for i in range(110):
        board.recolor(board.links[0], "Red" if i % 2 else "Blue")
    board.step()
    draft = BreadboardFile.capture(board, positive="J16", negative="-6")
    assert len(draft.frames) == 101 and draft.cursor == 99
    assert draft.restore().redo == board.redo
    for key, value in (("positive", "Z1"), ("negative", "A0"), ("cursor", 101)):
        with pytest.raises(ValueError):
            BreadboardFile.model_validate({**draft.model_dump(), key: value})
    for bad in (["A30", "A30", "Red"], ["+1", "-2", "Red"], ["A30", "A14", "Pink"],
                ["D30", "A14", "Blue"], ["A13", "J14", "Black"]):
        data = draft.model_dump(mode="json")
        data["frames"][0]["wires"][0] = bad
        with pytest.raises(ValueError):
            BreadboardFile.model_validate(data)
    data = draft.model_dump(mode="json")
    data["frames"][-1]["anchors"][1] = "G19"
    with pytest.raises(ValueError):
        BreadboardFile.model_validate(data)
