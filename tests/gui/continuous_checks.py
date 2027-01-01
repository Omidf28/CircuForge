"""End-to-end tests of the single-worker stream with all Tk windows withdrawn."""
import time

import numpy as np
import pytest

from circuforge.domain.breadboard_file import socket
from circuforge.domain.schematic_examples import led_flasher
from circuforge.simulation.ngspice import executable_path
from tests.gui.breadboard_control_checks import press, send
from tests.gui.schematic_ac_checks import desktop, interpreter


def wait(app, view, predicate):
    limit = time.monotonic() + 18
    while not predicate():
        app.root.update()
        if time.monotonic() > limit:
            pytest.fail(f"{view.status.get()} / {view.reading.get()} / {view.editor.notice.get()}")
        time.sleep(.01)


def start(desktop):
    app, editor, _ = desktop
    app.executable.set(executable_path())
    editor.replace(led_flasher())
    editor.breadboard_button.invoke()
    view = editor.breadboard
    view.view(90)
    view.probe.select("Current", socket("A20"))
    view.stream.button.invoke()
    wait(app, view, lambda: view.stream.last is not None)
    assert app.controller.busy and view.mode.get() == "Live"
    return app, editor, view


def test_continuous_controls_and_probe(desktop):
    app, editor, view = start(desktop)
    stream = view.stream
    job = stream.job
    before = stream.last
    assert view.capture is None and view.timer is None
    with pytest.raises(RuntimeError, match="already running"):
        app.controller.start_continuous(job)
    xy = press(view, "W1")
    send(view, "motion_notify_event", xy + [50, 0])
    wait(app, view, lambda: "W1 65%" in view.reading.get())
    assert view.values["W1"] == "40%"
    assert stream.last.time_s[-1] > before.time_s[-1]
    send(view, "button_release_event", xy)
    assert view.values["W1"] == "65%"
    assert len(view.board.undo) == 1
    press(view, "S1")
    wait(app, view, lambda: "S1 Open" in view.reading.get())
    assert stream.last.current("D1.1")[-1] < .0001
    press(view, "S1")
    wait(app, view, lambda: "S1 Closed" in view.reading.get() and view.lamps["D1"].lit)
    last = editor.session.last
    xy = press(view, "B1")
    wait(app, view, lambda: "B1 Pressed" in view.reading.get())
    assert not view.lamps["D1"].lit and editor.session.last == last
    send(view, "button_release_event", xy)
    wait(app, view, lambda: "B1 Released" in view.reading.get())
    assert stream.job is job and app.controller.busy
    saved, damaged = app.projects.load_bench(last)
    assert not damaged and not saved.capture and saved.draft == view.snapshot()
    view.mode.set("V+")
    view.change_mode()
    view.sample(socket("J16"))
    end = stream.last.time_s[-1]
    wait(app, view, lambda: stream.last.time_s[-1] > end)
    np.testing.assert_array_equal(view.probe.signal, stream.last.voltage("T1.3"))
    assert not view.capture and view.probe.times[-1] > before.time_s[-1]
    stream.button.invoke()
    wait(app, view, lambda: not app.controller.busy)
    assert not stream.active and stream.poll_id is None and job.stopped.is_set()
    assert view.run.instate(["!disabled"]) and editor.run_stream is None
    assert editor.sheet == led_flasher()


def test_rewiring_stops_stream_and_window_cleanup(desktop):
    app, editor, view = start(desktop)
    stream = view.stream
    view.selected = view.board.links[13]
    view.remove()
    wait(app, view, lambda: not app.controller.busy)
    assert not stream.active and "Circuit changed" in view.status.get()
    assert view.run.instate(["disabled"])
    view.undo()
    stream.button.invoke()
    wait(app, view, lambda: stream.last is not None)
    job = stream.job
    view.window.destroy()
    wait(app, view, lambda: not app.controller.busy)
    assert job.stopped.is_set() and editor.breadboard is None and editor.run_stream is None
