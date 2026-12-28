"""History invariants shared by both desktop editors, without a Tk display."""
from types import SimpleNamespace

import pytest

from circuforge.desktop.edit_history import EditHistory, bind_history


def test_restore_keeps_stack_bindings_and_resets_the_input_group():
    changes = EditHistory[int](3)
    undo, redo = changes.past, changes.future
    group = object()
    changes.remember(9, group=group)
    changes.restore((0, 1, 2, 3), 1)
    assert (list(undo), list(redo)) == ([0], [3, 2])
    for states, cursor in (((0, 1), -1), ((0, 1), 2), ((0, 1, 2, 3, 4), 2)):
        with pytest.raises(ValueError):
            changes.restore(states, cursor)
        assert changes.states(1) == (0, 1, 2, 3)
    changes.remember(1, group=group)
    assert list(undo) == [0, 1] and not redo


def test_jump_across_trimmed_history():
    changes = EditHistory[int](3)
    for n in range(6):
        changes.remember(n)
    assert changes.states(6) == (3, 4, 5, 6)
    assert changes.jump(6, 0) == 3
    assert changes.jump(3, 2) == 5
    assert changes.states(5) == (3, 4, 5, 6)
    changes.remember(5)
    assert changes.states(8) == (3, 4, 5, 8)


def test_limit_branch_and_empty_stack():
    changes = EditHistory[int](3)
    for value in range(6):
        changes.remember(value)
    assert list(changes.past) == [3, 4, 5]
    state = 6
    for expected in (5, 4, 3, 3):
        state = changes.step(state, redo=False)
        assert state == expected
    assert changes.step(state, redo=True) == 4
    changes.remember(4)
    assert changes.step(8, redo=True) == 8
    assert changes.step(8, redo=False) == 4
    changes.reset()
    assert not changes.past and not changes.future


def test_field_group_ends_with_undo_or_other_edit():
    history = EditHistory[str](5)
    token = object()
    history.remember("initial", group=token)
    history.remember("digit", group=token)
    assert history.step("complete", redo=False) == "initial"
    history.remember("initial", group=token)
    history.remember("first")
    history.remember("second", group=token)
    assert list(history.past) == ["initial", "first", "second"]
    assert not history.future


def test_keyboard_dispatch_stays_out_of_text_fields():
    bindings, events = {}, []
    window = SimpleNamespace(bind=bindings.__setitem__)
    bind_history(window, lambda: events.append("undo"), lambda: events.append("redo"))
    for kind in ("Entry", "TEntry", "Text", "TCombobox", "TSpinbox"):
        for callback in bindings.values():
            assert callback(SimpleNamespace(widget=SimpleNamespace(winfo_class=lambda: kind))) is None
    assert not events
    canvas = SimpleNamespace(widget=SimpleNamespace(winfo_class=lambda: "Canvas"))
    for key in ("<Control-z>", "<Control-y>", "<Control-Shift-Z>"):
        assert bindings[key](canvas) == "break"
    assert events == ["undo", "redo", "redo"]
