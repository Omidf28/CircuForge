from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import pytest


ROOT = Path(__file__).resolve().parents[2]


def write_zip(path, files, *, comment=b""):
    with ZipFile(path, "w") as bundle:
        bundle.comment = comment
        for name, data in files.items():
            bundle.writestr(name, data)


@pytest.fixture
def release(tmp_path):
    source = tmp_path / "source archive.zip"
    module = b'__version__ = "0.4.51"\n'
    write_zip(source, {
        "pyproject.toml": '[project]\nname = "circuforge"\nversion = "0.4.51"\n',
        "src/circuforge/__init__.py": module,
        "docs/WINDOWS_QUICKSTART.md": b"# Windows build\n",
        "examples/fixed-target.json": b'{"cutoff_hz": 1000}',
    }, comment=b"a" * 40)
    wheel = tmp_path / "circuforge-0.4.51-py3-none-any.whl"
    wheel_files = {
        "circuforge/__init__.py": module,
        "circuforge-0.4.51.dist-info/METADATA": "Name: circuforge\nVersion: 0.4.51\n",
    }
    write_zip(wheel, wheel_files)
    previous = tmp_path / "previous.zip"
    previous_files = {
        "QUICKSTART.md": b"# CircuForge 0.4.50\n",
        "VERIFICATION.json": b'{"version": "0.4.50"}',
        "examples/rc-board-layout.json": b'{"layout": "example"}',
    }
    previous_files["CHECKSUMS.sha256"] = "".join(f"{sha256(data).hexdigest()}  {name}\n"
                                                  for name, data in previous_files.items())
    write_zip(previous, previous_files)
    native = tmp_path / "native evidence"
    native.mkdir()
    project = native / "rc-lowpass-kicad-project.zip"
    project_files = {"rc-lowpass.kicad_pcb": "(kicad_pcb)", "rc-lowpass.kicad_sch": "(kicad_sch)",
                     "rc-lowpass.kicad_pro": "{}"}
    write_zip(project, project_files)
    parity = native / "project-reference-parity.json"
    report = {"kicad_version": "9.0.9", "source": "rc-lowpass.kicad_pcb", "schematic_parity": [],
              "unconnected_items": [{}, {}, {}, {}], "violations": []}
    parity.write_text(json.dumps(report), encoding="utf-8")
    return (source, wheel, wheel_files, previous, previous_files, native, project, project_files, parity, report)


def run_handoff(release, output, *options, with_previous=True):
    source, wheel, _, previous, _, native, *_ = release
    previous_args = []
    if with_previous:
        previous_args = ["--previous-release", str(previous),
                         "--previous-sha256", sha256(previous.read_bytes()).hexdigest()]
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/build_windows_handoff.py"),
         "--source", str(source), "--wheel", str(wheel), "--kicad-evidence", str(native),
         "--kicad-run", "123", "--output", str(output), *previous_args, *options],
        cwd=output.parent, env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True, text=True, timeout=15,
    )


def test_ci_handoff_uses_committed_inputs_without_a_predecessor(release, tmp_path):
    output = tmp_path / "ci.zip"
    rejected = run_handoff(release, output, "--previous-sha256", "a" * 64, with_previous=False)
    assert rejected.returncode == 2 and "must be supplied together" in rejected.stderr
    assert not output.exists()
    result = run_handoff(release, output, with_previous=False)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["previous_release"] is None
    with ZipFile(output) as archive:
        assert archive.read("QUICKSTART.md") == b"# Windows build\n"
        assert archive.read("examples/fixed-target.json") == b'{"cutoff_hz": 1000}'
        assert "examples/rc-board-layout.json" not in archive.namelist()


def test_handoff_repeatability_and_output_protection(release, tmp_path):
    first, second = tmp_path / "first handoff.zip", tmp_path / "other.zip"
    result = run_handoff(release, first)
    assert result.returncode == 0, result.stderr
    original = first.read_bytes()
    digest = sha256(original).hexdigest()
    assert json.loads(result.stdout)["archive_sha256"] == digest
    repeated = run_handoff(release, second, "--expected-sha256", digest)
    assert repeated.returncode == 0, repeated.stderr
    assert second.read_bytes() == original
    assert run_handoff(release, first).returncode == 2
    assert first.read_bytes() == original
    rejected = tmp_path / "rejected.zip"
    assert run_handoff(release, rejected, "--expected-sha256", "f" * 64).returncode == 2
    assert not rejected.exists()
    with ZipFile(first) as bundle:
        assert bundle.read("QUICKSTART.md") == b"# CircuForge 0.4.51\n"
        assert bundle.read("examples/rc-board-layout.json") == b'{"layout": "example"}'


@pytest.mark.parametrize(("issue", "message"), [
    ("wheel", "runtime files differ"),
    ("checksums", "checksum manifest does not match"),
    ("parity", "zero parity findings"),
    ("routing", "must be unrouted"),
    ("alias", "unsafe or duplicate ZIP member"),
])
def test_handoff_rejects_inconsistent_inputs(release, tmp_path, issue, message):
    _, wheel, wheel_files, previous, previous_files, _, project, project_files, parity, report = release
    if issue == "wheel":
        write_zip(wheel, {**wheel_files, "circuforge/__init__.py": b"changed"})
    elif issue == "checksums":
        write_zip(previous, {**previous_files, "QUICKSTART.md": b"changed"})
    elif issue == "parity":
        parity.write_text(json.dumps({**report, "schematic_parity": [{"type": "net_conflict"}]}), encoding="utf-8")
    elif issue == "routing":
        write_zip(project, {**project_files, "rc-lowpass.kicad_pcb": "(kicad_pcb (segment (net 1)))"})
    else:
        write_zip(project, {**project_files, "RC-LOWPASS.KICAD_PCB": "alias"})
    output = tmp_path / "invalid.zip"
    result = run_handoff(release, output)
    assert result.returncode == 2 and message in result.stderr
    assert not output.exists()
