"""Local shove for new manual strokes. Keep the existing endpoint graph fixed."""

from math import dist

from circuforge.domain.board_placement import MAX_TRACKS, BoardLayout, ManualCopper, Track
from circuforge.domain.manual_routing import clearance_issue, segment_gap, geometry, pins, on_pad, check_copper
from circuforge.domain.trace_shortcuts import shorten_traces
from circuforge.domain.routing_rules import RoutingRules
from circuforge.domain.smart_routing import suggest


def shove(layout: BoardLayout, fixed: ManualCopper, added: tuple[Track, ...],
          rules: RoutingRules) -> ManualCopper | None:
    """Try local movement first, then propagate through up to six spans."""
    if any(t.net in fixed.locked_nets for t in added) or len(fixed.tracks)+len(added) > MAX_TRACKS:
        return None
    local = _attempt(layout, fixed, added, rules, False)
    if local and local.tracks == fixed.tracks + added:
        return local
    chain = _attempt(layout, fixed, added, rules, True)
    return min((c for c in (local, chain) if c), key=length, default=None)


def length(copper):
    return sum(dist(t.start, t.end) for t in copper.tracks)


def optimize(layout: BoardLayout, copper: ManualCopper, rules: RoutingRules) -> ManualCopper:
    """Shorten complete routes while preserving pad contacts and every locked endpoint."""
    if check_copper(layout, copper, rules):
        return copper
    traces, vias = geometry(copper, rules)
    pads = list(pins(layout).values())
    anchors = {p for t in traces for p in (t.start, t.end)
               if t.net in copper.locked_nets or any(on_pad(p, pad) for pad in pads)}
    shorter = shorten_traces(traces, pads, list(vias), anchors, rules.clearance_mm,
                             layout.exclusions, layout.size)
    tracks = tuple(Track(net=t.net, layer=t.layer, start=tuple(round(x, 6) for x in t.start),
                         end=tuple(round(x, 6) for x in t.end)) for t in shorter)
    candidate = ManualCopper(tracks=tracks, vias=copper.vias, locked_nets=copper.locked_nets)
    if length(candidate) >= length(copper) - 1e-6 or check_copper(layout, candidate, rules):
        return copper
    return candidate


def _attempt(layout, fixed, added, rules, propagate):
    gap = rules.width_mm + rules.clearance_mm
    protected = set(fixed.locked_nets).union(s.net for s in added)
    replacements = {}

    def conflicts(spans):
        return [i for i, t in enumerate(fixed.tracks) if i not in replacements
                and any(t.layer == s.layer and t.net != s.net and
                        segment_gap(t.start, t.end, s.start, s.end) < gap - 1e-9
                        for s in spans)]

    pending = conflicts(added)
    while pending:
        if len(pending) + len(replacements) > 6:
            return None
        i = pending.pop()
        t = fixed.tracks[i]
        if t.net in protected:
            return None
        # Already displaced tracks are fixed for the rest of this attempt.
        stationary = tuple(s for j, s in enumerate(fixed.tracks)
                           if j != i and j not in replacements and (not propagate or s.net in protected))
        moved = tuple(s for chain in replacements.values() for s in chain)
        obstacles = ManualCopper(tracks=stationary + moved + added, vias=fixed.vias)
        path = suggest(layout, obstacles, rules, t.net, t.layer, t.start, t.end)
        count = len(fixed.tracks) + len(added) + len(moved) - len(replacements) + len(path) - 2
        if not path or count > MAX_TRACKS:
            return None
        replacements[i] = tuple(Track(net=t.net, layer=t.layer, start=a, end=b)
                                for a, b in zip(path, path[1:]))
        if propagate:
            pending.extend(j for j in conflicts(replacements[i]) if j not in pending)
    tracks = tuple(s for i, t in enumerate(fixed.tracks) for s in replacements.get(i, (t,)))
    result = ManualCopper(tracks=tracks + added, vias=fixed.vias, locked_nets=fixed.locked_nets)
    return None if clearance_issue(layout, result, rules) else result
