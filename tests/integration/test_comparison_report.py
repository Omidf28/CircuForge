"""Actual ngspice exports and CLI checks for the offline baseline report."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import errno
from hashlib import sha256
import json
import os
from pathlib import Path
from shutil import copytree
import subprocess
import sys
from threading import Barrier
from types import SimpleNamespace

import pytest

from circuforge import artifacts
from circuforge.cli import main
from circuforge.domain.specs import DesignSpec
from circuforge.evaluation import comparison_report
from circuforge.optimization.baselines import BaselineResult, compare, comparison_summary
from circuforge.simulation.ngspice import Ngspice, SimulationError


@pytest.fixture(scope="module")
def simulator():
    try:
        return Ngspice()
    except SimulationError as exc:
        pytest.skip(str(exc))


@pytest.fixture(scope="module")
def fixed_comparison(simulator, tmp_path_factory):
    source = Path(__file__).resolve().parents[2]
    spec = DesignSpec.model_validate_json((source / "examples/fixed-target.json").read_bytes())
    output = tmp_path_factory.mktemp("fixed comparison") / "run"
    compare(spec, simulator, seed=42, output=output)
    return output


def _render(comparison, output, capsys):
    # A deliberately missing executable proves this CLI route is offline.
    code = main(["--ngspice", str(output.parent / "missing.exe"), "comparison-report",
                 "--comparison", str(comparison), "--output", str(output)])
    return code, capsys.readouterr()


@pytest.mark.integration
def test_comparison_report_displays_three_raw_audited_candidates(fixed_comparison, tmp_path, capsys):
    before = {path: sha256(path.read_bytes()).hexdigest()
              for path in fixed_comparison.rglob("*") if path.is_file()}
    output = tmp_path / "baseline report.html"
    code, captured = _render(fixed_comparison, output, capsys)
    assert code == 0 and json.loads(captured.out)["status"] == "report_written"
    page = output.read_text(encoding="utf-8")
    assert page.count("Verified · target met") == 6
    assert page.count("<meter ") == 3
    assert "Actual simulator calls match across methods." in page
    assert all(f"{name} candidates (1)" in page for name in ("Random", "Grid", "SciPy"))
    assert "<script" not in page
    assert before == {path: sha256(path.read_bytes()).hexdigest()
                      for path in fixed_comparison.rglob("*") if path.is_file()}

    code, captured = _render(fixed_comparison, output, capsys)
    assert code == 2 and "output already exists" in captured.err
    assert output.read_text(encoding="utf-8") == page


@pytest.mark.integration
@pytest.mark.parametrize("tamper,reason", [
    ("summary", "differs from the method reports"),
    ("invalid_summary", "invalid JSON: comparison.json"),
    ("invalid_method", "invalid method report: grid/report.json"),
    ("raw", "CSV/raw output mismatch"),
    ("invalid_stdout", "grid/evaluations/call-0001/stdout.log: expected 601 AC points"),
    ("missing", "missing/unsafe evidence file"),
])
def test_comparison_report_rejects_incomplete_or_contradictory_evidence(
        fixed_comparison, tmp_path, capsys, tamper, reason):
    copied = tmp_path / "copied evidence"
    copytree(fixed_comparison, copied)
    if tamper == "summary":
        summary = copied / "comparison.json"
        payload = json.loads(summary.read_bytes())
        payload["matched_actual_calls"] = False
        summary.write_text(json.dumps(payload), encoding="utf-8")
    elif tamper == "invalid_summary":
        (copied / "comparison.json").write_text("{", encoding="utf-8")
    elif tamper == "invalid_method":
        (copied / "grid/report.json").write_text('{"history": "invalid"}', encoding="utf-8")
    elif tamper == "invalid_stdout":
        (copied / "grid/evaluations/call-0001/stdout.log").write_text("no AC data", encoding="utf-8")
    else:
        csv = copied / "grid/evaluations/call-0001/response.csv"
        if tamper == "missing":
            csv.unlink()
        else:
            lines = csv.read_text(encoding="utf-8").splitlines()
            values = lines[1].split(",")
            values[1] = "0"
            lines[1] = ",".join(values)
            csv.write_text("\n".join(lines) + "\n", encoding="utf-8")
    output = tmp_path / "must not exist.html"
    code, captured = _render(copied, output, capsys)
    assert code == 2 and reason in captured.err
    assert not output.exists()


def test_comparison_report_identifies_a_folder_without_a_comparison(tmp_path, capsys):
    output = tmp_path / "must not exist.html"
    code, captured = _render(tmp_path, output, capsys)
    assert code == 2
    assert json.loads(captured.err)["error"] == "missing/unsafe evidence file: comparison.json"
    assert not output.exists()


@pytest.fixture
def filesystem_without_hard_links(monkeypatch):
    def unavailable(*args):
        raise OSError(errno.EOPNOTSUPP, "controlled unsupported hard link")

    platform = SimpleNamespace(name="posix", path=os.path, fstat=os.fstat, link=unavailable)
    monkeypatch.setattr(artifacts, "os", platform)


@pytest.mark.integration
@pytest.mark.parametrize("when", ["write", "close"])
def test_comparison_report_can_retry_after_partial_output(
        fixed_comparison, tmp_path, capsys, monkeypatch, when, filesystem_without_hard_links):
    output = tmp_path / "retry.html"
    original_open = Path.open

    class PartialWrite:
        def __init__(self, stream):
            self.stream = stream

        def fileno(self):
            return self.stream.fileno()

        def write(self, text):
            self.stream.write(text[:32])
            raise OSError("controlled write failure")

    @contextmanager
    def faulty_open(path, *args, **kwargs):
        with original_open(path, *args, **kwargs) as stream:
            yield PartialWrite(stream) if when == "write" else stream
        if when == "close":
            raise OSError("controlled close failure")

    with monkeypatch.context() as fault:
        fault.setattr(Path, "open", lambda path, *args, **kwargs: (
            faulty_open(path, *args, **kwargs) if path == output else original_open(path, *args, **kwargs)
        ))
        code, captured = _render(fixed_comparison, output, capsys)
    assert code == 2 and f"controlled {when} failure" in captured.err
    assert not output.exists()
    assert not list(tmp_path.glob(".circuforge-report-*.tmp"))

    code, _ = _render(fixed_comparison, output, capsys)
    assert code == 0 and output.read_bytes().endswith(b"</html>\n")


@pytest.mark.integration
def test_comparison_report_keeps_a_replacement_after_write_failure(
        fixed_comparison, tmp_path, capsys, monkeypatch, filesystem_without_hard_links):
    output = tmp_path / "shared.html"
    abandoned = tmp_path / "moved.html"
    original_open = Path.open

    @contextmanager
    def replaced_open(path, *args, **kwargs):
        with original_open(path, *args, **kwargs) as stream:
            yield stream
        path.rename(abandoned)
        with original_open(path, "x", encoding="utf-8") as replacement:
            replacement.write("existing report from another writer")
        raise OSError("controlled close failure after replacement")

    with monkeypatch.context() as fault:
        fault.setattr(Path, "open", lambda path, *args, **kwargs: (
            replaced_open(path, *args, **kwargs) if path == output else original_open(path, *args, **kwargs)
        ))
        code, captured = _render(fixed_comparison, output, capsys)
    assert code == 2 and "controlled close failure" in captured.err
    assert output.read_text(encoding="utf-8") == "existing report from another writer"


@pytest.mark.integration
def test_comparison_report_concurrent_writers_keep_one_complete_output(fixed_comparison, tmp_path, monkeypatch):
    expected = tmp_path / "expected.html"
    output = tmp_path / "shared.html"
    comparison_report.write_comparison_report(fixed_comparison, expected)
    ready = Barrier(2, timeout=10)
    render = comparison_report._render

    def synchronized_render(runs):
        page = render(runs)
        ready.wait()
        return page

    def write():
        try:
            comparison_report.write_comparison_report(fixed_comparison, output)
        except FileExistsError:
            return "already exists"
        return "written"

    monkeypatch.setattr(comparison_report, "_render", synchronized_render)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: write(), range(2)))
    assert sorted(results) == ["already exists", "written"]
    assert output.read_bytes() == expected.read_bytes()
    assert not list(tmp_path.glob(".circuforge-report-*.tmp"))


@pytest.mark.integration
@pytest.mark.parametrize("when", ["writing", "publishing"])
def test_comparison_report_process_exit_before_publication_leaves_name_free(fixed_comparison, tmp_path, when):
    output = tmp_path / "report.html"
    source = Path(__file__).resolve().parents[2] / "src"
    worker = """
import os
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])
from circuforge import artifacts
from circuforge.evaluation import comparison_report

def stop_before_publish(staged, output, page):
    assert staged.read_text(encoding='utf-8') == page
    os._exit(71)

def stop_during_write(*args, **kwargs):
    with temporary_file(*args, **kwargs) as stream:
        stream.write('partial report')
        stream.flush()
        os._exit(71)

if sys.argv[4] == 'writing':
    temporary_file = artifacts.NamedTemporaryFile
    artifacts.NamedTemporaryFile = stop_during_write
else:
    artifacts._publish_text = stop_before_publish
comparison_report.write_comparison_report(Path(sys.argv[2]), Path(sys.argv[3]))
"""
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", worker, str(source), str(fixed_comparison), str(output), when],
        capture_output=True, timeout=30, check=False,
    )
    assert result.returncode == 71, result.stderr.decode(errors="replace")
    assert not output.exists()
    staged, = tmp_path.glob(".circuforge-report-*.tmp")
    comparison_report.write_comparison_report(fixed_comparison, output)
    assert output.read_bytes().endswith(b"</html>\n")
    expected = b"partial report" if when == "writing" else output.read_bytes()
    assert staged.read_bytes() == expected


@pytest.fixture(scope="module")
def unmeasurable_comparison(simulator, tmp_path_factory):
    spec = DesignSpec(cutoff_hz=1500.0, max_evaluations=1,
                      resistance_ohm={"minimum": 1000.0, "maximum": 20000.0},
                      capacitance_f={"minimum": 1e-7, "maximum": 1e-7},
                      sweep={"start_hz": 1000.0, "stop_hz": 10000.0, "points_per_decade": 50})
    root = tmp_path_factory.mktemp("unmeasurable comparison") / "run"
    runs = compare(spec, simulator, seed=42, output=root)
    assert runs[1].best is None and runs[1].history[0].failure_type == "cutoff_unmeasurable"
    return root


@pytest.mark.integration
def test_comparison_report_explains_unmeasured_candidates_and_escapes_recorded_text(
        unmeasurable_comparison, tmp_path, capsys):
    root = tmp_path / "recorded failure"
    copytree(unmeasurable_comparison, root)

    # Deliberate display fixture. Binding the two records does not make their
    # free-form diagnostic text trustworthy HTML.
    note = '<img src="https://example.invalid" onerror="alert(1)">'
    method_report = root / "grid/report.json"
    per_call_report = root / "grid/evaluations/call-0001/evaluation.json"
    method = json.loads(method_report.read_bytes())
    per_call = json.loads(per_call_report.read_bytes())
    method["history"][0]["reason"] += " " + note
    per_call["reason"] = method["history"][0]["reason"]
    method_report.write_text(json.dumps(method), encoding="utf-8")
    per_call_report.write_text(json.dumps(per_call), encoding="utf-8")

    output = tmp_path / "diagnostics.html"
    code, _ = _render(root, output, capsys)
    assert code == 0
    page = output.read_text(encoding="utf-8")
    assert "No verified candidate" in page and "Unverified" in page
    assert "&lt;img" in page and note not in page
    assert page.count("<meter ") == sum(
        json.loads((root / name / "report.json").read_bytes())["best"] is not None
        for name in ("random", "grid", "scipy")
    )


@pytest.mark.integration
@pytest.mark.parametrize("damage,message", [
    ("reason", "failed-call record differs"),
    ("returncode", "failed-call return code"),
    ("netlist", "failed-call netlist"),
    ("missing_log", "missing/unsafe evidence file"),
])
def test_comparison_report_rejects_detached_failure_evidence(
        unmeasurable_comparison, tmp_path, capsys, damage, message):
    root = tmp_path / "copied failure"
    copytree(unmeasurable_comparison, root)
    call = root / "grid/evaluations/call-0001"
    if damage == "reason":
        report = root / "grid/report.json"
        data = json.loads(report.read_bytes())
        data["history"][0]["reason"] = "replacement not present in the per-call evidence"
        report.write_text(json.dumps(data), encoding="utf-8")
    elif damage == "returncode":
        report = call / "evaluation.json"
        data = json.loads(report.read_bytes())
        data["returncode"] = 23
        report.write_text(json.dumps(data), encoding="utf-8")
    elif damage == "netlist":
        (call / "circuit.cir").write_text("different saved netlist", encoding="ascii")
    else:
        (call / "stdout.log").unlink()
    output = tmp_path / "must not exist.html"
    code, captured = _render(root, output, capsys)
    assert code == 2 and message in captured.err
    assert not output.exists()


def test_comparison_report_retains_launch_failure_without_response_csv(tmp_path, capsys):
    class FailedLaunch:
        info = SimpleNamespace(version="ngspice controlled failure fixture", executable="fixture.exe")

        def simulate(self, spec, candidate):
            raise SimulationError("launch_error", "controlled launch failure")

    comparison = tmp_path / "failed launch"
    reports = compare(DesignSpec(max_evaluations=1), FailedLaunch(), seed=42, output=comparison)
    assert all(run.simulator_calls == run.failures == 1 for run in reports)
    assert not list(comparison.rglob("response.csv"))

    output = tmp_path / "launch failures.html"
    code, _ = _render(comparison, output, capsys)
    assert code == 0
    page = output.read_text(encoding="utf-8")
    assert page.count("controlled launch failure") == 3
    assert "<meter " not in page


@pytest.mark.integration
def test_compare_html_keeps_exit_one_and_renders_recorded_failures(
        simulator, unmeasurable_comparison, tmp_path, capsys):
    spec = tmp_path / "spec.json"
    grid = json.loads((unmeasurable_comparison / "grid/report.json").read_bytes())
    spec.write_text(json.dumps(grid["spec"]), encoding="utf-8")
    output = tmp_path / "new comparison"
    code = main(["--ngspice", simulator.info.executable, "compare", "--spec", str(spec),
                 "--seed", "42", "--output", str(output), "--html"])
    assert code == 1
    summary = json.loads(capsys.readouterr().out)
    assert sum(row["simulator_calls"] for row in summary["results"]) == 3
    integrated = Path(summary["report_html"])
    assert integrated == output / "comparison.html"
    assert b"<td>Unverified</td>" in integrated.read_bytes()
    replay = tmp_path / "replay.html"
    code, _ = _render(output, replay, capsys)
    assert code == 0 and integrated.read_bytes() == replay.read_bytes()


@pytest.mark.integration
def test_compare_html_reports_export_error_but_retains_simulator_evidence(
        simulator, tmp_path, capsys, monkeypatch):
    def broken_report(*args):
        raise OSError("controlled HTML write error")

    monkeypatch.setattr("circuforge.evaluation.comparison_report.write_comparison_report", broken_report)
    spec = Path(__file__).resolve().parents[2] / "examples/fixed-target.json"
    output = tmp_path / "comparison"
    code = main(["--ngspice", simulator.info.executable, "compare", "--spec", str(spec),
                 "--output", str(output), "--html"])
    assert code == 2
    captured = capsys.readouterr()
    assert json.loads(captured.err)["error"] == "controlled HTML write error"
    assert not captured.out and not (output / "comparison.html").exists()
    summary = json.loads((output / "comparison.json").read_bytes())
    assert [row["simulator_calls"] for row in summary["results"]] == [1, 1, 1]
    assert len(list(output.rglob("response.csv"))) == 3


@pytest.mark.integration
def test_comparison_report_warns_when_actual_call_counts_differ(
        fixed_comparison, tmp_path, capsys):
    root = tmp_path / "unequal calls"
    copytree(fixed_comparison, root)
    runs = [BaselineResult.model_validate_json((root / method / "report.json").read_bytes())
            for method in ("random", "grid", "scipy")]
    # Model a method that stopped before submitting any simulator work.
    grid = runs[1].model_copy(update={"history": (), "simulator_calls": 0, "proposals": 0,
                                      "best": None, "converged": False, "stop_reason": "interrupted"})
    runs[1] = grid
    (root / "grid/report.json").write_text(grid.model_dump_json(), encoding="utf-8")
    (root / "comparison.json").write_text(json.dumps(comparison_summary(runs)), encoding="utf-8")

    output = tmp_path / "unequal.html"
    code, _ = _render(root, output, capsys)
    assert code == 0
    page = output.read_text(encoding="utf-8")
    assert "Actual simulator calls differ." in page and "No verified candidate" in page
    assert page.count("<meter ") == 2
