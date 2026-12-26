"""Negative trace cases with complete synthetic grids."""
import numpy as np
import pytest

from circuforge.simulation.transient import parse_trace


@pytest.mark.parametrize("fault", ["clock", "duplicate", "index", "nan", "bad source", "columns", "end"])
def test_corrupt_transient_capture(fault):
    t = np.linspace(0, .004, 2001)
    vin = 5 * np.sin(2000 * np.pi * t)
    rows = [f"{i} {x} {v} 0" for i, (x, v) in enumerate(zip(t, vin))]
    header = "Index time v(in) v(out)"
    if fault == "columns":
        header = "Index time v(out) v(in)"
    elif fault == "end":
        rows[-1] = "2000 0.003999 0 0"
    else:
        rows[1] = {
            "clock": "1 3e-6 0 0", "duplicate": "1 0 0 0", "index": "2 2e-6 0 0",
            "nan": "1 2e-6 .06283 nan", "bad source": "1 2e-6 3 0",
        }[fault]
    with pytest.raises(ValueError):
        parse_trace("\n".join([header, *rows]), "Sine")
