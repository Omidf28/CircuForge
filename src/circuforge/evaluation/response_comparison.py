"""Compare the original AC sweeps of two audited saved RC designs."""
from io import BytesIO
from pathlib import Path

from circuforge.artifacts import require_new_path, write_new_bytes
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


def write_response_comparison(design_a: Path | DesignResult, design_b: Path, output: Path) -> dict:
    """Compare an archived or already loaded result against a second audited design."""
    require_new_path(output)
    wave_a, a = _load_trace(design_a, "A")
    wave_b, b = _load_trace(design_b, "B")
    start = max(wave_a.frequency_hz[0], wave_b.frequency_hz[0])
    stop = min(wave_a.frequency_hz[-1], wave_b.frequency_hz[-1])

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
    subtitle = "Dotted lines mark measured cutoffs" if start <= stop else "The recorded frequency ranges do not overlap"
    fig.suptitle(f"Measured RC frequency responses\n{subtitle}")
    image = BytesIO()
    fig.savefig(image, dpi=140, format="png")
    write_new_bytes(output, image.getvalue(), temporary_prefix=".circuforge-response-compare-")
    return {
        "status": "comparison_written",
        "output": str(output),
        "design_a": a,
        "design_b": b,
        "overlap_hz": {"minimum": start, "maximum": stop} if start <= stop else None,
        "cutoff_delta_hz_b_minus_a": b["measured_cutoff_hz"] - a["measured_cutoff_hz"],
        "new_simulator_calls": 0,
    }
