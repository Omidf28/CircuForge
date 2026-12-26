"""Bounded two-channel time-domain measurements for typed schematics."""
from dataclasses import dataclass
import json
from pathlib import Path
import tempfile

import numpy as np

from circuforge.domain.schematic import Schematic
from circuforge.simulation.ngspice import SimulationError, _execute, preflight
from circuforge.synthesis.schematic_ac import branches, component_lines


DRIVES = {"Sine": "SIN(0 5 1k)", "Pulse": "PULSE(0 5 100u 5u 5u 495u 1m)"}
STOP = .004


@dataclass(frozen=True)
class Capture:
    sheet: Schematic
    drive: str
    time_s: np.ndarray
    vin: np.ndarray
    vout: np.ndarray


def transient_netlist(sheet: Schematic, drive: str) -> str:
    if drive not in DRIVES:
        raise ValueError("Choose Sine or Pulse")
    parts = branches(sheet, transient=True)
    lines = ["CircuForge transient", f"V1 in 0 {DRIVES[drive]}", *component_lines(parts),
             ".options numdgt=15 width=200", ".tran 2u 4m 0 2u",
             ".print tran v(in) v(out)", ".end"]
    return "\n".join(lines) + "\n"


def parse_trace(text: str, drive: str) -> tuple[np.ndarray, ...]:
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
    if len(rows) < 2001 or not np.isfinite(rows).all():
        raise ValueError("Incomplete or nonfinite waveform")
    t, vin, vout = np.array(rows).T
    if t[0] != 0 or abs(t[-1] - STOP) > 1e-9 or np.any(np.diff(t) <= 0) or np.max(np.diff(t)) > 2.02e-6:
        raise ValueError("Unexpected transient time grid")
    if drive == "Sine":
        expected = 5 * np.sin(2000 * np.pi * t)
    elif drive == "Pulse":
        phase = (t * 1e6) % 1000
        expected = np.interp(phase, [0, 100, 105, 600, 605, 1000], [0, 0, 5, 5, 0, 0])
    else:
        raise ValueError("Unknown drive")
    if not np.allclose(vin, expected, atol=.0011, rtol=0):
        raise ValueError("Measured input differs from the selected source")
    return t, vin, vout


def measure_transient(sheet: Schematic, output: Path, executable: str | None = None,
                      *, drive: str) -> Capture:
    circuit = transient_netlist(sheet, drive)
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
        t, vin, vout = parse_trace(stdout, drive)
    except ValueError as exc:
        raise SimulationError("parse_error", str(exc), stdout=stdout, stderr=stderr) from exc
    np.savetxt(output / "waveform.csv", np.column_stack((t, vin, vout)), delimiter=",",
               header="time_s,vin_v,vout_v", comments="")
    report = {"analysis": "transient", "ngspice": info.version, "source": DRIVES[drive],
              "samples": len(t), "stop_s": STOP, "vout_min": float(vout.min()),
              "vout_max": float(vout.max()), "input_checked": True}
    (output / "measurement.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return Capture(sheet, drive, t, vin, vout)
