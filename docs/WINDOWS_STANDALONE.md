# Windows x64 standalone preview

This local preview packages the 0.5.0 desktop with Python, Tk, Matplotlib
and the ngspice 47 console runtime. It is separate from the published
0.5.0 wheel ZIP. No Python installation, pip command or KiCad installation
is needed to use the editor and the reference RC simulation.

Close CircuForge before running Setup. The interactive installer uses
the current user's LocalAppData Programs folder, adds a Start menu shortcut
and registers an uninstaller for that account. Use the ordinary Start menu
entry after setup. Leave the simulator field empty for the packaged runtime.
An explicit simulator selection or CIRCUFORGE_NGSPICE overrides it.
Store work outside the program directory. Windows may warn about an
unsigned installer. This local build has no code signature or publisher
reputation. Verify its SHA-256 before use.

## Build and verify

Use a fresh Python 3.12 x64 environment with Tk and a trusted NSIS 3
compiler. Supply the original ngspice-47_64.7z archive. The builder checks
its SHA-256 before extracting the allowlisted runtime and notices.
Use a new output directory for every build.

```powershell
python -m pip install pyinstaller==6.22.3 py7zr==1.1.4 matplotlib==3.10.9 numpy==1.26.4 scipy==1.17.1 pydantic==2.13.4
python scripts/build_standalone.py --output C:\build\cf-preview --makensis C:\NSIS\Bin\makensis.exe --spice C:\build\ngspice-47_64.7z
python scripts/check_standalone.py C:\build\cf-preview\CircuForge-0.5.0-x64-preview-Setup.exe --version 0.5.0
python -m pytest -q tests/unit/test_standalone.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py
```

Use the matching checkout to verify a build. The checker compares embedded
source provenance and fabrication bytes against that checkout. For the last
command install pytest and set CIRCUFORGE_NGSPICE to
the extracted Spice64\bin\ngspice_con.exe under the output directory.
The checker runs trusted installers only. Its silent mode skips Start menu
and registry writes. It restricts PATH to System32, removes Python and
simulator environment overrides, opens withdrawn desktop and board widgets,
and measures the 1 kΩ / 100 nF low-pass response with bundled ngspice.
Each launch runs random, grid and SciPy searches with four simulator calls
apiece and the analytical method with one. The seed is 42. Bounds are
500–2000 Ω and 50–200 nF. The checker recalculates the best candidates'
cutoffs and verifies their reported target status. A valid measurement
can miss the target. Grid and analytical must reach it on this fixture.
The checker compares all 11 members of the reference manufacturing ZIP
with the source implementation and requires the same results after
reinstall. Removal must preserve an extra user file.

The [standalone workflow](../.github/workflows/windows-standalone.yml)
runs on relevant pushes on Windows x64. It checks the NSIS archive before
extraction and rejects any ngspice download whose SHA-256 differs from
the approved archive. CI saves a receipt and the Setup checksum only.
The installer stays on the ephemeral runner. The earlier Windows wheel
and KiCad checks remain separate.

This does not exercise a cross-version upgrade, a clean offline VM,
interactive shortcuts, or visual layout. Public redistribution still
needs a review of third-party runtime notices and source obligations.
