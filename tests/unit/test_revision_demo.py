"""Exercise all selectable combinations for the two saved RC designs."""
from itertools import combinations
from pathlib import Path

import pytest

from circuforge.domain.revisions import compare, restore
from circuforge.portable import load_project


@pytest.mark.parametrize("reverse", [False, True])
def test_every_selection_in_compare_demo(reverse):
    example = load_project(Path(__file__).parents[2] / "examples/compare-rc.cforge")
    assert example.results["AC"].crossings == pytest.approx([373.576435], rel=1e-6)
    first, last = (entry.drawing for entry in example.history)
    assert last == example.sheet
    base, source = (first, last) if reverse else (last, first)
    changes = compare(base, source)
    assert len(changes) == 11
    accepted = rejected = 0
    for count in range(len(changes) + 1):
        for selected in combinations(changes, count):
            try:
                draft = restore(base, source, selected)
            except ValueError as exc:
                assert "Select both" in str(exc)
                rejected += 1
                continue
            assert set(compare(base, draft)) == set(selected)
            assert set(compare(draft, source)) == set(changes).difference(selected)
            accepted += 1
    # Each of two branches allows no part/wires, or the part with any of
    # four wire subsets. Five other fields can be selected independently.
    assert accepted == 5 * 5 * 2**5
    assert rejected == 2**11 - accepted
