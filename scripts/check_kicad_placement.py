"""Run KiCad design-rule checks on the unrouted reference RC placement."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from circuforge.artifacts import require_new_path, write_new_text
from circuforge.domain.board_placement import (
    FOOTPRINTS, BoardLayout, load_layout, reference_layout,
)
from circuforge.synthesis.kicad_board import export_reference_board, reference_pad_uuid

_REPORT_LIMIT = 256 * 1024
_LIBRARY_WARNING = "lib_footprint_issues"
_SEVERITIES = ("error", "warning", "exclusion")


def _open_edges(entries: list[dict], pad_nets: dict[str, str]) -> tuple[Counter[str], bool]:
    # Each KiCad edge must join two known pads on the same logical net.
    # Joining two already-linked pads would leave another pad disconnected.
    groups = {uuid: {uuid} for uuid in pad_nets}
    counts = Counter()
    for entry in entries:
        items = entry.get("items")
        if (entry["type"] != "unconnected_items" or entry["severity"] != "error"
                or not isinstance(items, list) or len(items) != 2
                or not all(isinstance(item, dict) and isinstance(item.get("uuid"), str) for item in items)):
            return counts, False
        left, right = (item["uuid"] for item in items)
        net = pad_nets.get(left)
        if net is None or net != pad_nets.get(right) or groups[left] is groups[right]:
            return counts, False
        joined = groups[left] | groups[right]
        for uuid in joined:
            groups[uuid] = joined
        counts[net] += 1
    expected = {net: count - 1 for net, count in Counter(pad_nets.values()).items()}
    return counts, counts == expected


def audit_report(report: dict, layout: BoardLayout) -> dict:
    """Keep KiCad's open connections and library notices distinct from design findings."""
    severities = report.get("included_severities")
    if (report.get("$schema") != "https://schemas.kicad.org/drc.v1.json"
            or report.get("coordinate_units") != "mm"
            or not isinstance(severities, list)
            or not all(severity in severities for severity in _SEVERITIES)):
        raise ValueError("Expected a complete KiCad DRC v1 report in millimetres")
    violations = report["violations"]
    unconnected = report["unconnected_items"]
    parity = report["schematic_parity"]
    for entries in (violations, unconnected, parity):
        if not isinstance(entries, list) or any(
            not isinstance(item, dict)
            or not isinstance(item.get("type"), str)
            or item.get("severity") not in _SEVERITIES
            for item in entries
        ):
            raise ValueError("Invalid KiCad design-rule report entries")

    pad_nets = {reference_pad_uuid(part.ref, number): pad.net
                for part in layout.placements for number, pad in enumerate(FOOTPRINTS[part.ref].pads, 1)}
    expected_open = len(pad_nets) - len(set(pad_nets.values()))
    open_nets, open_matches = _open_edges(unconnected, pad_nets)
    library = [index for index, item in enumerate(violations)
               if item["type"] == _LIBRARY_WARNING and item["severity"] == "warning"]
    design = [index for index in range(len(violations)) if index not in library]
    return {
        "status": "passed" if not design and not parity and open_matches else "findings",
        "expected_open_connections": expected_open,
        "open_connections": len(unconnected),
        "open_connections_match": open_matches,
        "verified_open_connections_by_net": dict(open_nets),
        "library_warning_indices": library,
        "other_violation_indices": design,
    }


def check_placement(layout: BoardLayout, cli: str) -> dict:
    executable = shutil.which(cli)
    if executable is None:
        return {"status": "blocked", "reason": "kicad-cli unavailable"}
    if Path(executable).name.lower() not in {"kicad-cli", "kicad-cli.exe"}:
        raise ValueError("Specify a kicad-cli executable")
    executable = str(Path(executable).resolve())
    with TemporaryDirectory(prefix="circuforge-kicad-drc-") as workdir:
        work = Path(workdir)
        snapshot = work / "reference.kicad_pcb"
        export_reference_board(layout, snapshot)
        config = work / "config"
        config.mkdir()
        env = {**os.environ, "KICAD_CONFIG_HOME": str(config)}
        options = dict(cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=30, check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        version = subprocess.run([executable, "version"], **options).stdout.strip()
        command = ["pcb", "drc", "--format", "json", "--units", "mm", "--severity-all",
                   "--output", "drc.json", snapshot.name]
        result = subprocess.run([executable, *command], **options)
        with (work / "drc.json").open("rb") as stream:
            data = stream.read(_REPORT_LIMIT + 1)
        if len(data) > _REPORT_LIMIT:
            raise ValueError("KiCad design-rule report exceeds the size limit")
        report = json.loads(data)
        if not isinstance(report, dict):
            raise ValueError("Expected a KiCad design-rule JSON object")
        summary = audit_report(report, layout)
        return {
            "schema": "circuforge-kicad-placement-check-v1",
            **summary,
            "kicad_version": version,
            "kicad_args": command,
            "board_sha256": sha256(snapshot.read_bytes()).hexdigest(),
            "diagnostics": result.stderr,
            "kicad_report": report,
        }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", type=Path, help="saved placement JSON (default: reference placement)")
    parser.add_argument("--output", type=Path, required=True, help="new placement-check JSON path")
    parser.add_argument("--kicad-cli", default="kicad-cli", help="trusted executable override")
    args = parser.parse_args(argv)
    try:
        output = args.output.parent.resolve() / args.output.name
        require_new_path(output)
        layout = load_layout(args.layout) if args.layout is not None else reference_layout()
        receipt = check_placement(layout, args.kicad_cli)
        write_new_text(output, json.dumps(receipt, indent=2) + "\n",
                       temporary_prefix=".circuforge-kicad-drc-")
        print(receipt["status"])
        return {"passed": 0, "findings": 1, "blocked": 2}[receipt["status"]]
    except subprocess.CalledProcessError as exc:
        print(f"KiCad exited {exc.returncode}: {exc.stderr.strip()}", file=sys.stderr)
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(str(exc), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
