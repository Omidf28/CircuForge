![CircuForge — RC filter design and PCB routing](docs/circuforge.svg)

[![KiCad and Windows checks](https://github.com/Omidf28/CircuForge/actions/workflows/kicad-reference.yml/badge.svg)](https://github.com/Omidf28/CircuForge/actions/workflows/kicad-reference.yml)
![Python 3.11 or newer](https://img.shields.io/badge/Python-3.11%2B-3874a4)
[![Windows packages](https://img.shields.io/badge/Windows-packages-147764)](https://github.com/Omidf28/CircuForge/releases)

# CircuForge

Try [live breadboard controls in 0.5.53](docs/DESKTOP.md#live-breadboard-controls-in-0553).
Open **Examples → NE555 LED flasher → Test → 3D breadboard → Live**.
Drag W1, click S1 or hold B1 to see the simulated LED respond.

Build a [breadboard project](docs/DESKTOP.md#breadboard-projects-in-0551).
Choose **Test → 3D breadboard → Blank board**. Follow the
[NE555 socket list](examples/breadboard-flasher.json) or place your own parts.
CircuForge [autosaves the board locally](docs/DESKTOP.md#breadboard-recovery-in-0552).
After an interruption choose **Projects & recovery → Resume breadboard**.
Use **Save .cforge** for a separate portable copy.

Try **Examples → NE555 LED flasher → PCB / 3D → 3D assembly** in the
[0.5.48 preview](docs/DESKTOP.md#live-dial-preview-in-0548).
Choose **Run**, drag the blue W1 dial and pause while holding it.
Read the frequency, on-time, duty and peak LED current. Release to keep
the change or press **Esc** to cancel. Click S1 or hold B1 for reset.
Each preview runs a fresh ngspice transient. The 3D LED replays
the measured current. **Test → Live controls** offers the same circuit
with a slider and a voltage trace.

Design a first-order RC filter, simulate its frequency response with ngspice
and compare the measured cutoff with the analytical result. The desktop
also includes a two-layer PCB editor for a **fixed 1 kΩ / 100 nF low-pass
reference circuit**. You can route it, inspect the copper in 3D and export
an editable KiCad project or manufacturing files.

In **0.5.45**, choose **Examples → 5 V buffer** to
[simulate and route a powered op amp](docs/DESKTOP.md#powered-op-amps-in-0545)
in DIP-8 or SOIC-8. Use **Transient** to see the output clip at the rails.

Open the [placed RL filter](examples/radial-rl.json)
and choose **Autoroute · 45°**. Inspect the radial inductor in
**3D assembly** and [compare its simulated cutoff with theory](docs/DESKTOP.md#radial-inductors-in-0544).

You can also [place and route diodes, LEDs, BJTs and MOSFETs](docs/DESKTOP.md#semiconductor-boards-in-0543).
Run **Transient**, open **PCB / 3D** and select **3D assembly** to see the
LEDs follow the scope. Saved current traces also play offline.

Choose **Examples → Alternating LEDs → Test → Transient**.
Watch red and blue indicators switch with the measured anode currents.
[Try six LED colors, two Zener clamps and PNP, NMOS and PMOS switches](docs/DESKTOP.md#semiconductors-and-led-playback-in-0542).

Open **Half-wave rectifier** and select **D1** to
[compare Silicon, Schottky and Red LED](docs/DESKTOP.md#diode-models-in-0541).
Switch models without rewiring, then use Transient or Meter to measure the change.

Open **Projects & recovery → Library backups** to
[see the latest snapshot, next check and free space](docs/DESKTOP.md#backup-status-in-0540) or
[choose a destination, interval and number of backups](docs/DESKTOP.md#backup-settings-in-0539).
Use **Browse** to select a folder on a second drive and **Apply settings**
to save. By default the app keeps five local snapshots while open.

You can also [recover your measurements](docs/DESKTOP.md#recover-measurements-in-0537)
after an unexpected exit. Choose **Projects & recovery → Recover draft**
and open **Edit → Saved results** for AC, Transient or Meter data.
Press **F9** to resume at the saved step, with up to 100 Undo and Redo operations.
Use **Ctrl+Shift+S** to [take the history to another computer](docs/PORTABLE.md#undo-and-redo).

[Undo or redo edits](docs/DESKTOP.md#unified-undo-and-redo-in-0533)
across the schematic and PCB. Undoing a placement change brings the
previous tracks, vias, fill and routing settings back together.

[Inspect PCB changes by net](docs/DESKTOP.md#inspect-a-pcb-net-in-0532).
Open the [PCB history sample](examples/compare-pcb.cforge) and choose
**Projects & recovery → Compare PCB…**. Use **Inspect** to follow one
network and compare track lengths and vias. Preview changes to placement,
tracks and vias before saving a separate copy. When one edit would
break a connection, use **Find related** to preview a checked combination.

[Compare schematic versions](docs/DESKTOP.md#compare-versions-in-0529)
side by side. Restore selected values, placements or wires into an independent copy.
Try **Projects & recovery → Compare versions…** after opening the
[two RC versions](examples/compare-rc.cforge) with 11 differences.

[Save a portable circuit](docs/PORTABLE.md) with **Ctrl+Shift+S**.
Version 0.5.28 includes drawing revisions and custom thermal settings.
Use the same version on the receiving computer.
Try the [routed ladder with three revisions and three measurements](examples/portable-history.cforge).
Open [Projects & recovery](docs/DESKTOP.md#project-library-in-0526)
on Home to preview recent circuits and recover drafts. Applied schematic
edits save locally. Press **Ctrl+S** to keep a named checkpoint.
In the drawing you can
[arrange wires, drag a path and label a network](docs/SCHEMATIC.md#wire-layout-in-0525).
In the schematic editor,
press **F** on the drawing to see the [full 10 × 8 sheet](docs/SCHEMATIC.md#expanded-sheet-in-0524).
Drag a wire near a pin to preview the connection and check for shorts.
Open the [parts library](docs/SCHEMATIC.md#parts-library-in-0522) with **Ctrl+F**
in the schematic editor. Drag a symbol to a free cell to inspect its pins
and edit its value. Press **F7** to [switch between light and dark](docs/DESKTOP.md#appearance-in-0521).
In the custom editor,
the [schematic, placement, 3D and Gerber views](docs/SCHEMATIC.md#one-editor-in-0520)
share a window. Press **F8** for more space or **Ctrl+1** through
**Ctrl+4** to switch views.
Download the [راهنمای فارسی](docs/QUICKSTART_FA.html) and open it locally in a browser.
Choose **Open filter designer** to find R and C, **Open schematic** for
a custom circuit, or **Open reference board** for the fixed RC board.
The **راهنمای فارسی** switch changes the task descriptions and tool hints.
Try **Overload / PCB heat map** to open the example without a file picker.
In the editor, **Draw** contains parts and wiring, **Test** contains the
generator, AC sweep, oscilloscope and meter, and **PCB / 3D** contains
placement and KiCad export.

Use [thermal placement](docs/SCHEMATIC.md#thermal-placement-in-0518) on the routed board.
Compare peak temperatures, copper length and via count before accepting a layout.

To compare [front and back PCB temperatures](docs/SCHEMATIC.md#routed-copper-in-0517),
open the [overload example](examples/meter-overload.json) in **Schematic…**.
Use **Board → Autoroute**, wait for the route, then run **Test circuit → Meter**.
Under **Temperature and power limits…**, set ambient to 50 °C, click
**Heating / 3D…** and enable **PCB heat spreading**. Choose **All copper**
to include traces, pads, ground fill and plated holes where present.
Click **Optimize placement…** to lock parts, search and preview the routed
proposal. Move the time slider to follow heating and cooling. You can also use
the [uniform model](docs/SCHEMATIC.md#pcb-heat-spreading-in-0516) without
routing or turn off heat spreading to inspect each part independently.

For [resistance, temperature estimates and power alerts](docs/SCHEMATIC.md#resistance-and-power-limits-in-0514),
try **Schematic… → Open…** with the [overload example](examples/meter-overload.json),
then choose **Meter**. Select **J1.1** and **J1.3** for 20 Ω. Both
resistors exceed the illustrative 250 mW rating. Open **Temperature
and power limits…** to change the assumptions and save the results.

Open **Schematic… → Meter** to
[probe voltage, current and power](docs/SCHEMATIC.md#virtual-multimeter-in-0513).
On the default two-stage RC example, select **V+** at R1.1, **V−** at R1.2
and **I** at R1.1. With the default sine, expect about 2.291 V RMS across
R1 and 2.291 mA RMS through it. Move the probes without rerunning ngspice.

To use the [scope controls and phase](docs/SCHEMATIC.md#scope-controls-and-phase-in-0512),
start with **Schematic… → Examples → Two-stage RC** at 1 kHz with eight cycles, then
choose **Transient**. Set the trigger source, level, edge and horizontal
and vertical scales. The scope checks settling before reporting the
fundamental phase difference.

For harmonic analysis, open **Schematic…** and select
**Triangle** or **Sawtooth**. Try 500 Hz, 2 V peak and 1 V offset on the
two-stage RC example. Click **Transient** and then **FFT…** to compare
the [VIN and VOUT spectra](docs/SCHEMATIC.md#fft-and-thd-in-0511)
and read THD through the 40th harmonic.

For nonlinear examples, select **Schematic… → Examples →
Half-wave rectifier** or **NPN switch** and click **Transient**.
The [two-channel scope](docs/SCHEMATIC.md#transient-oscilloscope-in-059)
shows VIN and VOUT over the selected capture. Use two cursors to measure
time and voltage, zoom into an edge or open the recorded CSV.
The [function generator](docs/SCHEMATIC.md#function-generator-and-meters-in-0510)
controls frequency, amplitude, offset and pulse duty. Both channels show
total RMS and peak-to-peak voltage over the full recording.

For AC analysis, open **Schematic… → Examples** to try
a diode clamp, RL low-pass filter, NPN emitter follower or op amp with
a gain of ten. Select **Simulate AC** to measure gain and phase with
ngspice. The [component library](docs/SCHEMATIC.md#component-library-in-058)
includes adjustable DC bias for the diode and NPN. The original three-pin op amp remains simulation-only.

For drawings with supported footprints, choose
**Board → Autoroute · 45°** to compare copper length and via count
against orthogonal routing. The compact two-stage example now uses
82.18 mm of copper and no vias at the default settings.
Enable **B.Cu GND plane** and **Stitch GND** to connect front ground
tracks to the rear pour. The [stitched example](examples/passive-stitched.kicad_pcb)
uses the 500 mA layout preset for wider port traces.
Inspect both faces in **3D assembly**, then export an editable KiCad
PCB. Try the [two-stage filter](docs/SCHEMATIC.md) or open its
[routed board](examples/passive-routed.kicad_pcb). Open **Gerber / DFM**
to review the generated layers and [export fabrication files](docs/SCHEMATIC.md#export-fabrication-files-in-057)
for your drawing. Manual copper editing still uses the reference board.

[Windows setup](docs/WINDOWS_QUICKSTART.md) · [Board tutorial](docs/BOARD_PLACEMENT.md) · [Simulation guide](docs/OPERATIONS.md) · [Roadmap](planning/roadmap.md)

## Try the board

The board editor runs without ngspice or KiCad. Use Python 3.12 with
Tk on Windows. For a packaged build, extract the Windows ZIP and follow
its **QUICKSTART.md**. The ZIP includes a Python wheel and source.

From a source checkout, run these commands in PowerShell at the project root.

```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install ".[gui]"
& $python -m circuforge.desktop
```

<img align="right" width="330" src="docs/rc-preview.svg" alt="Isometric CircuForge preview of the two-via RC board">

1. Choose **Open reference board → Open layout…** and select [rc-ground-plane.json](examples/rc-ground-plane.json).
2. Open **3D preview…** and switch between the isometric and bottom views to inspect the two vias and rear ground plane.
3. Choose **Route → Gerber / DFM** to toggle layers and inspect the local manufacturing checks.
4. Choose **Export ZIP…** for fabrication files or **Export routed RC…** for a linked KiCad project.

<br clear="right">

## Explore the examples

| Open this layout | Try this |
| --- | --- |
| [Obstacle detour](examples/rc-smart-detour.json) | Enable Smart 45° and draw VIN from J1.1 to R1.1 around the keep-out. |
| [Interactive routing](examples/rc-shove.json) | See how VOUT moves aside to make room for VIN. |
| [Locked route](examples/rc-chain.json) | Click Optimize to shorten the copper from 62.980 to 57.562 mm while VOUT stays locked. |
| [Rear ground plane](examples/rc-ground-plane.json) | Inspect the GND return on both copper layers. |

The [fabrication ZIP](docs/BOARD_PLACEMENT.md#export-gerber-excellon-and-bom)
contains Gerber artwork, Excellon drills, a bill of materials, pick-and-place
coordinates and a DFM report. The Gerber viewer reads CircuForge's linear
metric subset. Check the assembly origin, rotation conventions and production
limits with your fabricator before ordering.

## Run a simulation

Install ngspice separately. Put its console executable on PATH or set
`CIRCUFORGE_NGSPICE` to its full path. In the same PowerShell session,
choose a new output directory for each run.

```powershell
& $python -m circuforge preflight
& $python -m circuforge simulate --spec examples/lowpass.json --output runs/lowpass
```

The simulation path supports ideal low-pass and high-pass filters with
an ideal source and infinite load. The example targets about 1.59 kHz.
Changing a simulation request does not change the reference PCB.
See [research results and reproducibility](RESEARCH.md) for optimization,
tolerance studies, measured failures and the loopback API.

## Development and verification

Install the test extras with `python -m pip install ".[gui,test]"` in a
virtual environment. Run `python -m pytest -q tests/unit` and
`python -m pytest -q tests/gui` separately. The desktop checks use
withdrawn Tk windows and need a display. The [CI workflow](.github/workflows/kicad-reference.yml)
checks native KiCad geometry, connectivity and routing, then builds the
Windows ZIP twice and tests installation and upgrade.

| Area | Current scope |
| --- | --- |
| Simulation | [Analytical RC design](docs/ANALYTIC_RC.md), ngspice sweeps and optimizer comparisons |
| Schematic | [Editable R, C, L, diode, NPN and op amp networks](docs/SCHEMATIC.md) with small-signal AC verification |
| Layout | [Placement, 3D inspection and two-layer routing](docs/BOARD_PLACEMENT.md) for the reference board and [custom R/C layouts](docs/SCHEMATIC.md) |
| Manufacturing | [Gerber preview and local checks](docs/BOARD_PLACEMENT.md#inspect-gerber-and-dfm) |

See the [project roadmap](planning/roadmap.md) and [technical handoff](planning/HANDOFF.md)
for task dependencies, verification evidence and limitations. General-purpose
schematic editing and arbitrary circuit layouts remain outside this release.
