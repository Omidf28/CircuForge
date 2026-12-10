"""Package, verify, reopen and export archived response comparisons."""
from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from typing import Literal
from zipfile import BadZipFile, ZIP_STORED, ZipFile, ZipInfo

from circuforge.application import MAX_BUNDLE_BYTES
from circuforge.artifacts import require_new_path, write_new_bytes
from circuforge.contracts import DesignResult
from circuforge.evaluation.design_acceptance import read_measured_design
from circuforge.evaluation.response_comparison import (
    MAX_RESPONSE_REPORT_BYTES, ResponseComparisonPlot, comparison_report_settings, read_verified_response_plot,
    verify_response_fingerprints, write_comparison_band_csv, write_comparison_band_json, write_response_comparison,
)

_MEMBERS = {
    "comparison.json": MAX_RESPONSE_REPORT_BYTES,
    "design-a.zip": MAX_BUNDLE_BYTES,
    "design-b.zip": MAX_BUNDLE_BYTES,
}
# The outer ZIP stores the already compressed design archives without recompressing them.
_MAX_ARCHIVE_BYTES = sum(_MEMBERS.values()) + 16 * 1024


def _read_bounded(path: Path, limit: int, label: str) -> bytes:
    if not path.is_file():
        raise ValueError(f"{label} must be a file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{label} exceeds the supported size")
    return data


@contextmanager
def _snapshot_members(files: dict[str, bytes]) -> Iterator[tuple[Path, Path, Path]]:
    with TemporaryDirectory(prefix="circuforge-response-bundle-") as directory:
        root = Path(directory)
        for name in _MEMBERS:
            (root / name).write_bytes(files[name])
        yield root / "comparison.json", root / "design-a.zip", root / "design-b.zip"


def _verify_members(files: dict[str, bytes], *, include_comparison: bool = False) -> dict:
    # Verify the exact bytes that will be written or those that arrived in the archive.
    with _snapshot_members(files) as (report, design_a, design_b):
        return verify_response_fingerprints(report, design_a, design_b, recompute=True,
                                            include_comparison=include_comparison)


def write_response_bundle(report: Path, design_a: Path, design_b: Path, output: Path) -> dict:
    """Write a new portable ZIP when the measured designs reproduce the report."""
    require_new_path(output)
    files = {
        "comparison.json": _read_bounded(report, MAX_RESPONSE_REPORT_BYTES, "Comparison report"),
        "design-a.zip": _read_bounded(design_a, MAX_BUNDLE_BYTES, "Design A ZIP"),
        "design-b.zip": _read_bounded(design_b, MAX_BUNDLE_BYTES, "Design B ZIP"),
    }
    receipt = _verify_members(files)
    if receipt["status"] == "comparison_matches":
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            for name, data in files.items():
                archive.writestr(ZipInfo(name), data)
        data = buffer.getvalue()
        write_new_bytes(output, data, temporary_prefix=".circuforge-response-bundle-")
        receipt.update(bundle=str(output), bundle_sha256=sha256(data).hexdigest())
    return receipt


def _read_bundle(bundle: Path) -> tuple[dict[str, bytes], str]:
    data = _read_bounded(bundle, _MAX_ARCHIVE_BYTES, "Response comparison bundle")
    try:
        with ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) != len(_MEMBERS) or {member.filename for member in members} != _MEMBERS.keys():
                raise ValueError("Bundle requires one comparison JSON and the two named design ZIPs")
            for member in members:
                if (member.is_dir() or stat.S_ISLNK(member.external_attr >> 16)
                        or member.flag_bits & 1 or member.compress_type != ZIP_STORED
                        or not 0 < member.file_size == member.compress_size <= _MEMBERS[member.filename]):
                    raise ValueError(f"Unsupported response bundle entry: {member.filename}")
            files = {member.filename: archive.read(member) for member in members}
    except (BadZipFile, NotImplementedError) as exc:
        raise ValueError("Invalid response comparison ZIP") from exc
    return files, sha256(data).hexdigest()


def _audit_bundle(bundle: Path, *, include_comparison: bool = False) -> tuple[dict[str, bytes], dict]:
    files, digest = _read_bundle(bundle)
    receipt = _verify_members(files, include_comparison=include_comparison)
    receipt.update(bundle=str(bundle), bundle_sha256=digest)
    return files, receipt


def verify_response_bundle(bundle: Path, *, include_comparison: bool = False) -> dict:
    """Recheck a portable comparison and optionally return its verified results."""
    _, receipt = _audit_bundle(bundle, include_comparison=include_comparison)
    return receipt


def load_response_bundle_plot(bundle: Path) -> tuple[dict, ResponseComparisonPlot | None]:
    """Prepare the interactive plots from a verified portable comparison."""
    files, digest = _read_bundle(bundle)
    with _snapshot_members(files) as (report, design_a, design_b):
        receipt, plot = read_verified_response_plot(report, design_a, design_b)
    receipt.update(bundle=str(bundle), bundle_sha256=digest)
    return receipt, plot


def extract_response_bundle_design(bundle: Path, design: Literal["A", "B"], output: Path) -> dict:
    """Write the selected design archive after the whole comparison has been verified."""
    if design not in {"A", "B"}:
        raise ValueError("Choose design A or B from the comparison bundle")
    require_new_path(output)
    files, receipt = _audit_bundle(bundle)
    if receipt["status"] == "comparison_matches":
        data = files[f"design-{design.lower()}.zip"]
        write_new_bytes(output, data, temporary_prefix=".circuforge-bundled-design-")
        receipt.update(design=design, output=str(output), design_sha256=sha256(data).hexdigest())
    return receipt


def export_response_bundle_comparison(
    bundle: Path,
    output: Path,
    *,
    output_format: Literal["png", "csv", "difference-png", "json", "html"] = "png",
    frequency_band_hz: tuple[float, float] | None = None,
) -> dict:
    """Save the original report or render a verified comparison with its recorded settings."""
    if output_format not in {"png", "csv", "difference-png", "json", "html"}:
        raise ValueError("Choose PNG, CSV, difference PNG, JSON or HTML for the comparison")
    if frequency_band_hz is not None and output_format not in {"csv", "json"}:
        raise ValueError("A new frequency band requires CSV or JSON output")
    require_new_path(output)
    if frequency_band_hz is not None:
        receipt, plot = load_response_bundle_plot(bundle)
        if plot is not None:
            receipt.pop("comparison")
            writer = write_comparison_band_csv if output_format == "csv" else write_comparison_band_json
            export = writer(plot, output, frequency_band_hz=frequency_band_hz)
            receipt["export"] = {"format": output_format, **export}
        return receipt

    files, digest = _read_bundle(bundle)
    with _snapshot_members(files) as (report, design_a, design_b):
        receipt = verify_response_fingerprints(report, design_a, design_b, recompute=True,
                                               include_comparison=output_format == "html")
        if receipt["status"] == "comparison_matches":
            if output_format == "html":
                from circuforge.evaluation.response_report_html import write_bundle_response_html

                comparison = receipt.pop("comparison")
                write_bundle_response_html(design_a, design_b, output, comparison, digest)
                export = {"status": "comparison_written", "output": str(output), **comparison}
            elif output_format == "json":
                report_bytes = files["comparison.json"]
                archived = json.loads(report_bytes)
                export = {
                    "status": "comparison_written", "output": str(output), "new_simulator_calls": 0,
                    "report_sha256": sha256(report_bytes).hexdigest(),
                }
                for field in ("comparison_band_hz", "difference_assessment", "difference_samples"):
                    if field in archived:
                        export[field] = archived[field]
                write_new_bytes(output, report_bytes, temporary_prefix=".circuforge-bundled-report-")
            else:
                band, limits = comparison_report_settings(json.loads(files["comparison.json"]))
                export = write_response_comparison(
                    design_a, design_b, output, output_format=output_format, frequency_band_hz=band,
                    max_gain_difference_db=limits.get("gain_db"), max_phase_difference_deg=limits.get("phase_deg"),
                )
            receipt["export"] = {"format": output_format, **export}
    receipt.update(bundle=str(bundle), bundle_sha256=digest)
    return receipt


def read_response_bundle_design(bundle: Path, design: Literal["A", "B"]) -> DesignResult:
    """Return one audited design after verifying the complete comparison."""
    if design not in {"A", "B"}:
        raise ValueError("Choose design A or B from the comparison bundle")
    files, _ = _read_bundle(bundle)
    with _snapshot_members(files) as (report, design_a, design_b):
        selected = read_measured_design(design_a if design == "A" else design_b)
        left, right = (selected, design_b) if design == "A" else (design_a, selected)
        receipt = verify_response_fingerprints(report, left, right, recompute=True)
    if receipt["status"] == "response_mismatch":
        raise ValueError("The archived designs differ from the report fingerprints")
    if receipt["status"] != "comparison_matches":
        raise ValueError("The recalculated results differ from the archived report")
    return selected
