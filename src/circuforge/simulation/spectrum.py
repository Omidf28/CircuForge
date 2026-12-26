"""Coherent spectra of four-period ngspice recordings."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

CYCLES = 3  # discard startup period
POINTS_PER_CYCLE = 10000
LAST_HARMONIC = 40
MAX_DRIFT = .01


@dataclass(frozen=True)
class Channel:
    rms_v: np.ndarray
    dc_v: float
    thd_percent: float | None
    reason: str | None

    def summary(self):
        return {"dc_v": self.dc_v, "fundamental_rms_v": float(self.rms_v[CYCLES]),
                "thd_percent": self.thd_percent, "unavailable_reason": self.reason}


@dataclass(frozen=True)
class Spectrum:
    frequency_hz: np.ndarray
    vin: Channel
    vout: Channel

    def summary(self):
        return {"cycles": CYCLES, "samples_per_cycle": POINTS_PER_CYCLE,
                "bin_hz": float(self.frequency_hz[1]), "last_harmonic": LAST_HARMONIC,
                "vin": self.vin.summary(), "vout": self.vout.summary()}

    def save(self, path: Path):
        np.savetxt(path, np.column_stack((self.frequency_hz, self.vin.rms_v, self.vout.rms_v)),
                   delimiter=",", header="frequency_hz,vin_rms_v,vout_rms_v", comments="")


def _channel(uniform: np.ndarray) -> Channel:
    # The retained bins exclude Nyquist. DC is reported separately with sign.
    dc = float(np.mean(uniform))
    centered = uniform - dc
    bins = np.fft.rfft(centered, norm="forward")[:CYCLES*LAST_HARMONIC+1]
    rms = np.abs(bins) * np.sqrt(2)
    rms[0] = abs(dc)
    harmonics = rms[CYCLES::CYCLES]
    fundamental = harmonics[0]
    thd = reason = None
    # Avoid division by an absent or numerically unresolved fundamental.
    if fundamental <= max(1e-12, 1e-5 * np.max(np.abs(uniform))):
        reason = "No resolved fundamental"
    else:
        cycles = centered.reshape(CYCLES, POINTS_PER_CYCLE)
        differences = np.diff(cycles, axis=0)
        drift = np.max(np.sqrt(np.mean(differences**2, axis=1)))
        if drift > MAX_DRIFT * fundamental:
            reason = "Cycles differ by more than 1% of H1 RMS"
        else:
            thd = float(100 * np.linalg.norm(harmonics[1:]) / fundamental)
    return Channel(rms, dc, thd, reason)


def analyze(time_s: np.ndarray, vin: np.ndarray, vout: np.ndarray, frequency_hz: float) -> Spectrum:
    """Linearly resample cycles 2–4, excluding the duplicate right endpoint."""
    if not np.isfinite(frequency_hz) or frequency_hz <= 0:
        raise ValueError("Invalid fundamental frequency")
    if any(x.ndim != 1 or x.shape != time_s.shape or not np.isfinite(x).all()
           for x in (time_s, vin, vout)):
        raise ValueError("Expected matching finite channels")
    phase = time_s * frequency_hz
    if (len(phase) < 2001 or phase[0] != 0 or abs(phase[-1]-4) > 3e-6
            or np.any(np.diff(phase) <= 0) or np.max(np.diff(phase)) > .00202):
        raise ValueError("FFT requires four complete, densely sampled periods")
    grid = 1 + np.arange(CYCLES * POINTS_PER_CYCLE) / POINTS_PER_CYCLE
    frequencies = np.arange(CYCLES * LAST_HARMONIC + 1) * (frequency_hz / CYCLES)
    return Spectrum(frequencies, _channel(np.interp(grid, phase, vin)),
                    _channel(np.interp(grid, phase, vout)))
