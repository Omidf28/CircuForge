"""Independent modified nodal analysis of the editor's idealized models."""
from dataclasses import dataclass, replace
import math

import numpy as np

from circuforge.simulation.ngspice import SimulationError
from circuforge.domain.diodes import DIODES
from circuforge.synthesis.schematic_ac import Branch


@dataclass(frozen=True)
class Junction:
    voltage: np.ndarray  # Terminal difference applied to the exponential.
    current: np.ndarray  # Distribution of the transport current across nodes.
    saturation_a: float = 1e-14
    ideality: float = 1.


def _linearize(linear: np.ndarray, source: np.ndarray, junctions: list[Junction]) -> np.ndarray:
    """Solve DC with limited Newton steps, then return the incremental Jacobian."""
    thermal_v = 1.380649e-23 * 300.15 / 1.602176634e-19
    state = np.zeros_like(source)
    for _ in range(100):
        jacobian = linear.copy()
        residual = linear @ state - source
        for junction in junctions:
            v = junction.voltage @ state
            if v > 2:
                raise SimulationError("verification_error", "Junction bias outside the reference model")
            scale = thermal_v * junction.ideality
            current = junction.saturation_a * math.expm1(v / scale)
            slope = (current + junction.saturation_a) / scale
            residual += junction.current * current
            jacobian += slope * np.outer(junction.current, junction.voltage)
        delta = np.linalg.solve(jacobian, residual)
        if np.isfinite(delta).all() and np.max(np.abs(delta)) < 1e-11:
            return jacobian
        # Limit forward steps at the junctions, irrespective of the input voltage.
        step = max(-j.voltage @ delta for j in junctions)
        state -= delta * (0.08 / step if step > 0.08 else 1.)
    raise SimulationError("verification_error", "Cannot verify the DC operating point")


def reference_transfer(elements: tuple[Branch, ...], frequency_hz: np.ndarray, bias_v: float) -> np.ndarray:
    """Build G + sC. Inductors and op amps use auxiliary branch currents."""
    nodes = sorted({node for part in elements for node in part.nodes} - {"0"})
    extra = [p.ref for p in elements if p.kind in "LU"]
    size = len(nodes) + len(extra)
    basis = dict(zip(nodes + extra, np.eye(size)))
    basis["0"] = np.zeros(size)
    linear = np.zeros((size, size))
    dynamic = np.zeros_like(linear)
    junctions = []
    for part in elements:
        a, b, *other = (basis[n] for n in part.nodes)
        diff = a - b
        if part.kind == "R":
            linear += np.outer(diff, diff) / part.value
        elif part.kind == "C":
            dynamic += part.value * np.outer(diff, diff)
        elif part.kind == "L":
            current = basis[part.ref]
            linear += np.outer(diff, current) + np.outer(current, diff)
            dynamic -= part.value * np.outer(current, current)
        elif part.kind == "U":
            out, = other
            current = basis[part.ref]
            # (1 + s / wp) Vout = A0 (Vplus - Vminus)
            linear += np.outer(out, current) + np.outer(current, out - 1e5 * diff)
            dynamic += np.outer(current, out) / (2 * math.pi * 10)
        elif part.kind == "D":
            model = DIODES[part.diode]
            junctions.append(Junction(diff, diff, model.saturation_a, model.ideality))
        elif part.kind == "Q":
            # Ebers-Moll forward and reverse transport, beta_F=100, beta_R=1.
            c, base, emitter = a, b, other[0]
            if part.p_type:
                c, base, emitter = -c, -base, -emitter
            be, bc = base - emitter, base - c
            junctions.append(Junction(be, c - emitter + be / 100))
            junctions.append(Junction(bc, emitter - c + bc))
        else:
            raise ValueError("Unknown component model")
    for j in junctions:
        linear += 1e-12 * np.outer(j.voltage, j.voltage)  # ngspice gmin
    vin = nodes.index("in")
    linear[vin] = basis["in"]
    dynamic[vin] = 0
    # The ideal source sets VIN regardless of current drawn by junctions.
    mask = 1 - basis["in"]
    junctions = [replace(j, current=j.current * mask) for j in junctions]
    try:
        if junctions:
            linear = _linearize(linear, basis["in"] * bias_v, junctions)
        matrix = linear + (2j * math.pi * frequency_hz[:, None, None]) * dynamic
        rhs = np.broadcast_to(basis["in"], (len(frequency_hz), size))
        return np.linalg.solve(matrix, rhs[..., None])[:, nodes.index("out"), 0]
    except np.linalg.LinAlgError as exc:
        raise SimulationError("verification_error", "Cannot resolve the schematic node voltages") from exc
