"""Bounded two-channel time-domain measurements for typed schematics."""
from dataclasses import dataclass
import json
from pathlib import Path
import tempfile

import numpy as np

from circuforge.domain.generator import Generator, validated_generator
from circuforge.domain.schematic import Schematic
from circuforge.simulation.spectrum import Spectrum, analyze
from circuforge.simulation.ngspice import SimulationError, _execute, preflight
from circuforge.synthesis.schematic_ac import branches, component_lines


def _source(g: Generator) -> str:
    a, o = g.amplitude_v, g.offset_v
    if g.waveform == "Sine":
        return f"SIN({o:.15g} {a:.15g} {g.frequency_hz:.15g})"
    period = g.period
    if g.waveform in ("Triangle", "Sawtooth"):
        # Explicit breakpoints guarantee a finite return ramp and exact peaks.
        rise = .5 if g.waveform == "Triangle" else .995
        points = [f"0 {o-a:.15g}"]
        for cycle in range(g.cycles):
            points.append(f"{(cycle+rise)*period:.15g} {o+a:.15g}")
            points.append(f"{(cycle+1)*period:.15g} {o-a:.15g}")
        return "PWL(" + " ".join(points) + ")"
    edge = .005 * period
    # Duty is defined between the two half-height crossings.
    width = period * g.duty_percent / 100 - edge
    args = (o-a, o+a, g.delay_fraction * period, edge, edge, width, period)
    return "PULSE(" + " ".join(f"{x:.15g}" for x in args) + ")"


def channel_metrics(time_s: np.ndarray, volts: np.ndarray) -> dict[str, float]:
    """Total RMS including DC, integrating each linear segment exactly."""
    time_s = np.asarray(time_s, dtype=float)
    volts = np.asarray(volts, dtype=float)
    if (time_s.ndim != 1 or time_s.size < 2 or time_s.shape != volts.shape
            or not np.isfinite(time_s).all() or not np.isfinite(volts).all()):
        raise ValueError("Expected finite voltages and strictly increasing times")
    dt = np.diff(time_s)
    if np.any(dt <= 0):
        raise ValueError("Expected strictly increasing times")
    scale = float(np.max(np.abs(volts))) or 1.
    a, b = volts[:-1] / scale, volts[1:] / scale
    mean_square = np.dot(dt, a*a + a*b + b*b) / (3 * dt.sum())
    span = float(volts.max()) - float(volts.min())
    if not np.isfinite(span):
        raise ValueError("Peak-to-peak voltage exceeds measurement range")
    return {"rms_v": scale * float(np.sqrt(mean_square)), "vpp_v": span}


@dataclass(frozen=True)
class Capture:
    sheet: Schematic
    drive: str
    time_s: np.ndarray
    vin: np.ndarray
    vout: np.ndarray
    generator: Generator | None = None
    spectrum: Spectrum | None = None

    @property
    def measurements(self) -> dict[str, dict[str, float]]:
        return {"vin": channel_metrics(self.time_s, self.vin),
                "vout": channel_metrics(self.time_s, self.vout)}


def transient_netlist(sheet: Schematic, drive: Generator | str) -> str:
    g = validated_generator(drive)
    step = g.period / 500
    parts = branches(sheet, transient=True)
    lines = ["CircuForge transient", f"V1 in 0 {_source(g)}", *component_lines(parts),
             ".options numdgt=15 width=200", f".tran {step:.15g} {g.cycles*g.period:.15g} 0 {step:.15g}",
             ".print tran v(in) v(out)", ".end"]
    return "\n".join(lines) + "\n"


def parse_trace(text: str, drive: Generator | str) -> tuple[np.ndarray, ...]:
    rows = []
    table = False
    for line in text.splitlines():
        fields = line.lower().split()
        if fields and fields[0] == "index":
            if fields != ["index", "time", "v(in)", "v(out)"]:
                raise ValueError("Unexpected transient columns")
            table = True
        elif table and fields and fields[0].isdigit():
            if len(fields) != 4 or int(fields[0]) != len(rows) or len(rows) >= 50000:
                raise ValueError("Malformed or excessive transient rows")
            rows.append(tuple(map(float, fields[1:])))
    g = validated_generator(drive)
    if len(rows) < g.cycles * 500 + 1 or not np.isfinite(rows).all():
        raise ValueError("Incomplete or nonfinite waveform")
    t, vin, vout = np.array(rows).T
    _check_input(t, vin, g)
    return t, vin, vout


def _check_input(t: np.ndarray, vin: np.ndarray, g: Generator) -> None:
    phase = t * g.frequency_hz
    if (t[0] != 0 or abs(phase[-1] - g.cycles) > g.cycles * 6e-7 or np.any(np.diff(t) <= 0)
            or np.max(np.diff(phase)) > .00202):
        raise ValueError("Unexpected transient time grid")
    if g.waveform == "Sine":
        normalized = np.sin(2 * np.pi * phase)
        tolerance = 2e-5
    elif g.waveform in ("Triangle", "Sawtooth"):
        rise = .5 if g.waveform == "Triangle" else .995
        normalized = np.interp(phase % 1, [0, rise, 1], [-1, 1, -1])
        tolerance = .001 if g.waveform == "Sawtooth" else 2e-5
    else:
        duty = g.duty_percent / 100
        normalized = np.interp((phase - g.delay_fraction) % 1,
                               [0, .005, duty, duty+.005, 1], [-1, 1, 1, -1, -1])
        # The time printed by ngspice is rounded even on a steep edge.
        tolerance = .001
    expected = g.offset_v + g.amplitude_v * normalized
    # For longer recordings the same number of printed time digits spans
    # more periods. Bound the induced error by the normalized edge slope.
    slope = {"Sine": 2*np.pi, "Triangle": 4., "Pulse": 400., "Sawtooth": 400.}
    tolerance = max(tolerance, slope[g.waveform] * g.cycles * 5.1e-7)
    # ngspice's fixed-width table uses six significant digits for negative
    # voltages and seven for positive ones. Allow half a final printed unit.
    decade = 10. ** np.floor(np.log10(np.maximum(np.abs(vin), 1e-15)))
    rounding = decade * np.where(vin < 0, 5e-6, 5e-7)
    if np.any(np.abs(vin - expected) > rounding + tolerance * g.amplitude_v):
        raise ValueError("Measured input differs from the selected source")


def measure_transient(sheet: Schematic, output: Path, executable: str | None = None,
                      *, drive: Generator | str) -> Capture:
    g = validated_generator(drive)
    circuit = transient_netlist(sheet, g)
    info = preflight(executable)
    output.mkdir(parents=True, exist_ok=False)
    sheet.save(output / "schematic.json")
    (output / "circuit.cir").write_text(circuit, encoding="ascii")
    with tempfile.TemporaryDirectory(prefix="cf-tran-") as work:
        (Path(work) / "circuit.cir").write_text(circuit, encoding="ascii")
        stdout, stderr, _, _ = _execute(info.executable, ["-n", "-b", "circuit.cir"], work, 10.)
    (output / "stdout.log").write_text(stdout, encoding="utf-8")
    (output / "stderr.log").write_text(stderr, encoding="utf-8")
    try:
        t, vin, vout = parse_trace(stdout, g)
    except ValueError as exc:
        raise SimulationError("parse_error", str(exc), stdout=stdout, stderr=stderr) from exc
    np.savetxt(output / "waveform.csv", np.column_stack((t, vin, vout)), delimiter=",",
               header="time_s,vin_v,vout_v", comments="")
    spectrum = analyze(t, vin, vout, g.frequency_hz, cycles=g.cycles)
    spectrum.save(output / "spectrum.csv")
    capture = Capture(sheet, g.waveform, t, vin, vout, g, spectrum)
    report = {"analysis": "transient", "ngspice": info.version, "source": _source(g),
              "spectrum": spectrum.summary(), "generator": g.model_dump(), "channels": capture.measurements,
              "samples": len(t), "stop_s": g.cycles*g.period, "vout_min": float(vout.min()),
              "vout_max": float(vout.max()), "input_checked": True}
    (output / "measurement.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return capture
