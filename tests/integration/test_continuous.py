"""Check the transient itself, including state that a restarted timer would lose."""
import math

import numpy as np
import pytest

from circuforge.domain.generator import Generator, WAVEFORMS
from circuforge.domain.schematic import two_stage
from circuforge.domain.schematic_examples import led_flasher
from circuforge.simulation.continuous import ContinuousRun, open_transient
from circuforge.simulation.ngspice import SimulationError, executable_path


@pytest.fixture
def spice():
    try:
        return executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")


def frequency(data, since):
    high = data.current("D1.1") > .0001
    edges = data.time_s[1:][high[1:] & ~high[:-1]]
    return 1 / np.mean(np.diff(edges[edges > since]))


@pytest.mark.integration
def test_timer_dial_switch_and_reset_keep_state(spice):
    drawing = led_flasher()
    drive = Generator(frequency_hz=1.)
    with open_transient(drawing, drive, spice) as sim:
        child, folder = sim.process, sim.directory

        def advance(n):
            for _ in range(n):
                end = sim.elapsed
                data = sim.advance(drawing)
                assert sim.process is child and child.poll() is None
                assert data.time_s[-1] > end
                if end:
                    assert np.count_nonzero(data.time_s == end) == 1
            return data

        before = advance(22)
        assert frequency(before, .5) == pytest.approx(1.31, abs=.004)
        cap = before.voltage("C1.1")[-1]
        assert 3.1 < cap < 3.34 and before.voltage("T1.3")[-1] < .1
        drawing = drawing.edit("W1", value="65%")
        after = advance(1)
        # In the discharge half-cycle the 555 latch is low. The capacitor
        # must discharge through R2, the new wiper setting and the 5 Ω switch.
        dt = after.time_s[-1] - before.time_s[-1]
        expected = cap * math.exp(-dt / ((10000 + 65000 + 5) * 10e-6))
        assert after.voltage("C1.1")[-1] == pytest.approx(expected, abs=.003)
        assert after.voltage("T1.3")[-1] < .1
        np.testing.assert_array_equal(before.voltage("C1.1"), after.voltage("C1.1")[:len(before.time_s)])
        stable = advance(40)
        assert frequency(stable, 2.4) == pytest.approx(.901, abs=.004)
        assert stable.time_s[0] > 2.29 and stable.current("D1.1")[-1] > .003
        cap = stable.voltage("C1.1")[-1]
        drawing = drawing.edit("S1", value="Open")
        off = advance(1)
        # Check continuity across the 5 ms contact transition, then verify
        # ideal exponential decay from the first fully open sample onward.
        index = np.searchsorted(off.time_s, stable.time_s[-1] + .005)
        remaining = off.time_s[-1] - off.time_s[index]
        settled = off.voltage("C1.1")[index]
        assert cap * math.exp(-.0071 / .75005) <= settled <= 5 - (5-cap) * math.exp(-.0071 / .85)
        assert off.voltage("C1.1")[-1] == pytest.approx(settled * math.exp(-remaining / .75005), abs=.004)
        assert off.current("D1.1")[-1] < .0001
        advance(6)
        drawing = drawing.edit("S1", value="Closed")
        on = advance(1)
        assert on.current("D1.1")[-1] > .003
        drawing = drawing.edit("B1", value="Pressed")
        reset = advance(1)
        assert reset.current("D1.1")[-1] < .0001
        assert 0 < reset.voltage("C1.1")[-1] < on.voltage("C1.1")[-1]
        drawing = drawing.edit("B1", value="Released")
        assert advance(1).current("D1.1")[-1] > .003
        with pytest.raises(ValueError, match="Circuit changed"):
            sim.advance(drawing.edit("R2", value="5k"))
        assert sim.elapsed == pytest.approx(7.3, abs=.0021)
    assert child.poll() is not None and not folder.exists()


@pytest.mark.integration
def test_repeated_contact_changes_during_dial_sweep(spice):
    sheet = led_flasher()
    settings = {2: ("S1", "Open"), 4: ("S1", "Closed"),
                7: ("B1", "Pressed"), 8: ("B1", "Released")}
    with open_transient(sheet, Generator(frequency_hz=1.), spice) as sim:
        for i in range(110):
            if i % 10 == 0:
                sheet = sheet.edit("W1", value=f"{i}%")
            elif i % 10 in settings:
                ref, value = settings[i % 10]
                sheet = sheet.edit(ref, value=value)
            data = sim.advance(sheet)
            if i % 10 in (2, 3, 7):
                assert data.current("D1.1")[-1] < .0001
        assert sim.elapsed == pytest.approx(11., abs=.0021)


@pytest.mark.integration
def test_contact_changes_at_both_ends_of_the_track(spice):
    # Reproducer for a stalled reset comparator at 2.50234 s when closing
    # S1 with the dial at the high stop after overlapping contact changes.
    settings = (40, 100, 0, 0, 71, 0, 0, 100, 24, 24, 100, 100, 100,
                0, 0, 0, 100, 0, 0, 0, 100, 100, 76, 100, 100, 100)
    sheet = led_flasher()
    with open_transient(sheet, Generator(frequency_hz=1.), spice) as sim:
        for i, percent in enumerate(settings):
            opened = i % 10 < 5
            held = i % 14 < 7
            sheet = sheet.edit("W1", value=f"{percent}%")
            sheet = sheet.edit("S1", value="Open" if opened else "Closed")
            sheet = sheet.edit("B1", value="Pressed" if held else "Released")
            data = sim.advance(sheet)
            if opened or held:
                assert data.current("D1.1")[-1] < .0001
        assert sim.elapsed == pytest.approx(2.6, abs=.0021)
        assert data.current("D1.1")[-1] > .003


@pytest.mark.integration
@pytest.mark.parametrize("wave", WAVEFORMS)
def test_generator_and_rolling_window_beyond_original_capture(spice, wave):
    sheet = two_stage()
    drive = Generator.preset(wave)
    with open_transient(sheet, drive, spice) as session:
        for _ in range(52):
            data = session.advance(sheet)
        assert data.time_s[-1] / drive.period == pytest.approx(5.2, abs=.0021)
        assert data.time_s[0] / drive.period == pytest.approx(1.2, abs=.0041)
        assert len(data.time_s) < session.count
        assert np.ptp(data.voltage("J1.2")) > .1
        assert np.all(np.diff(data.time_s) > 0)


def test_changes_are_limited_to_controls():
    sheet = led_flasher()
    job = ContinuousRun(sheet, Generator(frequency_hz=1.))
    assert job.update(sheet.edit("W1", value="50%"))
    assert job.update(sheet.edit("B1", value="Pressed"))
    assert not job.update(sheet.remove(sheet.wires[0]))
    assert job.stopped.is_set()
