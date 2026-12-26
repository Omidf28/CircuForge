"""Negative trace cases with complete synthetic grids."""
import numpy as np
import pytest

from circuforge.simulation.transient import parse_trace


@pytest.mark.parametrize("fault", ["clock", "duplicate", "index", "nan", "bad source", "columns", "end"])
def test_corrupt_transient_capture(fault):
    t = np.linspace(0, .004, 2001)
    vin = 5 * np.sin(2000 * np.pi * t)
    rows = [f"{i} {x} {v} 0" for i, (x, v) in enumerate(zip(t, vin))]
    header = "Index time v(in) v(out)"
    if fault == "columns":
        header = "Index time v(out) v(in)"
    elif fault == "end":
        rows[-1] = "2000 0.003999 0 0"
    else:
        rows[1] = {
            "clock": "1 3e-6 0 0", "duplicate": "1 0 0 0", "index": "2 2e-6 0 0",
            "nan": "1 2e-6 .06283 nan", "bad source": "1 2e-6 3 0",
        }[fault]
    with pytest.raises(ValueError):
        parse_trace("\n".join([header, *rows]), "Sine")


@pytest.mark.parametrize("field,invalid", [
    ("frequency_hz", 0), ("frequency_hz", 1_000_001), ("frequency_hz", float("nan")),
    ("amplitude_v", .0001), ("amplitude_v", True), ("offset_v", float("inf")),
    ("offset_v", 6), ("duty_percent", 0), ("duty_percent", 99.01),
    ("waveform", "Pulse\n.include file"), ("amplitude_v", "5\n.control")])
def test_no_unvalidated_generator_inputs(field, invalid):
    from circuforge.domain.generator import Generator
    from circuforge.domain.schematic import two_stage
    from circuforge.simulation.transient import transient_netlist

    with pytest.raises(ValueError):
        Generator(**{field: invalid})
    forged = Generator().model_copy(update={field: invalid})
    with pytest.raises(ValueError):
        transient_netlist(two_stage(), forged)


def test_time_weighted_total_rms_and_span():
    from circuforge.simulation.transient import channel_metrics

    t = np.array([0., .00001, .02, .95, 1.])
    # Exact RMS of a linear ramp ending at 3 V, regardless of sample spacing.
    assert channel_metrics(t, 3*t) == pytest.approx({"rms_v": np.sqrt(3), "vpp_v": 3})
    assert channel_metrics(t, np.full_like(t, -4)) == pytest.approx({"rms_v": 4, "vpp_v": 0})
    assert channel_metrics(t, np.zeros_like(t)) == {"rms_v": 0, "vpp_v": 0}


@pytest.mark.parametrize("t,v", [
    ([0], [0]), ([0, 1], [0]), ([0, 0], [1, 2]), ([2, 1], [1, 2]),
    ([0, 1], [0, np.nan]), ([0, np.inf], [0, 0])])
def test_invalid_meter_samples(t, v):
    from circuforge.simulation.transient import channel_metrics

    with pytest.raises(ValueError):
        channel_metrics(t, v)


def test_coherent_fft_known_distortion_after_startup():
    from circuforge.simulation.spectrum import analyze

    # Uneven samples, DC, an arbitrary first period and exactly 5% THD.
    i = np.arange(20001)
    phase = (i + .2*np.sin(i)) / 5000
    phase[-1] = 4
    x = 2*np.pi*phase
    signal = -2 + 3*np.sin(x) + .09*np.cos(2*x) - .12*np.sin(7*x)
    signal[phase < .95] = 20
    spectrum = analyze(phase/750, signal, signal*.1, 750)
    assert spectrum.frequency_hz[3] == 750
    for channel, scale in ((spectrum.vin, 1), (spectrum.vout, .1)):
        assert channel.dc_v == pytest.approx(-2*scale)
        assert channel.rms_v[0] == pytest.approx(2*scale)
        assert channel.rms_v[3] == pytest.approx(3*scale/np.sqrt(2))
        assert channel.rms_v[6] == pytest.approx(.09*scale/np.sqrt(2), rel=2e-6)
        assert channel.thd_percent == pytest.approx(5, abs=.0001)


def test_fft_rejects_unresolved_and_unsettled_channels():
    from circuforge.simulation.spectrum import analyze

    phase = np.linspace(0, 4, 16001)
    x = 2*np.pi*phase
    s = analyze(phase, np.sin(2*x), np.sin(x)*(1+phase), 1)
    assert s.vin.thd_percent is None and "fundamental" in s.vin.reason
    assert s.vout.thd_percent is None and "Cycles" in s.vout.reason
    dc = analyze(phase, np.zeros_like(phase), np.ones_like(phase), 1)
    assert dc.vin.thd_percent is dc.vout.thd_percent is None
    with pytest.raises(ValueError):
        analyze(phase, x, x, 2)
    with pytest.raises(ValueError):
        analyze(phase[:-2], x[:-2], x[:-2], 1)


@pytest.mark.parametrize("shape", ["Triangle", "Sawtooth"])
def test_ramp_models_cannot_override_duty(shape):
    from circuforge.domain.generator import Generator

    with pytest.raises(ValueError, match="Pulse only"):
        Generator(waveform=shape, duty_percent=80)


@pytest.mark.parametrize("cycles", [True, 3, 17, "8", 8.5, 1e6])
def test_bounded_recording_duration(cycles):
    from circuforge.domain.generator import Generator
    from circuforge.domain.schematic import two_stage
    from circuforge.simulation.transient import transient_netlist

    with pytest.raises(ValueError):
        transient_netlist(two_stage(), Generator().model_copy(update={"cycles": cycles}))


@pytest.mark.parametrize("degrees", [-170, -90, 0, 30, 179, 270])
def test_relative_phase_stable_suffix_and_wrap(degrees):
    from circuforge.simulation.spectrum import analyze

    t = np.linspace(0, 8, 16001)
    angle = 2*np.pi*t + .75
    vin = 1 + np.sin(angle)
    vout = -1 + .3*np.sin(angle + np.deg2rad(degrees))
    vout[t < 2] = 0.
    spec = analyze(t, vin, vout, 1, cycles=8)
    assert spec.vin.stable_from_cycle == 1
    assert spec.vout.stable_from_cycle == 3
    assert spec.phase_difference_deg == pytest.approx((degrees+180) % 360-180, abs=1e-7)
    vout[t >= 7] += .1
    drift = analyze(t, vin, vout, 1, cycles=8)
    assert drift.phase_difference_deg is None and drift.vout.stable_from_cycle is None
    assert analyze(t, vin, np.ones_like(vin), 1, cycles=8).phase_difference_deg is None
