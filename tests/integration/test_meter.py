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
    m = measure_meter(sheet, tmp_path / "run", spice, drive="Pulse" if name == "NPN switch" else "Sine")
    assert set(m.power) == {part.ref for part in sheet.parts}
    assert set(m.amps) == m.nets.keys()
    for net in m.volts:
        np.testing.assert_allclose(sum(m.current(p) for p in m.nets if m.nets[p] == net), 0, atol=1e-10)
    np.testing.assert_allclose(sum(m.watts.values()), 0, atol=1e-10)
    for part in sheet.parts:
        if part.ref.startswith("R"):
            r = float(part.value[:-1])*1000 if part.value.endswith("k") else float(part.value)
            np.testing.assert_allclose(m.watts[part.ref], r * m.current(part.pins[0])**2, atol=1e-12)
        if part.ref.startswith(("C", "L")):
            assert m.watts[part.ref].min() < 0 < m.watts[part.ref].max()
        if part.ref == "U1":
            assert m.power["U1"] < 0
            np.testing.assert_allclose(m.current("U1.1"), 0, atol=1e-12)
        if part.ref == "D1":
            assert m.power["D1"] > 0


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
