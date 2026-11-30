from dataclasses import dataclass
import math

import numpy as np
from numpy.typing import NDArray

from circuforge.domain.rc import rc_shape
from circuforge.domain.specs import CircuitCandidate, DesignSpec


@dataclass(frozen=True)
class Response:
    frequency_hz: NDArray[np.float64]
    transfer: NDArray[np.complex128]

    def __post_init__(self):
        f = np.array(self.frequency_hz, dtype=float, copy=True)
        h = np.array(self.transfer, dtype=complex, copy=True)
        if f.ndim != 1 or f.size < 2 or f.shape != h.shape:
            raise ValueError("frequency and complex transfer must be equal 1D arrays with >=2 points")
        if not np.all(np.isfinite(f)) or not np.all(np.isfinite(h)):
            raise ValueError("nonfinite AC data")
        if np.any(f <= 0) or np.any(np.diff(f) <= 0) or np.any(np.abs(h) == 0):
            raise ValueError("frequencies must be positive/increasing and transfer nonzero")
        f.setflags(write=False)
        h.setflags(write=False)
        object.__setattr__(self, "frequency_hz", f)
        object.__setattr__(self, "transfer", h)

    @property
    def gain_db(self):
        return 20 * np.log10(np.abs(self.transfer))

    @property
    def phase_deg(self):
        return np.rad2deg(np.unwrap(np.angle(self.transfer)))


def passband_gain(candidate: CircuitCandidate, spec: DesignSpec) -> float:
    return rc_shape(candidate.topology, candidate.resistance_ohm, spec.source_impedance_ohm, spec.load).passband_gain


def analytic_cutoff(candidate: CircuitCandidate, spec: DesignSpec | None = None) -> float:
    if spec is not None:
        shape = rc_shape(candidate.topology, candidate.resistance_ohm, spec.source_impedance_ohm, spec.load)
        return shape.cutoff_hz(candidate.capacitance_f)
    return 1 / (2 * math.pi * candidate.resistance_ohm * candidate.capacitance_f)


def analytic_response(candidate: CircuitCandidate, frequency_hz, spec: DesignSpec | None = None) -> Response:
    f = np.asarray(frequency_hz, dtype=float)
    normalized = 1j * f / analytic_cutoff(candidate, spec)
    gain = 1.0 if spec is None else passband_gain(candidate, spec)
    return Response(f, gain * ((1 if candidate.topology == "rc_lowpass" else normalized) / (1 + normalized)))


def response_matches_reference(response: Response, candidate: CircuitCandidate, spec: DesignSpec) -> bool:
    reference = analytic_response(candidate, response.frequency_hz, spec)
    return bool(np.allclose(response.transfer, reference.transfer, rtol=2e-5,
                            atol=1e-8 * passband_gain(candidate, spec)))


def cutoff_hz(response: Response, topology: str = "rc_lowpass", *, passband: float = 1.0) -> float:
    """Interpolate at half power relative to the model's asymptotic passband."""
    if not 0 < passband <= 1:
        raise ValueError("passband magnitude must be finite and in (0, 1]")
    db = response.gain_db
    level = 20 * math.log10(passband) - 10 * math.log10(2)
    # Batch .print rounds to ~6 significant digits, allowing tiny apparent
    # passband rises. 1e-5 dB covers that quantization, not actual peaking.
    if topology not in {"rc_lowpass", "rc_highpass"}:
        raise ValueError("unsupported topology")
    direction = -1 if topology == "rc_lowpass" else 1
    if np.any(direction * np.diff(db) < -1e-5):
        raise ValueError("expected monotone RC gain")
    crossings = np.flatnonzero((direction * (db[:-1] - level) <= 0) &
                              (direction * (db[1:] - level) >= 0))
    if crossings.size != 1:
        raise ValueError("sweep does not uniquely bracket the half-power cutoff")
    i = int(crossings[0])
    weight = (level - db[i]) / (db[i + 1] - db[i])
    return float(np.exp(np.log(response.frequency_hz[i]) + weight * np.log(response.frequency_hz[i + 1] / response.frequency_hz[i])))
