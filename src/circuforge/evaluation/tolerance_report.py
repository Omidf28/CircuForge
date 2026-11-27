"""Analytic component-tolerance interval for a saved measured RC design."""
from pathlib import Path
from zipfile import BadZipFile

from circuforge.contracts import DesignResult
from circuforge.domain.tolerance import ComponentTolerances
from circuforge.evaluation.design_acceptance import read_saved_design, read_saved_design_zip


def tolerance_report(path: Path, tolerances: ComponentTolerances) -> dict:
    reader = read_saved_design if path.is_dir() else read_saved_design_zip
    try:
        result = reader(path)
    except (BadZipFile, KeyError, TypeError) as exc:
        raise ValueError("invalid saved design evidence") from exc
    return tolerance_summary(result, tolerances)


def tolerance_summary(result: DesignResult, tolerances: ComponentTolerances) -> dict:
    """Predict cutoff bounds for a verified measurement already in memory."""
    if result.best is None or not result.best.verified or result.waveform is None:
        raise ValueError("Choose a design with verified measurements")
    spec = result.request.spec
    candidate = result.best.candidate
    minimum, maximum = tolerances.cutoff_range_hz(spec, candidate)
    target = spec.cutoff_hz
    target_min = target * (1 - spec.relative_error_tolerance)
    target_max = target * (1 + spec.relative_error_tolerance)
    if target_min <= minimum and maximum <= target_max:
        coverage = "fully_within_target"
    elif maximum < target_min or minimum > target_max:
        coverage = "outside_target"
    else:
        coverage = "partially_within_target"

    return {
        "analysis": "analytic_rc_component_tolerance_bounds",
        "candidate": candidate.model_dump(),
        "source_impedance_ohm": spec.source_impedance_ohm,
        "load": spec.load,
        **tolerances.model_dump(),
        "nominal_measured_status": result.status,
        "nominal_measured_cutoff_hz": result.best.measured_cutoff_hz,
        "target_cutoff_hz": target,
        "target_range_hz": {"minimum": target_min, "maximum": target_max},
        "predicted_cutoff_range_hz": {"minimum": minimum, "maximum": maximum},
        "worst_case_relative_error": max(abs(minimum / target - 1), abs(maximum / target - 1)),
        "target_coverage": coverage,
        "new_simulator_calls": 0,
    }
