"""Check validation of the portable comparison container."""
import json
import stat
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pytest

from circuforge.cli import main
from circuforge.evaluation.response_comparison import MAX_RESPONSE_REPORT_BYTES


@pytest.mark.parametrize("damage,error", [
    ("invalid", "Invalid response comparison ZIP"),
    ("extra", "two named design ZIPs"),
    ("missing", "two named design ZIPs"),
    ("duplicate", "two named design ZIPs"),
    ("symlink", "Unsupported response bundle entry"),
    ("compressed", "Unsupported response bundle entry"),
    ("oversized", "Unsupported response bundle entry"),
    ("bad-design", "invalid saved design evidence"),
])
def test_verify_rejects_malformed_portable_bundles(tmp_path, capsys, damage, error):
    bundle = tmp_path / "comparison.zip"
    if damage == "invalid":
        bundle.write_bytes(b"not a zip")
    else:
        report = {"status": "comparison_written", "response_fingerprints": {
            "encoding": "frequency-gain-phase-f64le-v1",
            "design_a_sha256": "a" * 64, "design_b_sha256": "b" * 64,
        }}
        entries = [("comparison.json", json.dumps(report).encode()), ("design-a.zip", b"a"), ("design-b.zip", b"b")]
        if damage == "extra":
            entries.append(("../extra", b"bad"))
        elif damage == "missing":
            entries.pop()
        elif damage == "duplicate":
            entries[-1] = ("design-a.zip", b"b")
        elif damage == "oversized":
            entries[0] = ("comparison.json", b"x" * (MAX_RESPONSE_REPORT_BYTES + 1))
        with ZipFile(bundle, "w") as archive:
            for name, data in entries:
                entry = ZipInfo(name)
                if name == "design-b.zip" and damage == "symlink":
                    entry.create_system = 3
                    entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                if damage == "duplicate" and name in archive.namelist():
                    with pytest.warns(UserWarning, match="Duplicate name"):
                        archive.writestr(entry, data)
                else:
                    archive.writestr(entry, data, compress_type=ZIP_DEFLATED if damage == "compressed" else None)
    for args in (
        ["response-verify-bundle", "--bundle", str(bundle)],
        ["response-bundle-extract", "--bundle", str(bundle), "--design", "A", "--output", str(tmp_path / "design.zip")],
        ["response-bundle-export", "--bundle", str(bundle), "--format", "json", "--output", str(tmp_path / "comparison.json")],
    ):
        assert main(args) == 2
        result = capsys.readouterr()
        assert not result.out and error in json.loads(result.err)["error"]
    assert list(tmp_path.iterdir()) == [bundle]
