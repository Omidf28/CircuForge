"""Export the reference RC schematic or verify its connectivity using KiCad CLI."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from circuforge.artifacts import require_new_path, write_new_text
from circuforge.domain.component_registry import read_passive_registry
from circuforge.synthesis.kicad_rc import export_reference_rc

_VALUES = {"R1": "1k", "C1": "100n", "J1": "Signal ports"}
_NETS = {
    "VIN": {"J1.1", "R1.1"},
    "VOUT": {"J1.2", "R1.2", "C1.1"},
    "GND": {"J1.3", "C1.2"},
}
_LIMIT = 256 * 1024


def _read_bounded(path: Path) -> bytes:
    with path.open("rb") as stream:
        data = stream.read(_LIMIT + 1)
    if len(data) > _LIMIT:
        raise ValueError(f"{path.name} exceeds the reference schematic size limit")
    return data


def audit_netlist(data: bytes) -> dict:
    root = ElementTree.fromstring(data)
    if root.tag != "export" or root.find("components") is None or root.find("nets") is None:
        raise ValueError("Expected a KiCad XML netlist")
    components = {}
    for component in root.findall("./components/comp"):
        ref = component.attrib["ref"]
        if ref in components:
            raise ValueError(f"Duplicate component in netlist: {ref}")
        components[ref] = component.findtext("value")
    nets = {}
    seen = set()
    for net in root.findall("./nets/net"):
        name = net.attrib["name"].removeprefix("/")
        if name in nets:
            raise ValueError(f"Duplicate net in netlist: {name}")
        pins = set()
        for node in net.findall("node"):
            pin = f"{node.attrib['ref']}.{node.attrib['pin']}"
            if pin in seen:
                raise ValueError(f"Duplicate pin in netlist: {pin}")
            pins.add(pin)
            seen.add(pin)
        nets[name] = pins
    expected = {key: sorted(pins) for key, pins in _NETS.items()}
    actual = {key: sorted(pins) for key, pins in nets.items()}
    return {"status": "passed" if components == _VALUES and nets == _NETS else "mismatch",
            "expected_values": _VALUES, "actual_values": components,
            "expected_nets": expected, "actual_nets": actual}


def verify_schematic(schematic: Path, cli: str) -> dict:
    data = _read_bounded(schematic)
    executable = shutil.which(cli)
    if executable is None:
        return {"status": "blocked", "reason": "kicad-cli unavailable"}
    if Path(executable).name.lower() not in {"kicad-cli", "kicad-cli.exe"}:
        raise ValueError("Specify a kicad-cli executable")
    executable = str(Path(executable).resolve())
    with TemporaryDirectory(prefix="circuforge-kicad-check-") as workdir:
        work = Path(workdir)
        snapshot = work / schematic.name
        snapshot.write_bytes(data)
        env = {**os.environ, "KICAD_CONFIG_HOME": str(work / "config")}
        options = dict(cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=30, check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        version = subprocess.run([executable, "version"], **options).stdout.strip()
        command = ["sch", "export", "netlist", "--format", "kicadxml", "--output",
                   "reference.xml", str(snapshot)]
        result = subprocess.run([executable, *command], **options)
        netlist = _read_bounded(work / "reference.xml")
        proof = audit_netlist(netlist)
        proof.update(kicad_version=version, kicad_args=[*command[:-1], schematic.name], diagnostics=result.stderr,
                     schematic_sha256=sha256(data).hexdigest(),
                     netlist_sha256=sha256(netlist).hexdigest(), netlist_xml=netlist.decode("utf-8"))
    return proof


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    export = actions.add_parser("export")
    export.add_argument("--registry", type=Path, required=True)
    export.add_argument("--output", type=Path, required=True)
    verify = actions.add_parser("verify")
    verify.add_argument("--schematic", type=Path, required=True)
    verify.add_argument("--output", type=Path, required=True, help="new verification JSON path")
    verify.add_argument("--kicad-cli", default="kicad-cli", help="trusted executable override")
    args = parser.parse_args(argv)
    try:
        output = args.output.parent.resolve() / args.output.name
        require_new_path(output)
        if args.action == "export":
            registry, _ = read_passive_registry(args.registry)
            export_reference_rc(registry, output)
            print(output)
            return 0
        proof = verify_schematic(args.schematic, args.kicad_cli)
        write_new_text(output, json.dumps(proof, indent=2) + "\n",
                       temporary_prefix=".circuforge-kicad-")
        print(proof["status"])
        return 0 if proof["status"] == "passed" else 1
    except subprocess.CalledProcessError as exc:
        print(f"KiCad exited {exc.returncode}: {exc.stderr.strip()}", file=sys.stderr)
    except (OSError, ValueError, KeyError, ElementTree.ParseError, subprocess.TimeoutExpired) as exc:
        print(str(exc), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
