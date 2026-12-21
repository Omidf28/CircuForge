import csv
import json
import math
from pathlib import Path

import numpy as np
import pytest

from circuforge.domain.schematic import Schematic
from circuforge.simulation.ngspice import SimulationError, executable_path
from circuforge.simulation.schematic import measure_sheet


@pytest.fixture
def spice():
    try:
        return executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")


@pytest.mark.integration
def test_ladder_file_vs_loaded_transfer(spice, tmp_path):
    sheet = Schematic.load(Path(__file__).resolve().parents[2] / "examples/passive-ladder.json")
    directory = tmp_path / "real sweep"
    measured = measure_sheet(sheet, directory, spice)
    response = measured.response
    assert len(response.frequency_hz) == 1201
    x = 2j * np.pi * response.frequency_hz * 1e-4
    np.testing.assert_allclose(response.transfer, 1 / (1 + 3*x + x*x), rtol=2e-5)
    fc = math.sqrt((math.sqrt(53) - 7) / 2) / (2 * math.pi * 1e-4)
    assert measured.crossings == pytest.approx((fc,), rel=1e-5)
    assert Schematic.load(directory / "schematic.json") == sheet
    assert json.loads((directory / "measurement.json").read_text())["verified"]
    with (directory / "response.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 1201 and float(rows[600]["frequency_hz"]) == 1000
    assert float(rows[600]["gain_db"]) == pytest.approx(-5.932126, abs=1e-5)
    assert float(rows[600]["phase_deg"]) == pytest.approx(-72.19939, abs=.0001)
    with pytest.raises(FileExistsError):
        measure_sheet(sheet, directory, spice)
    changed = measure_sheet(sheet.edit("R2", value="2k"), tmp_path / "edited", spice)
    np.testing.assert_allclose(changed.response.transfer, 1 / (1 + 4*x + 2*x*x), rtol=2e-5)
    assert changed.crossings[0] < fc


@pytest.mark.integration
def test_custom_highpass_from_empty_sheet(spice, tmp_path):
    sheet = Schematic().add("J", (0, 0)).add("R", (1, 0)).add("C", (2, 0))
    sheet = sheet.connect("J1.1", "C1.1").connect("C1.2", "J1.2")
    sheet = sheet.connect("J1.2", "R1.1").connect("J1.3", "R1.2")
    result = measure_sheet(sheet, tmp_path / "highpass", spice)
    x = 2j * np.pi * result.response.frequency_hz * 1e-4
    np.testing.assert_allclose(result.response.transfer, x / (1 + x), rtol=2e-5)
    assert result.crossings == pytest.approx((1591.54943,), rel=3e-5)
