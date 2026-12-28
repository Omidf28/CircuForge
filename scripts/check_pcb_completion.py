"""Check all partial ground stitch restores against an exhaustive validity table."""
from collections import Counter
from itertools import combinations
from pathlib import Path

from circuforge.domain.pcb_completion import completion_trials
from circuforge.domain.pcb_revisions import BoardVersion, compare_boards, restore_board
from circuforge.portable import load_project


def check_direction(base, source):
    changes = compare_boards(base, source)
    assert len(changes) == 9
    subsets = [frozenset(combo) for n in range(len(changes) + 1)
               for combo in combinations(changes, n)]
    valid = set()
    for chosen in subsets:
        try:
            draft = restore_board(base, source, chosen)
        except ValueError:
            continue
        assert draft.board.route and set(compare_boards(base, draft)) == chosen
        valid.add(chosen)
    # Without stitching each run is split or whole. With stitching a
    # split run may also carry its via. The two runs are independent.
    assert len(valid) == 2**2 + 3**2
    counts = Counter()
    for chosen in subsets[1:]:
        trials = list(completion_trials(base, source, chosen))
        if chosen in valid:
            assert not trials
            counts[0] += 1
            continue
        assert 0 < len(trials) <= 255 and not any(trials[:-1])
        extra = trials[-1]
        assert extra and chosen.isdisjoint(extra) and chosen.union(extra) in valid
        assert len(extra) == min(len(v - chosen) for v in valid if chosen < v)
        counts[len(extra)] += 1
    print(f"{base.board.route.stitches} -> {source.board.route.stitches} stitches",
          f"valid including empty {len(valid)}, additions per nonempty selection {dict(sorted(counts.items()))}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    sample = Path(__file__).resolve().parents[1] / "examples/compare-pcb.cforge"
    _, plain, stitched = [BoardVersion(v.drawing, v.board) for v in load_project(sample).history if v.board]
    check_direction(plain, stitched)
    check_direction(stitched, plain)
