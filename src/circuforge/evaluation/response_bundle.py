"""Package and recheck a saved response comparison with its measured designs."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_STORED, ZipFile, ZipInfo

from circuforge.application import MAX_BUNDLE_BYTES
from circuforge.artifacts import require_new_path, write_new_bytes
from circuforge.evaluation.response_comparison import MAX_RESPONSE_REPORT_BYTES, verify_response_fingerprints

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


def _verify_members(files: dict[str, bytes]) -> dict:
    # Verify the exact bytes that will be written or those that arrived in the archive.
    with TemporaryDirectory(prefix="circuforge-response-bundle-") as directory:
        paths = []
        for name in _MEMBERS:
            path = Path(directory) / name
            path.write_bytes(files[name])
            paths.append(path)
        report, design_a, design_b = paths
        return verify_response_fingerprints(report, design_a, design_b, recompute=True)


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


def verify_response_bundle(bundle: Path) -> dict:
    """Recheck a portable comparison without extracting paths from its entries."""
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
    receipt = _verify_members(files)
    receipt.update(bundle=str(bundle), bundle_sha256=sha256(data).hexdigest())
    return receipt
