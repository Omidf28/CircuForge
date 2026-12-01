"""Align measured comparisons without extrapolating or requiring a simulator."""
import csv

import pytest

from circuforge.contracts import Waveform
from circuforge.evaluation.response_comparison import _align_differences, _write_difference_csv, _write_difference_png


def waveform(frequencies, gain, phase):
    return Waveform(frequency_hz=frequencies, gain_db=gain, phase_deg=phase,
                    transfer_real=(1.0,) * len(frequencies), transfer_imag=(0.0,) * len(frequencies))


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader)
        rows = [tuple(map(float, row)) for row in reader]
    return header, rows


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
    peaks = _write_difference_png(aligned, chart)
    assert chart.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    if expected:
        assert peaks == {"gain_db": {"frequency_hz": 10., "delta": -1.},
                         "phase_deg": {"frequency_hz": 10., "delta": 3.}}
    else:
        assert peaks == {"gain_db": None, "phase_deg": None}


def test_difference_plot_chooses_lowest_frequency_when_peak_magnitudes_tie(tmp_path):
    a = waveform((1., 10.), (0., 0.), (0., 0.))
    b = waveform((1., 10.), (-3., 3.), (9., -9.))
    peaks = _write_difference_png(_align_differences(a, b, 1., 10.), tmp_path / "tied.png")
    assert peaks == {"gain_db": {"frequency_hz": 1., "delta": -3.}, "phase_deg": {"frequency_hz": 1., "delta": 9.}}
