"""Local shove for new manual strokes. Keep the existing endpoint graph fixed."""

from circuforge.domain.board_placement import MAX_TRACKS, BoardLayout, ManualCopper, Track
from circuforge.domain.manual_routing import clearance_issue, segment_gap
from circuforge.domain.routing_rules import RoutingRules
from circuforge.domain.smart_routing import suggest


def shove(layout: BoardLayout, fixed: ManualCopper, added: tuple[Track, ...],
          rules: RoutingRules) -> ManualCopper | None:
    """Replace up to three conflicting spans, keeping new tracks at the end.

    Refuse a collision at an anchored endpoint. Each replacement sees the
    entire new stroke, remaining obstacles and all earlier replacements.
    """
    gap = rules.width_mm + rules.clearance_mm
    blocked = [i for i, t in enumerate(fixed.tracks)
               if any(t.layer == s.layer and t.net != s.net and
                      segment_gap(t.start, t.end, s.start, s.end) < gap - 1e-9
                      for s in added)]
    if len(blocked) > 3 or len(fixed.tracks) + len(added) > MAX_TRACKS:
        return None
    tracks = list(fixed.tracks)
    for i in reversed(blocked):
        t = tracks.pop(i)
        obstacles = ManualCopper(tracks=tuple(tracks) + added, vias=fixed.vias)
        path = suggest(layout, obstacles, rules, t.net, t.layer, t.start, t.end)
        if not path or len(obstacles.tracks) + len(path) - 1 > MAX_TRACKS:
            return None
        tracks[i:i] = [Track(net=t.net, layer=t.layer, start=a, end=b)
                       for a, b in zip(path, path[1:])]
    result = ManualCopper(tracks=tuple(tracks) + added, vias=fixed.vias)
    return None if clearance_issue(layout, result, rules) else result
