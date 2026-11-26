"""Actual single-call desktop jobs; independent raw export audits, no UI automation."""
from shutil import copytree
import time
from zipfile import BadZipFile, ZIP_BZIP2, ZipFile

import pytest

from circuforge.desktop.model import FormValues, RunController, build_request, execute_run
from circuforge.evaluation import design_acceptance
from circuforge.simulation.ngspice import SimulationError, executable_path


@pytest.mark.integration
@pytest.mark.parametrize("values,status", [(FormValues(), "passed"),
                                          (FormValues(topology="High-pass"), "passed"),
                                          (FormValues(mode="Simulate R/C"), "target_missed")])
def test_real_background_desktop_job_preserves_physics_status_and_evidence(tmp_path, values, status):
    try:
        executable = executable_path()
    except SimulationError as exc:
        pytest.skip(str(exc))
    controller = RunController()
    request = build_request(values)
    path = controller.start(request, tmp_path / "desktop runs", executable)
    deadline = time.monotonic() + 20
    event = None
    while event is None and time.monotonic() < deadline:
        event = controller.poll()
        time.sleep(.01)
    assert event is not None and event.error is None and not controller.busy
    assert event.result.status == status and event.result.simulator_calls == 1
    assert design_acceptance.audit_design(path, request) == event.result
    assert design_acceptance.read_saved_design(path) == event.result
    assert design_acceptance.read_saved_design_zip(path / "bundle.zip") == event.result
    assert (path / "bundle.zip").is_file() and (path / "response.png").is_file()


def test_missing_simulator_is_an_error_not_a_design_pass(tmp_path):
    controller = RunController()
    path = controller.start(build_request(FormValues()), tmp_path / "runs", str(tmp_path / "missing-ngspice.exe"))
    deadline = time.monotonic() + 5
    event = None
    while event is None and time.monotonic() < deadline:
        event = controller.poll()
        time.sleep(.01)
    assert event is not None and event.result is None and "unavailable" in event.error
    assert not path.exists()


@pytest.fixture(scope="module")
def measured_design(tmp_path_factory):
    try:
        executable = executable_path()
    except SimulationError as exc:
        pytest.skip(str(exc))
    folder = tmp_path_factory.mktemp("saved design") / "original"
    request = build_request(FormValues())
    return folder, execute_run(request, folder, executable)


@pytest.mark.integration
def test_saved_design_audits_recorded_environment_without_weakening_current_gate(measured_design, monkeypatch):
    folder, original = measured_design
    monkeypatch.setattr(design_acceptance, "environment", lambda: {"changed": True})
    with pytest.raises(ValueError, match="numerical environment"):
        design_acceptance.audit_design(folder, original.request)
    assert design_acceptance.read_saved_design(folder) == original


@pytest.mark.integration
@pytest.mark.parametrize("oversized", [False, True])
def test_saved_design_refuses_damaged_or_unbounded_evidence(measured_design, tmp_path, oversized):
    source, _ = measured_design
    folder = tmp_path / "damaged"
    copytree(source, folder)
    log = folder / "engine/evaluations/call-0001/stdout.log"
    if oversized:
        with log.open("wb") as stream:
            stream.truncate(design_acceptance.MAX_SAVED_FILE_BYTES + 1)
        message = "exceeds size limit"
    else:
        log.write_text("no AC data", encoding="utf-8")
        message = "expected .* AC points"
    with pytest.raises(ValueError, match=message):
        design_acceptance.read_saved_design(folder)


def test_saved_design_zip_rejects_an_unreadable_archive(tmp_path):
    bundle = tmp_path / "invalid.zip"
    bundle.write_bytes(b"empty design archive")
    with pytest.raises(BadZipFile):
        design_acceptance.read_saved_design_zip(bundle)


def test_saved_design_zip_rejects_an_oversized_archive(tmp_path):
    bundle = tmp_path / "oversized.zip"
    with bundle.open("wb") as stream:
        stream.truncate(design_acceptance.MAX_BUNDLE_BYTES + 1)
    with pytest.raises(ValueError, match="oversized ZIP"):
        design_acceptance.read_saved_design_zip(bundle)


def test_saved_design_zip_explains_missing_report(tmp_path):
    bundle = tmp_path / "partial.zip"
    with ZipFile(bundle, "w") as stream:
        stream.writestr("manifest.json", "{}")
    with pytest.raises(ValueError, match="missing design report or manifest"):
        design_acceptance.read_saved_design_zip(bundle)


def test_saved_design_zip_explains_unsupported_compression(tmp_path):
    bundle = tmp_path / "different-compression.zip"
    with ZipFile(bundle, "w", compression=ZIP_BZIP2) as stream:
        stream.writestr("manifest.json", "{}")
    with pytest.raises(ValueError, match="unsupported ZIP compression"):
        design_acceptance.read_saved_design_zip(bundle)
