"""Export the reference RC board or a saved placement as fabrication files."""

import argparse
from pathlib import Path

from circuforge.domain.board_placement import BoardDocument, load_board_document, reference_layout
from circuforge.synthesis.fabrication import export_fabrication


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", type=Path, help="Saved RC layout with routing settings")
    parser.add_argument("--output", required=True, type=Path, help="New ZIP path")
    args = parser.parse_args(argv)
    try:
        board = load_board_document(args.layout) if args.layout else BoardDocument(reference_layout())
        export_fabrication(board.layout, args.output, rules=board.rules)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(args.output)


if __name__ == "__main__":
    main()
