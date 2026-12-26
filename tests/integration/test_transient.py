"""Independent transient checks for energy storage in edited drawings."""
import numpy as np
import pytest

from circuforge.domain.schematic import two_stage
from circuforge.domain.schematic_examples import half_wave
from circuforge.simulation.ngspice import SimulationError, executable_path
from circuforge.simulation.transient import measure_transient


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
