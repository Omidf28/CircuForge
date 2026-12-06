"""Align measured comparisons without extrapolating or requiring a simulator."""
import csv
from hashlib import sha256
import json
import math
import struct

import pytest

from circuforge.contracts import Waveform
from circuforge.cli import main
from circuforge.evaluation.response_comparison import (
    _align_differences, _assess_differences, _difference_peaks, _report_differences, _response_sha256,
    _write_difference_csv, _write_difference_png,
)


def waveform(frequencies, gain, phase):
    return Waveform(frequency_hz=frequencies, gain_db=gain, phase_deg=phase,
                    transfer_real=(1.0,) * len(frequencies), transfer_imag=(0.0,) * len(frequencies))


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader)
        rows = [tuple(map(float, row)) for row in reader]
    return header, rows


@pytest.mark.parametrize("changed_column", ["frequency_hz", "gain_db", "phase_deg"])
def test_response_fingerprint_uses_little_endian_triplets_in_sweep_order(changed_column):
    original = waveform((1., 10.), (-3., -10.), (0., -90.))
    expected = sha256(struct.pack("<6d", 1., -3., 0., 10., -10., -90.)).hexdigest()
    assert _response_sha256(original) == expected
    first, second = getattr(original, changed_column)
    changed = original.model_copy(update={changed_column: (first, math.nextafter(second, math.inf))})
    assert _response_sha256(changed) != expected


def test_difference_interpolates_each_trace_on_the_union_of_overlapping_frequencies(tmp_path):
    a = waveform((1., 100., 10000.), (0., 20., 40.), (0., 20., 40.))
    b = waveform((10., 1000.), (-30., -10.), (-60., -20.))
    output = tmp_path / "comparison.csv"
    aligned = _align_differences(a, b, 10., 1000.)
    _write_difference_csv(aligned, output)
    header, rows = read_rows(output)
    assert header == ["frequency_hz", "gain_a_db", "gain_b_db", "gain_delta_db_b_minus_a",
                      "phase_a_deg", "phase_b_deg", "phase_delta_deg_b_minus_a"]
    expected = [(10., 10., -30., -40., 10., -60., -70.),
                (100., 20., -20., -40., 20., -40., -60.),
                (1000., 30., -10., -40., 30., -20., -50.)]
    for row, answer in zip(rows, expected, strict=True):
        assert row == pytest.approx(answer, abs=1e-12)

    reversed_path = tmp_path / "reverse.csv"
    _write_difference_csv(_align_differences(b, a, 10., 1000.), reversed_path)
    for forward, backward in zip(rows, read_rows(reversed_path)[1], strict=True):
        f, ga, gb, dg, pa, pb, dp = forward
        assert backward == (f, gb, ga, -dg, pb, pa, -dp)


@pytest.mark.parametrize("second_grid,expected", [((10., 20.), [(10., 2., 1., -1., 0., 3., 3.)]), ((11., 20.), [])])
def test_difference_handles_touching_and_disjoint_ranges(tmp_path, second_grid, expected):
    a = waveform((1., 10.), (1., 2.), (0., 0.))
    b = waveform(second_grid, (1., 2.), (3., 4.))
    output = tmp_path / "comparison.csv"
    aligned = _align_differences(a, b, second_grid[0], 10.)
    _write_difference_csv(aligned, output)
    assert read_rows(output)[1] == expected

    chart = tmp_path / "comparison.png"
    peaks = _difference_peaks(aligned)
    _write_difference_png(aligned, chart, peaks)
    assert chart.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    if expected:
        assert peaks == {"gain_db": {"frequency_hz": 10., "delta": -1.},
                         "phase_deg": {"frequency_hz": 10., "delta": 3.}}
    else:
        assert peaks == {"gain_db": None, "phase_deg": None}


def test_difference_limits_use_signed_peaks_and_include_the_exact_boundary():
    a = waveform((1., 10.), (0., 0.), (0., 0.))
    b = waveform((1., 10.), (-3., 3.), (9., -9.))
    peaks = _difference_peaks(_align_differences(a, b, 1., 10.))
    assert peaks == {"gain_db": {"frequency_hz": 1., "delta": -3.}, "phase_deg": {"frequency_hz": 1., "delta": 9.}}
    gain_only = _assess_differences({"gain_db": 3.}, peaks)
    assert gain_only == {
        "status": "within_limits",
        "metrics": {"gain_db": {"limit": 3., "peak": peaks["gain_db"], "within_limit": True}},
    }

    both = _assess_differences({"gain_db": math.nextafter(3., 0.), "phase_deg": 9.}, peaks)
    assert both["status"] == "outside_limits"
    assert both["metrics"]["gain_db"]["within_limit"] is False
    assert both["metrics"]["phase_deg"]["within_limit"] is True


def test_band_interpolates_both_endpoints_even_without_recorded_samples():
    a = waveform((1., 100.), (0., 20.), (0., 40.))
    b = waveform((1., 100.), (0., 40.), (0., 20.))
    aligned = _align_differences(a, b, 10., 10. ** 1.5, include_endpoints=True)
    assert aligned.frequency.tolist() == [10., 10. ** 1.5]
    assert aligned.gain_delta.tolist() == pytest.approx([10., 15.])
    assert aligned.phase_delta.tolist() == pytest.approx([-10., -15.])
    peaks = _difference_peaks(aligned)
    assert all(peak["frequency_hz"] == 10. ** 1.5 for peak in peaks.values())
    assert _assess_differences({"gain_db": 16., "phase_deg": 16.}, peaks)["status"] == "within_limits"

    aligned = _align_differences(a, b, 1., 100., include_endpoints=True)
    assert aligned.frequency.tolist() == [1., 100.]


@pytest.mark.parametrize("bounds", [("0", "10"), ("10", "10"), ("20", "10"), ("nan", "10"), ("10", "inf")])
def test_invalid_frequency_bands_are_rejected_before_loading_or_writing(tmp_path, capsys, bounds):
    output = tmp_path / "ignored.csv"
    assert main(["response-compare", "--design-a", "missing-a", "--design-b", "missing-b", "--format", "csv",
                 "--output", str(output), "--frequency-band-hz", *bounds]) == 2
    captured = capsys.readouterr()
    assert not captured.out and not output.exists()
    assert "finite bounds in Hz" in json.loads(captured.err)["error"]


@pytest.mark.parametrize("flag,value,metric", [
    ("--max-gain-difference-db", "-0.1", "gain_db"),
    ("--max-phase-difference-deg", "nan", "phase_deg"),
    ("--max-gain-difference-db", "inf", "gain_db"),
])
def test_invalid_comparison_limits_are_rejected_before_loading_or_writing(tmp_path, capsys, flag, value, metric):
    output = tmp_path / "ignored.csv"
    assert main(["response-compare", "--design-a", "missing-a", "--design-b", "missing-b", "--format", "csv",
                 "--output", str(output), f"{flag}={value}"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and not output.exists()
    assert json.loads(captured.err)["error"] == f"{metric} difference limit must be finite and nonnegative"


def test_required_response_limits_reject_missing_limits_before_loading_or_writing(tmp_path, capsys):
    output = tmp_path / "ignored.json"
    assert main(["response-compare", "--design-a", "missing-a", "--design-b", "missing-b", "--format", "json",
                 "--output", str(output), "--require-within-limits"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and not output.exists()
    assert json.loads(captured.err)["error"] == "--require-within-limits requires a gain or phase difference limit"


@pytest.mark.parametrize("data, error", [
    (b"not JSON", "not valid JSON"),
    (b"[]", "Expected a response comparison"),
    (b'{"status":"comparison_written"}', "no supported response fingerprints"),
    (b'{"status":"comparison_written","response_fingerprints":{"encoding":"other"}}',
     "no supported response fingerprints"),
    (b'{"status":"comparison_written","response_fingerprints":{"encoding":"frequency-gain-phase-f64le-v1"}}',
     "requires a lowercase SHA-256 digest"),
    (b'{"status":"other","status":"comparison_written"}', "duplicate JSON fields"),
    (b" " * (64 * 1024 + 1), "exceeds 64 KiB"),
])
def test_response_verify_rejects_invalid_reports_before_loading_designs(tmp_path, capsys, data, error):
    report = tmp_path / "comparison.json"
    report.write_bytes(data)
    assert main(["response-verify", "--report", str(report), "--design-a", "missing-a", "--design-b", "missing-b"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and error in json.loads(captured.err)["error"]


@pytest.mark.parametrize("settings, error", [
    ({"comparison_band_hz": {"minimum": 1}}, "minimum and maximum"),
    ({"comparison_band_hz": {"minimum": True, "maximum": 10}}, "numeric minimum frequency"),
    ({"comparison_band_hz": {"minimum": 10, "maximum": 1}}, "finite bounds"),
    ({"difference_assessment": {"metrics": {}}}, "gain or phase difference limit"),
    ({"difference_assessment": {"metrics": {"gain_db": {}}}}, "missing the gain_db difference limit"),
    ({"difference_assessment": {"metrics": {"gain_db": {"limit": -1}}}}, "finite and nonnegative"),
    ({"difference_assessment": {"metrics": {"phase_deg": {"limit": 10**400}}}}, "finite phase_deg"),
])
def test_recomputed_report_rejects_invalid_settings_before_loading_designs(tmp_path, capsys, settings, error):
    path = tmp_path / "comparison.json"
    path.write_text(json.dumps({
        "status": "comparison_written",
        "response_fingerprints": {
            "encoding": "frequency-gain-phase-f64le-v1",
            "design_a_sha256": "a" * 64,
            "design_b_sha256": "b" * 64,
        },
        **settings,
    }), encoding="utf-8")
    assert main(["response-verify", "--recompute", "--report", str(path),
                 "--design-a", "missing-a", "--design-b", "missing-b"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and error in json.loads(captured.err)["error"]


@pytest.mark.parametrize("recorded, recomputed, expected", [
    ({"delta": 1.0}, {"delta": 1}, []),
    ({"delta": None}, {"delta": None}, []),
    ({}, {"delta": None}, [{"path": ["peak", "delta"], "reason": "missing", "recomputed": None}]),
    ({"delta": 1, "extra": "irrelevant"}, {"delta": 1}, [{"path": ["peak"], "reason": "unexpected_fields"}]),
    ({"delta": float("inf")}, {"delta": 0},
     [{"path": ["peak", "delta"], "reason": "changed", "recorded_type": "float", "recomputed": 0}]),
    ({"delta": {"unexpected": "nested value"}}, {"delta": 0},
     [{"path": ["peak", "delta"], "reason": "changed", "recorded_type": "dict", "recomputed": 0}]),
    ({"delta": "x" * 161}, {"delta": 0},
     [{"path": ["peak", "delta"], "reason": "changed", "recorded_type": "str", "recomputed": 0}]),
])
def test_report_differences_use_precise_paths_and_bounded_values(recorded, recomputed, expected):
    differences = list(_report_differences(recorded, recomputed, ["peak"]))
    assert differences == expected
    json.dumps(differences, allow_nan=False)


def test_writing_recomputed_report_requires_explicit_recompute(tmp_path, capsys):
    output = tmp_path / "new report.json"
    assert main(["response-verify", "--report", "missing-report", "--design-a", "missing-a",
                 "--design-b", "missing-b", "--write-recomputed-report", str(output)]) == 2
    captured = capsys.readouterr()
    assert not captured.out and not output.exists()
    assert json.loads(captured.err)["error"] == "--write-recomputed-report requires --recompute"
