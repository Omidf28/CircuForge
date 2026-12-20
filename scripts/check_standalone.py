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
from zipfile import ZipFile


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


def verify(setup: Path, version: str):
    with setup.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if setup.with_suffix(".exe.sha256").read_text("ascii") != f"{digest}  {setup.name}\n":
        raise ValueError("Setup checksum mismatch")

    import sys
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    from circuforge.domain.board_placement import reference_layout
    from circuforge.evaluation.records import source_digest
    from circuforge.synthesis.fabrication import fabrication_files

    source = source_digest(src / "circuforge")
    expected_files = fabrication_files(reference_layout())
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
        for phase in ("fresh", "reinstall"):
            execute(setup, f"/S /D={install}")
            receipt = d / f"{phase}.json"
            try:
                execute(install / "CircuForge.exe", f'--self-test "{receipt}"')
            except subprocess.CalledProcessError as exc:
                if receipt.is_file():
                    raise RuntimeError(receipt.read_text("utf-8")) from exc
                raise
            result = json.loads(receipt.read_text("utf-8"))
            expected = install / "_internal/Spice64/bin/ngspice_con.exe"
            if (result["version"] != version or not expected.samefile(result["simulator"])
                    or not math.isclose(result["cutoff_hz"], 1 / (2 * math.pi * 1e-4), rel_tol=0.001)):
                raise ValueError(f"Invalid {phase} smoke report: {result}")
            results[phase] = result["cutoff_hz"]
            validate_methods(result["methods"], source)
            validate_archive(receipt.with_suffix(".zip"), result["fabrication"], expected_files)
            if phase == "fresh":
                initial = result
                saved.write_text("preserve", "ascii")
            elif result != initial:
                raise ValueError("Reinstall results changed")
            elif saved.read_text("ascii") != "preserve":
                raise ValueError("Reinstall altered user data")

        # Run a separate copy so NSIS can remove the installed uninstaller synchronously.
        uninstaller = d / "remove.exe"
        shutil.copyfile(install / "Uninstall-CircuForge.exe", uninstaller)
        execute(uninstaller, f"/S _?={install}")
        if list(install.iterdir()) != [saved] or saved.read_text("ascii") != "preserve":
            raise ValueError("Unexpected content after uninstall")
    return {"sha256": digest, "version": version, "cutoff_hz": results, "uninstall": "passed",
            "methods": initial["methods"], "fabrication": initial["fabrication"],
            "files": len(expected_files)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.setup.resolve(), args.version)))
