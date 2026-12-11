"""Write a reproducible report for the current reference board placement."""

from dataclasses import asdict
import json
from pathlib import Path

from circuforge.artifacts import write_new_text
from circuforge.domain.board_placement import (
    BOARD_HEIGHT_MM, BOARD_LAYERS, BOARD_WIDTH_MM, FOOTPRINTS, BoardLayout,
    courtyard, geometry_findings, placed_pads,
)


def export_placement_report(layout: BoardLayout, output: Path) -> None:
    """Write the current layout, its pad geometry and any placement findings."""
    if output.suffix.lower() != ".json":
        raise ValueError("Choose a .json placement report filename")
    findings = geometry_findings(layout)
    report = {
        "schema_version": "circuforge-placement-report-v1",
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
    destination = output.parent.resolve() / output.name
    write_new_text(destination, json.dumps(report, indent=2, allow_nan=False) + "\n",
                   temporary_prefix=".circuforge-placement-report-")
