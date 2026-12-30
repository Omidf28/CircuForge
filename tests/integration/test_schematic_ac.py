import csv
import json
import math
from pathlib import Path

import numpy as np
import pytest

from circuforge.domain.schematic import Schematic
from circuforge.domain.schematic_examples import (
    diode_clamp, emitter_follower, half_wave, noninverting_amp, rl_lowpass,
)
from circuforge.simulation.ngspice import SimulationError, executable_path
from circuforge.simulation.schematic import measure_sheet


@pytest.fixture
def spice():
    try:
        return executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")


@pytest.mark.integration
@pytest.mark.parametrize("model,saturation,ideality", [
    ("Silicon", 1e-14, 1.), ("Schottky", 1e-7, 1.1), ("Red LED", 1e-18, 2.),
])
def test_diode_models_on_clamp_and_rectifier(tmp_path, spice, model, saturation, ideality):
    from circuforge.simulation.meter import measure_meter
    from circuforge.simulation.transient import measure_transient

    # Independent scalar load line at 27 °C with a 1 kΩ resistor.
    scale = ideality * 1.380649e-23 * 300.15 / 1.602176634e-19

    def forward_drop(supply):
        lo, hi = 0., supply
        for _ in range(64):
            v = (lo + hi) / 2
            if saturation * math.expm1(v / scale) + 1e-12*v > (supply - v) / 1000:
                hi = v
            else:
                lo = v
        return (lo + hi) / 2

    clamp = diode_clamp().edit("D1", value=model).with_bias(1000)
    ac = measure_sheet(clamp, tmp_path / "clamp", spice)
    conductance = saturation * math.exp(forward_drop(1.) / scale) / scale + 1e-12
    np.testing.assert_allclose(ac.response.transfer, 1 / (1 + 1000*conductance), rtol=2e-5)

    sheet = half_wave().edit("D1", value=model)
    trace = measure_transient(sheet, tmp_path / "wave", spice, drive="Sine")
    meter = measure_meter(sheet, tmp_path / "probe", spice, drive="Sine")
    expected = 5 - forward_drop(5.)
    assert max(trace.vout) == pytest.approx(expected, abs=1e-4)
    current = meter.current("D1.1")
    assert max(current) == pytest.approx(expected / 1000, abs=1e-7)
    np.testing.assert_allclose(current, -meter.current("D1.2"), atol=1e-11)
    np.testing.assert_allclose(current, meter.voltage("J1.2") / 1000, atol=1e-11)


@pytest.mark.integration
@pytest.mark.parametrize("package", ["Op amp DIP-8", "Op amp SOIC-8"])
def test_powered_amp_linear_follower(tmp_path, spice, package):
    from circuforge.domain.schematic_examples import powered_amp
    from circuforge.synthesis.schematic_ac import can_sweep

    sheet = powered_amp(package)
    assert can_sweep(sheet)
    measured = measure_sheet(sheet, tmp_path / "linear", spice)
    frequency = measured.response.frequency_hz
    expected = 1e5 / (1e5 + 1 + 1j * frequency / 10)
    np.testing.assert_allclose(measured.response.transfer, expected, rtol=2e-5)
    cutoff = 10 * math.sqrt(2 * 1e10 - (1e5 + 1)**2)
    assert measured.crossings == pytest.approx((cutoff,), rel=3e-5)

    # The AC shortcut is valid only for unloaded rails. P1 cannot silently
    # disappear when it also biases a resistor or semiconductor.
    biased = sheet.remove(("R1.2", "J1.3")).connect("R1.2", "P1.1")
    assert not can_sweep(biased)
    with pytest.raises(ValueError, match="Transient"):
        measure_sheet(biased, tmp_path / "unsupported", spice)
    assert not (tmp_path / "unsupported").exists()


@pytest.mark.integration
def test_partial_revision_restoration_matches_ladder_physics(spice, tmp_path):
    from circuforge.domain.revisions import compare, restore
    from circuforge.domain.schematic import two_stage

    source = two_stage()
    base = source.edit("R1", value="220").edit("C2", value="47n").remove(source.wires[-1])
    changes = compare(base, source)
    merged = restore(base, source, [c for c in changes if c.key != "C2"])
    assert merged.nets() == source.nets()
    measured = measure_sheet(merged, tmp_path / "restored", spice)
    s = 2j * np.pi * measured.response.frequency_hz
    r1 = r2 = 1000.
    c1, c2 = 100e-9, 47e-9
    response = 1 / (1 + s*(r1*c1 + (r1+r2)*c2) + s*s*r1*r2*c1*c2)
    np.testing.assert_allclose(measured.response.transfer, response, rtol=2e-5)


@pytest.mark.integration
def test_expanded_sheet_parallel_rc(spice, tmp_path):
    # Sixteen 1 kΩ resistors in parallel feed fifteen 100 nF capacitors.
    sheet = Schematic().add("J", (0, 0))
    for i, kind in enumerate("R"*16 + "C"*15, 1):
        sheet = sheet.add(kind, (i % 10, i // 10) if i < 31 else (9, 7))
        a, b = sheet.parts[-1].pins
        left, right = ("J1.1", "J1.2") if kind == "R" else ("J1.2", "J1.3")
        sheet = sheet.check_connection(left, a).check_connection(b, right)
    assert len(sheet.parts) == 32 and not sheet.supports_pcb
    assert "20 parts" in sheet.placement_errors()[0]
    with pytest.raises(ValueError):
        sheet.add("L", (9, 6))
    output = tmp_path / "expanded"
    result = measure_sheet(sheet, output, spice)
    assert Schematic.load(output / "schematic.json") == sheet
    tau = (1000 / 16) * (15 * 100e-9)
    x = 2j*np.pi*result.response.frequency_hz*tau
    np.testing.assert_allclose(result.response.transfer, 1/(1+x), rtol=2e-5)
    assert result.crossings == pytest.approx((1/(2*math.pi*tau),), rel=1e-5)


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


def _junction_gain(follower):
    # Find the DC voltage across the 1 kΩ load by bisection. No matrix stamps.
    vt = 8.617333262e-5 * 300.15
    factor = 1 + 10/101 if follower else 1
    lo, hi = 0., 1.
    for _ in range(60):
        v = (lo + hi) / 2
        current = (1.01 if follower else 1) * 1e-14 * math.expm1((1 - factor*v)/vt)
        if current > v/1000:
            lo = v
        else:
            hi = v
    return 1/(factor + vt/v) if follower else 1/(1 + v/vt)


@pytest.mark.integration
@pytest.mark.parametrize("factory", [diode_clamp, emitter_follower, rl_lowpass, noninverting_amp])
def test_component_response_against_closed_form(spice, tmp_path, factory):
    sheet = factory()
    output = tmp_path / "component"
    measured = measure_sheet(sheet, output, spice)
    f = measured.response.frequency_hz
    assert len(f) == 1201
    if factory == rl_lowpass:
        expected = 1000 / (1000 + 2j*np.pi*f*.01)
        assert measured.crossings == pytest.approx((1e5/(2*math.pi),), rel=3e-5)
    elif factory == noninverting_amp:
        expected = 1e5 / (10001 + 1j*f/10)
    else:
        expected = _junction_gain(factory == emitter_follower)
    np.testing.assert_allclose(measured.response.transfer, expected, rtol=2e-5)
    report = json.loads((output / "measurement.json").read_text())
    assert report["verified"] and report["source_v_dc"] == int(factory in (diode_clamp, emitter_follower))


@pytest.mark.integration
def test_mixed_rlc_and_buffer(spice, tmp_path):
    sheet = rl_lowpass().add("C", (1, 0)).add("U", (3, 0))
    sheet = sheet.remove(("L1.2", "J1.2")).remove(("J1.2", "R1.1"))
    sheet = sheet.connect("L1.2", "R1.1").connect("C1.1", "L1.2").connect("C1.2", "J1.3")
    sheet = sheet.connect("U1.1", "C1.1").connect("U1.2", "U1.3").connect("J1.2", "U1.3")
    measured = measure_sheet(sheet, tmp_path / "mixed", spice)
    s = 2j*np.pi*measured.response.frequency_hz
    expected = 1e5/(100001+s/(20*np.pi)) / (1+s*.01*(.001+s*1e-7))
    np.testing.assert_allclose(measured.response.transfer, expected, rtol=2e-5)


@pytest.mark.integration
@pytest.mark.parametrize("factory, gain", [(diode_clamp, .4389188), (emitter_follower, .5206374)])
def test_edited_operating_point(spice, tmp_path, factory, gain):
    sheet = factory().with_bias(600)
    data = measure_sheet(sheet, tmp_path / "biased", spice)
    np.testing.assert_allclose(data.response.transfer, gain, rtol=2e-5)
    assert json.loads((tmp_path / "biased/measurement.json").read_text())["source_v_dc"] == .6


@pytest.mark.integration
def test_half_wave_all_samples(spice, tmp_path):
    from circuforge.domain.schematic_examples import half_wave
    from circuforge.simulation.transient import measure_transient

    output = tmp_path / "rectified"
    r = measure_transient(half_wave(), output, spice, drive="Sine")
    # Invert Vin = Vload + Vdiode for 1 kOhm and the ideal Shockley diode.
    lo, hi = np.zeros_like(r.vin), np.maximum(r.vin, 0)
    for _ in range(50):
        v = (lo + hi) / 2
        source = v + 8.617333262e-5 * 300.15 * np.log1p(v / 1e-11)
        lo, hi = np.where(source < r.vin, v, lo), np.where(source < r.vin, hi, v)
    np.testing.assert_allclose(r.vout, hi, atol=1e-5)
    assert np.max(np.abs(r.vout[r.vin < 0])) < 1e-7
    assert max(r.vout) == pytest.approx(4.307, abs=.001)
    saved = np.loadtxt(output / "waveform.csv", delimiter=",", skiprows=1)
    np.testing.assert_array_equal(saved.T, [r.time_s, r.vin, r.vout])
    with pytest.raises(FileExistsError):
        measure_transient(half_wave(), output, spice, drive="Sine")


@pytest.mark.integration
def test_switch_all_cycles_and_corrupt_capture(spice, tmp_path):
    from circuforge.domain.schematic_examples import npn_switch
    from circuforge.simulation.transient import measure_transient, parse_trace

    output = tmp_path / "inverter"
    r = measure_transient(npn_switch(), output, spice, drive="Pulse")
    assert np.count_nonzero(np.diff(r.vout > 2.5)) == 8
    assert np.all(r.vout[r.vin == 5] < .1)
    assert np.all(r.vout[r.vin == 0] > 4.99)
    for cycle in range(4):
        assert np.interp((cycle+.25)/1000, r.time_s, r.vout) == pytest.approx(.0704, abs=.001)
        assert np.interp((cycle+.75)/1000, r.time_s, r.vout) == pytest.approx(5)
    raw = (output / "stdout.log").read_text()
    with pytest.raises(ValueError):
        parse_trace(raw[:len(raw)//2], "Pulse")
    with pytest.raises(ValueError, match="input"):
        parse_trace(raw, "Sine")
