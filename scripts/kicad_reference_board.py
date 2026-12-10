"""Export the reference RC placement to an editable, unrouted KiCad board."""

import argparse
from pathlib import Path
import sys

from circuforge.domain.board_placement import load_layout, reference_layout
from circuforge.synthesis.kicad_board import export_reference_board


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", type=Path, help="saved placement JSON (default: reference placement)")
    parser.add_argument("--output", type=Path, required=True, help="new .kicad_pcb path")
    args = parser.parse_args(argv)
    try:
        layout = load_layout(args.layout) if args.layout is not None else reference_layout()
        export_reference_board(layout, args.output)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
