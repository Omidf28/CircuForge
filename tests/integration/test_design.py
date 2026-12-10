"""Measured export/ASGI checks; the acceptance walkthrough also uses real HTTP."""
import asyncio
import csv
import json
from pathlib import Path
import shutil
import zipfile

import httpx
import pytest

from circuforge.api import create_app
from circuforge.application import load_request
from circuforge.application import run_design
from circuforge.cli import main
from circuforge.contracts import DesignResult
from circuforge.contracts import DesignRequest
from circuforge.evaluation.acceptance import AcceptanceError
from circuforge.evaluation.design_acceptance import audit_design, compare_interfaces, extract_bundle
from circuforge.evaluation.response_bundle import read_response_bundle_design
from circuforge.simulation.ngspice import SimulationError, executable_path
from circuforge.simulation.ngspice import Ngspice

REPO = Path(__file__).resolve().parents[2]
CASES = ("design-lowpass", "design-optimization", "design-target-miss")


@pytest.fixture(scope="module")
def real_designs(tmp_path_factory):
    try:
        executable_path()
    except SimulationError as exc:
        pytest.skip(str(exc))
    root = tmp_path_factory.mktemp("design-real")
    scratch = root / "scratch"
    scratch.mkdir()
    app = create_app(temporary_root=scratch)
    for name in CASES:
        source = REPO / "examples" / (name + ".json")
        output = root / name
        code = main(["design", "--request", str(source), "--output", str(output / "cli")])
        assert code == (1 if name == "design-target-miss" else 0)

        async def requests():
            transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 50000))
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                payload = json.loads(source.read_text(encoding="utf-8"))
                return await client.post("/v1/designs", json=payload), await client.post("/v1/designs/export", json=payload)

        data, archive = asyncio.run(requests())
        assert data.status_code == archive.status_code == 200
        (output / "api.json").write_text(data.text, encoding="utf-8")
        (output / "api.zip").write_bytes(archive.content)
        extract_bundle(output / "api.zip", output / "api")
        assert not list(scratch.iterdir())
    return root


@pytest.mark.integration
def test_cli_api_and_downloaded_raw_exports_match(real_designs):
    for name in CASES:
        request = load_request(REPO / "examples" / (name + ".json"))
        root = real_designs / name
        cli = audit_design(root / "cli", request)
        archive = audit_design(root / "api", request)
        api = DesignResult.model_validate_json((root / "api.json").read_bytes())
        compare_interfaces(cli, api, archive)
        assert cli.simulator_calls == (1 if name == "design-lowpass" else 4)
        assert cli.status == ("target_missed" if name == "design-target-miss" else "passed")


@pytest.mark.integration
@pytest.mark.parametrize("output_format", ["csv", "png"])
def test_response_export_uses_saved_measurement_and_never_replaces_output(real_designs, tmp_path, capsys, output_format):
    for name, expected_status in (("design-lowpass", "passed"), ("design-target-miss", "target_missed")):
        saved = real_designs / name / "cli"
        archived = saved / "bundle.zip"
        expected = (saved / f"response.{output_format}").read_bytes()
        samples = len((saved / "response.csv").read_bytes().splitlines()) - 1
        for source, suffix in ((saved, "folder"), (archived, "zip")):
            output = tmp_path / f"{name} {suffix}.{output_format}"
            args = ["--ngspice", str(tmp_path / "missing-ngspice"), "response-export",
                    "--design", str(source), "--output", str(output)]
            if output_format == "png":
                args.extend(["--format", "png"])
            assert main(args) == 0
            captured = capsys.readouterr()
            assert not captured.err
            assert json.loads(captured.out) == {
                "status": "response_written", "output": str(output), "samples": samples,
                "measured_status": expected_status, "new_simulator_calls": 0,
            }
            assert output.read_bytes() == expected
            assert main(args) == 2
            captured = capsys.readouterr()
            assert not captured.out and "already exists" in json.loads(captured.err)["error"]
            assert output.read_bytes() == expected

    bad_archive = tmp_path / "damaged.zip"
    bad_archive.write_bytes(b"not a ZIP")
    output = tmp_path / f"must not be created.{output_format}"
    assert main(["response-export", "--design", str(bad_archive), "--output", str(output), "--format", output_format]) == 2
    captured = capsys.readouterr()
    assert not captured.out and json.loads(captured.err)["status"] == "invalid_input_or_artifact"
    assert not output.exists() and not list(tmp_path.glob(".circuforge-response-*.tmp"))


@pytest.mark.integration
def test_response_comparison_preserves_samples_and_measured_status(real_designs, tmp_path, capsys, monkeypatch):
    from matplotlib.figure import Figure
    from PIL import Image

    a = real_designs / "design-lowpass/cli"
    b = real_designs / "design-target-miss/cli"
    recorded = [DesignResult.model_validate_json((folder / "report.json").read_bytes()) for folder in (a, b)]
    output = tmp_path / "A and B.png"
    args = ["--ngspice", str(tmp_path / "missing-ngspice"), "response-compare",
            "--design-a", str(a), "--design-b", str(b / "bundle.zip"), "--output", str(output)]
    original_save = Figure.savefig

    def check_series(figure, *args, **kwargs):
        for axis, attribute in zip(figure.axes, ("gain_db", "phase_deg"), strict=True):
            for index, measurement in enumerate(recorded):
                trace, marker = axis.lines[2 * index:2 * index + 2]
                assert tuple(trace.get_xdata()) == measurement.waveform.frequency_hz
                assert tuple(trace.get_ydata()) == getattr(measurement.waveform, attribute)
                assert tuple(marker.get_xdata()) == (measurement.best.measured_cutoff_hz,) * 2
        return original_save(figure, *args, **kwargs)

    monkeypatch.setattr(Figure, "savefig", check_series)
    assert main(args) == 0
    captured = capsys.readouterr()
    assert not captured.err
    report = json.loads(captured.out)
    assert report["status"] == "comparison_written" and report["new_simulator_calls"] == 0
    assert "difference_assessment" not in report and "difference_samples" not in report
    assert report["output"] == str(output)
    assert report["overlap_hz"] == {"minimum": 1., "maximum": 1e6}
    assert report["design_a"]["measured_status"] == "passed" and report["design_a"]["topology"] == "rc_lowpass"
    assert report["design_b"]["measured_status"] == "target_missed" and report["design_b"]["topology"] == "rc_highpass"
    assert report["cutoff_delta_hz_b_minus_a"] == recorded[1].best.measured_cutoff_hz - recorded[0].best.measured_cutoff_hz
    with Image.open(output) as chart:
        assert chart.format == "PNG" and chart.size == (1400, 980)
        chart.verify()
    original = output.read_bytes()
    assert main(args) == 2
    assert "already exists" in json.loads(capsys.readouterr().err)["error"]
    assert output.read_bytes() == original

    damaged = tmp_path / "damaged.zip"
    damaged.write_bytes(b"invalid ZIP")
    absent = tmp_path / "absent.png"
    assert main(["response-compare", "--design-a", str(a), "--design-b", str(damaged), "--output", str(absent)]) == 2
    captured = capsys.readouterr()
    assert not captured.out and json.loads(captured.err)["error"].startswith("Design B:")
    assert not absent.exists() and not list(tmp_path.glob(".circuforge-response-compare-*.tmp"))

    difference = tmp_path / "A and B.csv"
    csv_args = [*args[:-1], str(difference), "--format", "csv"]
    assert main(csv_args) == 0
    csv_report = json.loads(capsys.readouterr().out)
    assert csv_report["new_simulator_calls"] == 0 and csv_report["design_b"] == report["design_b"]
    assert csv_report["difference_interpolation"] == "linear_in_log_frequency"
    assert csv_report["difference_grid"] == "union_of_recorded_frequencies_in_overlap"
    with difference.open(encoding="utf-8", newline="") as stream:
        data = list(csv.DictReader(stream))
    assert len(data) == csv_report["difference_samples"] == len(recorded[0].waveform.frequency_hz)
    left, right = (m.waveform for m in recorded)
    for index, row in enumerate(data):
        assert float(row["frequency_hz"]) == left.frequency_hz[index] == right.frequency_hz[index]
        assert float(row["gain_a_db"]) == left.gain_db[index]
        assert float(row["gain_b_db"]) == right.gain_db[index]
        assert float(row["gain_delta_db_b_minus_a"]) == right.gain_db[index] - left.gain_db[index]
        assert float(row["phase_delta_deg_b_minus_a"]) == right.phase_deg[index] - left.phase_deg[index]
    original_csv = difference.read_bytes()
    assert main(csv_args) == 2
    assert "already exists" in json.loads(capsys.readouterr().err)["error"]
    assert difference.read_bytes() == original_csv

    def check_differences(figure, *args, **kwargs):
        for axis, key in zip(figure.axes, ("gain_delta_db_b_minus_a", "phase_delta_deg_b_minus_a"), strict=True):
            zero, trace = axis.lines
            assert tuple(zero.get_ydata()) == (0, 0)
            assert tuple(trace.get_xdata()) == tuple(float(row["frequency_hz"]) for row in data)
            assert tuple(trace.get_ydata()) == tuple(float(row[key]) for row in data)
        return original_save(figure, *args, **kwargs)

    monkeypatch.setattr(Figure, "savefig", check_differences)
    chart_path = tmp_path / "A and B differences.png"
    chart_args = [*args[:-1], str(chart_path), "--format", "difference-png",
                  "--max-gain-difference-db", "0", "--max-phase-difference-deg", "180"]
    assert main(chart_args) == 0
    plot_report = json.loads(capsys.readouterr().out)
    assert plot_report["difference_samples"] == len(data) and plot_report["new_simulator_calls"] == 0
    for metric, column in (("gain_db", "gain_delta_db_b_minus_a"), ("phase_deg", "phase_delta_deg_b_minus_a")):
        peak = max(data, key=lambda row: abs(float(row[column])))
        assert plot_report["difference_peaks"][metric] == {
            "frequency_hz": float(peak["frequency_hz"]), "delta": float(peak[column])}
    with Image.open(chart_path) as chart:
        assert chart.format == "PNG" and chart.size == (1400, 980)
        chart.verify()
    assert plot_report["difference_assessment"] == {
        "status": "outside_limits",
        "metrics": {
            "gain_db": {"limit": 0., "peak": plot_report["difference_peaks"]["gain_db"], "within_limit": False},
            "phase_deg": {"limit": 180., "peak": plot_report["difference_peaks"]["phase_deg"], "within_limit": True},
        },
    }


@pytest.mark.integration
def test_portable_response_comparison_round_trip(real_designs, tmp_path, capsys):
    from hashlib import sha256

    left = real_designs / "design-lowpass/cli/bundle.zip"
    right = real_designs / "design-target-miss/cli/bundle.zip"
    report, bundle, other = (tmp_path / name for name in ("comparison.json", "portable.zip", "repeat.zip"))
    no_simulator = ["--ngspice", str(tmp_path / "absent-ngspice")]
    pair = ["--design-a", str(left), "--design-b", str(right)]
    assert main([*no_simulator, "response-compare", *pair, "--format", "json", "--output", str(report)]) == 0
    capsys.readouterr()
    pack = [*no_simulator, "response-bundle", *pair, "--report", str(report), "--output"]
    assert main([*pack, str(bundle)]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["status"] == "comparison_matches" and receipt["new_simulator_calls"] == 0
    assert receipt["bundle_sha256"] == sha256(bundle.read_bytes()).hexdigest()
    with zipfile.ZipFile(bundle) as archive:
        assert archive.namelist() == ["comparison.json", "design-a.zip", "design-b.zip"]
        members = {name: archive.read(name) for name in archive.namelist()}
    assert members == {"comparison.json": report.read_bytes(), "design-a.zip": left.read_bytes(),
                       "design-b.zip": right.read_bytes()}
    assert main([*pack, str(other)]) == 0 and other.read_bytes() == bundle.read_bytes()
    capsys.readouterr()
    assert main([*pack, str(bundle)]) == 2
    assert "already exists" in json.loads(capsys.readouterr().err)["error"]
    assert bundle.read_bytes() == other.read_bytes()

    verify = [*no_simulator, "response-verify-bundle", "--bundle", str(bundle)]
    assert main(verify) == 0 and json.loads(capsys.readouterr().out) == receipt
    assert main([*verify, "--details"]) == 0
    details = json.loads(capsys.readouterr().out)
    original_report = json.loads(members["comparison.json"])
    expected = {key: value for key, value in original_report.items()
                if key not in {"status", "output", "response_fingerprints"}}
    assert details == {**receipt, "comparison": expected}
    for role, source in (("A", left), ("B", right)):
        saved = DesignResult.model_validate_json((source.parent / "report.json").read_bytes())
        assert read_response_bundle_design(bundle, role) == saved
        output = tmp_path / f"extracted-{role}.zip"
        extract = [*no_simulator, "response-bundle-extract", "--bundle", str(bundle), "--design", role,
                   "--output", str(output)]
        assert main(extract) == 0
        extracted = json.loads(capsys.readouterr().out)
        assert output.read_bytes() == source.read_bytes()
        assert extracted == {**receipt, "design": role, "output": str(output),
                             "design_sha256": sha256(source.read_bytes()).hexdigest()}
        assert main(extract) == 2
        assert "already exists" in json.loads(capsys.readouterr().err)["error"]
        assert output.read_bytes() == source.read_bytes()
    edited = json.loads(members["comparison.json"])
    edited["difference_samples"] += 1
    report.write_text(json.dumps(edited), encoding="utf-8")
    failed = tmp_path / "must not be written.zip"
    assert main([*pack, str(failed)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "comparison_mismatch" and not failed.exists()
    assert result["mismatched_fields"] == ["difference_samples"]

    altered = tmp_path / "altered bundle.zip"
    with zipfile.ZipFile(altered, "w") as archive:
        for name, data in {**members, "comparison.json": report.read_bytes()}.items():
            archive.writestr(name, data)
    assert main([*no_simulator, "response-verify-bundle", "--bundle", str(altered), "--details"]) == 1
    mismatch = json.loads(capsys.readouterr().out)
    assert mismatch["mismatched_fields"] == ["difference_samples"] and "comparison" not in mismatch
    assert main([*no_simulator, "response-bundle-extract", "--bundle", str(altered), "--design", "B",
                 "--output", str(failed)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "comparison_mismatch" and "output" not in result and not failed.exists()
    for output_format in ("csv", "json", "html"):
        failed_export = tmp_path / f"must not be exported.{output_format}"
        assert main([*no_simulator, "response-bundle-export", "--bundle", str(altered), "--format", output_format,
                     "--output", str(failed_export)]) == 1
        result = json.loads(capsys.readouterr().out)
        assert result["status"] == "comparison_mismatch" and "export" not in result and not failed_export.exists()
    with pytest.raises(ValueError, match="results differ from the archived report"):
        read_response_bundle_design(altered, "A")


@pytest.mark.integration
def test_export_directly_from_response_bundle_reuses_band_and_limits(real_designs, tmp_path, capsys):
    left = real_designs / "design-lowpass/cli/bundle.zip"
    right = real_designs / "design-target-miss/cli/bundle.zip"
    report, bundle = tmp_path / "comparison.json", tmp_path / "received.zip"
    no_simulator = ["--ngspice", str(tmp_path / "absent-ngspice")]
    pair = ["--design-a", str(left), "--design-b", str(right)]
    settings = ["--frequency-band-hz", "1000.1", "1000.2", "--max-phase-difference-deg", "0"]
    compare = [*no_simulator, "response-compare", *pair, *settings]
    assert main([*compare, "--format", "json", "--output", str(report)]) == 0
    saved = json.loads(capsys.readouterr().out)
    assert saved["difference_samples"] == 2 and saved["difference_assessment"]["status"] == "outside_limits"
    assert main([*no_simulator, "response-bundle", *pair, "--report", str(report), "--output", str(bundle)]) == 0
    verified = json.loads(capsys.readouterr().out)
    bundle_bytes = bundle.read_bytes()

    for output_format, suffix in (("csv", ".csv"), ("png", ".png"), ("difference-png", ".png")):
        direct = tmp_path / f"direct-{output_format}{suffix}"
        output = tmp_path / f"received-{output_format}{suffix}"
        assert main([*compare, "--format", output_format, "--output", str(direct)]) == 0
        expected = json.loads(capsys.readouterr().out)
        format_args = [] if output_format == "png" else ["--format", output_format]
        export = [*no_simulator, "response-bundle-export", "--bundle", str(bundle), "--output", str(output), *format_args]
        assert main(export) == 0
        receipts = json.loads(capsys.readouterr().out)
        assert receipts == {**verified, "export": {**expected, "format": output_format, "output": str(output)}}
        expected_bytes = direct.read_bytes()
        assert output.read_bytes() == expected_bytes
        assert main(export) == 2
        assert "already exists" in json.loads(capsys.readouterr().err)["error"]
        assert output.read_bytes() == expected_bytes

    from base64 import b64decode
    import re

    output = tmp_path / "standalone report.html"
    export = [*no_simulator, "response-bundle-export", "--bundle", str(bundle), "--format", "html", "--output", str(output)]
    assert main(export) == 0
    result = json.loads(capsys.readouterr().out)
    assert result == {**verified, "export": {
        **{key: value for key, value in saved.items() if key != "response_fingerprints"},
        "format": "html", "output": str(output),
    }}
    html = output.read_text(encoding="utf-8")
    assert "Outside difference limits" in html and "<dt>Aligned samples</dt><dd>2</dd>" in html
    assert "1000.1–1000.2 Hz" in html and verified["bundle_sha256"] in html
    assert str(report) not in html and str(left) not in html and str(right) not in html
    images = re.findall(r'<img src="data:image/png;base64,([^"]+)"', html)
    assert [b64decode(data, validate=True) for data in images] == [
        (tmp_path / "direct-png.png").read_bytes(),
        (tmp_path / "direct-difference-png.png").read_bytes(),
    ]
    assert main(export) == 2
    assert "already exists" in json.loads(capsys.readouterr().err)["error"]
    assert output.read_text(encoding="utf-8") == html
    assert bundle.read_bytes() == bundle_bytes


@pytest.mark.integration
def test_bundle_csv_sub_band_reuses_measurements_and_recorded_limits(real_designs, tmp_path, capsys):
    from circuforge.evaluation.response_bundle import load_response_bundle_plot
    from circuforge.evaluation.response_comparison import summarize_comparison_band

    left = real_designs / "design-lowpass/cli/bundle.zip"
    right = real_designs / "design-target-miss/cli/bundle.zip"
    report, bundle = tmp_path / "comparison.json", tmp_path / "received.zip"
    offline = ["--ngspice", str(tmp_path / "absent-ngspice")]
    pair = ["--design-a", str(left), "--design-b", str(right)]
    limits = ["--max-phase-difference-deg", "0"]
    compare = [*offline, "response-compare", *pair, *limits]
    assert main([*compare, "--frequency-band-hz", "1000", "2000", "--format", "json", "--output", str(report)]) == 0
    capsys.readouterr()
    assert main([*offline, "response-bundle", *pair, "--report", str(report), "--output", str(bundle)]) == 0
    verified = json.loads(capsys.readouterr().out)
    archive = bundle.read_bytes()

    reference, output = tmp_path / "reference.csv", tmp_path / "sub-band.csv"
    bounds = ["--frequency-band-hz", "1150.3", "1560.7"]
    assert main([*compare, *bounds, "--format", "csv", "--output", str(reference)]) == 0
    control = json.loads(capsys.readouterr().out)
    export = [*offline, "response-bundle-export", "--bundle", str(bundle)]
    selected = [*export, *bounds, "--format", "csv", "--output", str(output)]
    assert main(selected) == 0
    proof = json.loads(capsys.readouterr().out)
    assert proof == {**verified, "export": {**control, "format": "csv", "output": str(output)}}
    data = output.read_bytes()
    assert data == reference.read_bytes()
    rows = list(csv.DictReader(data.decode("utf-8").splitlines()))
    assert len(rows) == control["difference_samples"] > 2
    assert [float(rows[index]["frequency_hz"]) for index in (0, -1)] == [1150.3, 1560.7]
    assert control["difference_assessment"]["status"] == "outside_limits"
    assert control["difference_assessment"]["metrics"]["phase_deg"]["limit"] == 0
    receipt, plot = load_response_bundle_plot(bundle)
    assert receipt["status"] == "comparison_matches" and plot is not None
    assert main([*compare, *bounds, "--format", "json", "--output", str(tmp_path / "sub-band.json")]) == 0
    direct = json.loads(capsys.readouterr().out)
    summary = summarize_comparison_band(plot, frequency_band_hz=(1150.3, 1560.7))
    assert summary == {key: value for key, value in direct.items()
                       if key not in {"status", "output", "response_fingerprints"}}
    report_output = tmp_path / "exported summary.json"
    json_args = [*export, *bounds, "--format", "json", "--output", str(report_output)]
    assert main(json_args) == 0
    expected_report = {**direct, "output": str(report_output)}
    assert json.loads(report_output.read_bytes()) == expected_report
    assert json.loads(capsys.readouterr().out) == {**verified, "export": {"format": "json", **expected_report}}
    data_json = report_output.read_bytes()
    assert main(json_args) == 2
    assert "already exists" in json.loads(capsys.readouterr().err)["error"]
    assert report_output.read_bytes() == data_json
    derived = tmp_path / "derived.zip"
    assert main([*offline, "response-bundle", *pair, "--report", str(report_output), "--output", str(derived)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "comparison_matches"
    for metric, column in (("gain_db", "gain_delta_db_b_minus_a"), ("phase_deg", "phase_delta_deg_b_minus_a")):
        peak = max(rows, key=lambda row: abs(float(row[column])))
        assert summary["difference_peaks"][metric] == {
            "frequency_hz": float(peak["frequency_hz"]), "delta": float(peak[column]),
        }
    with pytest.raises(ValueError, match="within the verified comparison range"):
        summarize_comparison_band(plot, frequency_band_hz=(999, 1300))
    assert main(selected) == 2
    assert "already exists" in json.loads(capsys.readouterr().err)["error"]
    assert output.read_bytes() == data

    for options, message in (
        (["--format", "csv", "--frequency-band-hz", "999", "1500"], "within the verified comparison range"),
        (["--format", "csv", "--frequency-band-hz", "1600", "1500"], "finite bounds"),
        (["--format", "csv", "--frequency-band-hz", "nan", "1500"], "finite bounds"),
        (["--format", "json", "--frequency-band-hz", "999", "1500"], "within the verified comparison range"),
        (["--format", "png", *bounds], "requires CSV or JSON output"),
    ):
        refused = tmp_path / "must not exist.csv"
        assert main([*export, *options, "--output", str(refused)]) == 2
        assert message in json.loads(capsys.readouterr().err)["error"]
        assert not refused.exists()
    assert bundle.read_bytes() == archive


@pytest.mark.integration
def test_bundled_json_export_keeps_original_bytes_for_reverification(real_designs, tmp_path, capsys):
    from hashlib import sha256

    left = real_designs / "design-lowpass/cli/bundle.zip"
    right = real_designs / "design-target-miss/cli/bundle.zip"
    report, bundle, output = (tmp_path / name for name in ("comparison.json", "received.zip", "original report.json"))
    offline = ["--ngspice", str(tmp_path / "absent-ngspice")]
    pair = ["--design-a", str(left), "--design-b", str(right)]
    assert main([*offline, "response-compare", *pair, "--format", "json", "--output", str(report),
                 "--frequency-band-hz", "1000.1", "1000.2", "--max-phase-difference-deg", "0"]) == 0
    saved = json.loads(capsys.readouterr().out)
    archived = "\ufeff" + json.dumps(saved, indent=4).replace("\n", "\r\n") + "\r\n"
    original = archived.encode("utf-8")
    report.write_bytes(original)
    pack = [*offline, "response-bundle", *pair, "--report"]
    assert main([*pack, str(report), "--output", str(bundle)]) == 0
    verified = json.loads(capsys.readouterr().out)
    bundle_bytes = bundle.read_bytes()

    export = [*offline, "response-bundle-export", "--bundle", str(bundle), "--format", "json", "--output", str(output)]
    assert main(export) == 0
    assert output.read_bytes() == original
    assert json.loads(capsys.readouterr().out) == {
        **verified,
        "export": {
            "format": "json", "status": "comparison_written", "output": str(output), "new_simulator_calls": 0,
            "report_sha256": sha256(original).hexdigest(), "comparison_band_hz": saved["comparison_band_hz"],
            "difference_assessment": saved["difference_assessment"], "difference_samples": saved["difference_samples"],
        },
    }
    assert main(export) == 2
    assert "already exists" in json.loads(capsys.readouterr().err)["error"]
    assert output.read_bytes() == original
    assert main([*offline, "response-verify", *pair, "--report", str(output), "--recompute"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "comparison_matches"
    repeat = tmp_path / "repacked.zip"
    assert main([*pack, str(output), "--output", str(repeat)]) == 0
    assert repeat.read_bytes() == bundle.read_bytes() == bundle_bytes


@pytest.mark.integration
def test_response_comparison_band_limits_csv_and_both_charts(real_designs, tmp_path, capsys, monkeypatch):
    from matplotlib.figure import Figure

    a = real_designs / "design-lowpass/cli"
    b = real_designs / "design-target-miss/cli/bundle.zip"
    args = ["--ngspice", str(tmp_path / "missing-ngspice"), "response-compare",
            "--design-a", str(a), "--design-b", str(b)]
    lower, upper = 1000.1, 1000.2
    bounded = [*args, "--frequency-band-hz", str(lower), str(upper), "--max-phase-difference-deg", "180"]
    output = tmp_path / "band.csv"
    assert main([*bounded, "--format", "csv", "--output", str(output)]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["comparison_band_hz"] == {"minimum": lower, "maximum": upper}
    assert receipt["overlap_hz"] == {"minimum": 1., "maximum": 1e6}
    assert receipt["difference_samples"] == 2 and receipt["new_simulator_calls"] == 0
    assert receipt["difference_grid"] == "union_of_recorded_frequencies_and_band_endpoints"
    assert receipt["difference_assessment"]["status"] == "within_limits"
    with output.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [float(row["frequency_hz"]) for row in rows] == [lower, upper]

    saved = Figure.savefig

    def check_chart(figure, *args, **kwargs):
        assert all(axis.get_xlim() == (lower, upper) for axis in figure.axes)
        for axis in figure.axes:
            assert any(tuple(line.get_xdata()) == (lower, upper) for line in axis.lines)
        return saved(figure, *args, **kwargs)

    monkeypatch.setattr(Figure, "savefig", check_chart)
    for fmt in ("png", "difference-png"):
        chart = tmp_path / f"band-{fmt}.png"
        assert main([*bounded, "--format", fmt, "--output", str(chart)]) == 0
        report = json.loads(capsys.readouterr().out)
        assert report["difference_assessment"] == receipt["difference_assessment"]
        assert chart.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    summary = tmp_path / "band report.json"
    summary_args = [*bounded, "--format", "json", "--output", str(summary)]
    assert main([*summary_args, "--require-within-limits"]) == 0
    captured = capsys.readouterr()
    saved_summary = summary.read_bytes()
    report = json.loads(saved_summary)
    assert not captured.err and report == json.loads(captured.out)
    assert report["comparison_band_hz"] == receipt["comparison_band_hz"]
    assert report["difference_assessment"] == receipt["difference_assessment"]
    fingerprints = report["response_fingerprints"]
    assert fingerprints["encoding"] == "frequency-gain-phase-f64le-v1"
    assert fingerprints["design_a_sha256"] != fingerprints["design_b_sha256"]
    for metric, column in (("gain_db", "gain_delta_db_b_minus_a"), ("phase_deg", "phase_delta_deg_b_minus_a")):
        peak = max(rows, key=lambda row: abs(float(row[column])))
        assert report["difference_peaks"][metric] == {
            "frequency_hz": float(peak["frequency_hz"]), "delta": float(peak[column]),
        }
    assert main([*summary_args, "--require-within-limits"]) == 2
    assert "already exists" in json.loads(capsys.readouterr().err)["error"]
    assert summary.read_bytes() == saved_summary

    strict = tmp_path / "outside limit.json"
    assert main([*args, "--format", "json", "--output", str(strict), "--frequency-band-hz", str(lower), str(upper),
                 "--max-gain-difference-db", "0", "--max-phase-difference-deg", "180",
                 "--require-within-limits"]) == 1
    captured = capsys.readouterr()
    report = json.loads(strict.read_bytes())
    assert not captured.err and report == json.loads(captured.out)
    assessment = report["difference_assessment"]
    assert assessment["status"] == "outside_limits"
    assert assessment["metrics"]["gain_db"]["within_limit"] is False
    assert assessment["metrics"]["phase_deg"]["within_limit"] is True
    assert report["response_fingerprints"] == fingerprints

    verify = ["--ngspice", str(tmp_path / "missing-ngspice"), "response-verify", "--report", str(summary)]
    for left, right, code, matches in ((a, b, 0, (True, True)), (b, a, 1, (False, False)),
                                       (a, a, 1, (True, False))):
        assert main([*verify, "--design-a", str(left), "--design-b", str(right)]) == code
        captured = capsys.readouterr()
        result = json.loads(captured.out)
        assert not captured.err and result["new_simulator_calls"] == 0
        assert result["status"] == ("responses_match" if code == 0 else "response_mismatch")
        for slot, match in zip(("design_a", "design_b"), matches, strict=True):
            check = result[slot]
            assert check["matches"] is match and check["expected_sha256"] == fingerprints[f"{slot}_sha256"]
            assert (check["actual_sha256"] == check["expected_sha256"]) is match
    assert summary.read_bytes() == saved_summary

    replay = ["response-verify", "--recompute", "--design-a", str(a), "--design-b", str(b)]
    for saved in (summary, strict):
        assert main([*replay, "--report", str(saved)]) == 0
        receipt = json.loads(capsys.readouterr().out)
        assert receipt["status"] == "comparison_matches"
        assert receipt["mismatched_fields"] == [] and receipt["new_simulator_calls"] == 0
        assert "differences" not in receipt
    assert main([*verify, "--recompute", "--design-a", str(b), "--design-b", str(a)]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "response_mismatch"

    changed = json.loads(saved_summary)
    changed["output"] = str(tmp_path / "must not be opened.json")
    changed["extra_metadata"] = {"note": "not part of the comparison"}
    changed["difference_peaks"]["gain_db"]["delta"] += 0.001
    changed["difference_assessment"]["status"] = "outside_limits"
    changed["difference_assessment"]["metrics"]["phase_deg"]["within_limit"] = 1
    changed["difference_samples"] += 1
    changed["new_simulator_calls"] = False
    del changed["cutoff_delta_hz_b_minus_a"]
    edited = tmp_path / "edited comparison.json"
    edited.write_text(json.dumps(changed), encoding="utf-8")
    assert main([*replay, "--report", str(edited)]) == 1
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["status"] == "comparison_mismatch"
    assert receipt["design_a"]["matches"] and receipt["design_b"]["matches"]
    assert set(receipt["mismatched_fields"]) == {
        "cutoff_delta_hz_b_minus_a", "new_simulator_calls", "difference_samples",
        "difference_assessment", "difference_peaks",
    }
    original = json.loads(saved_summary)
    assert receipt["differences"] == [
        {"path": ["cutoff_delta_hz_b_minus_a"], "reason": "missing",
         "recomputed": original["cutoff_delta_hz_b_minus_a"]},
        {"path": ["new_simulator_calls"], "reason": "changed", "recorded": False, "recomputed": 0},
        {"path": ["difference_samples"], "reason": "changed",
         "recorded": changed["difference_samples"], "recomputed": original["difference_samples"]},
        {"path": ["difference_assessment", "status"], "reason": "changed",
         "recorded": "outside_limits", "recomputed": "within_limits"},
        {"path": ["difference_assessment", "metrics", "phase_deg", "within_limit"], "reason": "changed",
         "recorded": 1, "recomputed": True},
        {"path": ["difference_peaks", "gain_db", "delta"], "reason": "changed",
         "recorded": changed["difference_peaks"]["gain_db"]["delta"],
         "recomputed": original["difference_peaks"]["gain_db"]["delta"]},
    ]
    assert json.loads(edited.read_text(encoding="utf-8")) == changed
    assert summary.read_bytes() == saved_summary
    assert not (tmp_path / "must not be opened.json").exists()

    corrected = tmp_path / "recomputed band report.json"
    edited_before = edited.read_bytes()
    assert main([*replay, "--report", str(edited), "--write-recomputed-report", str(corrected)]) == 1
    assert json.loads(capsys.readouterr().out) == {**receipt, "recomputed_report": str(corrected)}
    assert json.loads(corrected.read_bytes()) == {**original, "output": str(corrected)}
    assert main([*replay, "--report", str(corrected)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "comparison_matches"

    for existing in (edited, corrected):
        before = existing.read_bytes()
        assert main([*replay, "--report", str(edited), "--write-recomputed-report", str(existing)]) == 2
        captured = capsys.readouterr()
        assert not captured.out and "already exists" in json.loads(captured.err)["error"]
        assert existing.read_bytes() == before
    assert edited.read_bytes() == edited_before

    rejected = tmp_path / "swapped report.json"
    assert main([*verify, "--recompute", "--design-a", str(b), "--design-b", str(a),
                 "--write-recomputed-report", str(rejected)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "response_mismatch" and "recomputed_report" not in result
    assert not rejected.exists()

    copied = tmp_path / "recomputed outside limits.json"
    assert main([*replay, "--report", str(strict), "--write-recomputed-report", str(copied)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "comparison_matches" and result["recomputed_report"] == str(copied)
    assert json.loads(copied.read_bytes()) == {**json.loads(strict.read_bytes()), "output": str(copied)}

    full = tmp_path / "full fingerprint report.json"
    assert main([*args, "--format", "json", "--output", str(full)]) == 0
    assert json.loads(capsys.readouterr().out)["response_fingerprints"] == fingerprints

    for low, high in (("0.5", "10"), ("2e6", "3e6")):
        rejected = tmp_path / "out of coverage.csv"
        assert main([*args, "--frequency-band-hz", low, high, "--format", "csv", "--output", str(rejected)]) == 2
        captured = capsys.readouterr()
        assert not captured.out and not rejected.exists()
        assert "entire requested frequency band" in json.loads(captured.err)["error"]


@pytest.mark.integration
def test_response_comparison_reports_disjoint_sweeps(real_designs, tmp_path, capsys):
    request = DesignRequest.model_validate({
        "spec": {"cutoff_hz": 15915494.309, "max_evaluations": 1, "timeout_s": 2.0,
                 "sweep": {"start_hz": 2e6, "stop_hz": 1e8, "points_per_decade": 60}},
        "candidate": {"resistance_ohm": 100.0, "capacitance_f": 1e-10},
    })
    far_band = tmp_path / "far band"
    measurement = run_design(request, Ngspice(), far_band)
    assert measurement.status == "passed" and measurement.simulator_calls == 1
    a = real_designs / "design-lowpass/cli"
    output = tmp_path / "two disjoint sweeps.png"
    assert main(["response-compare", "--design-a", str(a), "--design-b", str(far_band), "--output", str(output)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["overlap_hz"] is None and report["new_simulator_calls"] == 0
    assert report["design_b"]["frequency_range_hz"]["minimum"] > report["design_a"]["frequency_range_hz"]["maximum"]
    assert report["design_a"]["samples"] != report["design_b"]["samples"]
    assert output.is_file()

    csv_output = output.with_suffix(".csv")
    assert main(["response-compare", "--design-a", str(a), "--design-b", str(far_band),
                 "--output", str(csv_output), "--format", "csv", "--max-gain-difference-db", "0"]) == 0
    csv_report = json.loads(capsys.readouterr().out)
    assert csv_report["overlap_hz"] is None and csv_report["difference_samples"] == 0
    assert csv_report["difference_assessment"] == {
        "status": "no_overlap", "metrics": {"gain_db": {"limit": 0., "peak": None, "within_limit": None}},
    }
    assert len(csv_output.read_text(encoding="utf-8").splitlines()) == 1

    required = tmp_path / "required disjoint.csv"
    assert main(["response-compare", "--design-a", str(a), "--design-b", str(far_band),
                 "--output", str(required), "--format", "csv", "--max-gain-difference-db", "0",
                 "--require-within-limits"]) == 1
    captured = capsys.readouterr()
    assert not captured.err and json.loads(captured.out)["difference_assessment"] == csv_report["difference_assessment"]
    assert required.read_bytes() == csv_output.read_bytes()

    difference = tmp_path / "disjoint difference.png"
    assert main(["response-compare", "--design-a", str(a), "--design-b", str(far_band),
                 "--output", str(difference), "--format", "difference-png"]) == 0
    png_report = json.loads(capsys.readouterr().out)
    assert png_report["overlap_hz"] is None and png_report["difference_samples"] == 0
    assert png_report["difference_peaks"] == {"gain_db": None, "phase_deg": None}
    assert difference.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    summary = tmp_path / "disjoint.json"
    assert main(["response-compare", "--design-a", str(a), "--design-b", str(far_band),
                 "--output", str(summary), "--format", "json"]) == 0
    report = json.loads(summary.read_bytes())
    assert report == json.loads(capsys.readouterr().out)
    assert report["overlap_hz"] is None and report["difference_samples"] == 0
    assert report["difference_peaks"] == {"gain_db": None, "phase_deg": None}
    assert "difference_assessment" not in report and report["new_simulator_calls"] == 0
    copied = tmp_path / "recomputed disjoint report.json"
    assert main(["response-verify", "--recompute", "--report", str(summary),
                 "--design-a", str(a), "--design-b", str(far_band), "--write-recomputed-report", str(copied)]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["status"] == "comparison_matches" and receipt["mismatched_fields"] == []
    assert json.loads(copied.read_bytes()) == {**report, "output": str(copied)}
    bundle = tmp_path / "disjoint comparison.zip"
    assert main(["response-bundle", "--report", str(summary), "--design-a", str(a / "bundle.zip"),
                 "--design-b", str(far_band / "bundle.zip"), "--output", str(bundle)]) == 0
    capsys.readouterr()
    assert main(["response-verify-bundle", "--bundle", str(bundle), "--details"]) == 0
    comparison = json.loads(capsys.readouterr().out)["comparison"]
    assert comparison["overlap_hz"] is None and comparison["difference_samples"] == 0
    assert comparison["difference_peaks"] == {"gain_db": None, "phase_deg": None}
    from circuforge.evaluation.response_bundle import load_response_bundle_plot

    checked, plot = load_response_bundle_plot(bundle)
    assert checked["status"] == "comparison_matches" and checked["comparison"] == comparison
    assert plot is not None and plot.band is None and plot.aligned is None
    assert len(plot.wave_a.frequency_hz) == comparison["design_a"]["samples"]
    assert len(plot.wave_b.frequency_hz) == comparison["design_b"]["samples"]
    output = tmp_path / "disjoint report.html"
    assert main(["response-bundle-export", "--bundle", str(bundle), "--format", "html", "--output", str(output)]) == 0
    assert json.loads(capsys.readouterr().out)["export"]["difference_samples"] == 0
    html = output.read_text(encoding="utf-8")
    assert "No shared frequency range" in html and "<dt>Aligned samples</dt><dd>0</dd>" in html
    assert html.count('<img src="data:image/png;base64,') == 1


@pytest.mark.integration
@pytest.mark.parametrize("damage", ["status", "waveform", "checksum", "selected_csv", "missing_chart", "zip"])
def test_corrupt_design_evidence_blocks_acceptance(real_designs, tmp_path, damage):
    source = real_designs / "design-target-miss/cli"
    root = tmp_path / "copy"
    shutil.copytree(source, root)
    path = root / "report.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    if damage == "status":
        report["status"] = "passed"
    elif damage == "waveform":
        report["waveform"]["transfer_real"][0] += .1
    elif damage == "checksum":
        p = root / "manifest.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        data["files"][0]["sha256"] = "wrong"
        p.write_text(json.dumps(data), encoding="utf-8")
    elif damage == "selected_csv":
        (root / "response.csv").write_text("unrelated data", encoding="utf-8")
    elif damage == "zip":
        with zipfile.ZipFile(root / "bundle.zip", "w") as stream:
            stream.writestr("unrelated.txt", "wrong export")
    else:
        (root / "response.png").unlink()
    path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(AcceptanceError):
        audit_design(root, load_request(REPO / "examples/design-target-miss.json"))


def test_archive_traversal_is_rejected_without_writing_outside(tmp_path):
    source = tmp_path / "malicious.zip"
    with zipfile.ZipFile(source, "w") as stream:
        stream.writestr("../outside.txt", "must never be extracted")
    with pytest.raises(AcceptanceError, match="unsafe"):
        extract_bundle(source, tmp_path / "destination")
    assert not (tmp_path / "outside.txt").exists() and not (tmp_path / "destination").exists()


@pytest.mark.integration
@pytest.mark.parametrize("method", ["random", "scipy"])
def test_other_declared_optimizer_methods_export_verified_real_history(tmp_path, method):
    try:
        executable_path()
    except SimulationError as exc:
        pytest.skip(str(exc))
    payload = json.loads((REPO / "examples/design-lowpass.json").read_text(encoding="utf-8"))
    payload.pop("candidate")
    payload["method"] = method
    payload["spec"]["max_evaluations"] = 2
    request = DesignRequest.model_validate(payload)
    output = tmp_path / "run"
    result = run_design(request, Ngspice(), output)
    audited = audit_design(output, request)
    assert audited == result and result.simulator_calls == 2 and result.failures == 0
