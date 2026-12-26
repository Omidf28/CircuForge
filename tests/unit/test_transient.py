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
