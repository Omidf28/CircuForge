import json
from pathlib import Path
import runpy

import pytest

from circuforge.domain.board_placement import reference_layout
from circuforge.synthesis.kicad_board import reference_pad_uuid

_COMMAND = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/check_kicad_placement.py"))


@pytest.fixture
def report():
    pairs = [(("J1", 1), ("R1", 1)), (("R1", 2), ("J1", 2)),
             (("C1", 1), ("R1", 2)), (("J1", 3), ("C1", 2))]
    return {
        "$schema": "https://schemas.kicad.org/drc.v1.json",
        "coordinate_units": "mm",
        "included_severities": ["error", "warning", "exclusion"],
        "violations": [{"type": "lib_footprint_issues", "severity": "warning"}],
        "unconnected_items": [
            {"type": "unconnected_items", "severity": "error",
             "items": [{"uuid": reference_pad_uuid(*pin)} for pin in pair]}
            for pair in pairs
        ],
        "schematic_parity": [],
    }


def test_placement_receipt_preserves_expected_open_connections_and_library_warnings(report):
    observed = _COMMAND["audit_report"](report, reference_layout())
    assert observed == {
        "status": "passed",
        "expected_open_connections": 4,
        "open_connections": 4,
        "open_connections_match": True,
        "verified_open_connections_by_net": {"VIN": 1, "VOUT": 2, "GND": 1},
        "library_warning_indices": [0],
        "other_violation_indices": [],
    }


@pytest.mark.parametrize(("rule", "severity"), [
    ("clearance", "error"),
    ("silk_edge_clearance", "warning"),
    ("lib_footprint_issues", "error"),
    ("lib_footprint_issues", "exclusion"),
])
def test_non_advisory_finding_fails_even_with_expected_open_connections(report, rule, severity):
    report["violations"].append({"type": rule, "severity": severity})
    result = _COMMAND["audit_report"](report, reference_layout())
    assert result["status"] == "findings"
    assert result["library_warning_indices"] == [0] and result["other_violation_indices"] == [1]


def test_incomplete_or_wrong_open_connection_measurement_fails(report):
    report["unconnected_items"].pop()
    result = _COMMAND["audit_report"](report, reference_layout())
    assert result["status"] == "findings" and not result["open_connections_match"]
    report["included_severities"].remove("exclusion")
    with pytest.raises(ValueError, match="complete KiCad DRC"):
        _COMMAND["audit_report"](report, reference_layout())


@pytest.mark.parametrize("wrong_pad", [("J1", 1), ("J1", 2)])
def test_open_connection_count_alone_does_not_pass_wrong_pad_pairs(report, wrong_pad):
    report["unconnected_items"][2]["items"][0]["uuid"] = reference_pad_uuid(*wrong_pad)
    result = _COMMAND["audit_report"](report, reference_layout())
    assert result["status"] == "findings"
    assert result["open_connections"] == 4 and not result["open_connections_match"]


def test_missing_kicad_writes_blocked_receipt_and_does_not_replace_it(tmp_path):
    output = tmp_path / "receipt with spaces.json"
    opts = ["--output", str(output), "--kicad-cli", str(tmp_path / "missing-kicad-cli")]
    assert _COMMAND["main"](opts) == 2
    expected = {"status": "blocked", "reason": "kicad-cli unavailable"}
    assert json.loads(output.read_text(encoding="utf-8")) == expected
    assert _COMMAND["main"](opts) == 2
    assert json.loads(output.read_text(encoding="utf-8")) == expected
