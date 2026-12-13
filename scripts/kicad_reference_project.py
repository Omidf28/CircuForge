"""Export an editable KiCad project ZIP for the reference RC placement."""

import argparse
from pathlib import Path
import sys

from circuforge.domain.board_placement import BoardDocument, load_board_document, reference_layout
from circuforge.domain.board_routing import supports_reference_route
from circuforge.domain.routing_rules import (
    CLEARANCES, DEFAULT_RULES, PROFILES, TRACK_WIDTHS, VIA_DIAMETERS, RoutingRules,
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
    parser.add_argument("--profile", choices=tuple(PROFILES), help="replace the saved routing settings")
    parser.add_argument("--width-mm", type=float, choices=TRACK_WIDTHS)
    parser.add_argument("--clearance-mm", type=float, choices=CLEARANCES)
    parser.add_argument("--via-mm", type=float, choices=VIA_DIAMETERS)
    parser.add_argument("--front-only", action="store_true", help="disable the via fallback")
    parser.add_argument("--output", type=Path, required=True, help="new KiCad project ZIP path")
    args = parser.parse_args(argv)
    try:
        registry, _ = read_passive_registry(args.registry)
        document = load_board_document(args.layout) if args.layout else BoardDocument(reference_layout())
        layout = document.layout
        if args.routed_reference and (not supports_reference_route(layout) or document.rules != DEFAULT_RULES):
            raise ValueError("Use --autoroute for edited placements or routing settings")
        if not args.autoroute and (args.profile or args.front_only or args.width_mm or args.clearance_mm or args.via_mm):
            raise ValueError("Routing settings require --autoroute")
        base = PROFILES[args.profile] if args.profile else document.rules
        rules = RoutingRules(args.width_mm or base.width_mm, args.clearance_mm or base.clearance_mm,
                             args.via_mm or base.via_mm, base.allow_via and not args.front_only)
        export_reference_project(registry, layout, args.output, routed=args.routed_reference or args.autoroute,
                                 rules=rules)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
