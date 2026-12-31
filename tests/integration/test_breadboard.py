"""Verify that socket edits change the simulated timing network."""
import math

import numpy as np
import pytest

from circuforge.domain.breadboard import Breadboard
from circuforge.domain.generator import Generator
from circuforge.domain.schematic_examples import led_flasher
from circuforge.simulation.ngspice import SimulationError, executable_path
from circuforge.simulation.transient import measure_transient


@pytest.mark.integration
def test_reverse_potentiometer_on_breadboard(tmp_path):
    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    board = Breadboard(led_flasher())
    original = board.links
    board.clear()
    swap = {"W1.1": "W1.3", "W1.3": "W1.1"}
    free = {pin: list(board.sockets(pin)) for pin in board.pins}
    for pair in original:
        pins = [board.pin(h) for h in pair]
        board.insert(*(free[swap.get(pin, pin)].pop(0) for pin in pins))
    changed = board.drawing()
    assert changed.parts == board.source.parts
    assert changed.nets()["W1.2"] == changed.nets()["W1.1"]
    assert changed.nets()["W1.3"] == changed.nets()["R2.2"]

    for sheet, resistance in ((board.source, 40_000), (changed, 60_000)):
        data = measure_transient(sheet, tmp_path / str(resistance), spice,
                                 drive=Generator(waveform="Sine", frequency_hz=1.))
        lit = data.led_amps["D1"] > .0001
        edges = data.time_s[1:][lit[1:] & ~lit[:-1]]
        assert len(edges) >= 3
        expected = math.log(2) * (30_000 + 2*resistance) * 10e-6
        np.testing.assert_allclose(np.diff(edges[1:]), expected, rtol=.01)
