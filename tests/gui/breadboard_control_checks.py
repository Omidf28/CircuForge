"""Drive projected control locations without mapping a native window."""
import time

import numpy as np
import pytest
from matplotlib.backend_bases import MouseEvent
from mpl_toolkits.mplot3d import proj3d

from circuforge.domain.breadboard_file import socket
from circuforge.domain.schematic_examples import led_flasher
from circuforge.simulation.ngspice import executable_path
from tests.gui.schematic_ac_checks import desktop, interpreter


@pytest.fixture
def live(desktop):
    app, editor, _ = desktop
    app.executable.set(executable_path())
    editor.replace(led_flasher())
    editor.breadboard_button.invoke()
    view = editor.breadboard
    view.mode.set("Live")
    view.change_mode()
    return app, editor, view


def send(view, event, xy):
    mouse = MouseEvent(event, view.canvas, *xy, button=1)
    view.canvas.callbacks.process(event, mouse)


def press(view, ref):
    view.canvas.draw()
    body = next(m.body for m in view.board.mounts if m.ref == ref)
    height = {"W1": 7., "S1": 4., "B1": 6.}[ref]
    point = proj3d.proj_transform(body.x_mm, body.y_mm, height, view.axes.get_proj())
    xy = view.axes.transData.transform(point[:2])
    send(view, "button_press_event", xy)
    return xy


def wait(app, view, hz):
    end = time.monotonic() + 25
    while view.playing is None and time.monotonic() < end:
        app.root.update()
        time.sleep(.01)
    assert view.playing is not None, (view.reading.get(), view.status.get())
    amps = view.playing.current("D1.1")
    if hz:
        lit = amps > .0001
        rising = view.playing.time_s[1:][lit[1:] & ~lit[:-1]]
        assert 1 / np.median(np.diff(rising[1:])) == pytest.approx(hz, abs=.003)
    else:
        assert np.max(amps) < .0001 and not view.lamps["D1"].lit
        assert "OFF" in view.reading.get()
    return view.playing


def test_turn_cancel_commit_button_and_recovery(live):
    app, editor, view = live
    view.probe.select("Current", socket("A20"))
    view.simulate()
    initial = wait(app, view, 1.31)
    original = view.snapshot()
    number = editor.session.last
    angle = view.axes.azim, view.axes.elev
    xy = press(view, "W1")
    assert view.controls.held.ref == "W1"
    for dx in (10, 30, 50):
        send(view, "motion_notify_event", xy + [dx, 0])
    wait(app, view, .901)
    assert view.capture is initial and view.snapshot() == original
    assert editor.session.last == number and "Preview" in view.reading.get()
    view.cancel()
    assert view.playing is initial
    send(view, "button_release_event", xy)
    xy = press(view, "W1")
    send(view, "motion_notify_event", xy + [50, 0])
    measured = wait(app, view, .901)
    send(view, "button_release_event", xy)
    assert view.capture is measured and view.values["W1"] == "65%"
    assert len(view.board.undo) == 1 and editor.sheet == led_flasher()
    assert (view.axes.azim, view.axes.elev) == angle
    assert view.probe.positive == socket("A20")
    number = editor.session.last
    xy = press(view, "B1")
    wait(app, view, None)
    assert "B1 Pressed" in view.reading.get()
    assert editor.session.last == number and view.capture is measured
    stored, lost = app.projects.load_bench(number)
    assert not lost and stored.draft == view.snapshot()
    assert stored.capture.sheet == view.board.drawing()
    send(view, "button_release_event", xy)
    assert view.playing is measured and view.controls.held is None
    np.testing.assert_array_equal(view.probe.signal, measured.current("D1.1") * 1000)
    view.undo()
    assert view.values["W1"] == "40%"
    view.redo()
    assert view.values["W1"] == "65%"


def test_top_switch_fast_drag_and_stale_preview(live):
    app, editor, view = live
    view.view(90)
    press(view, "S1")
    wait(app, view, None)
    assert view.values["S1"] == "Open"
    press(view, "S1")
    previous = wait(app, view, 1.31)
    xy = press(view, "W1")
    send(view, "motion_notify_event", xy + [50, 0])
    send(view, "button_release_event", xy)
    measured = wait(app, view, .901)
    assert previous is not measured and view.capture is measured
    xy = press(view, "B1")
    view.window.after_cancel(view.controls.pending)
    view.controls.start_run()
    assert editor.run_panel is view
    send(view, "button_release_event", xy)
    end = time.monotonic() + 20
    while editor.run_panel and time.monotonic() < end:
        app.root.update()
        time.sleep(.01)
    assert editor.run_panel is None and view.playing is measured
    assert view.capture is measured and view.timer is not None
    assert editor.sheet == led_flasher() and len(view.board.undo) == 3


def test_pending_drag_focus_loss_and_unfinished_board(live):
    app, editor, view = live
    initial = view.snapshot()
    xy = press(view, "W1")
    send(view, "motion_notify_event", xy + [240, 0])
    assert view.controls.value == "100%" and view.controls.pending
    # Withdrawn windows do not receive native focus events. Invoke the Tk binding.
    widget = view.canvas.get_tk_widget()
    assert view.controls.focus_handler in widget.bind("<FocusOut>")
    widget.tk.call(view.controls.focus_handler, "FocusOut")
    assert view.controls.held is None and view.controls.pending is None
    assert view.snapshot() == initial
    view.selected = view.board.links[13]
    view.remove()
    assert view.run.instate(["disabled"])
    press(view, "S1")
    assert view.values["S1"] == "Open"
    assert not app.controller.busy and view.controls.pending is None
    assert len(view.board.links) == 25
    assert not editor.save_error
