"""Independent transient checks for energy storage in edited drawings."""
import numpy as np
import pytest

from circuforge.domain.schematic import two_stage
from circuforge.domain.schematic_examples import half_wave
from circuforge.simulation.ngspice import SimulationError, executable_path
from circuforge.simulation.transient import measure_transient


@pytest.mark.integration
@pytest.mark.parametrize("percent", [0, 40, 100])
def test_555_frequency_and_led_current(tmp_path, device_spice, percent):
    from circuforge.domain.generator import Generator
    from circuforge.domain.schematic_examples import led_flasher
    from circuforge.simulation.meter import measure_meter

    sheet = led_flasher().edit("W1", value=f"{percent}%")
    drive = Generator(waveform="Sine", frequency_hz=1.)
    trace = measure_transient(sheet, tmp_path / "scope", device_spice, drive=drive)
    meter = measure_meter(sheet, tmp_path / "meter", device_spice, drive=drive)
    rb = 10_000 + 1_000 * percent
    expected = np.log(2) * (10_000 + 2 * rb) * 10e-6
    for t, amps in ((trace.time_s, trace.led_amps["D1"]), (meter.time_s, meter.current("D1.1"))):
        assert .003 < max(amps) < .0033
        lit = amps > .0001
        edges = t[1:][lit[1:] & ~lit[:-1]]
        assert len(edges) >= 3
        np.testing.assert_allclose(np.diff(edges[1:]), expected, rtol=.01)


@pytest.mark.integration
@pytest.mark.parametrize("ref,value", [("S1", "Open"), ("B1", "Pressed")])
def test_555_reset_stops_led(tmp_path, device_spice, ref, value):
    from circuforge.domain.generator import Generator
    from circuforge.domain.schematic_examples import led_flasher

    sheet = led_flasher().edit(ref, value=value)
    trace = measure_transient(sheet, tmp_path / "scope", device_spice, drive=Generator(frequency_hz=1.))
    assert max(trace.led_amps["D1"]) < 1e-8
    assert max(trace.vout) < .01


@pytest.fixture
def device_spice():
    try:
        return executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")


@pytest.mark.integration
@pytest.mark.parametrize("volts", [3.3, 5.1])
def test_zener_knee_and_forward_clamp(tmp_path, device_spice, volts):
    from circuforge.domain.schematic_examples import zener_clamp
    from circuforge.domain.generator import Generator
    from circuforge.simulation.meter import measure_meter

    sheet = zener_clamp().edit("D1", value=f"Zener {volts}V")
    drive = Generator(amplitude_v=volts + 1)
    trace = measure_transient(sheet, tmp_path / "scope", device_spice, drive=drive)
    meter = measure_meter(sheet, tmp_path / "meter", device_spice, drive=drive)
    assert max(trace.vout) == pytest.approx(volts, abs=.002)
    assert -.8 < min(trace.vout) < -.6
    assert min(meter.current("D1.1")) == pytest.approx(-.001, abs=2e-6)


@pytest.mark.integration
@pytest.mark.parametrize("package", ["Op amp DIP-8", "Op amp SOIC-8"])
def test_powered_amp_clips_and_recovers(tmp_path, device_spice, package):
    from circuforge.domain.generator import Generator
    from circuforge.domain.schematic_examples import powered_amp
    from circuforge.simulation.meter import measure_meter

    sheet = powered_amp(package)
    drive = Generator(amplitude_v=7., offset_v=1.)
    wave = measure_transient(sheet, tmp_path / "wave", device_spice, drive=drive)
    meter = measure_meter(sheet, tmp_path / "probe", device_spice, drive=drive)
    assert wave.vout.min() == pytest.approx(0, abs=1e-8)
    assert wave.vout.max() == pytest.approx(5, abs=1e-8)
    # With a 1 MHz closed-loop bandwidth, the 1 kHz sine lags by ~1 mrad.
    # Check recovery from both rails rather than just clamped extrema.
    np.testing.assert_allclose(wave.vout, np.clip(wave.vin, 0, 5), atol=.01)
    sampled = np.interp(wave.time_s, meter.time_s, meter.voltage("U1.3"))
    np.testing.assert_allclose(wave.vout, sampled, atol=1e-5)


@pytest.mark.integration
def test_powered_amp_led_full_length_pulse(tmp_path, device_spice):
    from circuforge.domain.generator import Generator
    from circuforge.domain.schematic_examples import powered_amp
    from circuforge.simulation.meter import measure_meter

    sheet = powered_amp().remove(("R1.2", "J1.3")).edit("R1", value="1k")
    sheet = sheet.add("D", (4, 3)).edit("D1", value="Red LED")
    sheet = sheet.connect("R1.2", "D1.1").connect("D1.2", "J1.3")
    drive = Generator(waveform="Pulse", cycles=16, amplitude_v=2.5, offset_v=2.5)
    wave = measure_transient(sheet, tmp_path / "scope", device_spice, drive=drive)
    meter = measure_meter(sheet, tmp_path / "meter", device_spice, drive=drive)
    assert wave.time_s[-1] == pytest.approx(.016)
    lit = wave.led_amps["D1"] > .0001
    assert np.count_nonzero(lit[1:] & ~lit[:-1]) == 16
    assert max(wave.led_amps["D1"]) == pytest.approx(.003154, abs=1e-6)
    np.testing.assert_allclose(meter.current("U1.5"), meter.current("D1.1"), atol=1e-11)


@pytest.mark.integration
@pytest.mark.parametrize("name", ["PNP switch", "NMOS switch", "PMOS switch"])
def test_semiconductor_switches(tmp_path, device_spice, name):
    from circuforge.domain.schematic_examples import EXAMPLES
    from circuforge.simulation.meter import measure_meter

    sheet = EXAMPLES[name]()
    trace = measure_transient(sheet, tmp_path / "scope", device_spice, drive="Pulse")
    meter = measure_meter(sheet, tmp_path / "meter", device_spice, drive="Pulse")
    assert min(trace.vout[trace.vin == 0]) > 4.9
    assert max(trace.vout[trace.vin == 5]) < .02
    if name.startswith("PNP"):
        assert min(meter.current("Q1.1")) < -.0048
        assert max(meter.current("Q1.3")) > .0048
    else:
        assert max(abs(meter.current("M1.2"))) < 1e-10
        sign = 1 if name.startswith("N") else -1
        assert max(sign * meter.current("M1.1")) > .0049


@pytest.mark.integration
@pytest.mark.parametrize("color", ["Red", "Green", "Blue", "Yellow", "Orange", "White"])
def test_led_current_and_csv(tmp_path, device_spice, color):
    sheet = half_wave().edit("D1", value=color + " LED")
    trace = measure_transient(sheet, tmp_path / "led", device_spice, drive="Sine")
    measured = trace.led_amps["D1"]
    np.testing.assert_allclose(measured, trace.vout / 1000, atol=1e-11)
    assert 1e-3 < max(measured) < 4e-3
    assert max(measured[trace.vin < 0]) < 1e-9
    table = np.genfromtxt(tmp_path / "led" / "waveform.csv", delimiter=",", names=True)
    np.testing.assert_array_equal(table["D1_anode_a"], measured)


@pytest.mark.integration
def test_alternating_leds_match_independent_meter_and_reopen(tmp_path, device_spice):
    from dataclasses import replace
    from circuforge.domain.schematic_examples import alternating_leds
    from circuforge.domain.generator import Generator, WAVEFORMS
    from circuforge.simulation.meter import measure_meter
    from circuforge.portable import (Project, RoutingOptions, save_project, load_project,
                                    encode_samples, decode_samples)

    sheet = alternating_leds()
    trace = measure_transient(sheet, tmp_path / "wave", device_spice, drive="Sine")
    meter = measure_meter(sheet, tmp_path / "meter", device_spice, drive="Sine")
    assert set(trace.led_amps) == {"D1", "D2"}
    for ref, amps in trace.led_amps.items():
        expected = np.interp(trace.time_s, meter.time_s, meter.current(ref + ".1"))
        np.testing.assert_allclose(amps, expected, atol=1e-7)
    assert not np.any((trace.led_amps["D1"] > .0001) & (trace.led_amps["D2"] > .0001))
    options = tuple(Generator.preset(k) for k in WAVEFORMS)
    project = Project(sheet, RoutingOptions(), None, "Sine", options, {"Transient": trace})
    path = tmp_path / "lights.cforge"
    save_project(project, path)
    spec, raw = encode_samples("Transient", trace)
    assert encode_samples("Transient", load_project(path).results["Transient"]) == (spec, raw)
    with pytest.raises(ValueError, match="LED"):
        decode_samples(sheet, "Transient", spec.model_copy(update={"leds": ("D2", "D1")}), raw, 0)
    old = replace(trace, led_amps={})
    legacy, block = encode_samples("Transient", old)
    assert not decode_samples(sheet, "Transient", legacy, block, 0)[0].led_amps


@pytest.mark.integration
def test_rc_startup_and_filtered_rectifier(tmp_path):
    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    rc = two_stage().remove("R2").remove("C2").connect("R1.2", "J1.2")
    r = measure_transient(rc, tmp_path / "rc", spice, drive="Sine")
    w, tau, t = 2*np.pi*1000, 1e-4, r.time_s
    expected = 5*(np.sin(w*t) - w*tau*np.cos(w*t) + w*tau*np.exp(-t/tau)) / (1+(w*tau)**2)
    np.testing.assert_allclose(r.vout, expected, atol=1e-4, rtol=0)
    sheet = half_wave().add("C", (4, 2)).edit("C1", value="1u")
    sheet = sheet.connect("C1.1", "J1.2").connect("C1.2", "J1.3")
    result = measure_transient(sheet, tmp_path / "filtered", spice, drive="Sine")
    last = result.vout[result.time_s > .003]
    assert 1.89 < min(last) < 1.92
    assert 4.29 < max(last) < 4.32


@pytest.mark.integration
@pytest.mark.parametrize("shape,hz,amp,offset,duty", [
    ("Sine", 2500, 2, 1, 50), ("Sine", 1, 4, -2, 50), ("Sine", 1000, .001, -2, 50),
    ("Pulse", 400, 2.5, 2.5, 25), ("Pulse", 12345.67, 2.25, .25, 22.2),
    ("Pulse", 1e6, 4, 2, 99), ("Pulse", 1, 1, -1, 1)])
def test_generator_and_meters_on_divider(tmp_path, shape, hz, amp, offset, duty):
    import json
    from circuforge.domain.generator import Generator

    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    g = Generator(waveform=shape, frequency_hz=hz, amplitude_v=amp,
                  offset_v=offset, duty_percent=duty)
    sheet = two_stage().remove("C1").remove("C2").remove(("J1.2", "R2.2"))
    sheet = sheet.connect("J1.2", "R2.1").connect("J1.3", "R2.2")
    out = tmp_path / "divider"
    r = measure_transient(sheet, out, spice, drive=g)
    assert r.time_s[-1] == pytest.approx(4/hz, rel=2e-6)
    assert r.generator == g
    # Half of the 10 µV output digit plus half of the scaled input digit.
    np.testing.assert_allclose(r.vout, r.vin / 2, atol=7.5e-6, rtol=0)
    if shape == "Sine":
        mean_square = offset**2 + amp**2/2
    else:
        # Two linear edges of 0.5% each replace part of both plateaus.
        low, high = offset - amp, offset + amp
        d = duty/100
        mean_square = (1-d)*low**2 + d*high**2 - .005*(high-low)**2/3
        above = r.vin > offset
        edge = np.flatnonzero(above[1:] != above[:-1])
        assert len(edge) == 8
        crossing = r.time_s[edge] + ((offset-r.vin[edge]) / np.diff(r.vin)[edge]) * np.diff(r.time_s)[edge]
        np.testing.assert_allclose(np.diff(crossing[::2])*hz, 1, atol=3e-6)
        np.testing.assert_allclose((crossing[1::2]-crossing[::2])*hz, d, atol=3e-6)
    report = json.loads((out / "measurement.json").read_text())
    assert report["generator"] == g.model_dump()
    assert r.measurements == report["channels"]
    for channel, scale in (("vin", 1), ("vout", .5)):
        assert r.measurements[channel] == pytest.approx(
            {"rms_v": np.sqrt(mean_square)*scale, "vpp_v": 2*amp*scale}, rel=3e-5)


@pytest.mark.integration
@pytest.mark.parametrize("shape,rise", [("Triangle", .5), ("Sawtooth", .995)])
@pytest.mark.parametrize("hz", [1., 2500., 1e6])
def test_ramp_fourier_coefficients(tmp_path, shape, rise, hz):
    import json
    from circuforge.domain.generator import Generator

    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    sheet = two_stage().remove("C1").remove("C2").remove(("J1.2", "R2.2"))
    sheet = sheet.connect("J1.2", "R2.1").connect("J1.3", "R2.2")
    g = Generator(waveform=shape, frequency_hz=hz, amplitude_v=2, offset_v=1)
    out = tmp_path / shape
    capture = measure_transient(sheet, out, spice, drive=g)
    phase = capture.time_s * hz
    np.testing.assert_allclose(np.interp(np.arange(4)+rise, phase, capture.vin), 3, atol=.001)
    np.testing.assert_allclose(np.interp(np.arange(5), phase, capture.vin), -1, atol=.001)
    # Fourier series for a continuous linear rise followed by linear return.
    n = np.arange(1, 41)
    rms = np.sqrt(2)*g.amplitude_v*abs(np.sin(np.pi*n*rise))/(np.pi**2*n**2*rise*(1-rise))
    expected = 100*np.linalg.norm(rms[1:])/rms[0]
    spec = capture.spectrum
    for channel, scale in ((spec.vin, 1), (spec.vout, .5)):
        assert channel.dc_v == pytest.approx(scale, abs=1e-6)
        np.testing.assert_allclose(channel.rms_v[3::3], scale*rms, atol=2e-6)
        assert channel.thd_percent == pytest.approx(expected, abs=.001)
    assert json.loads((out / "measurement.json").read_text())["spectrum"] == spec.summary()
    data = np.loadtxt(out / "spectrum.csv", delimiter=",", skiprows=1)
    np.testing.assert_array_equal(data.T, [spec.frequency_hz, spec.vin.rms_v, spec.vout.rms_v])
    np.testing.assert_allclose(data[3::3, 0], n*hz)


@pytest.mark.integration
@pytest.mark.parametrize("wave", ["Sine", "Triangle", "Sawtooth", "Pulse"])
def test_longer_capture_recovers_loaded_rc_phase(tmp_path, wave):
    import json
    from circuforge.domain.generator import Generator

    try:
        spice = executable_path()
    except SimulationError:
        pytest.skip("Requires ngspice")
    for count in (8, 16):
        drive = Generator(waveform=wave, cycles=count, amplitude_v=2, offset_v=1)
        dest = tmp_path / str(count)
        r = measure_transient(two_stage(), dest, spice, drive=drive)
        assert r.time_s[-1] == pytest.approx(count / 1000)
        s = 2j*np.pi*1000*1e-4
        phase = np.angle(1/(1+3*s+s*s), deg=True)
        assert r.spectrum.phase_difference_deg == pytest.approx(phase, abs=.005)
        assert r.spectrum.vout.stable_from_cycle <= count - 2
        saved = json.loads((dest / "measurement.json").read_text())
        assert saved["spectrum"]["phase_vout_minus_vin_deg"] == r.spectrum.phase_difference_deg
        assert saved["generator"]["cycles"] == count
    if wave == "Triangle":
        short = measure_transient(two_stage(), tmp_path / "short", spice,
                                  drive=Generator(waveform=wave, amplitude_v=2, offset_v=1))
        assert short.spectrum.phase_difference_deg is None
        assert short.spectrum.vout.thd_percent is None
