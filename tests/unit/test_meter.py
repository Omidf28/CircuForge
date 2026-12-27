"""Meter model, typed netlist boundaries and binary plot integrity."""
from types import SimpleNamespace

import numpy as np
import pytest

from circuforge.domain.generator import Generator
from circuforge.domain.schematic import two_stage
from circuforge.simulation import meter
from circuforge.simulation.ngspice import SimulationError
from circuforge.simulation.probe_trace import read_trace


def test_generated_sensors_and_guarded_inputs():
    sheet = two_stage()
    text, names = meter.meter_netlist(sheet, "Sine")
    assert "vsr1x1 in nvsr1x1 0\n" in text and "vsr1x2 N1 nvsr1x2 0\n" in text
    assert "R1 nvsr1x1 nvsr1x2 1000" in text
    assert {"v(in)", "v(n1)", "v(out)", "i(v1)", "i(vsc1x1)"} <= names
    assert text.count(".save ") == len(names) == 12
    assert ".control" not in text and ".include" not in text
    forged = Generator().model_copy(update={"waveform": "Sine\n.control"})
    bad = sheet.parts[1].model_copy(update={"ref": "R1\n.include fake"})
    with pytest.raises(ValueError):
        meter.meter_netlist(sheet, forged)
    with pytest.raises(ValueError):
        meter.meter_netlist(sheet.model_copy(update={"parts": (bad, *sheet.parts[1:])}), "Pulse")


def test_nonuniform_capture_readings_and_power():
    t = np.array([0., .1, 1.])
    cap = meter.MeterCapture(two_stage(), Generator(), t, {}, {}, {}, {"R1": t})
    assert cap.readings(t) == pytest.approx({"dc": .5, "rms": 1/np.sqrt(3),
                                            "ac_rms": 1/np.sqrt(12), "min": 0., "max": 1.})
    assert meter._mean_product(t, t, t) == pytest.approx(1/3)
    assert meter._mean_product(t, t, 1-t) == pytest.approx(1/6)


def probe_bytes(fault):
    t = np.linspace(0, .004, 2001)
    vin = 5 * np.sin(2000*np.pi*t)
    data = np.column_stack((t, vin/2000, vin))
    header = ("Title: probes\nPlotname: Transient Analysis\nFlags: real\nNo. Variables: 3\n"
              "No. Points: 2001   \nVariables:\n0 time time\n1 i(v1) current\n"
              "2 v(in) voltage\nBinary:\n")
    if fault == "clock":
        data[1, 0] = 0
    if fault == "source":
        data[1, 2] = 10
    if fault == "nonfinite":
        data[1, 1] = np.nan
    raw = header.encode() + data.tobytes()
    return {
        "truncated": raw[:-1], "trailing": raw+b"x", "wrong units": raw.replace(b"current", b"time"),
        "extra": raw.replace(b"Flags:", b"Flags: real\nFlags:"),
        "vectors": raw.replace(b"v(in)", b"v(out)"), "index": raw.replace(b"2 v", b"4 v"),
        "count": raw.replace(b"2001", b"50001"), "complex": raw.replace(b"real", b"complex"),
        "wrong analysis": raw.replace(b"Transient", b"AC"),
        "missing": raw.replace(b"Binary:", b"Values:"),
    }.get(fault, raw)


def test_vectors_by_label():
    trace = read_trace(probe_bytes(None), {"v(in)", "i(v1)"}, Generator())
    np.testing.assert_allclose(trace["v(in)"], 2000 * trace["i(v1)"])


@pytest.mark.parametrize("fault", ["clock", "source", "nonfinite", "truncated", "trailing",
                                   "wrong units", "extra", "vectors", "index", "count",
                                   "complex", "wrong analysis", "missing"])
def test_corrupt_binary_rejected(fault):
    with pytest.raises(ValueError):
        read_trace(probe_bytes(fault), {"v(in)", "i(v1)"}, Generator())


def test_missing_raw_is_not_a_measurement(tmp_path, monkeypatch):
    monkeypatch.setattr(meter, "preflight", lambda _: SimpleNamespace(executable="stub"))
    monkeypatch.setattr(meter, "_execute", lambda *a, **k: ("log", "broken", 0, .1))
    with pytest.raises(SimulationError) as caught:
        meter.measure_meter(two_stage(), tmp_path / "run", drive="Sine")
    assert caught.value.stderr == "broken"
    assert not (tmp_path / "run/measurement.json").exists()
