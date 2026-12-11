"""Assemble a Windows handoff from a built wheel and accepted release inputs."""

import argparse
from email.parser import BytesParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PureWindowsPath
import re
from stat import S_ISLNK
import sys
import tomllib
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

from circuforge.artifacts import require_new_path, write_new_bytes

from check_secrets import findings


PROJECT = "rc-lowpass-kicad-project.zip"
PARITY = "project-reference-parity.json"
BOARD = "rc-lowpass.kicad_pcb"
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
SHA256 = re.compile(r"[a-f0-9]{64}")


def archive_files(data: bytes) -> dict[str, bytes]:
    files = {}
    seen = set()
    with ZipFile(BytesIO(data)) as archive:
        for member in archive.infolist():
            name = member.orig_filename.rstrip("/")
            parts = name.split("/")
            normalized = name.casefold()
            if (normalized in seen or S_ISLNK(member.external_attr >> 16)
                    or any(part in {"", ".", ".."} or part.endswith((" ", "."))
                           or PureWindowsPath(part).is_reserved() for part in parts)
                    or re.search(r'[\\:*?"<>|\x00-\x1f]', name)):
                raise ValueError(f"unsafe or duplicate ZIP member: {name!r}")
            seen.add(normalized)
            if not member.is_dir():
                files[name] = archive.read(member)
    return files


def read_predecessor(path: Path, expected_sha256: str) -> tuple[str, dict[str, bytes]]:
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected_sha256:
        raise ValueError("previous release does not match its expected SHA-256")
    files = archive_files(data)
    manifest = [line.split("  ", 1) for line in files.pop("CHECKSUMS.sha256").decode().splitlines()]
    expected = {name: digest for digest, name in manifest}
    actual = {name: sha256(content).hexdigest() for name, content in files.items()}
    if len(expected) != len(manifest) or expected != actual:
        raise ValueError("previous release checksum manifest does not match its files")
    version = json.loads(files["VERIFICATION.json"])["version"]
    if not VERSION.fullmatch(version):
        raise ValueError("previous release must have a three-part numeric version")
    return version, files


def source_and_wheel(source: bytes, files: dict[str, bytes],
                     wheel_path: Path) -> tuple[str, str, tuple[int, ...], bytes, int]:
    with ZipFile(BytesIO(source)) as archive:
        commit = archive.comment.decode("ascii")
        date = archive.getinfo("pyproject.toml").date_time[:3]
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit):
        raise ValueError("source ZIP must come from git archive of a commit")
    project = tomllib.loads(files["pyproject.toml"].decode())["project"]
    version = project["version"]
    if project["name"] != "circuforge" or not VERSION.fullmatch(version):
        raise ValueError("source project name or version is invalid")
    wheel_name = f"circuforge-{version}-py3-none-any.whl"
    if wheel_path.name != wheel_name:
        raise ValueError(f"expected wheel filename {wheel_name}")
    wheel = wheel_path.read_bytes()
    wheel_files = archive_files(wheel)
    metadata = BytesParser().parsebytes(wheel_files[f"circuforge-{version}.dist-info/METADATA"])
    if metadata["Name"].lower() != "circuforge" or metadata["Version"] != version:
        raise ValueError("wheel metadata does not match the source version")
    runtime = {name: data for name, data in wheel_files.items() if name.startswith("circuforge/")}
    expected = {name.removeprefix("src/"): data for name, data in files.items()
                if name.startswith("src/circuforge/")}
    if not runtime or runtime != expected:
        raise ValueError("wheel runtime files differ from the committed source")
    check_contents(files)
    check_contents(wheel_files)
    return commit, version, (*date, 0, 0, 0), wheel, len(runtime)


def read_kicad_evidence(path: Path) -> tuple[bytes, bytes, str]:
    project = (path / PROJECT).read_bytes()
    files = archive_files(project)
    if files.keys() != {BOARD, "rc-lowpass.kicad_sch", "rc-lowpass.kicad_pro"}:
        raise ValueError("expected a linked three-file reference KiCad project")
    if re.search(rb"\(\s*(?:segment|via|zone)(?=[\s(])", files[BOARD]):
        raise ValueError("reference PCB must be unrouted")
    receipt = (path / PARITY).read_bytes()
    report = json.loads(receipt)
    version = report["kicad_version"]
    if (report["source"] != BOARD or not isinstance(version, str) or not VERSION.fullmatch(version)
            or report["schematic_parity"] != [] or len(report["unconnected_items"]) != 4
            or any(item["type"] != "lib_footprint_issues" for item in report["violations"])):
        raise ValueError("KiCad report must show zero parity findings and four expected opens")
    return project, receipt, version


def check_contents(files: dict[str, bytes]) -> None:
    for name, data in files.items():
        parts = name.casefold().split("/")
        if ({".git", ".env", ".aws", ".codex", "__pycache__"}.intersection(parts)
                or any(part.startswith(".env.") for part in parts)
                or PureWindowsPath(name).suffix.lower() in {".key", ".pem", ".pfx", ".raw"}
                or findings(data)):
            raise ValueError(f"excluded or credential-like release content: {name}")


def build(args: argparse.Namespace) -> dict:
    if args.output.suffix.lower() != ".zip":
        raise ValueError("choose a new .zip output filename")
    output = args.output.parent.resolve() / args.output.name
    require_new_path(output)
    source = args.source.read_bytes()
    source_files = archive_files(source)
    commit, version, stamp, wheel, runtime_count = source_and_wheel(source, source_files, args.wheel)
    project, parity, kicad_version = read_kicad_evidence(args.kicad_evidence)
    proof = {
        "version": version, "source": commit, "python": "3.12",
    }
    if args.previous_release is None:
        quickstart = source_files["docs/WINDOWS_QUICKSTART.md"]
        files = {"examples/fixed-target.json": source_files["examples/fixed-target.json"]}
        proof["previous_release"] = None
    else:
        previous_version, old = read_predecessor(args.previous_release, args.previous_sha256)
        if tuple(map(int, version.split("."))) <= tuple(map(int, previous_version.split("."))):
            raise ValueError("source version must be newer than the previous release")
        guide = old["QUICKSTART.md"].decode().replace(previous_version, version)
        quickstart = guide.replace(
            "The board is unrouted. KiCad opens and edits the exported project.",
            "The board is unrouted. Exports from the same placement produce identical ZIPs.",
        ).encode()
        files = {name: data for name, data in old.items() if name.startswith(("examples/", "example-"))
                 or name in {"fixed-target.json", "constraints-tested.txt"}}
        proof["previous_release"] = {"version": previous_version, "sha256": args.previous_sha256}
    proof.update({
        "wheel_sha256": sha256(wheel).hexdigest(), "matching_runtime_files": runtime_count,
        "kicad_sample": {"sha256": sha256(project).hexdigest(), "run": args.kicad_run,
                         "version": kicad_version, "parity_findings": 0,
                         "expected_open_connections": 4, "routing": "unrouted"},
    })
    files.update({
        args.wheel.name: wheel, "CircuForge-source.zip": source, "QUICKSTART.md": quickstart,
        f"examples/{PROJECT}": project, "examples/rc-lowpass-kicad-parity.json": parity,
        "VERIFICATION.json": (json.dumps(proof, indent=2) + "\n").encode(),
    })
    check_contents(files)
    for name, data in files.items():
        if name.endswith(".zip"):
            check_contents(archive_files(data))
    count = len(files)
    files["CHECKSUMS.sha256"] = "".join(f"{sha256(raw).hexdigest()}  {name}\n"
                                         for name, raw in sorted(files.items())).encode()
    archive = BytesIO()
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
        for name, data in sorted(files.items()):
            info = ZipInfo(name, stamp)
            info.create_system = 0  # Preserve Windows ZIP metadata on every host.
            info.compress_type = ZIP_DEFLATED
            bundle.writestr(info, data)
    packed = archive.getvalue()
    if archive_files(packed) != files:
        raise ValueError("assembled ZIP does not preserve its input files")
    digest = sha256(packed).hexdigest()
    if args.expected_sha256 is not None and digest != args.expected_sha256:
        raise ValueError(f"assembled ZIP SHA-256 mismatch: {digest}")
    write_new_bytes(output, packed, temporary_prefix=".circuforge-handoff-")
    return {**proof, "archive": output.name, "archive_sha256": digest,
            "archive_size": len(packed), "verified_checksums": count}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="ZIP produced by git archive of the release commit")
    parser.add_argument("--wheel", type=Path, required=True, help="wheel built from that commit")
    parser.add_argument("--previous-release", type=Path, help="accepted predecessor Windows ZIP")
    parser.add_argument("--previous-sha256", help="SHA-256 of the supplied predecessor")
    parser.add_argument("--kicad-evidence", type=Path, required=True, help="extracted rc-lowpass-kicad workflow artifact")
    parser.add_argument("--kicad-run", type=int, required=True, help="GitHub Actions run ID for the evidence")
    parser.add_argument("--output", type=Path, required=True, help="new ZIP to write")
    parser.add_argument("--expected-sha256", help="require this output hash before publishing the ZIP")
    args = parser.parse_args(argv)
    if (args.previous_release is None) != (args.previous_sha256 is None):
        parser.error("--previous-release and --previous-sha256 must be supplied together")
    if any(value is not None and not SHA256.fullmatch(value) for value in (args.previous_sha256, args.expected_sha256)):
        parser.error("SHA-256 arguments must use 64 lowercase hexadecimal characters")
    if args.kicad_run < 1:
        parser.error("--kicad-run must be positive")
    try:
        print(json.dumps(build(args), indent=2))
    except (OSError, ValueError, BadZipFile, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        print(f"Windows handoff failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
