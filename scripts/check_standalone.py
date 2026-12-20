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


def verify(setup: Path, version: str):
    with setup.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if setup.with_suffix(".exe.sha256").read_text("ascii") != f"{digest}  {setup.name}\n":
        raise ValueError("Setup checksum mismatch")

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
            execute(install / "CircuForge.exe", f'--self-test "{receipt}"')
            result = json.loads(receipt.read_text("utf-8"))
            expected = install / "_internal/Spice64/bin/ngspice_con.exe"
            if (result["version"] != version or not expected.samefile(result["simulator"])
                    or not math.isclose(result["cutoff_hz"], 1 / (2 * math.pi * 1e-4), rel_tol=0.001)):
                raise ValueError(f"Invalid {phase} smoke report: {result}")
            results[phase] = result["cutoff_hz"]
            if phase == "fresh":
                saved.write_text("preserve", "ascii")
            elif saved.read_text("ascii") != "preserve":
                raise ValueError("Reinstall altered user data")

        # Run a separate copy so NSIS can remove the installed uninstaller synchronously.
        uninstaller = d / "remove.exe"
        shutil.copyfile(install / "Uninstall-CircuForge.exe", uninstaller)
        execute(uninstaller, f"/S _?={install}")
        if list(install.iterdir()) != [saved] or saved.read_text("ascii") != "preserve":
            raise ValueError("Unexpected content after uninstall")
    return {"sha256": digest, "version": version, "cutoff_hz": results, "uninstall": "passed"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.setup.resolve(), args.version)))
