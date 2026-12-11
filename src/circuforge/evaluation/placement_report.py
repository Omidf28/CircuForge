"""Write a reproducible report for the current reference board placement."""

from dataclasses import asdict
import json
from pathlib import Path

from circuforge.artifacts import write_new_text
from circuforge.domain.board_placement import (
    BOARD_HEIGHT_MM, BOARD_LAYERS, BOARD_WIDTH_MM, FOOTPRINTS, BoardLayout,
    courtyard, geometry_findings, placed_pads,
)


REPORT_SCHEMA = "circuforge-placement-report-v1"
MAX_PLACEMENT_REPORT_BYTES = 64 * 1024


def _placement_report(layout: BoardLayout) -> dict[str, object]:
    findings = geometry_findings(layout)
    return {
        "schema_version": REPORT_SCHEMA,
        "board": {"width_mm": BOARD_WIDTH_MM, "height_mm": BOARD_HEIGHT_MM, "copper_layers": BOARD_LAYERS},
        "layout": layout.model_dump(mode="json"),
        "courtyards": {
            part.ref: {"footprint": FOOTPRINTS[part.ref].library_id, "bounds_mm": courtyard(part)}
            for part in layout.placements
        },
        "pads": {
            f"{part.ref}.{number}": asdict(pad)
            for part in layout.placements
            for number, pad in enumerate(placed_pads(part), 1)
        },
        "geometry": {
            "status": "issues_found" if findings else "passed",
            "findings": [
                {"refs": finding.refs, "message": finding.message, "overlap_bounds_mm": finding.overlap}
                for finding in findings
            ],
        },
    }


def export_placement_report(layout: BoardLayout, output: Path) -> None:
    """Write the current layout, its pad geometry and any placement findings."""
    if output.suffix.lower() != ".json":
        raise ValueError("Choose a .json placement report filename")
    destination = output.parent.resolve() / output.name
    write_new_text(destination, json.dumps(_placement_report(layout), indent=2, allow_nan=False) + "\n",
                   temporary_prefix=".circuforge-placement-report-")


def _unique_fields(pairs):
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise ValueError(f"Duplicate field in placement report: {name!r}")
        fields[name] = value
    return fields


def load_placement_report(source: Path) -> BoardLayout:
    """Return the embedded layout only after verifying the report's derived fields."""
    with source.open("rb") as stream:
        data = stream.read(MAX_PLACEMENT_REPORT_BYTES + 1)
    if len(data) > MAX_PLACEMENT_REPORT_BYTES:
        raise ValueError("Placement report exceeds the input size limit")
    try:
        report = json.loads(data, object_pairs_hook=_unique_fields)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Invalid placement report JSON") from exc
    if not isinstance(report, dict) or report.get("schema_version") != REPORT_SCHEMA:
        raise ValueError("Choose a CircuForge placement report with a supported schema version")

    layout = BoardLayout.model_validate(report.get("layout"))
    expected = _placement_report(layout)
    if report.keys() != expected.keys():
        raise ValueError("Placement report fields do not match the schema")
    for field, value in expected.items():
        # JSON serialization preserves distinctions such as true versus 1.
        try:
            actual = json.dumps(report[field], sort_keys=True, allow_nan=False)
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"Invalid placement report field: {field}") from exc
        if actual != json.dumps(value, sort_keys=True):
            raise ValueError(f"Placement report {field} does not match the embedded layout")
    return layout
