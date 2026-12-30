"""Cross-check real ngspice terminal measurements against circuit laws."""
import csv
import json

import numpy as np
import pytest

from circuforge.domain.generator import Generator
from circuforge.domain.schematic import two_stage
from circuforge.domain.schematic_examples import EXAMPLES, npn_switch
from circuforge.simulation import ngspice
from circuforge.simulation.meter import measure_meter

pytestmark = pytest.mark.integration


@pytest.fixture
def spice():
    try:
        return ngspice.executable_path()
    except ngspice.SimulationError:
        pytest.skip("Requires ngspice")


def divider():
    s = two_stage().remove("C1").remove("C2").remove(("J1.2", "R2.2"))
    return s.connect("J1.2", "R2.1").connect("J1.3", "R2.2")


@pytest.mark.parametrize("shape", ["Sine", "Triangle", "Sawtooth", "Pulse"])
def test_resistive_divider_signs_and_report(tmp_path, spice, shape):
    g = Generator(waveform=shape, frequency_hz=2500, amplitude_v=2, offset_v=1, cycles=16)
    out = tmp_path / "divider"
    m = measure_meter(divider(), out, spice, drive=g)
    vin = m.voltage("J1.1")
    drop = m.voltage("R1.1", "R1.2")
    i = m.current("R1.1")
    np.testing.assert_allclose(drop, vin / 2, atol=1e-12)
    np.testing.assert_allclose(i, drop/1000, atol=1e-14)
    np.testing.assert_allclose(m.current("R1.2"), -i, atol=1e-14)
    np.testing.assert_allclose(m.current(("J1.1", "R1.1")), i, atol=1e-14)
    np.testing.assert_allclose(m.current(("R1.1", "J1.1")), -i, atol=1e-14)
    np.testing.assert_allclose(m.current("J1.3"), i, atol=1e-14)
    np.testing.assert_allclose(m.voltage("R2.1", "J1.2"), 0)
    assert m.readings(i)["dc"] == pytest.approx(.0005, rel=1e-5)
    variance = {"Sine": 2, "Triangle": 4/3, "Sawtooth": 4/3, "Pulse": 4*(1-.01*2/3)}[shape]
    assert m.readings(drop)["rms"] == pytest.approx(np.sqrt(1+variance)/2, rel=2e-5)
    assert m.readings(i)["ac_rms"] == pytest.approx(np.sqrt(variance)/2000, rel=2e-5)
    watts = (1+variance) / 4000
    assert m.power == pytest.approx({"R1": watts, "R2": watts, "J1": -2*watts}, rel=2e-5)
    report = json.loads((out / "measurement.json").read_text())
    assert report["mean_w"] == m.power and report["pins"] == divider().nets()
    assert report["pin_a"]["R1.1"] == m.readings(i)
    with (out / "probes.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len(m.time_s) == report["samples"]
    np.testing.assert_allclose([float(row["R1_W"]) for row in rows], i**2 * 1000, atol=1e-15)
    np.testing.assert_allclose([float(row["R1.1_A"]) for row in rows], i, atol=1e-15)
    with pytest.raises(FileExistsError):
        measure_meter(divider(), out, spice, drive=g)


@pytest.mark.parametrize("name", EXAMPLES)
def test_all_parts_obey_kcl_and_conserve_power(tmp_path, spice, name):
    sheet = EXAMPLES[name]()
    from circuforge.domain.generator import Generator

    drive = "Pulse" if name == "NPN switch" else "Sine"
    if name == "NE555 LED flasher":
        drive = Generator(waveform="Sine", frequency_hz=1.)
    m = measure_meter(sheet, tmp_path / "run", spice, drive=drive)
    assert set(m.power) == {part.ref for part in sheet.parts}
    assert set(m.amps) == m.nets.keys()
    for net in m.volts:
        np.testing.assert_allclose(sum(m.current(p) for p in m.nets if m.nets[p] == net), 0, atol=1e-10)
    np.testing.assert_allclose(sum(m.watts.values()), 0, atol=1e-10)
    for part in sheet.parts:
        if part.ref.startswith("R"):
            scale = {"k": 1e3, "M": 1e6}.get(part.value[-1])
            r = float(part.value[:-1]) * scale if scale else float(part.value)
            np.testing.assert_allclose(m.watts[part.ref], r * m.current(part.pins[0])**2, atol=1e-12)
        if part.ref.startswith(("C", "L")):
            assert m.watts[part.ref].min() < 0 < m.watts[part.ref].max()
        if part.ref == "U1":
            if part.powered_amp:
                assert m.power["P1"] < 0 < m.power["U1"]
            else:
                assert m.power["U1"] < 0
            np.testing.assert_allclose(m.current("U1.1"), 0, atol=1e-12)
        if part.ref == "D1":
            assert m.power["D1"] > 0


@pytest.mark.parametrize("package", ["Op amp DIP-8", "Op amp SOIC-8"])
@pytest.mark.parametrize("pull_up", [False, True])
def test_powered_amp_sources_and_sinks_load_current(tmp_path, spice, package, pull_up):
    from circuforge.domain.schematic_examples import powered_amp

    sheet = powered_amp(package)
    if pull_up:
        sheet = sheet.remove(("R1.2", "J1.3")).connect("R1.2", "P1.1")
    drive = Generator(amplitude_v=7., offset_v=1.)
    m = measure_meter(sheet, tmp_path / "amp", spice, drive=drive)
    vout = m.voltage("U1.3")
    np.testing.assert_allclose(m.voltage("U1.4"), 0, atol=1e-12)
    np.testing.assert_allclose(m.voltage("U1.5"), 5, atol=1e-12)
    # Current into OUT is positive for a load connected to +5 V.
    into_out = ((5 if pull_up else 0) - vout) / 10000
    np.testing.assert_allclose(m.current("U1.3"), into_out, atol=1e-12)
    np.testing.assert_allclose(m.current("U1.4"), -np.maximum(0, into_out), atol=1e-12)
    np.testing.assert_allclose(m.current("U1.5"), np.maximum(0, -into_out), atol=1e-12)
    np.testing.assert_allclose(sum(m.current(f"U1.{i}") for i in range(1, 6)), 0, atol=1e-12)
    assert max(abs(into_out)) == pytest.approx(.0005)
    assert m.power["U1"] > 0
    assert sum(m.power.values()) == pytest.approx(0, abs=1e-12)
    assert m.resistance("U1.4", "U1.5").status == "nonlinear"


def test_npn_terminal_work_and_rail(tmp_path, spice):
    m = measure_meter(npn_switch(), tmp_path / "npn", spice, drive="Pulse")
    ic, ib, ie = (m.current(pin) for pin in ("Q1.1", "Q1.2", "Q1.3"))
    np.testing.assert_allclose(ic + ib + ie, 0, atol=1e-11)
    np.testing.assert_allclose(m.watts["Q1"], m.voltage("Q1.1", "Q1.3") * ic
                               + m.voltage("Q1.2", "Q1.3") * ib, atol=1e-12)
    assert ic.max() > .004 and ib.max() > .0003 and ie.min() < -.004
    assert m.power["P1"] < -.01 and m.power["Q1"] > 0
    np.testing.assert_allclose(m.current(("P1.1", "R2.1")), ic, atol=1e-12)


def test_branched_and_cyclic_wires(tmp_path, spice):
    m = measure_meter(two_stage(), tmp_path / "tree", spice, drive="Triangle")
    np.testing.assert_allclose(m.current(("J1.3", "C1.2")), m.amps["C1.2"] + m.amps["C2.2"])
    np.testing.assert_allclose(m.current(("R1.2", "R2.1")), m.amps["R2.1"])
    with pytest.raises(ValueError, match="Select a wire"):
        m.current(("R1.1", "R1.2"))
    loop = two_stage().connect("C1.1", "R2.1")
    other = measure_meter(loop, tmp_path / "cycle", spice, drive="Triangle")
    with pytest.raises(ValueError, match="no unique current"):
        other.current(("R1.2", "R2.1"))
    np.testing.assert_allclose(other.current("R2.1"), m.current("R2.1"))
    np.testing.assert_allclose(other.voltage("C1.1", "R2.1"), 0)


def test_raw_trace_counts_toward_budget(tmp_path, spice, monkeypatch):
    monkeypatch.setattr(ngspice, "MAX_OUTPUT_BYTES", 65536)
    with pytest.raises(ngspice.SimulationError) as error:
        measure_meter(two_stage(), tmp_path / "big", spice, drive="Pulse")
    assert error.value.status == "output_limit"
    assert not (tmp_path / "big/measurement.json").exists()


def test_full_sheet_series_ladder_at_max_capture_length(tmp_path, spice):
    from circuforge.domain.schematic import Schematic

    s = Schematic().add("J", (0, 0))
    previous = "J1.1"
    for index in range(1, 20):
        s = s.add("R", (index % 5, index // 5)).connect(previous, f"R{index}.1")
        previous = f"R{index}.2"
    s = s.connect(previous, "J1.3").connect("R10.1", "J1.2")
    m = measure_meter(s, tmp_path / "full", spice, drive=Generator(cycles=16))
    assert len(m.volts) == 20 and len(m.amps) == 41 and len(m.power) == 20
    np.testing.assert_allclose(m.voltage("J1.2"), m.voltage("J1.1") * (10 / 19), atol=1e-11)
    for index in range(1, 20):
        np.testing.assert_allclose(m.current(f"R{index}.1"), m.voltage("J1.1") / 19000, atol=1e-12)
        assert m.power[f"R{index}"] == pytest.approx(12.5 / (19**2 * 1000), rel=3e-5)


def bridge():
    s = divider().add("R", (1, 2)).add("R", (2, 2)).add("R", (3, 2))
    s = s.edit("R3", value="2k").edit("R4", value="4k").edit("R5", value="3k")
    return (s.connect("R3.1", "J1.1").connect("R3.2", "R4.1").connect("R4.2", "J1.3")
            .connect("R5.1", "J1.2").connect("R5.2", "R3.2"))


@pytest.mark.parametrize("kind", ["series", "parallel", "bridge", "inductor"])
def test_disconnected_ohmmeter_against_independent_dc_current_sweep(tmp_path, spice, kind):
    """Independent fixed test fixtures. Sweep ±1 mA between the actual test points."""
    from circuforge.domain.schematic_examples import rl_lowpass

    fixtures = {
        "series": (two_stage(), "J1.2", ["R1 a b 1k", "R2 b 0 1k"]),
        "parallel": (divider().add("R", (1, 3)).connect("R3.1", "J1.1").connect("R3.2", "J1.3"),
                     "J1.3", ["R1 a b 1k", "R2 b 0 1k", "R3 a 0 1k"]),
        "bridge": (bridge(), "J1.3", ["R1 a b 1k", "R2 b 0 1k", "R3 a c 2k", "R4 c 0 4k", "R5 b c 3k"]),
        "inductor": (rl_lowpass(), "J1.3", ["L1 a b 10m", "R1 b 0 1k"]),
    }
    sheet, negative, components = fixtures[kind]
    recording = measure_meter(sheet, tmp_path / "meter", spice, drive="Sine")
    result = recording.resistance("J1.1", negative)
    assert result == recording.resistance(negative, "J1.1")
    assert result.status == "measured"
    circuit = ["Ohmmeter reference", "Itest 0 a 0", *components, ".dc Itest -1m 1m 2m",
               ".print dc v(a)", ".end", ""]
    (tmp_path / "test.cir").write_text("\n".join(circuit), encoding="ascii")
    stdout, _, _, _ = ngspice._execute(spice, ["-n", "-b", "test.cir"], str(tmp_path), 10.)
    rows = [line.split() for line in stdout.splitlines() if line.split()[:1] in (["0"], ["1"])]
    assert len(rows) == 2
    for row, expected in zip(rows, (-.001, .001)):
        assert float(row[1]) == pytest.approx(expected)
        assert float(row[2]) / expected == pytest.approx(result.ohms, rel=2e-6)
    raw = json.loads((tmp_path / "meter/measurement.json").read_text())
    pair = sorted(["VIN", recording.nets[negative]])
    saved, = [entry for entry in raw["resistance"]["pairs"] if entry["nets"] == pair]
    assert saved["ohms"] == result.ohms


def test_thermal_stress_and_ambient_without_another_run(tmp_path, spice):
    from circuforge.simulation.thermal import Limits, thermal_report

    sheet = divider().edit("R1", value="10").edit("R2", value="10")
    m = measure_meter(sheet, tmp_path / "stress", spice, drive="Sine")
    assert m.resistance("J1.1", "J1.3").ohms == pytest.approx(20, rel=1e-14, abs=0.)
    default = json.loads((tmp_path / "stress/measurement.json").read_text())["thermal"]
    for key in ("R1", "R2"):
        # 5 Vpeak divided equally, (2.5 / sqrt(2))^2 / 10 = 312.5 mW.
        row = default["parts"][key]
        assert row["loss_w"] == pytest.approx(.3125, rel=3e-5)
        assert row["temperature_c"] == pytest.approx(87.5, abs=.002)
        assert row["warnings"] == ["Power limit"]
    custom = Limits(rated_w=.5, theta_c_per_w=100)
    report = thermal_report(m, ambient_c=50, overrides={"R1": custom})
    assert report.parts["R1"].temperature_c == pytest.approx(81.25, abs=.002)
    assert report.parts["R1"].warnings == ()
    assert report.parts["R2"].temperature_c == pytest.approx(112.5, abs=.002)
    assert report.parts["R2"].warnings == ("Power limit", "Hot")
    assert report.parts["J1"].temperature_c is None and not report.parts["J1"].warnings
    for invalid in ({"R9": custom}, {"J1": custom}, {"R1": Limits(series_ohm=3)},
                    {"R1": custom.model_copy(update={"rated_w": -1})}):
        with pytest.raises(ValueError):
            thermal_report(m, overrides=invalid)
    with pytest.raises(ValueError):
        thermal_report(m, ambient_c=float("nan"))


@pytest.mark.parametrize("name,ref", [("Two-stage RC", "C1"), ("RL low-pass", "L1")])
def test_reactive_energy_never_automatically_counted_as_heat(tmp_path, spice, name, ref):
    from circuforge.simulation.thermal import Limits, thermal_report

    m = measure_meter(EXAMPLES[name](), tmp_path / "sample", spice, drive="Sine")
    assert abs(m.power[ref]) > 1e-9
    unknown = thermal_report(m).parts[ref]
    assert unknown.loss_w is None and unknown.temperature_c is None and not unknown.warnings
    ideal = thermal_report(m, overrides={ref: Limits(series_ohm=0)}).parts[ref]
    assert ideal.loss_w == 0 and ideal.temperature_c == 25
    row = thermal_report(m, overrides={ref: Limits(series_ohm=.5)}).parts[ref]
    i = m.current(ref + ".1")
    expected = np.dot(np.diff(m.time_s), .25*(i[1:]**2 + i[:-1]**2)) / m.time_s[-1]
    assert row.loss_w == pytest.approx(expected, rel=5e-5)
    assert row.temperature_c == pytest.approx(25 + 200*expected, abs=.0001)


@pytest.mark.parametrize("name,ref", [
    ("Half-wave rectifier", "D1"), ("NPN switch", "Q1"), ("Op amp ×10", "U1")])
def test_semiconductor_loss_models(tmp_path, spice, name, ref):
    from circuforge.simulation.thermal import thermal_report

    m = measure_meter(EXAMPLES[name](), tmp_path / "sample", spice, drive="Pulse")
    row = thermal_report(m).parts[ref]
    if ref == "U1":
        assert row.temperature_c is None and row.loss_w is None
    else:
        assert row.loss_w == pytest.approx(m.power[ref]) and row.temperature_c > 25


def test_overload_thermal_cycle_against_independent_ode(tmp_path, spice):
    from pathlib import Path
    from scipy.integrate import solve_ivp
    from circuforge.domain.schematic import Schematic
    from circuforge.simulation.thermal import Limits, thermal_report
    from circuforge.simulation.heat_cycle import HeatCycle, Timing

    sheet = Schematic.load(Path(__file__).resolve().parents[2] / "examples/meter-overload.json")
    m = measure_meter(sheet, tmp_path / "overload", spice, drive="Sine")
    model = thermal_report(m, ambient_c=50, overrides={"R2": Limits(tau_s=10)})
    cycle = HeatCycle(model, Timing())
    assert cycle.temperatures(0) == {"R1": 50., "R2": 50.}
    assert cycle.crossings() == pytest.approx({"R1": 32.19086, "R2": 16.09543}, abs=.0001)
    for ref, capacity in (("R1", .1), ("R2", .05)):
        temp = 50.
        for start, power in ((0, m.power[ref]), (60, 0.)):
            times = np.linspace(start, start + 60, 121)
            solution = solve_ivp(lambda t, y: (power - (y-50)/200)/capacity,
                                 (start, start + 60), [temp], t_eval=times, atol=1e-11, rtol=1e-11)
            np.testing.assert_allclose([cycle.temperatures(t)[ref] for t in times],
                                       solution.y[0], rtol=0, atol=2e-8)
            temp = solution.y[0, -1]
    assert not HeatCycle(model, Timing(on_s=10)).crossings()
    assert HeatCycle(thermal_report(m, ambient_c=100), Timing()).crossings() == {"R1": 0., "R2": 0.}
    dest = tmp_path / "heat.csv"
    cycle.save(dest)
    with dest.open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 601 and rows[300]["power_on"] == "0" and rows[299]["power_on"] == "1"
    assert float(rows[300]["R1_C"]) == pytest.approx(109.38675)
    with pytest.raises(FileExistsError):
        cycle.save(dest)
    for invalid in (-1, 121, float("nan")):
        with pytest.raises(ValueError):
            cycle.temperatures(invalid)
