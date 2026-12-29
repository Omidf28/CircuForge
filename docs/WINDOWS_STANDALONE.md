# Windows x64 standalone preview

This local preview packages the 0.5.37 desktop with Python, Tk, Matplotlib
and the ngspice 47 console runtime. It is separate from the published
0.5.0 wheel ZIP. No Python installation, pip command or KiCad installation
is needed to use the editor and the reference RC simulation.

[Home](DESKTOP.md#start-in-0519) opens first. The filter designer
contains the simulator and result folder settings. For custom boards,
open the schematic and choose [Board](SCHEMATIC.md#one-editor-in-0520).

Close CircuForge before running Setup. The welcome page explains the
bundled runtime. The finish page offers to launch the app, initially
unchecked. The interactive installer uses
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
Use a new output directory for every build. Keep certifi in local
builds to match the files shipped with the local 0.5.25 installer.
Omitting its data files can leave the previous package's CA bundle
and type marker in the application folder after upgrade and uninstall.
The isolated CI baseline uses a separate clean dependency set.

```powershell
python -m pip install pyinstaller==6.22.3 py7zr==1.1.4 matplotlib==3.10.9 numpy==1.26.4 scipy==1.17.1 pydantic==2.13.4 certifi==2026.11.20
python scripts/build_standalone.py --output C:\build\cf-preview --makensis C:\NSIS\Bin\makensis.exe --spice C:\build\ngspice-47_64.7z
python scripts/check_standalone.py C:\build\cf-preview\CircuForge-0.5.37-x64-preview-Setup.exe --version 0.5.37 --previous C:\build\previous\CircuForge-0.5.0-x64-preview-Setup.exe --previous-version 0.5.0 --transfer-dir C:\build\handoff
python -m pytest -q tests/unit/test_standalone.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py
```

For upgrade coverage, build the previous installer from commit
`3a01dbd8c7cfac2e6dce28fb8c0ba58406ca3529` in a separate directory
using the same dependencies, or use the verified 0.5.0 preview 2 with its
checksum. Omitting both previous arguments runs fresh and reinstall checks
only. Run trusted binaries only. A matching sidecar detects accidental
changes but cannot establish the identity of the publisher.

Use the matching checkout to verify a build. The checker compares embedded
source provenance and fabrication bytes against that checkout. For the last
command install pytest and set CIRCUFORGE_NGSPICE to
the extracted Spice64\bin\ngspice_con.exe under the output directory.
The checker runs trusted installers only. Its silent mode skips Start menu
and registry writes. It restricts PATH to System32, removes Python and
simulator environment overrides, opens withdrawn desktop and board widgets,
and measures the 1 kΩ / 100 nF low-pass response with bundled ngspice.
The 0.5.37 check runs the four [component examples](SCHEMATIC.md#component-library-in-058)
with bundled ngspice, verifies the full complex response and checks
each 1 kHz gain and sample count on fresh install, reinstall and upgrade.
The self-test also renders the two transient examples offscreen and
checks the output at 0.25 and 0.75 ms against the rectified and inverted
levels, with 2 mV absolute tolerance. It drives a 1 kΩ / 1 kΩ divider
with a 2.5 kHz sine and a 400 Hz pulse at 25% duty. The installed
VIN and VOUT meters must match RMS and Vpp references within 0.003%.
The [virtual multimeter](SCHEMATIC.md#virtual-multimeter-in-0513) also
measures the sine divider at 2 V peak and +1 V offset. The check requires
√3/2 V RMS across R1, 0.5 mA DC on the input wire, +0.75 mW for each
resistor and −1.5 mW for the source within 0.002% relative error.
The [overload example](SCHEMATIC.md#resistance-and-power-limits-in-0514)
also checks 20 Ω across the disconnected divider, 312.5 mW per 10 Ω
resistor and a projection of 112.5 °C at 50 °C ambient. The checker
requires both power and temperature alerts on both resistors.
It also renders the thermal 3D assembly offscreen and checks the
100 °C crossing, 60 s peak and temperature after a further 60 s of
cooling for both resistors. The coupled run checks 180 rendered board
cells, a 62.60 °C board maximum at 60 s, a 53.84 °C maximum after cooling
and the first crossing for both parts near 28.225 s. See
[PCB heat spreading](SCHEMATIC.md#pcb-heat-spreading-in-0516).
The [routed overload](SCHEMATIC.md#routed-copper-in-0517) also checks
a ground stitch and both sides at switch-off. The front and back
maxima are 61.86 °C and 54.97 °C. R1 reaches 116.32 °C and R2
115.93 °C at 60 s. The [thermal placement](SCHEMATIC.md#thermal-placement-in-0518)
check evaluates 12 layouts, verifies 39.67 mm of copper, one ground
stitch, both warnings and the two sampled temperature maxima.
Fresh and upgraded measurements must agree.
The pulse reference includes both finite edges. The checker also runs
the triangle and sawtooth examples at 2.5 kHz with 2 V peak and a +1 V
offset, renders both [FFT plots](SCHEMATIC.md#fft-and-thd-in-0511)
offscreen, and compares H1 and H2–H40 THD to Fourier-series references
on both channels. Limits are 2 µV RMS and 0.001 percentage points.
The eight-cycle triangle test measures the loaded RC ladder phase
at 1 kHz, detects agreement from cycle 3 and locates the last rising
1 V input crossing with a full 1 ms trigger window at 6.25 ms.
It also routes the rotated R2 fixture and verifies
22 segments including 11 diagonals, 183.195959 mm of copper and one via.
The orthogonal control uses 211.25 mm and four vias. A second route
uses the 500 mA port preset, a 3,748.75 mm² connected rear pour, two
ground stitches and one signal via. The checker verifies the exported
zone, widths and offscreen back view.
It checks both copper layers and via rings
in the offscreen assembly, renders all five packages, checks the
R2 position and angle in KiCad export and measures the two-stage schematic with
1,201 samples. It checks the reported crossing against the loaded ladder
formula and compares fresh and upgraded results. See [AC guide](SCHEMATIC.md).
Each launch runs random, grid and SciPy searches with four simulator calls
apiece and the analytical method with one. The seed is 42. Bounds are
500–2000 Ω and 50–200 nF. The checker recalculates the best candidates'
cutoffs and verifies their reported target status. A valid measurement
can miss the target. Grid and analytical must reach it on this fixture.
The checker compares all 11 members of each manufacturing ZIP (reference
RC and rotated two-stage board) with the source implementation. The
installed application reopens the seven Gerber layers in the two-stage
archive. The checker requires the same results after
reinstall. The upgrade check independently installs and runs the older
release, places a copy of the two-via ground-plane board in the program
directory, and installs the new version there. It verifies the updated
application version, compares the saved bytes, reloads the document using
the source reader, and compares the new results to a fresh installation.
The frozen application opens the [history sample](../examples/portable-history.cforge)
on fresh install, reinstall and upgrade. Each run restores the three drawing
revisions to an isolated SQLite store, reads them back and writes a new project.
The frozen comparison engine must recover a missing connection from the
oldest revision without reverting a later resistor edit.
It also removes one of two ground stitches, records the result as an
independent PCB copy, reopens it and requires exactly two remaining vias.
It then saves a separate `.cforge` file at step two of three, reopens
the file, writes an autosave and opens the SQLite store again. It
exercises Undo and Redo across all four recovered states, including
the selectively restored two-via board. The receipt must show four
autosaved states, two Undo steps and one Redo step at import.
The installed runner compares all three restored measurement arrays
byte for byte with the source data and checks the generator presets
and thermal settings. The separate source check in
`tests/gui/measurement_recovery_checks.py` records three measurements
with ngspice, exits abruptly and reopens only the SQLite file in a
different directory without a simulator.
Separate source tests in `tests/gui/autosave_checks.py` exit a disposable
editor process before or after commit and reopen the draft through
**Projects & recovery**.
In the other direction the installed program asks for one ground stitch,
checks that four supporting changes are suggested and requires exactly
one stitch in the resulting board.
The checker compares all data after normalizing Windows line endings. It also
checks the meter's custom thermal limits, copper and measurement types.
Removal must leave only the saved board and unmodified user project.
The checker reads version and icon
resources in the new Setup, application and uninstaller.

To check the History window after installation, open the [PCB sample](../examples/compare-pcb.cforge)
and follow [the three-step example](DESKTOP.md#history-panel-in-0534).
The standalone install check covers file and project recovery. Separate
desktop tests cover panel navigation and the compact board toolbar.

The [standalone workflow](../.github/workflows/windows-standalone.yml)
runs on relevant pushes on Windows x64. It checks the NSIS archive before
extraction and rejects any ngspice download whose SHA-256 differs from
the approved archive. With `--transfer-dir`, the checker packages the verified
installer and its checksum, the Persian quickstart and three samples
including compare-pcb.cforge. It checks each member against its source,
reopens all three files and writes a SHA-256 sidecar for the ZIP. Choose a new output
directory for repeat runs. CI saves a receipt and both checksums only.
The installer and ZIP stay on the ephemeral runner. The earlier Windows wheel
and KiCad checks remain separate.

Silent tests do not exercise interactive shortcuts, visual layout,
interrupted updates, downgrade or a clean offline VM.

## Before public distribution

The preview is unsigned. Keep the installer out of public artifacts
while distribution review is open. The local build includes Python.txt,
package notices under Licenses, and ngspice COPYING and README under
_internal/Spice64/docs. The supplied COPYING lists several code-specific
exceptions including KLU, numparam, OSDI and the XSPICE table model.
Check which components the distributed console binary actually contains.
Record exact sources and notices for the accompanying libomp140.x86_64.dll,
samplerate.dll and sndfile.dll and verify the rest of the bundled
runtime inventory. No license clearance is recorded. Before signing,
establish a publisher identity, then verify signed executables and regenerate
the final checksum after signing. Repeat the installer checks on those bytes.
