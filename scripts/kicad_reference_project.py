"""Export an editable KiCad project ZIP for the reference RC placement."""

import argparse
from pathlib import Path
import sys

from circuforge.domain.board_placement import load_layout, reference_layout
from circuforge.domain.board_routing import (
    CLEARANCES, DEFAULT_RULES, TRACK_WIDTHS, VIA_DIAMETERS, RoutingRules, supports_reference_route,
)
from circuforge.domain.component_registry import read_passive_registry
from circuforge.synthesis.kicad_project import export_reference_project


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--layout", type=Path, help="saved placement JSON (default: reference placement)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--routed-reference", action="store_true",
                      help="include the verified trace layout for the default footprint positions")
    mode.add_argument("--autoroute", action="store_true", help="route the RC placement, allowing one via if needed")
    parser.add_argument("--width-mm", type=float, choices=TRACK_WIDTHS)
    parser.add_argument("--clearance-mm", type=float, choices=CLEARANCES)
    parser.add_argument("--via-mm", type=float, choices=VIA_DIAMETERS)
    parser.add_argument("--front-only", action="store_true", help="disable the via fallback")
    parser.add_argument("--output", type=Path, required=True, help="new KiCad project ZIP path")
    args = parser.parse_args(argv)
    try:
        registry, _ = read_passive_registry(args.registry)
        layout = load_layout(args.layout) if args.layout is not None else reference_layout()
        if args.routed_reference and not supports_reference_route(layout):
            raise ValueError("Use --autoroute for edited placements")
        if not args.autoroute and (args.front_only or args.width_mm or args.clearance_mm or args.via_mm):
            raise ValueError("Routing settings require --autoroute")
        rules = RoutingRules(args.width_mm or DEFAULT_RULES.width_mm,
                             args.clearance_mm or DEFAULT_RULES.clearance_mm,
                             args.via_mm or DEFAULT_RULES.via_mm, not args.front_only)
        export_reference_project(registry, layout, args.output, routed=args.routed_reference or args.autoroute,
                                 rules=rules)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
