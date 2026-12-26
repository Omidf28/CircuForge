"""Coherent spectra of multi-period ngspice recordings."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

CYCLES = 3  # FFT window at the end of the recording
POINTS_PER_CYCLE = 10000
LAST_HARMONIC = 40
MAX_DRIFT = .01


@dataclass(frozen=True)
class Channel:
    rms_v: np.ndarray
    dc_v: float
    thd_percent: float | None
    reason: str | None
    phase_deg: float | None
    stable_from_cycle: int | None

    def summary(self):
        return {"dc_v": self.dc_v, "fundamental_rms_v": float(self.rms_v[CYCLES]),
                "stable_from_cycle": self.stable_from_cycle,
                "thd_percent": self.thd_percent, "unavailable_reason": self.reason}


@dataclass(frozen=True)
class Spectrum:
    frequency_hz: np.ndarray
    vin: Channel
    vout: Channel

    @property
    def phase_difference_deg(self) -> float | None:
        """Fundamental VOUT relative to VIN, wrapped to [-180, 180)."""
        if self.vin.phase_deg is None or self.vout.phase_deg is None:
            return None
        return (self.vout.phase_deg - self.vin.phase_deg + 180) % 360 - 180

    def summary(self):
        return {"phase_vout_minus_vin_deg": self.phase_difference_deg,
                "cycles": CYCLES, "samples_per_cycle": POINTS_PER_CYCLE,
                "bin_hz": float(self.frequency_hz[1]), "last_harmonic": LAST_HARMONIC,
                "vin": self.vin.summary(), "vout": self.vout.summary()}

    def save(self, path: Path):
        np.savetxt(path, np.column_stack((self.frequency_hz, self.vin.rms_v, self.vout.rms_v)),
                   delimiter=",", header="frequency_hz,vin_rms_v,vout_rms_v", comments="")


def _channel(uniform: np.ndarray) -> Channel:
    # The retained bins exclude Nyquist. DC is reported separately with sign.
    periods = uniform.reshape(-1, POINTS_PER_CYCLE)
    tail = uniform[-CYCLES * POINTS_PER_CYCLE:]
    dc = float(np.mean(tail))
    centered = tail - dc
    bins = np.fft.rfft(centered, norm="forward")[:CYCLES*LAST_HARMONIC+1]
    rms = np.abs(bins) * np.sqrt(2)
    rms[0] = abs(dc)
    harmonics = rms[CYCLES::CYCLES]
    fundamental = harmonics[0]
    thd = reason = phase_deg = stable_from = None
    # Avoid division by an absent or numerically unresolved fundamental.
    if fundamental <= max(1e-12, 1e-5 * np.max(np.abs(tail))):
        reason = "No resolved fundamental"
    else:
        # Earliest cycle in the final consecutive run of matching periods.
        drift = np.sqrt(np.mean(np.diff(periods, axis=0)**2, axis=1))
        bad = np.flatnonzero(drift > MAX_DRIFT * fundamental)
        start = int(bad[-1]) + 1 if bad.size else 0
        if len(periods) - start < CYCLES:
            reason = "Cycles differ by more than 1% of H1 RMS"
        else:
            stable_from = start + 1
            phase_deg = float(np.angle(bins[CYCLES], deg=True))
            thd = float(100 * np.linalg.norm(harmonics[1:]) / fundamental)
    return Channel(rms, dc, thd, reason, phase_deg, stable_from)


def analyze(time_s: np.ndarray, vin: np.ndarray, vout: np.ndarray, frequency_hz: float,
            *, cycles: int = 4) -> Spectrum:
    """Linearly resample complete cycles, excluding the duplicate right endpoint."""
    if type(cycles) is not int or not 4 <= cycles <= 16:
        raise ValueError("Expected 4 to 16 complete cycles")
    if not np.isfinite(frequency_hz) or frequency_hz <= 0:
        raise ValueError("Invalid fundamental frequency")
    if any(x.ndim != 1 or x.shape != time_s.shape or not np.isfinite(x).all()
           for x in (time_s, vin, vout)):
        raise ValueError("Expected matching finite channels")
    phase = time_s * frequency_hz
    if (len(phase) < cycles*500 + 1 or phase[0] != 0 or abs(phase[-1]-cycles) > 6e-7 * cycles
            or np.any(np.diff(phase) <= 0) or np.max(np.diff(phase)) > .00202):
        raise ValueError("FFT requires complete, densely sampled periods")
    grid = np.arange(cycles * POINTS_PER_CYCLE) / POINTS_PER_CYCLE
    frequencies = np.arange(CYCLES * LAST_HARMONIC + 1) * (frequency_hz / CYCLES)
    return Spectrum(frequencies, _channel(np.interp(grid, phase, vin)),
                    _channel(np.interp(grid, phase, vout)))
