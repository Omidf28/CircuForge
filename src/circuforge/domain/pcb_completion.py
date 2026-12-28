"""Bounded suggestions for incomplete copper selections. No autorouting or writes."""
from collections.abc import Iterable, Iterator
from itertools import combinations

from circuforge.domain.pcb_revisions import BoardChange, BoardVersion, compare_boards, restore_board

_PORTS = {"VIN", "VOUT", "GND"}
_PLACEMENT = {"Position", "Angle"}


def _groups(base, source, changes, picked):
    # Connect only changed placements to their incident nets. Unmoved parts
    # should not make an unrelated branch eligible for inclusion.
    pins = base.nets() if base.board.route or source.board.route else {}
    moved = {c.key[1] for c in changes if c.key[0] in _PLACEMENT}
    incident = {ref: {net for pin, net in pins.items() if pin.split(".")[0] == ref}
                for ref in moved}
    refs = {c.key[1] for c in picked if c.key[0] in _PLACEMENT}
    nets = {c.net for c in picked if c.net}
    requested = {c.key[1] for c in picked if c.key[0] == "Option"}
    if requested & {"stitch", "ground_plane"}:
        nets.add("GND")
    if "current_ma" in requested:
        nets.update(_PORTS)

    def connected():
        return frozenset(c for c in changes if c.net in nets or
                         (c.key[0] in _PLACEMENT and c.key[1] in refs))

    yield connected()
    while True:
        before = len(refs), len(nets)
        for ref in sorted(moved):
            if ref in refs or incident[ref] & nets:
                refs.add(ref)
                nets.update(incident[ref])
        if before == (len(refs), len(nets)):
            break
        yield connected()

    options = set()
    if "GND" in nets:
        options.update(("stitch", "ground_plane"))
    if nets & _PORTS and base.board.options.current_ma != source.board.options.current_ma:
        options.add("current_ma")
        nets.update(_PORTS)
    yield connected() | {c for c in changes if c.key[0] == "Option" and c.key[1] in options}


def _candidates(base, source, changes, picked):
    groups = list(_groups(base, source, changes, picked))
    related = set().union(*groups) - picked
    pool = [c for c in changes if c in related]
    if len(pool) <= 8 and len(changes) <= 48:
        # Prefer fewer additions for small edits such as a split track at a stitch.
        for size in range(1, len(pool) + 1):
            yield from combinations(pool, size)
    else:
        # Keep the search independent of the number of subsets on a dense PCB.
        seen = set()
        for group in groups:
            additions = group - picked
            if additions and additions not in seen:
                seen.add(additions)
                yield tuple(c for c in pool if c in additions)


def completion_trials(base: BoardVersion, source: BoardVersion, selected: Iterable[BoardChange]
                      ) -> Iterator[tuple[BoardChange, ...] | None]:
    """Yield None per failed check so the UI can pause. Return only validated additions."""
    picked = frozenset(selected)
    changes = compare_boards(base, source)
    if not picked or not picked.issubset(changes):
        raise ValueError("Select changes from the current comparison.")
    try:
        restore_board(base, source, picked)
    except ValueError:
        pass
    else:
        return
    if base.board.route and not source.board.route:
        # Never offer to clear the starting copper as a way to make a selection valid.
        return
    for additions in _candidates(base, source, changes, picked):
        candidate = picked.union(additions)
        try:
            draft = restore_board(base, source, candidate)
        except ValueError:
            yield None
            continue
        if ((base.board.route is None or draft.board.route is not None)
                and set(compare_boards(base, draft)) == candidate):
            yield additions
            return
        yield None
