"""Compare the AC sweeps of two audited saved RC designs."""
import csv
from io import BytesIO, StringIO
from pathlib import Path
from typing import Literal

import numpy as np

from circuforge.artifacts import require_new_path, write_new_bytes, write_new_text
from circuforge.contracts import DesignResult, Waveform
from circuforge.evaluation.design_acceptance import read_measured_design


def _load_trace(design: Path | DesignResult, label: str) -> tuple[Waveform, dict]:
    try:
        result = read_measured_design(design) if isinstance(design, Path) else design
    except (OSError, ValueError) as exc:
        raise ValueError(f"Design {label}: {exc}") from exc

    wave, best = result.waveform, result.best
    if (result.status == "simulation_failed" or wave is None or best is None
            or not best.verified or best.measured_cutoff_hz is None):
        raise ValueError(f"Design {label}: choose a design with complete measured results")
    spec = result.request.spec
    return wave, {
        "topology": spec.filter_type,
        "measured_status": result.status,
        "measured_cutoff_hz": best.measured_cutoff_hz,
        "target_cutoff_hz": spec.cutoff_hz,
        "source_impedance_ohm": spec.source_impedance_ohm,
        "load": spec.load,
        "samples": len(wave.frequency_hz),
        "frequency_range_hz": {"minimum": wave.frequency_hz[0], "maximum": wave.frequency_hz[-1]},
    }


def write_response_comparison(design_a: Path | DesignResult, design_b: Path, output: Path,
                              *, output_format: Literal["png", "csv"] = "png") -> dict:
    """Compare an archived or already loaded result against a second audited design."""
    require_new_path(output)
    wave_a, a = _load_trace(design_a, "A")
    wave_b, b = _load_trace(design_b, "B")
    start = max(wave_a.frequency_hz[0], wave_b.frequency_hz[0])
    stop = min(wave_a.frequency_hz[-1], wave_b.frequency_hz[-1])
    overlap = {"minimum": start, "maximum": stop} if start <= stop else None
    report = {
        "status": "comparison_written",
        "output": str(output),
        "design_a": a,
        "design_b": b,
        "overlap_hz": overlap,
        "cutoff_delta_hz_b_minus_a": b["measured_cutoff_hz"] - a["measured_cutoff_hz"],
        "new_simulator_calls": 0,
    }
    if output_format == "png":
        _write_comparison_png(wave_a, a, wave_b, b, output, has_overlap=overlap is not None)
    elif output_format == "csv":
        samples = _write_difference_csv(wave_a, wave_b, start, stop, output)
        report.update(difference_samples=samples, difference_grid="union_of_recorded_frequencies_in_overlap",
                      difference_interpolation="linear_in_log_frequency")
    else:
        raise ValueError("Choose PNG or CSV for the comparison")
    return report


def _write_comparison_png(wave_a: Waveform, a: dict, wave_b: Waveform, b: dict, output: Path,
                          *, has_overlap: bool) -> None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(10, 7), layout="constrained")
    FigureCanvasAgg(fig)
    gain, phase = fig.subplots(2, 1, sharex=True)
    for label, wave, summary, color, style in (
        ("A", wave_a, a, "#086c78", "-"),
        ("B", wave_b, b, "#a44821", "--"),
    ):
        cutoff = summary["measured_cutoff_hz"]
        target = summary["target_cutoff_hz"]
        topology = "Low-pass" if summary["topology"] == "rc_lowpass" else "High-pass"
        status = "target met" if summary["measured_status"] == "passed" else "target missed"
        legend = f"{label} · {topology} · {status}\nCutoff {cutoff:.6g} Hz · Target {target:.6g} Hz"
        gain.semilogx(wave.frequency_hz, wave.gain_db, color=color, linestyle=style, label=legend)
        phase.semilogx(wave.frequency_hz, wave.phase_deg, color=color, linestyle=style)
        for axis in (gain, phase):
            axis.axvline(cutoff, color=color, linestyle=":", linewidth=1)

    gain.set_ylabel("Gain (dB)")
    phase.set_ylabel("Phase (degrees)")
    phase.set_xlabel("Frequency (Hz)")
    for axis in (gain, phase):
        axis.grid(True, which="both", alpha=.2)
    gain.legend()
    subtitle = "Dotted lines mark measured cutoffs" if has_overlap else "The recorded frequency ranges do not overlap"
    fig.suptitle(f"Measured RC frequency responses\n{subtitle}")
    image = BytesIO()
    fig.savefig(image, dpi=140, format="png")
    write_new_bytes(output, image.getvalue(), temporary_prefix=".circuforge-response-compare-")


def _write_difference_csv(a: Waveform, b: Waveform, start: float, stop: float, output: Path) -> int:
    """Align the sweeps on the recorded frequencies within their common range."""
    frequency = np.union1d(a.frequency_hz, b.frequency_hz)
    frequency = frequency[(frequency >= start) & (frequency <= stop)]
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("frequency_hz", "gain_a_db", "gain_b_db", "gain_delta_db_b_minus_a",
                     "phase_a_deg", "phase_b_deg", "phase_delta_deg_b_minus_a"))
    if frequency.size:
        query = np.log(frequency)
        log_a, log_b = np.log(a.frequency_hz), np.log(b.frequency_hz)
        gain_a, gain_b = np.interp(query, log_a, a.gain_db), np.interp(query, log_b, b.gain_db)
        phase_a, phase_b = np.interp(query, log_a, a.phase_deg), np.interp(query, log_b, b.phase_deg)
        columns = (frequency, gain_a, gain_b, gain_b - gain_a, phase_a, phase_b, phase_b - phase_a)
        writer.writerows(zip(*(column.tolist() for column in columns), strict=True))
    write_new_text(output, stream.getvalue(), temporary_prefix=".circuforge-response-compare-")
    return int(frequency.size)
