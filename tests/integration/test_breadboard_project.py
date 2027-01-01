"""Construct the timer from physical socket addresses and round-trip the lab."""
import json
from pathlib import Path

import numpy as np
import pytest

from circuforge.domain.breadboard import Breadboard
from circuforge.domain.breadboard_file import BreadboardFile, socket
from circuforge.domain.generator import Generator, WAVEFORMS
from circuforge.domain.schematic import Schematic
from circuforge.domain.schematic_examples import led_flasher
from circuforge.domain.schematic_router import RoutingOptions
from circuforge.portable import Project, load_project, save_project
from circuforge.simulation.meter import measure_meter
from circuforge.simulation.ngspice import executable_path, SimulationError

RECIPE = Path(__file__).parents[2] / "examples/breadboard-flasher.json"


def assemble():
    recipe = json.loads(RECIPE.read_text())
    board = Breadboard.blank()
    for ref, hole, value in recipe["parts"]:
        assert board.add_part(ref[0], socket(hole), value) == ref
    for a, b, color in recipe["jumpers"]:
        board.insert(socket(a), socket(b), color)
    return board


def project(board):
    settings = tuple(Generator(waveform=name) for name in WAVEFORMS)
    draft = BreadboardFile.capture(board, positive="A20", current=True, color="Green",
                                   elevation=90., origin=Schematic())
    return Project(Schematic(), RoutingOptions(), None, "Sine", settings, {}, breadboard=draft)


def test_incomplete_with_redo(tmp_path):
    board = assemble()
    board.remove_part("R1")
    board.set_value("W1", "65%")
    board.step()
    path = tmp_path / "in progress.cforge"
    save_project(project(board), path)
    copy = load_project(path).breadboard.restore()
    assert (copy.snapshot(), copy.undo, copy.redo) == (board.snapshot(), board.undo, board.redo)
    with pytest.raises(ValueError):
        copy.drawing().nets()
    copy.step(redo=True)
    assert dict((p.ref, p.value) for p in copy.drawing().parts)["W1"] == "65%"
    copy.step()
    copy.step()
    assert copy.drawing().nets() == led_flasher().nets()


@pytest.mark.integration
def test_blank_flasher_transfer(tmp_path):
    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    board = assemble()
    reference = led_flasher()
    sheet = board.drawing()
    assert sheet.nets() == reference.nets() and sheet.wires == reference.wires
    assert [(p.ref, p.value) for p in sheet.parts] == [(p.ref, p.value) for p in reference.parts]
    drive = Generator(waveform="Sine", frequency_hz=1.)
    original = measure_meter(reference, tmp_path / "reference", spice, drive=drive)
    before = measure_meter(sheet, tmp_path / "before", spice, drive=drive)
    p = project(board)
    p.breadboard_capture = before
    path = tmp_path / "NE555.cforge"
    save_project(p, path)
    restored = load_project(path)
    assert restored.breadboard == p.breadboard
    reopened = restored.breadboard.restore()
    assert reopened.snapshot() == board.snapshot()
    after = measure_meter(reopened.drawing(), tmp_path / "after", spice, drive=drive)
    for data in (before, restored.breadboard_capture, after):
        np.testing.assert_array_equal(data.time_s, original.time_s)
        for key, arr in original.amps.items():
            np.testing.assert_array_equal(data.amps[key], arr)
        for key, arr in original.volts.items():
            np.testing.assert_array_equal(data.volts[key], arr)
    lit = after.current("D1.1") > .0001
    edges = after.time_s[1:][lit[1:] & ~lit[:-1]]
    assert len(edges) >= 4
    assert 1/np.mean(np.diff(edges[1:])) == pytest.approx(1.31, abs=.01)
    p.breadboard = BreadboardFile.capture(Breadboard.blank())
    with pytest.raises(ValueError, match="Outdated"):
        save_project(p, tmp_path / "stale.cforge")
