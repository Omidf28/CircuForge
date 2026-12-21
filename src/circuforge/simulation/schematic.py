"""Check the measured complex AC response against passive nodal equations."""
from dataclasses import dataclass
import json
import math
from pathlib import Path

import numpy as np

from circuforge.domain.schematic import Schematic
from circuforge.evaluation.records import write_response
from circuforge.simulation.metrics import Response
from circuforge.simulation.ngspice import Ngspice, SimulationError
from circuforge.synthesis.schematic_ac import branches


HALF_POWER_DB = -10 * math.log10(2)


@dataclass(frozen=True)
class SheetMeasurement:
    sheet: Schematic
    response: Response
    crossings: tuple[float, ...]


def crossings(response: Response) -> tuple[float, ...]:
    """Interpolate all half-power crossings relative to VIN, in log frequency."""
    db = response.gain_db - HALF_POWER_DB
    f = response.frequency_hz
    hits = []
    for i, value in enumerate(db):
        if abs(value) < 1e-10:
            if not i or abs(db[i-1]) >= 1e-10:
                hits.append(float(f[i]))
        elif i and abs(db[i-1]) >= 1e-10 and db[i-1] * value < 0:
            weight = db[i-1] / (db[i-1] - value)
            hits.append(float(f[i-1] * (f[i] / f[i-1]) ** weight))
    return tuple(hits)


def check_response(sheet: Schematic, response: Response) -> None:
    elements = branches(sheet)
    unknown = sorted({node for e in elements for node in (e.a, e.b)} - {"0", "in"})
    index = {name: i for i, name in enumerate(unknown)}
    count, size = len(response.frequency_hz), len(index)
    matrix = np.zeros((count, size, size), dtype=complex)
    rhs = np.zeros((count, size, 1), dtype=complex)
    omega = 2j * math.pi * response.frequency_hz
    for part in elements:
        admittance = 1 / part.value if part.ref.startswith("R") else omega * part.value
        for a, b in ((part.a, part.b), (part.b, part.a)):
            if a not in index:
                continue
            row = index[a]
            matrix[:, row, row] += admittance
            if b in index:
                matrix[:, row, index[b]] -= admittance
            elif b == "in":
                rhs[:, row, 0] += admittance
    try:
        reference = np.linalg.solve(matrix, rhs)[:, index["out"], 0]
    except np.linalg.LinAlgError as exc:
        raise SimulationError("verification_error", "Cannot resolve the passive node voltages") from exc
    if not np.allclose(response.transfer, reference, rtol=2e-5, atol=1e-10):
        raise SimulationError("verification_error", "AC response disagrees with passive nodal analysis")


def measure_sheet(sheet: Schematic, output: Path, executable: str | None = None) -> SheetMeasurement:
    branches(sheet)
    output.mkdir(parents=True, exist_ok=False)
    sheet.save(output / "schematic.json")
    result = Ngspice(executable).simulate_schematic(sheet)
    write_response(output, result)
    check_response(sheet, result.response)
    hits = crossings(result.response)
    summary = {"ngspice": result.version, "source_v_ac": 1, "source_ohm": 0,
               "load": "infinite", "samples": len(result.response.frequency_hz),
               "verified": True, "level_db_relative_to_input": HALF_POWER_DB,
               "crossings_hz": hits}
    (output / "measurement.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return SheetMeasurement(sheet, result.response, hits)
