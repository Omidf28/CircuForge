"""Compare the AC sweeps of two audited saved RC designs."""
from collections.abc import Iterator
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import re
from typing import TYPE_CHECKING, Literal, NamedTuple

import numpy as np

from circuforge.artifacts import require_new_path, write_new_bytes, write_new_text
from circuforge.contracts import DesignResult, Waveform
from circuforge.evaluation.design_acceptance import read_measured_design

if TYPE_CHECKING:
    from matplotlib.figure import Figure

_FINGERPRINT_ENCODING = "frequency-gain-phase-f64le-v1"
MAX_RESPONSE_REPORT_BYTES = 64 * 1024
_MISSING = object()


class _AlignedDifferences(NamedTuple):
    frequency: np.ndarray
    gain_a: np.ndarray
    gain_b: np.ndarray
    gain_delta: np.ndarray
    phase_a: np.ndarray
    phase_b: np.ndarray
    phase_delta: np.ndarray


class ResponseComparisonPlot(NamedTuple):
    wave_a: Waveform
    wave_b: Waveform
    comparison: dict
    aligned: _AlignedDifferences | None
    band: tuple[float, float] | None

    @property
    def frequency_range(self) -> tuple[float, float] | None:
        """Return the range covered by this verified comparison."""
        if self.band is not None:
            return self.band
        overlap = self.comparison["overlap_hz"]
        return (overlap["minimum"], overlap["maximum"]) if overlap is not None else None


def _comparison_design(design: Path | DesignResult, label: str) -> DesignResult:
    try:
        return read_measured_design(design) if isinstance(design, Path) else design
    except (OSError, ValueError) as exc:
        raise ValueError(f"Design {label}: {exc}") from exc


def _load_trace(design: Path | DesignResult, label: str) -> tuple[Waveform, dict]:
    result = _comparison_design(design, label)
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


def validate_difference_limits(max_gain_difference_db: float | None,
                               max_phase_difference_deg: float | None) -> dict[str, float]:
    """Return the requested finite, nonnegative limits keyed by response metric."""
    limits = {}
    for metric, limit in (("gain_db", max_gain_difference_db), ("phase_deg", max_phase_difference_deg)):
        if limit is not None:
            if not math.isfinite(limit) or limit < 0:
                raise ValueError(f"{metric} difference limit must be finite and nonnegative")
            limits[metric] = limit
    return limits


def validate_frequency_band(frequency_band_hz: tuple[float, float]) -> None:
    lower, upper = frequency_band_hz
    if not math.isfinite(lower) or not math.isfinite(upper) or not 0 < lower < upper:
        raise ValueError("Frequency band requires finite bounds in Hz with 0 < minimum < maximum")


def write_response_comparison(design_a: Path | DesignResult, design_b: Path, output: Path,
                              *, output_format: Literal["png", "csv", "difference-png", "json"] = "png",
                              max_gain_difference_db: float | None = None,
                              max_phase_difference_deg: float | None = None,
                              frequency_band_hz: tuple[float, float] | None = None) -> dict:
    """Compare an archived or already loaded result against a second audited design."""
    limits = validate_difference_limits(max_gain_difference_db, max_phase_difference_deg)
    if output_format not in {"png", "csv", "difference-png", "json"}:
        raise ValueError("Choose PNG, CSV, difference PNG or JSON for the comparison")
    if frequency_band_hz is not None:
        validate_frequency_band(frequency_band_hz)
    require_new_path(output)
    wave_a, a = _load_trace(design_a, "A")
    wave_b, b = _load_trace(design_b, "B")
    details, aligned = _comparison_details(wave_a, a, wave_b, b, output_format, limits, frequency_band_hz)
    if output_format == "json":
        return _write_comparison_json(output, details, _response_sha256(wave_a), _response_sha256(wave_b))
    report = {"status": "comparison_written", "output": str(output), **details}
    if output_format == "png":
        _write_comparison_png(wave_a, a, wave_b, b, output, has_overlap=details["overlap_hz"] is not None,
                              band_trace=aligned if frequency_band_hz is not None else None)
    else:
        assert aligned is not None
        if output_format == "csv":
            _write_difference_csv(aligned, output)
        else:
            _write_difference_png(aligned, output, details["difference_peaks"], frequency_band_hz=frequency_band_hz)
    return report


def _write_comparison_json(output: Path, details: dict, digest_a: str, digest_b: str) -> dict:
    report = {
        "status": "comparison_written",
        "output": str(output),
        **details,
        "response_fingerprints": {
            "encoding": _FINGERPRINT_ENCODING,
            "design_a_sha256": digest_a,
            "design_b_sha256": digest_b,
        },
    }
    write_new_text(output, json.dumps(report, indent=2, allow_nan=False) + "\n",
                   temporary_prefix=".circuforge-response-compare-")
    return report


def _comparison_details(wave_a: Waveform, a: dict, wave_b: Waveform, b: dict, output_format: str,
                        limits: dict[str, float], frequency_band_hz: tuple[float, float] | None,
                        ) -> tuple[dict, _AlignedDifferences | None]:
    start = max(wave_a.frequency_hz[0], wave_b.frequency_hz[0])
    stop = min(wave_a.frequency_hz[-1], wave_b.frequency_hz[-1])
    overlap = {"minimum": start, "maximum": stop} if start <= stop else None
    report = {
        "design_a": a,
        "design_b": b,
        "overlap_hz": overlap,
        "cutoff_delta_hz_b_minus_a": b["measured_cutoff_hz"] - a["measured_cutoff_hz"],
        "new_simulator_calls": 0,
    }
    if frequency_band_hz is not None:
        lower, upper = frequency_band_hz
        if not start <= lower < upper <= stop:
            raise ValueError("Both recorded sweeps must cover the entire requested frequency band")
        start, stop = lower, upper
        report["comparison_band_hz"] = {"minimum": start, "maximum": stop}
    band_selected = frequency_band_hz is not None
    if output_format == "png" and not (limits or band_selected):
        return report, None
    aligned = _align_differences(wave_a, wave_b, start, stop, include_endpoints=band_selected)
    grid = ("union_of_recorded_frequencies_and_band_endpoints" if band_selected
            else "union_of_recorded_frequencies_in_overlap")
    report.update(difference_samples=int(aligned.frequency.size), difference_grid=grid,
                  difference_interpolation="linear_in_log_frequency")
    include_peaks = output_format in {"difference-png", "json"}
    if include_peaks or limits:
        peaks = _difference_peaks(aligned)
        if limits:
            report["difference_assessment"] = _assess_differences(limits, peaks)
        if include_peaks:
            report["difference_peaks"] = peaks
    return report, aligned


def _unique_report_fields(pairs: list[tuple[str, object]]) -> dict:
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise ValueError("Comparison report contains duplicate JSON fields")
        fields[name] = value
    return fields


def verify_response_fingerprints(report_path: Path, design_a: Path | DesignResult, design_b: Path | DesignResult,
                                 *, recompute: bool = False, recomputed_output: Path | None = None,
                                 include_comparison: bool = False) -> dict:
    """Check the fingerprints and optionally return or save recalculated results."""
    if include_comparison and not recompute:
        raise ValueError("Comparison details require recomputing the report")
    if recomputed_output is not None:
        if not recompute:
            raise ValueError("--write-recomputed-report requires --recompute")
        require_new_path(recomputed_output)
    with report_path.open("rb") as stream:
        data = stream.read(MAX_RESPONSE_REPORT_BYTES + 1)
    if len(data) > MAX_RESPONSE_REPORT_BYTES:
        raise ValueError("Comparison report exceeds 64 KiB")
    try:
        report = json.loads(data, object_pairs_hook=_unique_report_fields)
    except (json.JSONDecodeError, UnicodeError, RecursionError) as exc:
        raise ValueError("Comparison report is not valid JSON") from exc
    if not isinstance(report, dict) or report.get("status") != "comparison_written":
        raise ValueError("Expected a response comparison JSON report")
    fingerprints = report.get("response_fingerprints")
    if not isinstance(fingerprints, dict) or fingerprints.get("encoding") != _FINGERPRINT_ENCODING:
        raise ValueError("Comparison report has no supported response fingerprints")

    expected_a = fingerprints.get("design_a_sha256")
    expected_b = fingerprints.get("design_b_sha256")
    for digest in (expected_a, expected_b):
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise ValueError("Comparison report requires a lowercase SHA-256 digest for each response")

    if recompute:
        band, limits = comparison_report_settings(report)
    checks = {}
    traces = []
    for label, path, expected in (("A", design_a, expected_a), ("B", design_b, expected_b)):
        wave, summary = _load_trace(path, label)
        traces.append((wave, summary))
        actual = _response_sha256(wave)
        checks[f"design_{label.lower()}"] = {
            "expected_sha256": expected, "actual_sha256": actual, "matches": actual == expected,
        }
    matches = all(check["matches"] for check in checks.values())
    receipt = {"status": "responses_match" if matches else "response_mismatch",
               "encoding": _FINGERPRINT_ENCODING, **checks, "new_simulator_calls": 0}
    if recompute and matches:
        (wave_a, a), (wave_b, b) = traces
        details, _ = _comparison_details(wave_a, a, wave_b, b, "json", limits, band)
        differences = [
            difference
            for key, value in details.items()
            for difference in _report_differences(report.get(key, _MISSING), value, [key])
        ]
        receipt.update(status="comparison_mismatch" if differences else "comparison_matches",
                       mismatched_fields=list(dict.fromkeys(item["path"][0] for item in differences)))
        if differences:
            receipt["differences"] = differences
        elif include_comparison:
            receipt["comparison"] = details
        if recomputed_output is not None:
            _write_comparison_json(recomputed_output, details,
                                   checks["design_a"]["actual_sha256"], checks["design_b"]["actual_sha256"])
            receipt["recomputed_report"] = str(recomputed_output)
    return receipt


def read_verified_response_plot(report: Path, design_a: Path, design_b: Path) -> tuple[dict, ResponseComparisonPlot | None]:
    """Audit the archived comparison and prepare its plot data without creating figures."""
    a = _comparison_design(design_a, "A")
    b = _comparison_design(design_b, "B")
    receipt = verify_response_fingerprints(report, a, b, recompute=True, include_comparison=True)
    comparison = receipt.get("comparison")
    if comparison is None:
        return receipt, None
    wave_a, wave_b = a.waveform, b.waveform
    assert wave_a is not None and wave_b is not None
    band, _ = comparison_report_settings(comparison)
    overlap = comparison["overlap_hz"]
    aligned = None
    if overlap is not None:
        bounds = band if band is not None else (overlap["minimum"], overlap["maximum"])
        aligned = _align_differences(wave_a, wave_b, *bounds, include_endpoints=band is not None)
    return receipt, ResponseComparisonPlot(wave_a, wave_b, comparison, aligned, band)


def _verified_band_details(plot: ResponseComparisonPlot, frequency_band_hz: tuple[float, float],
                           output_format: Literal["csv", "json"]) -> tuple[dict, _AlignedDifferences]:
    validate_frequency_band(frequency_band_hz)
    available = plot.frequency_range
    if available is None or not available[0] <= frequency_band_hz[0] < frequency_band_hz[1] <= available[1]:
        raise ValueError("The requested band must lie entirely within the verified comparison range")
    comparison = plot.comparison
    _, limits = comparison_report_settings(comparison)
    details, aligned = _comparison_details(
        plot.wave_a, comparison["design_a"], plot.wave_b, comparison["design_b"],
        output_format, limits, frequency_band_hz,
    )
    assert aligned is not None
    return details, aligned


def summarize_comparison_band(plot: ResponseComparisonPlot, *, frequency_band_hz: tuple[float, float]) -> dict:
    """Recompute both difference peaks and the recorded limit checks for a verified sub-band."""
    details, _ = _verified_band_details(plot, frequency_band_hz, "json")
    return details


def write_comparison_band_json(plot: ResponseComparisonPlot, output: Path,
                               *, frequency_band_hz: tuple[float, float]) -> dict:
    """Write a re-verifiable report for a sub-band of the archived measurements."""
    details = summarize_comparison_band(plot, frequency_band_hz=frequency_band_hz)
    return _write_comparison_json(output, details, _response_sha256(plot.wave_a), _response_sha256(plot.wave_b))


def write_comparison_band_csv(plot: ResponseComparisonPlot, output: Path,
                              *, frequency_band_hz: tuple[float, float]) -> dict:
    """Export a sub-band of the verified comparison, aligned from the original measured responses."""
    details, aligned = _verified_band_details(plot, frequency_band_hz, "csv")
    require_new_path(output)
    _write_difference_csv(aligned, output)
    return {"status": "comparison_written", "output": str(output), **details}


def _report_number(value: object, label: str) -> float:
    if type(value) not in (int, float):
        raise ValueError(f"Comparison report requires a numeric {label}")
    try:
        return float(value)
    except OverflowError as exc:
        raise ValueError(f"Comparison report requires a finite {label}") from exc


def comparison_report_settings(report: dict) -> tuple[tuple[float, float] | None, dict[str, float]]:
    """Read and validate the frequency band and limits recorded in a comparison JSON object."""
    band = None
    if "comparison_band_hz" in report:
        bounds = report["comparison_band_hz"]
        if not isinstance(bounds, dict) or bounds.keys() != {"minimum", "maximum"}:
            raise ValueError("Comparison report requires minimum and maximum frequency band bounds")
        band = (_report_number(bounds["minimum"], "minimum frequency"),
                _report_number(bounds["maximum"], "maximum frequency"))
        validate_frequency_band(band)

    if "difference_assessment" not in report:
        return band, {}
    assessment = report["difference_assessment"]
    metrics = assessment.get("metrics") if isinstance(assessment, dict) else None
    if not isinstance(metrics, dict) or not metrics or metrics.keys() - {"gain_db", "phase_deg"}:
        raise ValueError("Comparison report requires a gain or phase difference limit")
    limits = {}
    for metric, entry in metrics.items():
        if not isinstance(entry, dict) or "limit" not in entry:
            raise ValueError(f"Comparison report is missing the {metric} difference limit")
        limits[metric] = _report_number(entry["limit"], f"{metric} difference limit")
    return band, validate_difference_limits(limits.get("gain_db"), limits.get("phase_deg"))


def _report_differences(recorded: object, recomputed: object, path: list[str]) -> Iterator[dict]:
    if recorded is _MISSING:
        yield {"path": path, "reason": "missing", "recomputed": recomputed}
        return
    if isinstance(recorded, dict) and isinstance(recomputed, dict):
        for key, value in recomputed.items():
            yield from _report_differences(recorded.get(key, _MISSING), value, [*path, key])
        if recorded.keys() - recomputed.keys():
            yield {"path": path, "reason": "unexpected_fields"}
        return
    same_type = type(recorded) is type(recomputed)
    both_numbers = type(recorded) in (int, float) and type(recomputed) in (int, float)
    if (same_type or both_numbers) and recorded == recomputed:
        return
    difference = {"path": path, "reason": "changed", "recomputed": recomputed}
    if (recorded is None or type(recorded) in (bool, int)
            or isinstance(recorded, float) and math.isfinite(recorded)
            or isinstance(recorded, str) and len(recorded) <= 160):
        difference["recorded"] = recorded
    else:
        difference["recorded_type"] = type(recorded).__name__
    yield difference


def _response_sha256(wave: Waveform) -> str:
    """Hash recorded frequency, gain and phase triplets in sweep order."""
    rows = np.column_stack((wave.frequency_hz, wave.gain_db, wave.phase_deg))
    return sha256(rows.astype("<f8", copy=False).tobytes(order="C")).hexdigest()


def _write_comparison_png(wave_a: Waveform, a: dict, wave_b: Waveform, b: dict, output: Path,
                          *, has_overlap: bool, band_trace: _AlignedDifferences | None = None) -> None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(10, 7), layout="constrained")
    FigureCanvasAgg(fig)
    _draw_response_overlay(fig, wave_a, a, wave_b, b, has_overlap=has_overlap, band_trace=band_trace)
    _save_response_png(fig, output)


def _draw_response_overlay(fig: "Figure", wave_a: Waveform, a: dict, wave_b: Waveform, b: dict,
                           *, has_overlap: bool, band_trace: _AlignedDifferences | None = None) -> None:
    gain, phase = fig.subplots(2, 1, sharex=True)
    series_a = ((wave_a.frequency_hz, wave_a.gain_db, wave_a.phase_deg) if band_trace is None
                else (band_trace.frequency, band_trace.gain_a, band_trace.phase_a))
    series_b = ((wave_b.frequency_hz, wave_b.gain_db, wave_b.phase_deg) if band_trace is None
                else (band_trace.frequency, band_trace.gain_b, band_trace.phase_b))
    for label, (frequency, gain_db, phase_deg), summary, color, style in (
        ("A", series_a, a, "#086c78", "-"),
        ("B", series_b, b, "#a44821", "--"),
    ):
        cutoff = summary["measured_cutoff_hz"]
        target = summary["target_cutoff_hz"]
        topology = "Low-pass" if summary["topology"] == "rc_lowpass" else "High-pass"
        status = "target met" if summary["measured_status"] == "passed" else "target missed"
        legend = f"{label} · {topology} · {status}\nCutoff {cutoff:.6g} Hz · Target {target:.6g} Hz"
        gain.semilogx(frequency, gain_db, color=color, linestyle=style, label=legend)
        phase.semilogx(frequency, phase_deg, color=color, linestyle=style)
        if band_trace is None or frequency[0] <= cutoff <= frequency[-1]:
            for axis in (gain, phase):
                axis.axvline(cutoff, color=color, linestyle=":", linewidth=1)

    gain.set_ylabel("Gain (dB)")
    phase.set_ylabel("Phase (degrees)")
    phase.set_xlabel("Frequency (Hz)")
    for axis in (gain, phase):
        axis.grid(True, which="both", alpha=.2)
    gain.legend()
    subtitle = "Dotted lines mark measured cutoffs" if has_overlap else "The recorded frequency ranges do not overlap"
    if band_trace is not None:
        phase.set_xlim(band_trace.frequency[0], band_trace.frequency[-1])
        subtitle = "Selected frequency band · dotted lines mark cutoffs within the band"
    fig.suptitle(f"Measured RC frequency responses\n{subtitle}")


def _save_response_png(fig: "Figure", output: Path) -> None:
    image = BytesIO()
    fig.savefig(image, dpi=140, format="png")
    write_new_bytes(output, image.getvalue(), temporary_prefix=".circuforge-response-compare-")


def _align_differences(a: Waveform, b: Waveform, start: float, stop: float,
                       *, include_endpoints: bool = False) -> _AlignedDifferences:
    """Align the sweeps on recorded frequencies and any selected band endpoints."""
    frequency = np.union1d(a.frequency_hz, b.frequency_hz)
    frequency = frequency[(frequency >= start) & (frequency <= stop)]
    if include_endpoints:
        frequency = np.union1d(frequency, (start, stop))
    query = np.log(frequency)
    log_a, log_b = np.log(a.frequency_hz), np.log(b.frequency_hz)
    gain_a, gain_b = np.interp(query, log_a, a.gain_db), np.interp(query, log_b, b.gain_db)
    phase_a, phase_b = np.interp(query, log_a, a.phase_deg), np.interp(query, log_b, b.phase_deg)
    return _AlignedDifferences(frequency, gain_a, gain_b, gain_b - gain_a, phase_a, phase_b, phase_b - phase_a)


def _write_difference_csv(aligned: _AlignedDifferences, output: Path) -> None:
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("frequency_hz", "gain_a_db", "gain_b_db", "gain_delta_db_b_minus_a",
                     "phase_a_deg", "phase_b_deg", "phase_delta_deg_b_minus_a"))
    writer.writerows(zip(*(column.tolist() for column in aligned), strict=True))
    write_new_text(output, stream.getvalue(), temporary_prefix=".circuforge-response-compare-")


def _difference_peaks(aligned: _AlignedDifferences) -> dict:
    peaks = {"gain_db": None, "phase_deg": None}
    if aligned.frequency.size:
        for metric, delta in (("gain_db", aligned.gain_delta), ("phase_deg", aligned.phase_delta)):
            index = int(np.argmax(np.abs(delta)))
            peaks[metric] = {"frequency_hz": float(aligned.frequency[index]), "delta": float(delta[index])}
    return peaks


def _assess_differences(limits: dict, peaks: dict) -> dict:
    metrics = {}
    for metric, limit in limits.items():
        peak = peaks[metric]
        magnitude = abs(peak["delta"]) if peak is not None else None
        metrics[metric] = {
            "limit": limit,
            "peak": peak,
            "within_limit": magnitude <= limit if magnitude is not None else None,
        }
    if all(check["peak"] is None for check in metrics.values()):
        status = "no_overlap"
    elif all(check["within_limit"] for check in metrics.values()):
        status = "within_limits"
    else:
        status = "outside_limits"
    return {"status": status, "metrics": metrics}


def _write_difference_png(aligned: _AlignedDifferences, output: Path, peaks: dict,
                          *, frequency_band_hz: tuple[float, float] | None = None) -> None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(10, 7), layout="constrained")
    FigureCanvasAgg(fig)
    _draw_response_differences(fig, aligned, peaks, frequency_band_hz=frequency_band_hz)
    _save_response_png(fig, output)


def _draw_response_differences(fig: "Figure", aligned: _AlignedDifferences, peaks: dict,
                               *, frequency_band_hz: tuple[float, float] | None = None) -> None:
    fig.suptitle("RC response differences · B minus A")
    if aligned.frequency.size:
        gain, phase = fig.subplots(2, 1, sharex=True)
        for axis, key, delta, label, unit, color in (
            (gain, "gain_db", aligned.gain_delta, "Gain difference (dB)", "dB", "#086c78"),
            (phase, "phase_deg", aligned.phase_delta, "Phase difference (degrees)", "°", "#a44821"),
        ):
            frequency, value = peaks[key]["frequency_hz"], peaks[key]["delta"]
            axis.axhline(0, color="#64748b", linestyle=":", linewidth=1)
            axis.semilogx(aligned.frequency, delta, color=color)
            axis.scatter([frequency], [value], color=color, zorder=3,
                         label=f"Peak difference · {value:+.6g} {unit} at {frequency:.6g} Hz")
            axis.set_ylabel(label)
            axis.grid(True, which="both", alpha=.2)
            axis.legend()
        if frequency_band_hz is not None:
            phase.set_xlim(*frequency_band_hz)
            phase.set_xlabel("Frequency (Hz) · selected band")
        else:
            phase.set_xlabel("Frequency (Hz) · shared sweep range")
    else:
        fig.text(.5, .5, "The recorded frequency ranges do not overlap", ha="center", va="center")


def draw_verified_response_plot(figure: "Figure", plot: ResponseComparisonPlot, *, differences: bool = False) -> None:
    """Draw the same traces as the PNG export on a caller-owned figure."""
    comparison = plot.comparison
    if differences:
        if plot.aligned is None:
            raise ValueError("The recorded frequency ranges do not overlap")
        _draw_response_differences(figure, plot.aligned, comparison["difference_peaks"], frequency_band_hz=plot.band)
    else:
        _draw_response_overlay(
            figure, plot.wave_a, comparison["design_a"], plot.wave_b, comparison["design_b"],
            has_overlap=comparison["overlap_hz"] is not None, band_trace=plot.aligned if plot.band is not None else None,
        )
