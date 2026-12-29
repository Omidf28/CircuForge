"""Independent limits and invariants of the plate/contact network."""
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from circuforge.domain.schematic import Pose, Schematic
from circuforge.domain.schematic_examples import noninverting_amp
from circuforge.simulation.board_heat import BoardCycle, BoardMaterial, CELLS, centre_mm, contacts
from circuforge.simulation.heat_cycle import HeatCycle, Timing
from circuforge.simulation.thermal import Estimate, Limits, ThermalReport, estimate


SHEET = Schematic.load(Path(__file__).resolve().parents[2] / "examples/meter-overload.json")


def model(*, load=.3, second=.3, limit=100., contact=75., sheet=SHEET):
    rows = {"R1": estimate(load, "fixture", 50., Limits()),
            "R2": estimate(second, "fixture", 50., Limits(max_c=limit)),
            "J1": Estimate("Source")}
    return BoardCycle(ThermalReport(50., rows), Timing(), sheet, BoardMaterial(contact_percent=contact))


@pytest.mark.parametrize("params", [
    {"conductivity": -1}, {"conductivity": float("nan")}, {"conductivity": 401},
    {"capacity_mj_m3k": 0}, {"capacity_mj_m3k": True}, {"convection": 0},
    {"convection": float("inf")}, {"contact_percent": -.1}, {"contact_percent": 101},
])
def test_invalid_plate_settings(params):
    with pytest.raises(ValueError):
        BoardMaterial(**params)


@pytest.mark.parametrize("point", [(0, 0), (70, 56), (21, 7), (49, 7), (21.125, 39.825)])
def test_contact_preserves_total_conductance(point):
    weights = dict(contacts(*point))
    assert sum(weights.values()) == pytest.approx(1.)
    assert all(0 <= i < CELLS and w > 0 for i, w in weights.items())
    assert len(weights) <= 4
    if point == (21, 7):
        assert centre_mm(max(weights, key=weights.get)) == point


def test_passive_links_and_capacity_conservation():
    net = model().network
    assert net.capacity[:CELLS].sum() == pytest.approx(.07 * .056 * .0016 * 1.5e6)
    np.testing.assert_allclose(net.capacity[-2:], [.1, .1])
    np.testing.assert_array_equal(net.conductance, net.conductance.T)
    assert np.max(net.conductance - np.diag(net.conductance.diagonal())) == 0
    # Every internal link cancels. Only face cooling and the unsplit
    # remainder of the component conductance reach the environment.
    expected = np.r_[np.full(CELLS, 2 * 10 * .07 * .056 / CELLS), [.25/200]*2]
    np.testing.assert_allclose(net.conductance.sum(axis=1), expected, atol=1e-14)
    np.testing.assert_allclose(net.conductance.diagonal()[-2:], [.005]*2)


def test_no_board_path_recovers_isolated_model():
    cycle = model(contact=0.)
    isolated = HeatCycle(cycle.report, cycle.timing)
    for t in (0., .1, 20., 59.99999, 60., 60.01, 120.):
        assert cycle.temperatures(t) == pytest.approx(isolated.temperatures(t), abs=2e-9)
        np.testing.assert_allclose(cycle.field(t), 50., atol=2e-10, rtol=0)
    assert cycle.crossings() == pytest.approx(isolated.crossings(), abs=2e-9)


def test_no_power_and_unknown_loss_never_create_heat():
    c = model(load=0, second=0, contact=100)
    np.testing.assert_array_equal(c.samples, 50.)
    assert not c.crossings()
    parts = {**c.report.parts, "R2": Estimate("Unknown")}
    updated = replace(c, report=ThermalReport(50, parts))
    assert updated.temperatures(60) == {"R1": 50.}
    assert updated.samples.shape == (601, CELLS+1)


def test_unpowered_neighbour_can_cross_its_limit_during_cooling():
    placed = SHEET.place("R2", Pose(x_mm=35., y_mm=7.))
    near = model(second=0., sheet=placed, limit=51.)
    far = model(second=0.)
    assert near.temperatures(60.)["R2"] > far.temperatures(60.)["R2"]
    assert near.temperatures(60.)["R2"] < 51 < near.temperatures(100.)["R2"]
    t = near.crossings()["R2"]
    assert 60 < t < 100
    assert near.temperatures(t)["R2"] == pytest.approx(51., abs=1e-9)
    assert near.temperatures(t - .01)["R2"] < 51
    assert near.temperatures(t + .01)["R2"] > 51


def test_invalid_geometry_and_outside_time_rejected():
    with pytest.raises(ValueError, match="Simulation only"):
        model(sheet=noninverting_amp())
    with pytest.raises(ValueError, match="overlaps"):
        model(sheet=SHEET.model_copy(update={"parts": tuple(
            p.model_copy(update={"pcb": Pose(x_mm=21., y_mm=7.)}) if p.ref == "R2" else p
            for p in SHEET.parts)}))
    for t in (float("nan"), -.1, 121.):
        with pytest.raises(ValueError):
            model().field(t)


def test_full_board_path_and_strongest_cooling():
    cycle = model(contact=100)
    cool = replace(cycle, material=BoardMaterial(contact_percent=100., convection=500.))
    assert cool.temperatures(60)["R1"] < cycle.temperatures(60)["R1"]
    np.testing.assert_allclose(cycle.field(60), cycle.field(60)[:, ::-1], rtol=1e-10)
    assert cycle.field(60).max() < cycle.temperatures(60)["R1"]


def test_copper_union_layer_width_and_drill_masks():
    from types import SimpleNamespace
    from circuforge.domain.board_routing import Trace
    from circuforge.simulation.copper_heat import coverage

    def area(*traces, plane=()):
        route = SimpleNamespace(traces=traces, plane=plane, vias=())
        return coverage(SHEET, route, True) * (.07 * .056 * 1e6 / CELLS)

    trace = Trace("demo", "VIN", (10., 30.), (30., 50.), .4, "F.Cu")
    base = area()
    front = area(trace)
    np.testing.assert_array_equal(front, area(trace, trace))
    np.testing.assert_array_equal(front[1], base[1])
    expected = 20 * np.sqrt(2)*.4 + np.pi*.2**2
    assert (front-base).sum() == pytest.approx(expected, rel=.1)
    wide = area(replace(trace, width_mm=.8))
    assert (wide-base).sum() > 1.8*(front-base).sum()
    back = area(replace(trace, layer="B.Cu"))
    np.testing.assert_allclose(back[1]-base[1], front[0]-base[0], atol=1e-12)
    full = area(plane=((0., 0., 70., 56.),))
    assert full[1].sum() == pytest.approx(70*56 - 3*np.pi*.5**2, abs=.15)
    np.testing.assert_array_equal(full[0], base[0])


def test_placement_ranking_rejects_tradeoffs_and_rewards_fewer_vias():
    from circuforge.simulation.thermal_placement import Metrics

    base = Metrics(110., 61., 80., 2)
    assert base.gain(base, 50.) == 0.
    assert replace(base, vias=1).gain(base, 50.) > replace(base, length_mm=79.).gain(base, 50.)
    for worse in ({"part_c": 111.}, {"board_c": 62.}, {"length_mm": 81.}, {"vias": 3}):
        assert replace(Metrics(101., 58., 50., 0), **worse).gain(base, 50.) == 0.


def test_thermal_placement_guards_and_locked_rotation():
    from concurrent.futures import CancelledError
    from threading import Event

    from circuforge.domain.schematic_router import RoutingOptions, route_schematic
    from circuforge.simulation.copper_heat import CopperCycle
    from circuforge.simulation.thermal_placement import optimize

    options = RoutingOptions()
    sheet = SHEET.place("R2", Pose(x_mm=49., y_mm=7., rotation_deg=90))
    cycle = CopperCycle(model(sheet=sheet).report, Timing(), sheet, BoardMaterial(),
                        route_schematic(sheet, options))
    for locks in ({"J1", "R1", "R2"}, {"R3"}):
        with pytest.raises(ValueError):
            optimize(cycle, options, frozenset(locks))
    for budget in (True, 13, 0):
        with pytest.raises(ValueError, match="budget"):
            optimize(cycle, options, budget=budget)
    with pytest.raises(ValueError, match="differs"):
        optimize(cycle, RoutingOptions(current_ma=500))
    with pytest.raises(ValueError, match="All copper"):
        optimize(replace(cycle, stack="Bare stack"), options)
    with pytest.raises(ValueError, match="nonzero"):
        optimize(replace(cycle, report=model(load=0., second=0.).report), options)
    stop = Event()
    stop.set()
    with pytest.raises(CancelledError):
        optimize(cycle, options, cancel=stop)
    result = optimize(cycle, options, frozenset({"R2"}), budget=3)
    assert result.cycle.sheet.parts[2] == sheet.parts[2]
    assert result.cycle.sheet.parts[0] == sheet.parts[0]
    assert result.attempted <= 3
