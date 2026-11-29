"""Analytic component-tolerance interval for a saved measured RC design."""
from collections.abc import Iterable
import csv
from io import StringIO
from pathlib import Path
from zipfile import BadZipFile

from circuforge.contracts import DesignResult
from circuforge.domain.tolerance import (MAX_COMPONENT_TOLERANCE, ComponentTolerances,
                                        component_tolerance_tradeoff,
                                        maximum_capacitance_tolerance, maximum_equal_component_tolerance,
                                        maximum_resistance_tolerance)
from circuforge.evaluation.design_acceptance import read_saved_design, read_saved_design_zip


def format_tradeoff_csv(points: Iterable[tuple[float, float]]) -> str:
    """Serialize tradeoff fractions as numeric percentages."""
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("resistance_percent", "maximum_capacitance_percent"))
    writer.writerows((r * 100, c * 100) for r, c in points)
    return stream.getvalue()


def _read_measurement(path: Path) -> DesignResult:
    reader = read_saved_design if path.is_dir() else read_saved_design_zip
    try:
        return reader(path)
    except (BadZipFile, KeyError, TypeError) as exc:
        raise ValueError("invalid saved design evidence") from exc


def tolerance_report(path: Path, tolerances: ComponentTolerances) -> dict:
    return tolerance_summary(_read_measurement(path), tolerances)


def tolerance_budget(path: Path, tolerances: ComponentTolerances, *, include_equal_limit: bool = False,
                     tradeoff_samples: int | None = None) -> dict:
    """Analyze the entered pair plus the limit on each component independently."""
    measured = _read_measurement(path)
    report = tolerance_summary(measured, tolerances)
    spec, candidate = measured.request.spec, measured.best.candidate
    budget = {
        **report,
        "analysis": "analytic_rc_component_tolerance_budget",
        "maximum_resistance_fraction_at_selected_capacitance": maximum_resistance_tolerance(
            spec, candidate, tolerances.capacitance_fraction),
        "maximum_capacitance_fraction_at_selected_resistance": maximum_capacitance_tolerance(
            spec, candidate, tolerances.resistance_fraction),
        "maximum_supported_component_fraction": MAX_COMPONENT_TOLERANCE,
    }
    if include_equal_limit:
        budget["maximum_equal_component_fraction"] = maximum_equal_component_tolerance(spec, candidate)
    if tradeoff_samples is not None:
        budget["component_tolerance_tradeoff"] = [
            {"resistance_fraction": resistance, "maximum_capacitance_fraction": capacitance}
            for resistance, capacitance in component_tolerance_tradeoff(spec, candidate, tradeoff_samples)
        ]
    return budget


def tolerance_summary(result: DesignResult, tolerances: ComponentTolerances) -> dict:
    """Predict cutoff bounds for a verified measurement already in memory."""
    if result.best is None or not result.best.verified or result.waveform is None:
        raise ValueError("Choose a design with verified measurements")
    spec = result.request.spec
    candidate = result.best.candidate
    minimum, maximum = tolerances.cutoff_range_hz(spec, candidate)
    target = spec.cutoff_hz
    target_min, target_max = spec.target_cutoff_range_hz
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
