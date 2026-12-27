"""Cross-check ngspice-driven plate temperatures against a direct heat balance."""
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from circuforge.domain.schematic import Schematic, Pose
from circuforge.simulation.board_heat import BoardCycle, BoardMaterial
from circuforge.simulation.heat_cycle import Timing
from circuforge.simulation.meter import measure_meter
from circuforge.simulation.ngspice import SimulationError, executable_path
from circuforge.simulation.thermal import thermal_report

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def overload(tmp_path_factory):
    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    board = Schematic.load(Path(__file__).resolve().parents[2] / "examples/meter-overload.json")
    run = measure_meter(board, tmp_path_factory.mktemp("coupled") / "run", spice, drive="Sine")
    report = thermal_report(run, ambient_c=50.)
    return BoardCycle(report, Timing(), board, BoardMaterial())


def test_independent_finite_volume_heat_balance(overload):
    # Input powers from ngspice, capacity and conductances from SI dimensions.
    # Rebuild the stencil without using the production matrices or eigensolver.
    power = np.array([overload.report.parts[ref].loss_w for ref in ("R1", "R2")])
    np.testing.assert_allclose(power, .3125, rtol=3e-5)
    area = .07 * .056 / 180
    cap = area * .0016 * 1.5e6

    def rhs(_t, state, on):
        board = state[:180].reshape(12, 15)
        parts = state[180:182]
        # The last variable accumulates all watts rejected to ambient.
        padded = np.pad(board, 1, mode="edge")
        laplace = (padded[1:-1, 2:] + padded[1:-1, :-2] + padded[2:, 1:-1]
                   + padded[:-2, 1:-1] - 4*board)
        flow = .75 / 200 * (parts - board[1, [4, 10]])
        cells = 5 * .0016 * laplace - 2 * 10 * area * board
        cells[1, [4, 10]] += flow
        losses = parts * .25 / 200
        emitted = losses.sum() + 2 * 10 * area * board.sum()
        return np.r_[cells.ravel() / cap, (power * on - losses - flow)/.1, emitted]

    initial = np.zeros(183)
    for start, on in ((0, True), (60, False)):
        solution = solve_ivp(rhs, (start, start+60), initial, args=(on,), method="DOP853",
                             t_eval=np.linspace(start, start+60, 301), rtol=1e-10, atol=1e-11)
        assert solution.success
        recorded = overload.samples[0:301] if on else overload.samples[300:]
        np.testing.assert_allclose(recorded, solution.y[:-1].T + 50., atol=2e-7, rtol=0)
        stored = cap*(recorded[:, :180]-50).sum(axis=1) + .1*(recorded[:, 180:]-50).sum(axis=1)
        supplied = power.sum() * np.minimum(solution.t, 60)
        np.testing.assert_allclose(stored + solution.y[-1], supplied, atol=1e-8, rtol=0)
        initial = solution.y[:, -1]
    assert overload.crossings() == pytest.approx({"R1": 28.22502, "R2": 28.22502}, abs=.001)


def test_placement_and_archive(overload, tmp_path):
    moved = overload.sheet.place("R2", Pose(x_mm=35., y_mm=7.))
    near = BoardCycle(overload.report, overload.timing, moved, overload.material)
    assert near.field(60).max() > overload.field(60).max() + 1
    assert near.temperatures(60)["R1"] > overload.temperatures(60)["R1"]
    assert near.crossings()["R1"] < overload.crossings()["R1"]
    dest = tmp_path / "plate.zip"
    near.save(dest)
    with ZipFile(dest) as z:
        assert z.testzip() is None
        assert Schematic.model_validate_json(z.read("schematic.json")) == moved
        info = json.loads(z.read("board-model.json"))
        assert info["first_detected_s"] == near.crossings()
        assert info["centres_mm"][19] == [21, 7]
        assert info["centres_mm"][22] == [35, 7]
        samples = np.loadtxt(BytesIO(z.read("temperatures.csv")), delimiter=",", skiprows=1)
        assert samples.shape == (601, 184)
        np.testing.assert_array_equal(samples[:, 0], near.times)
        np.testing.assert_array_equal(samples[:, 1], near.times < 60)
        np.testing.assert_allclose(samples[:, 2:4], near.samples[:, -2:])
        np.testing.assert_allclose(samples[:, 4:], near.samples[:, :180])
    with pytest.raises(FileExistsError):
        near.save(dest)
