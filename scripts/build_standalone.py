"""Build the Windows desktop in a clean Python 3.12 x64 environment."""
import argparse
import hashlib
from importlib.metadata import distribution, PackageNotFoundError
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]["version"]
SPICE_SHA256 = "59225971bd68cdd1199443649aa4615a9e6d684933f205ab49006a3942518f5a"
SPICE_FILES = [
    "Spice64/bin/ngspice_con.exe", "Spice64/bin/libomp140.x86_64.dll",
    "Spice64/bin/samplerate.dll", "Spice64/bin/sndfile.dll",
    "Spice64/docs/COPYING", "Spice64/docs/README",
]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract_spice(archive, target):
    if digest(archive) != SPICE_SHA256:
        raise ValueError("Expected the verified ngspice-47_64.7z archive")
    import py7zr

    with py7zr.SevenZipFile(archive) as package:
        package.extract(target, targets=SPICE_FILES)
    if not all((target / name).is_file() for name in SPICE_FILES):
        raise ValueError("Incomplete ngspice runtime")


def freeze(work):
    from windows_branding import render

    render(work, VERSION)
    sys.path.insert(0, str(ROOT / "src"))
    from circuforge.evaluation.records import source_digest

    stamp = work / "source.sha256"
    stamp.write_text(source_digest(ROOT / "src/circuforge"), "ascii")
    data = ROOT / "src/circuforge/synthesis/reference_rc_passives.json"
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--windowed", "--noupx",
        "--name", "CircuForge", "--paths", ROOT / "src",
        "--icon", work / "CircuForge.ico", "--version-file", work / "version.txt",
        "--add-data", f"{work / 'CircuForge.ico'}:circuforge",
        "--add-data", f"{stamp}:circuforge",
        "--add-data", f"{data}:circuforge/synthesis",
        "--add-data", f"{work / 'Spice64'}:Spice64",
        "--hidden-import", "matplotlib.backends.backend_tkagg",
        "--exclude-module", "pytest", "--exclude-module", "py7zr",
        "--distpath", work / "dist", "--workpath", work / "build",
        "--specpath", work, ROOT / "scripts/windows_desktop.py",
    ], cwd=work, check=True, timeout=1200)
    if stamp.read_text("ascii") != source_digest(ROOT / "src/circuforge"):
        raise RuntimeError("Source changed during build")


def notices(payload):
    destination = payload / "Licenses"
    destination.mkdir(exist_ok=True)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", destination / "Python.txt")
    for name in ("numpy", "scipy", "matplotlib", "pydantic", "pydantic-core",
                 "annotated-types", "typing-extensions", "typing-inspection",
                 "contourpy", "cycler", "fonttools", "kiwisolver", "packaging",
                 "pillow", "pyparsing", "python-dateutil", "six", "PyInstaller"):
        try:
            package = distribution(name)
        except PackageNotFoundError:
            if name == "six":  # Only older python-dateutil versions require it.
                continue
            raise
        for entry in package.files or ():
            if ".dist-info/" in str(entry) and "license" in str(entry).lower():
                path = destination / name / Path(*entry.parts[1:])
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(package.locate_file(entry), path)


def removal_list(payload):
    """Never generate wildcard or recursive removal of a user's directory."""
    lines = []
    for item in sorted(payload.rglob("*"), reverse=True):
        relative = item.relative_to(payload)
        if item.is_symlink() or any(c in str(relative) for c in '$"*?\r\n'):
            raise ValueError(f"Unsafe installer entry: {relative}")
        command = "RMDir" if item.is_dir() else "Delete"
        lines.append(f'{command} "$INSTDIR\\{PureWindowsPath(relative)}"')
    return "\n".join(lines) + "\n"


def build(work, compiler, archive):
    work.mkdir(parents=True, exist_ok=False)
    extract_spice(archive, work)
    freeze(work)
    return package_setup(work, compiler)


def package_setup(work, compiler):
    payload = work / "dist/CircuForge"
    notices(payload)
    remove = work / "remove.nsh"
    remove.write_text(removal_list(payload), encoding="utf-8-sig")
    setup = work / f"CircuForge-{VERSION}-x64-preview-Setup.exe"
    subprocess.run([
        compiler, "/V2", f"/DVERSION={VERSION}", f"/DPAYLOAD={payload}", f"/DART={work}",
        f"/DOUTPUT={setup}", f"/DREMOVE_LIST={remove}", ROOT / "scripts/windows_setup.nsi",
    ], cwd=work, check=True, timeout=900)
    setup.with_suffix(".exe.sha256").write_text(f"{digest(setup)}  {setup.name}\n", "ascii")
    return setup


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--makensis", required=True, type=Path)
    parser.add_argument("--spice", required=True, type=Path)
    args = parser.parse_args()
    print(build(args.output.resolve(), args.makensis.resolve(), args.spice.resolve()))
