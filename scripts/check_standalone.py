"""Exercise a trusted local setup in an isolated directory without opening windows."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile


def package_transfer(folder: Path, setup: Path, report: dict) -> Path:
    """Publish a checked installer, transfer guide and both file generations together."""
    from circuforge.portable import load_project

    root = Path(__file__).resolve().parents[1]
    version = report["version"]
    if (setup.name != f"CircuForge-{version}-x64-preview-Setup.exe"
            or checked_digest(setup) != report["sha256"]):
        raise ValueError("Installer differs from verification receipt")
    samples = {root / "examples" / name: count for name, count in (
        ("portable-ladder.cforge", 0), ("portable-history.cforge", 3), ("compare-pcb.cforge", 4))}
    members = [setup, setup.with_suffix(".exe.sha256"), root / "docs/QUICKSTART_FA.html", *samples]
    name = f"CircuForge-{version}-transfer.zip"
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / name
    sidecar = output.with_suffix(".zip.sha256")
    if output.exists() or sidecar.exists():
        raise FileExistsError("Choose a new transfer directory")
    with tempfile.TemporaryDirectory(dir=folder) as directory:
        stage = Path(directory) / name
        with ZipFile(stage, "x") as archive:
            for item in members:
                archive.write(item, item.name, compress_type=ZIP_STORED if item == setup else ZIP_DEFLATED)
        with ZipFile(stage) as archive:
            if archive.namelist() != [item.name for item in members]:
                raise ValueError("Transfer ZIP member mismatch")
            for item in members:
                with archive.open(item.name) as archived, item.open("rb") as original:
                    digest = hashlib.file_digest(archived, "sha256").hexdigest()
                    if (digest != hashlib.file_digest(original, "sha256").hexdigest()
                            or (item == setup and digest != report["sha256"])):
                        raise ValueError(f"Transfer ZIP content mismatch for {item.name}")
            for item, revisions in samples.items():
                copy = Path(directory) / item.name
                copy.write_bytes(archive.read(item.name))
                project = load_project(copy)
                if (len(project.history) != revisions or not project.copper
                        or set(project.results) != {"AC", "Transient", "Meter"}):
                    raise ValueError(f"Incomplete sample {item.name}")
        with stage.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        # The temporary directory and final file share a volume. Never replace a previous build.
        if os.name == "nt":
            stage.rename(output)
        else:
            os.link(stage, output)
        with sidecar.open("x", encoding="ascii") as stream:
            stream.write(f"{checksum}  {name}\n")
    return output


def validate_methods(methods, source):
    budgets = {"random": 4, "grid": 4, "scipy": 4, "analytic_rc": 1}
    if methods.keys() != budgets.keys():
        raise ValueError("Incomplete optimizer report")
    target = 1 / (2 * math.pi * 1e-4)
    for name, budget in budgets.items():
        row = methods[name]
        if row["source"] != source or type(row["calls"]) is not int or row["calls"] != budget:
            raise ValueError(f"Invalid source or call count for {name}")
        r, c, hz = row["r"], row["c"], row["hz"]
        if not (500 <= r <= 2000 and 5e-8 <= c <= 2e-7
                and math.isclose(hz, 1 / (2 * math.pi * r * c), rel_tol=0.001)):
            raise ValueError(f"Invalid RC response for {name}")
        if row["passed"] is not (abs(hz / target - 1) <= 0.001):
            raise ValueError(f"Incorrect target status for {name}")
        if name in ("grid", "analytic_rc") and not row["passed"]:
            raise ValueError(f"Reference target missed by {name}")


def validate_archive(path, reported, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != reported:
        raise ValueError("Fabrication checksum mismatch")
    with ZipFile(path) as archive:
        if (len(archive.namelist()) != len(expected) or set(archive.namelist()) != expected.keys()
                or any(archive.read(name) != data for name, data in expected.items())):
            raise ValueError("Fabrication output differs from source")


def validate_transfer(source, restored, report):
    if report != {"versions": 3, "results": ["AC", "Meter", "Transient"], "undo": 2, "redo": 1,
                  "autosave_states": 4, "autosave_results": ["AC", "Meter", "Transient"],
                  "ambient_c": 41.5, "r2_rating_w": .012, "stack": "All copper", "segments": 24,
                  "restored_wires": 7, "remaining_vias": 2}:
        raise ValueError("Incomplete installed project transfer")
    if restored.read_bytes().replace(b"\r\n", b"\n") != source.replace(b"\r\n", b"\n"):
        raise ValueError("Installed project round trip changed the file")


def checked_digest(setup: Path):
    with setup.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if setup.with_suffix(".exe.sha256").read_text("ascii") != f"{digest}  {setup.name}\n":
        raise ValueError("Setup checksum mismatch")
    return digest


def check_resources(binary: Path, version: str):
    """Read the Windows resources without showing the installer or desktop."""
    import pefile

    with pefile.PE(str(binary), fast_load=True) as pe:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        ids = {entry.id for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries}
        info = pe.VS_FIXEDFILEINFO[0]
        parts = (info.FileVersionMS >> 16, info.FileVersionMS & 65535,
                 info.FileVersionLS >> 16, info.FileVersionLS & 65535)
        if parts != tuple(map(int, version.split("."))) + (0,):
            raise ValueError(f"Wrong Windows file version in {binary.name}")
        if not {pefile.RESOURCE_TYPE["RT_ICON"], pefile.RESOURCE_TYPE["RT_GROUP_ICON"]} <= ids:
            raise ValueError(f"Missing Windows icon in {binary.name}")


def verify(setup: Path, version: str, *, previous: Path | None = None, previous_version=None):
    digest = checked_digest(setup)
    check_resources(setup, version)
    if previous is not None:
        if not previous_version or previous_version == version or checked_digest(previous) == digest:
            raise ValueError("Expected a distinct previous installer and version")

    import sys
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    from circuforge.domain.board_placement import load_layout, reference_layout
    from circuforge.evaluation.records import source_digest
    from circuforge.synthesis.fabrication import fabrication_files, schematic_files
    from circuforge.domain.schematic import Pose, two_stage
    from circuforge.domain.schematic_router import RoutingOptions

    source = source_digest(src / "circuforge")
    expected_files = fabrication_files(reference_layout())
    sheet = two_stage().place("R2", Pose(x_mm=42.125, y_mm=21.25, rotation_deg=90))
    expected_ladder = schematic_files(sheet, RoutingOptions(ground_plane=True, stitch=True, current_ma=500))
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PYTHON", "CIRCUFORGE_", "TCL_", "TK_"))}
    env["PATH"] = os.path.join(os.environ["SystemRoot"], "System32")
    results = {}
    with tempfile.TemporaryDirectory(prefix="CF test ") as tmp:
        d = Path(tmp)
        install = d / "RC Studio"
        env["MPLCONFIGDIR"] = str(d / "mpl")

        def execute(binary, arguments):
            # NSIS needs its directory argument unquoted at the end, even with spaces.
            subprocess.run(f'"{binary}" {arguments}', cwd=d, env=env, shell=False,
                           creationflags=subprocess.CREATE_NO_WINDOW, check=True, timeout=180)

        saved = install / "user layout.json"
        portable = install / "user project.cforge"
        snapshot = (src.parent / "examples/portable-history.cforge").read_bytes()
        fixture = src.parent / "examples/rc-ground-plane.json"
        original = fixture.read_bytes()
        layout = load_layout(fixture)
        phases = ("fresh", "reinstall") if previous is None else ("baseline", "upgrade")
        for phase in phases:
            baseline = phase == "baseline"
            execute(previous if baseline else setup, f"/S /D={install}")
            if not baseline:
                check_resources(install / "CircuForge.exe", version)
                check_resources(install / "Uninstall-CircuForge.exe", version)
            receipt = d / f"{phase}.json"
            if phase == phases[0]:
                with portable.open("xb") as stream:
                    stream.write(snapshot)
            if portable.read_bytes() != snapshot:
                raise ValueError("Installer changed a portable project")
            arguments = f'--self-test "{receipt}"'
            if not baseline:
                arguments += f' "{portable}"'
            try:
                execute(install / "CircuForge.exe", arguments)
            except subprocess.CalledProcessError as exc:
                if receipt.is_file():
                    raise RuntimeError(receipt.read_text("utf-8")) from exc
                raise
            result = json.loads(receipt.read_text("utf-8"))
            expected = install / "_internal/Spice64/bin/ngspice_con.exe"
            if (result["version"] != (previous_version if baseline else version)
                    or not expected.samefile(result["simulator"])
                    or not math.isclose(result["cutoff_hz"], 1 / (2 * math.pi * 1e-4), rel_tol=0.001)):
                raise ValueError(f"Invalid {phase} smoke report: {result}")
            results[phase] = result["cutoff_hz"]
            if not baseline:
                validate_transfer(snapshot, receipt.with_suffix(".cforge"), result["portable"])
                for drive, reference in (("Sine", (4.307, 0)), ("Pulse", (.0704, 5))):
                    values = result["transient"][drive]
                    if len(values) != 2 or not all(math.isclose(v, ref, abs_tol=.002)
                                                   for v, ref in zip(values, reference)):
                        raise ValueError(f"Unexpected {drive} transient response")
                expected_gains = {"D": .06524561, "Q": .85091784,
                                  "L": 1 / math.hypot(1, 2 * math.pi * .01),
                                  "U": 1e5 / math.hypot(10001, 100)}
                for drive, rms, span in (("Sine", math.sqrt(3), 4),
                                         ("Pulse", 5 * math.sqrt(.25 - .005 / 3), 5)):
                    for channel, scale in (("vin", 1), ("vout", .5)):
                        meter = result["readings"][drive][channel]
                        if not (math.isclose(meter["rms_v"], rms * scale, rel_tol=3e-5)
                                and math.isclose(meter["vpp_v"], span * scale, rel_tol=3e-5)):
                            raise ValueError(f"Incorrect {channel} measurements for {drive}")
                for kind, h1, thd in (("Triangle", 1.14631834, 12.114219),
                                      ("Sawtooth", .90480331, 78.558639)):
                    spectrum = result["spectra"][kind]
                    for name, scale in (("vin", 1), ("vout", .5)):
                        ch = spectrum[name]
                        if (spectrum["last_harmonic"] != 40 or ch["thd_percent"] is None
                                or not math.isclose(ch["fundamental_rms_v"], h1*scale, abs_tol=2e-6)
                                or not math.isclose(ch["thd_percent"], thd, abs_tol=.001)):
                            raise ValueError(f"Unexpected {kind} spectrum for {name}")
                controls = result["scope_check"]
                meter = result["meter"]
                if (not math.isclose(meter["drop_rms_v"], math.sqrt(3) / 2, rel_tol=2e-5)
                        or not math.isclose(meter["current_dc_a"], .0005, rel_tol=2e-5)
                        or any(not math.isclose(meter["power_w"][ref], expected, rel_tol=2e-5)
                               for ref, expected in (("R1", .00075), ("R2", .00075), ("J1", -.0015)))):
                    raise ValueError("Unexpected divider voltage, current or power")
                stress = meter["stress"]
                cycle = meter["cycle"]
                spread = meter["board_heat"]
                copper_heat = meter["copper_heat"]
                if (copper_heat["stitches"] != 1
                        or not math.isclose(copper_heat["front"], 61.85647, abs_tol=.002)
                        or not math.isclose(copper_heat["back"], 54.97237, abs_tol=.002)
                        or not math.isclose(copper_heat["parts"]["R1"], 116.31924, abs_tol=.002)
                        or not math.isclose(copper_heat["parts"]["R2"], 115.92599, abs_tol=.002)):
                    raise ValueError("Unexpected routed PCB thermal response")
                placement = meter["placement"]
                if (placement["tested"] != 12 or placement["hot"] != ["R1", "R2"]
                        or placement["vias"] != 1 or placement["stitches"] != 1
                        or not math.isclose(placement["length_mm"], 39.67336, abs_tol=.001)
                        or not math.isclose(placement["part_c"], 113.49669, abs_tol=.002)
                        or not math.isclose(placement["board_c"], 57.54761, abs_tol=.002)):
                    raise ValueError("Unexpected thermal placement on overload example")
                if (spread["cells"] != 180 or not math.isclose(spread["max_c"], 62.60246, abs_tol=.002)
                        or not math.isclose(spread["cooled_c"], 53.84197, abs_tol=.002)):
                    raise ValueError("Unexpected board temperature field")
                if cycle["packages"] != ["J1", "R1", "R2"]:
                    raise ValueError("Incomplete thermal board")
                for ref in ("R1", "R2"):
                    if (not math.isclose(spread["parts"][ref], 116.54002, abs_tol=.002)
                            or not math.isclose(spread["crossings"][ref], 28.22502, abs_tol=.002)):
                        raise ValueError("Unexpected coupled overload response")
                    if (not math.isclose(cycle["peak"][ref], 109.38675, abs_tol=.002)
                            or not math.isclose(cycle["end"][ref], 52.95669, abs_tol=.002)
                            or not math.isclose(cycle["crossings"][ref], 32.19086, abs_tol=.002)):
                        raise ValueError("Unexpected thermal response")
                if (not math.isclose(stress["ohms"], 20, rel_tol=1e-14)
                        or not math.isclose(stress["loss_w"], .3125, rel_tol=3e-5)
                        or not math.isclose(stress["temp_c"], 112.5, abs_tol=.002)
                        or stress["alerts"] != {ref: ["Power limit", "Hot"] for ref in ("R1", "R2")}):
                    raise ValueError("Incorrect resistance, thermal projection or overload warnings")
                if (controls["stable_cycle"] != 3
                        or not math.isclose(controls["phase_deg"], -72.19939, abs_tol=.005)
                        or not math.isclose(controls["trigger_s"], .00625, abs_tol=1e-8)):
                    raise ValueError("Unexpected settled phase or edge position")
                for kind, gain in expected_gains.items():
                    model = result["models"][kind]
                    if model["points"] != 1201 or not math.isclose(model["gain_1khz"], gain, rel_tol=2e-5):
                        raise ValueError(f"Unexpected installed AC result for {kind}")
                validate_methods(result["methods"], source)
                validate_archive(receipt.with_suffix(".ladder.zip"), result["ladder_zip"], expected_ladder)
                if result["copper"] != {"segments": 22, "vias": 1, "length_mm": 183.195959,
                                        "diagonals": 11, "orthogonal_mm": 211.25, "orthogonal_vias": 4}:
                    raise ValueError("Unexpected two-layer routing for rotated R2")
                if result["plane"] != {"area_mm2": 3748.75, "stitches": 2, "vias": 3,
                                       "widths_mm": {"VIN": .4, "VOUT": .4, "GND": .4, "N1": .25}}:
                    raise ValueError("Unexpected stitched ground plane for rotated R2")
                if result["assembly"] != [f"{ref} package" for ref in ("C1", "C2", "J1", "R1", "R2")]:
                    raise ValueError("Incomplete 3D assembly")
                reference_hz = math.sqrt((math.sqrt(53) - 7) / 2) / (2 * math.pi * 1e-4)
                if (result["ladder_points"] != 1201 or
                        not math.isclose(result["ladder_hz"], reference_hz, rel_tol=1e-5)):
                    raise ValueError("Unexpected loaded two-stage RC response")
            validate_archive(receipt.with_suffix(".zip"), result["fabrication"], expected_files)
            if phase == phases[0]:
                initial = result
                saved.write_bytes(original)
            elif phase == "reinstall" and result != initial:
                raise ValueError("Reinstall results changed")
            elif saved.read_bytes() != original or load_layout(saved) != layout:
                raise ValueError("Installer altered saved board")

        # Run a separate copy so NSIS can remove the installed uninstaller synchronously.
        uninstaller = d / "remove.exe"
        shutil.copyfile(install / "Uninstall-CircuForge.exe", uninstaller)
        execute(uninstaller, f"/S _?={install}")
        if (set(install.iterdir()) != {saved, portable} or saved.read_bytes() != original
                or portable.read_bytes() != snapshot):
            raise ValueError("Unexpected content after uninstall")
    return {"sha256": digest, "version": version, "cutoff_hz": results, "uninstall": "passed",
            "portable": result["portable"],
            "transient": result["transient"],
            "readings": result["readings"],
            "spectra": result["spectra"],
            "scope_check": result["scope_check"],
            "meter": result["meter"],
            "models": result["models"], "methods": result["methods"], "fabrication": result["fabrication"],
            "files": len(expected_files), "ladder_hz": result["ladder_hz"],
            "ladder_points": result["ladder_points"], "assembly": result["assembly"],
            "copper": result["copper"], "plane": result["plane"], "ladder_zip": result["ladder_zip"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--previous-version")
    parser.add_argument("--transfer-dir", type=Path)
    args = parser.parse_args()
    if bool(args.previous) != bool(args.previous_version):
        parser.error("Use --previous and --previous-version together")
    current = args.setup.resolve()
    report = verify(current, args.version)
    if args.previous:
        upgrade = verify(current, args.version, previous=args.previous.resolve(),
                         previous_version=args.previous_version)
        if any(report[key] != upgrade[key] for key in ("methods", "fabrication", "files",
                                                        "ladder_hz", "ladder_points", "ladder_zip", "models",
                                                        "transient", "readings", "spectra", "scope_check", "meter")):
            raise ValueError("Upgraded results differ from fresh installation")
        report["upgrade"] = {"from": args.previous_version, "cutoff_hz": upgrade["cutoff_hz"],
                             "uninstall": upgrade["uninstall"], "layout": "preserved",
                             "project": "preserved"}
    if args.transfer_dir:
        package_transfer(args.transfer_dir, current, report)
    print(json.dumps(report))
