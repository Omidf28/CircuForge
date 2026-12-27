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


def test_two_slab_heat_balance_and_via_effect(overload, tmp_path):
    from circuforge.domain.schematic_router import RoutingOptions, route_schematic
    from circuforge.simulation.copper_heat import CopperCycle, STACKS
    from scipy.sparse import csr_matrix

    route = route_schematic(overload.sheet, RoutingOptions(ground_plane=True, stitch=True, current_ma=500))
    models = [CopperCycle(overload.report, Timing(), overload.sheet, BoardMaterial(), route, mode)
              for mode in STACKS]
    bare, traces, plane, all_cu = models
    assert len(route.vias) == route.stitches == 1
    assert not bare.fraction.any()
    assert 0 < traces.fraction[1].mean() < .01
    assert plane.fraction[1].mean() > .95
    np.testing.assert_array_equal(traces.fraction[0], plane.fraction[0])
    np.testing.assert_array_equal(plane.fraction, all_cu.fraction)
    assert all_cu.temperatures(60)["R2"] < plane.temperatures(60)["R2"] - .4
    assert plane.field(60).max() < traces.field(60).max() < bare.field(60).max()
    assert all_cu.field(60, 1).max() > plane.field(60, 1).max()
    net = all_cu.network
    # Check the sum of extra front-to-back links against the annular barrel area.
    difference = net.conductance - plane.network.conductance
    barrel_area = np.pi * (.00022**2 - .00020**2)
    assert -difference[:180, 180:360].sum() == pytest.approx(390 * barrel_area/.0016)
    assert (net.capacity-plane.network.capacity).sum() == pytest.approx(3.45e6 * barrel_area*.0016)
    np.testing.assert_allclose(net.conductance, net.conductance.T)
    air = np.r_[np.full(360, 10*.07*.056/180), [.25/200]*2]
    np.testing.assert_allclose(net.conductance.sum(axis=1), air, atol=1e-13)
    # Independent time integration and heat rejected to air.
    g = csr_matrix(net.conductance)
    state = np.zeros(363)
    for start, on in ((0, True), (60, False)):
        def rhs(t, y):
            return np.r_[(net.power*on-g@y[:-1])/net.capacity, air@y[:-1]]
        sol = solve_ivp(rhs, (start, start+60), state, method="DOP853",
                        t_eval=np.linspace(start, start+60, 301), max_step=.2, rtol=1e-12, atol=1e-13)
        assert sol.success
        actual = all_cu.samples[0:301] if on else all_cu.samples[300:]
        np.testing.assert_allclose(actual, sol.y[:-1].T + 50., atol=2e-7, rtol=0)
        np.testing.assert_allclose((actual-50)@net.capacity + sol.y[-1],
                                   net.power.sum()*np.minimum(sol.t, 60), atol=1e-8, rtol=0)
        state = sol.y[:, -1]
    dest = tmp_path / "metal.zip"
    all_cu.save(dest)
    with ZipFile(dest) as z:
        info = json.loads(z.read("board-model.json"))
        assert info["model"] == "two-slab-v1" and info["stack"] == "All copper"
        assert len(info["front_fraction"]) == len(info["back_fraction"]) == 180
        table = np.loadtxt(BytesIO(z.read("temperatures.csv")), delimiter=",", skiprows=1)
        assert table.shape == (601, 364)
        np.testing.assert_allclose(table[:, 4:], all_cu.samples[:, :360])
        np.testing.assert_allclose(table[:, 2:4], all_cu.samples[:, 360:])
    with pytest.raises(ValueError):
        all_cu.field(0, 2)


def test_reroute_overload_remeasure_and_check_placement(overload, tmp_path):
    from circuforge.domain.schematic_router import RoutingOptions, route_schematic, length_mm
    from circuforge.simulation.copper_heat import CopperCycle
    from circuforge.simulation.thermal_placement import optimize

    options = RoutingOptions(ground_plane=True, stitch=True, current_ma=500)
    sheet = overload.sheet
    initial = CopperCycle(overload.report, overload.timing, sheet, overload.material,
                          route_schematic(sheet, options))
    result = optimize(initial, options)
    assert result.attempted == result.evaluated == 12
    new = result.cycle.sheet
    assert not new.placement_errors() and new.nets() == sheet.nets()
    assert new.wires == sheet.wires and new.parts[0] == sheet.parts[0]
    assert all(p.pcb is None for p in sheet.parts)
    assert [p.position_mm for p in new.parts[1:]] == [(14., 14.), (14., 28.)]
    rerouted = route_schematic(new, options)
    assert rerouted == result.cycle.route
    assert len(rerouted.vias) == rerouted.stitches == 1
    assert length_mm(rerouted) == pytest.approx(39.67336, abs=.0001)
    assert result.after.length_mm < result.before.length_mm
    again = measure_meter(new, tmp_path/"placed", executable_path(), drive="Sine")
    report = thermal_report(again, ambient_c=50.)
    for ref in ("R1", "R2"):
        assert report.parts[ref].loss_w == pytest.approx(overload.report.parts[ref].loss_w, abs=1e-12)
    check = CopperCycle(report, overload.timing, new, overload.material, rerouted)
    assert check.samples[:, :360].max() == pytest.approx(result.after.board_c, abs=.002)
    assert check.samples[:, 360:].max() == pytest.approx(result.after.part_c, abs=.002)
    assert result.before.board_c - result.after.board_c > 4
    assert result.before.part_c - result.after.part_c > 2
    assert set(check.crossings()) == {"R1", "R2"}
    assert all(check.crossings()[ref] > initial.crossings()[ref] for ref in check.refs)


def test_thermal_placement_eliminates_signal_via_on_two_stage_board(tmp_path):
    from circuforge.domain.schematic import two_stage
    from circuforge.domain.schematic_router import RoutingOptions, route_schematic
    from circuforge.simulation.copper_heat import CopperCycle
    from circuforge.simulation.thermal_placement import optimize

    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    sheet = two_stage()
    run = measure_meter(sheet, tmp_path / "ladder", spice, drive="Sine")
    options = RoutingOptions(ground_plane=True, stitch=True, current_ma=500)
    base = CopperCycle(thermal_report(run, ambient_c=50.), Timing(), sheet,
                       BoardMaterial(), route_schematic(sheet, options))
    result = optimize(base, options)
    assert result.cycle.sheet.nets() == sheet.nets()
    assert not result.cycle.sheet.placement_errors()
    assert result.before.vias == 3 and result.after.vias == 2
    assert base.route.stitches == result.cycle.route.stitches == 2
    assert result.after.length_mm < result.before.length_mm
    assert result.after.part_c <= result.before.part_c
    assert result.after.board_c <= result.before.board_c
