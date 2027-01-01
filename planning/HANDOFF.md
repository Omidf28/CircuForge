# CircuForge — portable handoff

## P8-C117 Live breadboard controls in 0.5.53

Runtime cc9769d. [Usage and simulation limits](../docs/DESKTOP.md#live-breadboard-controls-in-0553).
Live mode uses the projected adapter geometry. Dial previews and held
buttons affect only the displayed capture. One dial release commits a
single edit. Switches persist. Measurements restart from initial conditions.

Commands with local build and transfer paths abbreviated

```powershell
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/unit/test_breadboard.py tests/unit/test_breadboard_store.py tests/unit/test_backups.py tests/unit/test_project_store.py tests/unit/test_measurement_store.py tests/unit/test_desktop_model.py tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/unit/test_package_mesh.py tests/unit/test_portable.py tests/unit/test_pcb_revisions.py tests/unit/test_fabrication.py tests/unit/test_schematic_plane.py tests/unit/test_meter.py tests/unit/test_transient.py tests/integration/test_breadboard.py tests/integration/test_breadboard_project.py tests/integration/test_schematic_ac.py tests/integration/test_meter.py tests/integration/test_transient.py tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py tests/gui/edit_history_checks.py tests/gui/autosave_checks.py tests/gui/breadboard_recovery_checks.py tests/gui/breadboard_control_checks.py tests/gui/measurement_recovery_checks.py tests/gui/backup_checks.py
python scripts/build_standalone.py --output rc57 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc57/CircuForge-0.5.53-x64-preview-Setup.exe --version 0.5.53 --previous rc56/CircuForge-0.5.52-x64-preview-Setup.exe --previous-version 0.5.52 --transfer-dir Standalone-0.5.53-Live
python planning/render_plan.py --output-dir rendered57
```

600 tests passed in 351.25 s. The withdrawn Tk checks covered top and
angled picks, immediate release, preview cancellation, a late button
response, a disconnected circuit and saved state. Synthetic FocusOut
did not fire in the withdrawn widget. The test invokes the registered
Tcl callback directly. No native visual or focus inspection was performed.
The plan renderer validated dependencies for 234 tasks.

A separate fresh-profile run opened NE555-Recovered.cforge with W1
at 65% and 0.901 Hz. Dragging 50 pixels left gave 40% and 1.310 Hz.
S1 open and B1 held both measured below the 0.1 mA LED threshold.
Closing the test window with B1 held left the saved button released.
All 2362 LED current samples matched a new run after recovery. The
original project hash stayed unchanged. NE555-Live.cforge reopened with
46 undo steps and SHA-256
`bdf700ef4bf967b7af1b287c00b3cb73138bb3effa64a3669b4a103b3b5704ff`.

Isolated fresh installation, reinstallation, upgrade from 0.5.52 and
removal passed on Windows. The layout and project fixtures survived.
Installer SHA-256
`3bf1c2332bbbb0371335c55342a624e9d12f95f2dc866761625a558f9e405edc`.
Transfer ZIP SHA-256
`cc1e1a85c2c79615af1e1d5995030a0f28fb7901a52adbc3196649fc817dd142`.
Both hashes matched their sidecars and all six ZIP entries passed CRC checks.

Both GitHub jobs passed on cc9769d,
[Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/53185888110)
and [KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/53185888121).

## P8-C116 Local breadboard recovery in 0.5.52

Runtime 0c92fb6. [Recovery steps](../docs/DESKTOP.md#breadboard-recovery-in-0552).
Completed edits, probes, view changes and completed meter captures use the
same SQLite transaction as the project revision. The board can differ
from the schematic. Captures share payloads by digest. A broken trace
does not hide the board and a broken draft does not hide the schematic.
The existing 50 automatic revisions per project and 100 reversible board
edits apply. Uncommitted text and unfinished jumper gestures are excluded.
Opening a revision does not write a new one or run ngspice.

Commands with local build and transfer paths abbreviated

```powershell
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/unit/test_breadboard.py tests/unit/test_breadboard_store.py tests/unit/test_backups.py tests/unit/test_project_store.py tests/unit/test_measurement_store.py tests/unit/test_desktop_model.py tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/unit/test_package_mesh.py tests/unit/test_portable.py tests/unit/test_pcb_revisions.py tests/unit/test_fabrication.py tests/unit/test_schematic_plane.py tests/unit/test_meter.py tests/unit/test_transient.py tests/integration/test_breadboard.py tests/integration/test_breadboard_project.py tests/integration/test_schematic_ac.py tests/integration/test_meter.py tests/integration/test_transient.py tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py tests/gui/edit_history_checks.py tests/gui/autosave_checks.py tests/gui/breadboard_recovery_checks.py
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/gui/measurement_recovery_checks.py tests/gui/backup_checks.py
python scripts/build_standalone.py --output rc56 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc56/CircuForge-0.5.52-x64-preview-Setup.exe --version 0.5.52 --previous rc55/CircuForge-0.5.51-x64-preview-Setup.exe --previous-version 0.5.51 --transfer-dir Standalone-0.5.52-Recovery
python planning/render_plan.py --output-dir rendered56
```

The first group had 587 passes and one failure. The disk-full test
double rejected the new bench argument before raising the intended
OSError. 1be99f7 accepts it, asserts it is absent for the schematic-only
case, and adds the board recovery suite to Windows CI. The isolated
regression passed. The full rerun passed 588 checks in 280.75 s.
The separate measurement and backup group passed
9 checks in 13.69 s. All UI checks used withdrawn widgets.

Three disposable processes terminated without cleanup after a measured
edit, inside a subsequent uncommitted transaction and with the LED
unplugged. SQLite integrity and foreign keys passed after each restart.
Resume breadboard restored the board, probe and redo state even with a
blank schematic. Undo restored the missing 26th wire in the incomplete
case. A separate test forced a write failure and retried in the same
window. Backup restoration recovered an intentionally damaged trace.

In a fresh profile the local NE555-Bench.cforge ran at 1.310 Hz.
Changing W1 from 40% to 65% and jumper 14 to Blue left the schematic
at 40%. With no portable save, the process exited via os._exit(78).
Reopening revision 5 restored the 43-step board, current probe at A20
and 0.901 Hz capture. All 2245 LED samples matched a fresh ngspice 47
run exactly. The source file hash was unchanged. The post-recovery
export NE555-Recovered.cforge reopened with SHA-256
`d3d687adfd5294a586cbbf08b133bcb715d74246d3b42dc146385c2fd8fe82d1`.

Isolated Windows fresh install, reinstall, upgrade from 0.5.51 and
uninstall passed. Project and layout fixtures survived. Installer SHA-256
`afbce20eba4627cd8d585047be0c15e479dbdfc2e7aa2c8a31bf53b9bcf0750c`.
Transfer ZIP SHA-256
`28ffcdaca86d2ecf9b24c105be7ab3e81390790e067caa16c70c7aa18aafb9a6`.
Both matched their sidecars and all six ZIP entries passed CRC checks.

The [original Windows run](https://github.com/Omidf28/CircuForge/actions/runs/53140132195)
reproduced the disk-full test double failure. The
[updated Windows run](https://github.com/Omidf28/CircuForge/actions/runs/53140634095)
passed with the additional breadboard checks.
[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/53140132194)
passed on the runtime commit. Roadmap generation validated 233 tasks.

## P8-C115 Breadboard projects in 0.5.51

Runtime ed609c7. [Build instructions](../docs/DESKTOP.md#breadboard-projects-in-0551)
and [physical socket list](../examples/breadboard-flasher.json).
The CFORGE/1 manifest optionally stores an independent board draft,
its schematic of origin, up to 101 states including the current one,
orientation and probe selections. The optional meter block follows the
schematic measurements. The reader reconstructs the adapter geometry and
checks every history state. Older projects omit these fields. Schematic
autosave and JSON do not store this draft. Use Save .cforge.

Commands with local build and transfer paths abbreviated

```powershell
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/unit/test_breadboard.py tests/unit/test_desktop_model.py tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/unit/test_package_mesh.py tests/unit/test_portable.py tests/unit/test_pcb_revisions.py tests/unit/test_fabrication.py tests/unit/test_schematic_plane.py tests/unit/test_meter.py tests/unit/test_transient.py tests/integration/test_breadboard.py tests/integration/test_breadboard_project.py tests/integration/test_schematic_ac.py tests/integration/test_meter.py tests/integration/test_transient.py tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/gui/edit_history_checks.py tests/gui/autosave_checks.py
python scripts/build_standalone.py --output rc55 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc55/CircuForge-0.5.51-x64-preview-Setup.exe --version 0.5.51 --previous rc54/CircuForge-0.5.50-x64-preview-Setup.exe --previous-version 0.5.50 --transfer-dir Standalone-0.5.51-Breadboard
python planning/render_plan.py --output-dir rendered55
```

523 grouped checks passed in 204.17 s. The withdrawn Tk test placed
15 parts and 26 jumpers, edited and removed R6, undid both edits,
opened the saved draft with an empty schematic, then applied and
exported it. An unfinished board with redo survived transfer as well.
The separate schematic edit history and crash recovery group passed
11 checks in 24.64 s. No visible-window QA. The plan renderer validated
232 tasks.

The project integration test ran ngspice 47 for the reference, new
board and reopened board. Time, all net voltages and all pin currents
matched exactly, including the decoded saved measurement. P1 at D30
clears the button courtyard. The local NE555-Bench.cforge example
restored 41 undo steps to blank and 41 redo steps back to the same
board. In a clean profile, the saved A20 current appeared before a
fresh run. A20, J16 and +6 then matched all 2362 CSV samples each
(rtol 1e-8, atol 1e-9). At 40% wiper the LED gave 1.310 Hz, 54.5%
duty, 2.392 mA RMS and 3.138 mA peak. J16 measured 3.799 V RMS.
Local Breadboard-Lab.zip passed CRC with SHA-256
`c9a3d49001be6d7b6bc54ea6ee4c81622a524daa4c6fe2494635fc8d70ed3291`.

Isolated Windows fresh install, reinstall, upgrade from 0.5.50 and
uninstall passed. Both the fixture layout and portable project survived.
Bundled RC checks measured 1591.49 Hz across all four installations.
Installer SHA-256
`23165f0b531e5a47b8ae757fe5648f395fcaa3279e793e264f4a7d7050549cc3`.
Transfer ZIP SHA-256
`4b97bc56be6d04490a49994e764478e06e481fb629f89d733c65e74a354adfd0`.
Both matched their sidecars. All six ZIP entries passed CRC.

GitHub checks passed on ed609c7,
[Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/53137897464)
and [KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/53137897286).

## P8-C114 Interactive breadboard tools in 0.5.50

Runtime 9f1fa07. [Lab steps and persistence](../docs/DESKTOP.md#breadboard-tools-in-0550).
The 300 main contacts now have 60 additional rail contacts. Each rail is
one ideal node. Moves preserve connected jumper ends. Temporary probes
read differential voltage or current entering the chosen component pin.
Only applied connectivity persists in the saved schematic.

Commands with local build and transfer paths abbreviated

```powershell
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/unit/test_breadboard.py tests/unit/test_desktop_model.py tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/unit/test_package_mesh.py tests/unit/test_portable.py tests/unit/test_pcb_revisions.py tests/unit/test_fabrication.py tests/unit/test_schematic_plane.py tests/unit/test_meter.py tests/unit/test_transient.py tests/integration/test_breadboard.py tests/integration/test_schematic_ac.py tests/integration/test_meter.py tests/integration/test_transient.py tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py
python scripts/build_standalone.py --output rc54 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc54/CircuForge-0.5.50-x64-preview-Setup.exe --version 0.5.50 --previous rc53/CircuForge-0.5.49-x64-preview-Setup.exe --previous-version 0.5.49 --transfer-dir Standalone-0.5.50-Bench
python planning/render_plan.py --output-dir rendered54
```

518 grouped tests passed in 191.65 s. Tk widgets stayed withdrawn.
The probe cursor check called the motion handler directly. No visible
window inspection was performed. Roadmap generation validated 231 tasks.

The local Probe-Lab.zip includes a project, CSV, combined offscreen
render, Persian guide and exercise. SHA-256
`bb5fcdc4a769d719be8a19f0766ba86403858b9cbb4a3e05e76fee5502a4dba5`.
Reopening in a fresh profile, moving R1, rewiring both rails and coloring
the LED jumper preserved the schematic with 26 jumpers. All three traces
matched the CSV at 2362 samples each (rtol 1e-8, atol 1e-9).
The four-second ngspice 47 capture measured 1.310 Hz. J16 relative to
ground gave 2.89549 V mean, 3.79895 V RMS and 4.98431 V peak-to-peak.
A20 gave 1.82320 mA mean, 2.39207 mA RMS and 3.13846 mA peak-to-peak.
The upper rail stayed at 5 V. The live panel shows one signal at a time.

Isolated Windows fresh install, reinstall, upgrade from 0.5.49 and
uninstall passed. The test project and layout survived. All four
installed checks measured 1591.487746 Hz using the bundled simulator.
Local installer SHA-256
`4af9089a6738a0b6463a649918935123e62f868753215d6af1ebde1bbf12ebdb`.
Transfer ZIP SHA-256
`a71699cf77b941160e57eb2b35d391cceb3ff91c52b1f5ed7e9c8462108d9050`.
Both matched their sidecars and all six ZIP entries passed CRC checks.

Both GitHub checks passed on 9f1fa07,
[Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/53135040269)
and [KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/53135040375).

## P8-C113 Solderless breadboard in 0.5.49

Runtime ad33751. [Lab exercise and scope](../docs/DESKTOP.md#breadboard-in-0549).
The two banks use five contacts per strip. Pin pairs persist through
Apply wiring and project save. Automatic placement, virtual R/C adapters
and jumper arcs are educational. No physical prototype was built.

```powershell
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/unit/test_breadboard.py tests/unit/test_desktop_model.py tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/unit/test_package_mesh.py tests/unit/test_portable.py tests/unit/test_pcb_revisions.py tests/unit/test_fabrication.py tests/unit/test_schematic_plane.py tests/unit/test_meter.py tests/unit/test_transient.py tests/integration/test_schematic_ac.py tests/integration/test_meter.py tests/integration/test_transient.py tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py
python -m pytest -q --tb=short -p no:cacheprovider tests/integration/test_breadboard.py
python scripts/build_standalone.py --output rc53 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc53/CircuForge-0.5.49-x64-preview-Setup.exe --version 0.5.49 --previous rc52/CircuForge-0.5.48-x64-preview-Setup.exe --previous-version 0.5.48 --transfer-dir Standalone-0.5.49-Breadboard
python planning/render_plan.py --output-dir rendered53
```

510 grouped tests passed in 193.66 s. The additional reversed-trimmer
integration test passed in 0.97 s. The withdrawn Tk check picked every
socket in two views. A wide canvas initially clipped the outer columns
and excluded J26 from mouse input. The final projection and unclipped
artists passed the check. Agg render review used no desktop screenshots.

The flasher maps 15 parts to 37 strips with 26 jumpers and 11 nets.
Removing A20–J26 disabled simulation with an open D1.1. Reconnecting it
restored 1.310 Hz. Rebuilding in reverse insertion order reproduced
all 2359 ngspice time, OUT and LED samples exactly. The 40% wiper
measured 416.2 ms on, 54.5% duty, 3.14 mA peak. D1 was still on at
0.65 s during startup. The saved ON and OFF renders use actual
measurements at 0.10 and 0.85 s. Reversing the two ends of W1 changed
the timing resistance from 40 to 60 kΩ and gave 0.961 Hz, 554.9 ms on
and 53.3% duty. A two-stage RC drawing also ran with seven jumpers.

A separate clean profile followed the lab using Matplotlib mouse events,
applied the reversed connections, saved and reopened the project without
retaining stale traces and closed the view during another capture.
Breadboard-Lab.zip includes both portable samples, two renders, a socket
list and two guides. All seven files passed ZIP integrity checks.
SHA-256 `a571b7b45068480a0536a86a7d303c80875c0ce1fddf54c0e28c05abcf672ae3`.

The [Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/53017965135)
and [KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/53017965093)
workflows passed on ad33751. The additional reversed-wiper test ran locally.
Isolated fresh install, reinstall, upgrade from 0.5.48 and uninstall passed,
preserving project and layout. Both local SHA-256 sidecars matched and all
six entries of the transfer archive passed CRC checks.

```text
EXE 156982ec7f3c7e5afafeebbf8c961d8828a86b524ea503b7cb909688b4ea6023
ZIP f02e9b07c6cc4b92a224ca05346d7acb5da7c78d0195f8053bbbe6dbf9883ec9
```

## P8-C112 Live wiper preview in 0.5.48

Runtime 448be37. [Usage and measurement definitions](../docs/DESKTOP.md#live-dial-preview-in-0548).
The preview runs on the existing single worker. Release can reuse the
capture, including an in-flight result. Use Run to retain raw files.
The [KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52917888145)
and [standalone installer](https://github.com/Omidf28/CircuForge/actions/runs/52917888176)
workflows both passed on 448be37. The subsequent changes cover tests and documentation.

```powershell
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/unit/test_desktop_model.py tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/unit/test_package_mesh.py tests/unit/test_portable.py tests/unit/test_pcb_revisions.py tests/unit/test_fabrication.py tests/unit/test_schematic_plane.py tests/unit/test_meter.py tests/unit/test_transient.py tests/integration/test_schematic_ac.py tests/integration/test_meter.py tests/integration/test_transient.py tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py
python scripts/build_standalone.py --output rc52 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc52/CircuForge-0.5.48-x64-preview-Setup.exe --version 0.5.48 --previous rc51c/CircuForge-0.5.47-x64-preview-Setup.exe --previous-version 0.5.47 --transfer-dir Standalone-0.5.48-Live
python planning/render_plan.py --output-dir rendered52
```

500 tests passed in 147.37 s including the delayed worker test. Withdrawn
Tk widgets received Matplotlib events. Esc restored the earlier trace and
left history unchanged. A superseded capture never replaced the latest
setting. Releasing mid-run committed the requested value once and retained
copper. A separate check with the 0.5.47 portable sample closed the board
while a capture was pending. All five temporary run directories were removed.
The injected failure test checked partial-file cleanup. No visible UI QA.

The first GUI assertion expected the ideal 52.2% after rounding at W1=100%.
ngspice measured 52.1%. The regression now compares with 120/230 within
0.2 percentage points and checks on-time independently. For W1=0 to 100%
in 1% increments use measure_transient with a four-cycle 1 Hz sine generator
on the saved flasher, then pulse_window and led_summary on D1 at 0.1 mA.
Frequency decreased monotonically and on-time increased monotonically.
Across all 101 actual ngspice 47 runs, maximum displayed duty error versus
100 × (20 + W1)/(30 + 2 × W1) was 0.07895 percentage points. Maximum
displayed on-time error versus ln(2) × (20 + W1) × 10 ms was 0.09556%.
These are software comparisons with an ideal astable, without bench data.

Fresh install, reinstall, upgrade from 0.5.47 with layout and project
preserved, and uninstall passed in isolation. Both sidecars matched.
All six ZIP entries passed CRC checks. Local SHA-256 values follow.

```text
CSV 3c2b4c4b5d275c000cd4a97c43497c4c1bd092f1f042ae291151d1067da33fc2
EXE 2dd7153202774d3fd600d641df999aac2e9331885b73f08658ce940701cb9788
ZIP cdfee8bf5164047a61ca6dee0dc6d35729f833e9e698691edd14d707c5625913
```

## P8-C111 Operate the 3D flasher in 0.5.47

Runtime 13acb83 and 130108c. [Controls, footprints and limits](../docs/DESKTOP.md#interactive-3d-flasher-in-0547).
The board uses educational through-hole patterns. No physical build was
verified. Interactive meshes are rendered by CircuForge.

```powershell
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/unit/test_package_mesh.py tests/unit/test_portable.py tests/unit/test_pcb_revisions.py tests/unit/test_fabrication.py tests/unit/test_schematic_plane.py tests/unit/test_meter.py tests/unit/test_transient.py tests/integration/test_schematic_ac.py tests/integration/test_meter.py tests/integration/test_transient.py tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py
python scripts/build_standalone.py --output rc51c --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc51c/CircuForge-0.5.47-x64-preview-Setup.exe --version 0.5.47 --previous rc50/CircuForge-0.5.46-x64-preview-Setup.exe --previous-version 0.5.46 --transfer-dir Standalone-0.5.47-Flasher3D
python planning/render_plan.py --output-dir rendered51
```

475 local tests passed in 169.94 s. The Tk test dispatched Matplotlib
mouse events to a withdrawn editor. Dragging W1 to both stops produced
4.803 and 0.627 Hz in ngspice. Pressing B1 and opening S1 independently
stopped D1. Releasing and closing restarted it. The panel measured
LED current, using the same fresh capture policy as Live controls.
Switching away stopped playback. The old 0.5.46 portable sample reopened
and a new transient reproduced the stored LED samples. Peak was 3.138 mA.

Separate hidden checks verified front picking at four angles, rear rejection,
ON and OFF changes of the 3D lamp, release during a pending job and Undo
after a 40% to 65% adjustment (1.310 to 0.901 Hz). Existing copper survived.
Agg render checks confirmed a visible gold pointer at 0%, 40% and 100%
after replacing a raised stripe which the dial lid could hide. No native
screen capture or visible window testing was performed.

The example has 37 pads on 15 parts. Default routing used 459.856 mm and
three vias. Rotating T1, W1, S1 and B1 by 90° gave 477.606 mm and five vias.
Local DFM and CRC checks passed for the 11-member fabrication ZIP after
adding missing B, S, T and W silkscreen glyphs. NE555-3D.zip contains
the routed portable sample, editable KiCad board, fabrication ZIP, renderer
preview and two guides. Six entries passed CRC checks. SHA-256
`c94d7fa79ea94c69be12635cd160dac81d38b91d3a7703fece3466dd241db55e`.

The [native KiCad connectivity job](https://github.com/Omidf28/CircuForge/actions/runs/52835042414)
passed pad and net checks plus DRC before and after native save at both angles.
The Windows handoff in the same run and the separate
[Windows standalone workflow](https://github.com/Omidf28/CircuForge/actions/runs/52835042411)
also passed on 130108c.
Two preliminary builds became stale during glyph and pointer changes and were
rejected by the source checks. Only rc51c is accepted locally. Isolated fresh
install, reinstall, upgrade from 0.5.46, project and layout retention and
uninstall passed. Both SHA-256 sidecars matched and six ZIP entries passed CRC.

```text
EXE ae2ba2344713c4f8104ac40ab6f7c31e14573c89a5a2d6725818817682974a4c
ZIP e2abc33e9088329ef64ce879d40a9c56334a544b441e226d7760bea00fcd7195
```

## P8-C110 Live NE555 flasher in 0.5.46

Runtime 0371ff7. [Controls and model limits](../docs/DESKTOP.md#ne555-led-flasher-in-0546).
Each change requests a new bounded batch, with no continuous solver state.
Only the released sample configuration and steady switch and wiper edits
are saved during the momentary reset test. No PCB or hardware validation.

```powershell
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/unit/test_package_mesh.py tests/unit/test_portable.py tests/unit/test_pcb_revisions.py tests/unit/test_fabrication.py tests/unit/test_schematic_plane.py tests/unit/test_meter.py tests/unit/test_transient.py tests/integration/test_schematic_ac.py tests/integration/test_meter.py tests/integration/test_transient.py tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py
python scripts/build_standalone.py --output rc50 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc50/CircuForge-0.5.46-x64-preview-Setup.exe --version 0.5.46 --previous rc49/CircuForge-0.5.45-x64-preview-Setup.exe --previous-version 0.5.45 --transfer-dir Standalone-0.5.46-NE555
python planning/render_plan.py --output-dir rendered50
```

456 tests passed in 216.49 s after adding MΩ parsing to the independent
resistor-power check. Tk tests used withdrawn widgets without pixel inspection.
The live test drove W1, S1 and B1 through reset and release. Additional
checks changed W1 repeatedly during a pending run, saved and reopened
the final 90% setting (0.686 Hz) and closed the panel during another run.
The 15-part sample restored both transient and meter samples byte-for-byte
and opened in a clean profile.

With ngspice 47, measure_transient on led_flasher() with W1 from 0%
through 100% in 10% increments and a four-cycle 1 Hz sine drive gave
these D1 rates in Hz via pulse_window at 100 µA.

```text
4.803030  2.881992  2.058557  1.601096  1.309986  1.108449
0.960655  0.847636  0.758410  0.686181  0.626518
```

Maximum relative frequency error against the astable equation was
0.123791%. D1 peaked at 3.138 mA at 40%. Both resets kept current below
10 nA. Windows isolated setup, reinstall, upgrade from 0.5.45 and uninstall
passed with project and layout preserved. Both SHA-256 sidecars matched
and all six ZIP members passed CRC checks.

```text
EXE 6db0394178eab2b18b494cb435d5789ae54b585a92901a7ef7c7bbecc56ce93a
ZIP bce1086abd85969d49e011c26baede46a9009905d2f5255b51755e3dfd056506
```

## P8-C109 Powered op amps in 0.5.45

Runtime 36f1b9f. [Pin mapping, usage and model limits](../docs/DESKTOP.md#powered-op-amps-in-0545).
The old three-pin model stays available. The five-terminal model requires
V− at J1.3 and V+ at P1. Both package choices preserve the same schematic
terminal order. Physical pads 1, 5 and 8 remain isolated obstacles. Package
changes clear routing and cross-package copper restores are rejected.

### Reproduction

```powershell
python -m pytest -q --tb=short --capture=sys -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/unit/test_package_mesh.py tests/unit/test_portable.py tests/unit/test_pcb_revisions.py tests/unit/test_fabrication.py tests/unit/test_schematic_plane.py tests/unit/test_meter.py tests/unit/test_transient.py tests/integration/test_schematic_ac.py tests/integration/test_meter.py tests/integration/test_transient.py tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py
python scripts/build_standalone.py --output rc49 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc49/CircuForge-0.5.45-x64-preview-Setup.exe --version 0.5.45 --previous rc48b/CircuForge-0.5.44-x64-preview-Setup.exe --previous-version 0.5.44 --transfer-dir Standalone-0.5.45-OpAmp
python planning/render_plan.py --output-dir rendered49
```

443 tests passed in 184.04 s. GUI checks used withdrawn Tk widgets.
The sample image uses the assembly renderer and captured data on Agg.
No laptop screen inspection was performed.

### Measurements and exports

The **5 V buffer** uses a 10 kΩ load. ngspice 47 gave the same AC
crossing of 999989.942 Hz for each package. With a 1 kHz, 4 V peak
sine at 2.5 V offset, both outputs clipped at 0 and 5 V and sourced
0.5 mA peak. A separate 100 kHz, 1 V peak sine centered at 2.5 V
stayed within 1.77 µV of the analytical closed-loop waveform after
the first period. The internal compensation RC was rescaled at fixed
10 Hz pole after a long pulse simulation exceeded the sample limit.
The 16-cycle LED regression passed without relaxing the limit.

| Local sample | Copper mm | Vias | Captures |
|---|---:|---:|---|
| DIP-8 | 138.790 | 0 | AC, Transient, Meter |
| SOIC-8 | 144.780 | 0 | AC, Transient, Meter |
| SOIC-8 with red LED and 1 kΩ | 179.171 | 1 | Transient, Meter |

Each reopened offline with identical copper and encoded measurements.
The LED load drew 3.154 mA peak. Its 3D lamp was on at 0.3 ms and off
at 0.8 ms. Separate rear-fill runs at the 100 mA width preset passed
DFM with 1, 2 and 1 stitches respectively. OpAmp-boards.zip contains
three portable projects, KiCad boards, fabrication archives and the
preview. All ten members passed CRC checks. Archive SHA-256
`4be1088792d175b739f2bae4cc956f91e449895b15033eb666b71114c25a0f1a`.

[KiCad verification](https://github.com/Omidf28/CircuForge/actions/runs/52751849364)
passed native DRC and pad checks before and after save for each package
at 0° and 90°. [Windows verification](https://github.com/Omidf28/CircuForge/actions/runs/52751849334)
also passed. Local isolated installation, upgrade from 0.5.44 and removal
passed with project and layout preserved. Both local SHA-256 sidecars
matched. All six ZIP members passed CRC and the Persian guide matched.
The user's installation was left unchanged.

| Local file | SHA-256 |
|---|---|
| Setup | `ccda67d18e242df674170d19a15c05804fb1f4084a94704aba2844dc01c24134` |
| Transfer ZIP | `d6d6036d052d3d302a8cd244a75b6f2161f05582de2058b870f9f910085e2d47` |

## P8-C108 Radial inductor boards in 0.5.44

Runtime 37a9176 and 0323e6e. [How to use the board](../docs/DESKTOP.md#radial-inductors-in-0544)
and [placed RL example](../examples/radial-rl.json). The 8 mm radial teaching
footprint uses 5.08 mm lead spacing. Terminal 1 is square. The AC, transient
and meter models remain ideal. The illustrated turns have no electrical
calibration. The op amp still has no physical power pins or board package.

### Automatic checks

The final grouped local run passed 918 tests in 256.05 s, including
withdrawn Tk widgets. No visible desktop inspection was used. The first Agg
render exposed a depth sorting defect near the bottom winding. Shortening
the core facets fixed the occlusion. The new geometry test checks that
the wire clears the core and that axial walls are shorter than a turn.
The editor test moves and rotates L1, autoroutes, draws both sides, reloads
the AC result and copper and verifies that rotating again clears routing.
Legacy simulation-only L projects with no board payload remain readable.

```powershell
python -m pytest -q --tb=short -p no:cacheprovider --capture=sys -W error::pytest.PytestUnraisableExceptionWarning tests/unit/test_schematic.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_board_heat.py tests/unit/test_portable.py tests/unit/test_fabrication.py tests/unit/test_package_mesh.py tests/integration/test_meter.py tests/unit/test_schematic_plane.py tests/unit/test_pcb_revisions.py tests/unit/test_board_placement.py tests/unit/test_kicad_board.py tests/unit/test_cam_review.py tests/unit/test_standalone.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_board_heat.py tests/unit/test_project_store.py tests/unit/test_revisions.py tests/unit/test_revision_demo.py tests/unit/test_edit_history.py tests/unit/test_measurement_store.py tests/unit/test_backups.py tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py
.venv/bin/python -m pytest -q -ra --junitxml evidence/schematic-tests.xml tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_fabrication.py tests/integration/test_schematic.py
python scripts/build_standalone.py --output rc48b --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc48b/CircuForge-0.5.44-x64-preview-Setup.exe --version 0.5.44 --previous rc47/CircuForge-0.5.43-x64-preview-Setup.exe --previous-version 0.5.43 --transfer-dir Standalone-0.5.44-RL
python planning/render_plan.py --output-dir rendered48
```

The [Windows job](https://github.com/Omidf28/CircuForge/actions/runs/52599893927)
passed for 0323e6e. Its receipt matched the local one within 1e-11 relative
and 1e-15 absolute tolerance, excluding the installer hash and the upgrade
baseline (CI used 0.5.0).
The [KiCad 9 job](https://github.com/Omidf28/CircuForge/actions/runs/52599893933)
passed on Linux. It checks the stock
RL drawing with L1 rotated 270° before and after a native save. The compact
JSON uses a separate placement with L1 and R1 at 90°.

### Compact board evidence

ngspice 47 at 10 mH and 1 kΩ with an ideal input and unloaded output
measured 15915.260513 Hz against 15915.494309 Hz from R/(2πL).
Relative error was 0.001469%. The 0–5 V pulse produced 5 mA peak
current. Interpolating between 20% and 80% of the rising current and
dividing the time interval by ln(4) gave 10.021 µs against 10 µs.
The sum of the two sensed L1 terminal currents was zero at every sample.

The default route used eight traces, 75.269553 mm and no vias. All
ten local DFM checks passed. Separate 100 mA preset runs with rear
ground fill passed copper checks at all four quarter turns, each with
one stitching via. The local RL.cforge round-tripped all three captures
and copper. Reloading the JSON reproduced the same route, KiCad PCB
bytes and all 11 fabrication members in RL-lab.zip.

The first local build used the earlier mesh. Its source hash differed
from the revised checkout and the installer checker correctly rejected
it. The clean rc48b rebuild matched the current source and passed
isolated installation, upgrade from 0.5.43, project and layout retention,
and uninstallation. All six transfer members passed CRC. Both local
SHA-256 sidecars and the Persian guide matched. No live installation changed.

| Local artifact | SHA-256 |
|---|---|
| Setup | `32191d190c5bd474f74d7c2089089f5d0c8c5a6769cc975be96b64ae57cdd042` |
| Transfer ZIP | `5e2354c8c020ac08c65ed733213b0b60e89b795df23935169020319c627498fd` |
| RL-lab.zip | `12d60e45358fe314c3c7ec15a6a26cf018beca85cb86b63bf56168a64670620f` |

## P8-C107 Semiconductor boards in 0.5.43

Runtime cdf9bc6. [Placement, playback and pin order](../docs/DESKTOP.md#semiconductor-boards-in-0543).
The custom editor now supports through-hole D, LED, Q, M and P1 packages.
The reference RC footprint table stays separate. KiCad exports include
the embedded footprint and connectivity. Meshes are local to the preview.
These pin orders and dimensions require a datasheet check before manufacture.

### Automated checks

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic_ac.py tests/gui/schematic_ac_checks.py -k "device_board or led_board or component_examples" --capture=sys --tb=short
python -m pytest -q -p no:cacheprovider tests/unit/test_portable.py tests/gui/schematic_ac_checks.py --capture=sys -k "legacy_semiconductor or led_board" --tb=short
python -m pytest -q -p no:cacheprovider tests/gui/schematic_ac_checks.py -k "editor_search_and_mode or led_board" --tb=short
python -m pytest -q -ra --junitxml evidence/schematic-tests.xml tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_fabrication.py tests/integration/test_schematic.py
python scripts/build_standalone.py --output rc47 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc47/CircuForge-0.5.43-x64-preview-Setup.exe --version 0.5.43 --previous rc46b/CircuForge-0.5.42-x64-preview-Setup.exe --previous-version 0.5.42 --transfer-dir Standalone-0.5.43-semiconductor-board
python planning/render_plan.py --output-dir rendered47
```

The first three focused runs passed 11, 3 and 2 checks respectively.
The initial grouped GUI run caught an obsolete assertion requiring the
half-wave board button to be disabled. Its replacement checks both the
enabled diode board and the unsupported RL board.
The final local runs passed 764 unit and integration tests plus 174
withdrawn GUI checks (132 + 18 + 4 + 20). Four visible layout cases
were deselected. Rendered images used the Agg backend. No native
window or screen capture was used for visual QA.

[Windows standalone checks](https://github.com/Omidf28/CircuForge/actions/runs/52542316056)
passed, including the 0.5.0 upgrade. The downloaded receipt agreed with
the local run within relative 1e-11 and absolute 1e-15, excluding the
different baseline version and installer hash. CI and local packages
have separate checksums. The local values appear below.

[Native KiCad 9 job](https://github.com/Omidf28/CircuForge/actions/runs/52542316128)
checked the Zener, alternating LEDs, NPN, PNP, NMOS and PMOS at 270°.
Before and after native save, each pin matched its position, drill and
net. No DRC errors, open connections or dangling vias were found.
This check allows other warnings, including local library differences.

The twelve 0.5.42 lab files loaded with empty legacy board data. After
routing, each exported a KiCad PCB and passed local fabrication checks.
The new local PCB-lab.zip contains twelve boards and twelve projects.
All reopened with identical copper and 24 matching encoded instrument
results. SHA-256 `0d49efd928a0edba2d85a01bbedc29a73a422641171ac55be69a699423a53f3f`.
The withdrawn editor replayed six colors offline. At current extrema,
the rendered face colors matched the selected tint when on and dimmed
when off. The live ngspice 47 scope drove red at 0.25 ms, blue at 0.75 ms
and both off at 1 ms. Closing the scope kept the board paused at its cursor.
Changing a model invalidated the old replay.

An additional withdrawn test moved each listed part by (+1.25, −1.5) mm,
rotated 90°, checked copper invalidation, invoked Autoroute, waited for the
worker and checked the reopened portable sheet, copper and timeline.

| Project | Ref | New copper mm | Vias |
|---|---|---:|---:|
| Alternating LEDs | D1 | 156.147 | 0 |
| PNP switch | Q1 | 211.943 | 0 |
| PMOS switch | M1 | 157.958 | 0 |
| Zener 3.3 V | D1 | 142.755 | 0 |

Isolated local installation, upgrade from 0.5.42 and removal passed.
Layout and project survived the upgrade. Both cutoff readings were
1591.4877459159616 Hz. All six transfer members passed CRC checks,
the packaged Persian guide matched the source and both SHA-256 files matched.
The user's live installation was left untouched.

| Local artifact | SHA-256 |
|---|---|
| Setup | `eb42b54bcf7b9f79a4f26e6eee3ee9700237ee014839f9661843985134cc2da4` |
| Transfer ZIP | `db47fc11ae267c3bfc6234c1ea6b4a7bb21fb49ed641b3a6c8465e64e65821d4` |

## P8-C106 Semiconductor library and LED playback in 0.5.42

Runtime 07f0097. [User guide and limits](../docs/DESKTOP.md#semiconductors-and-led-playback-in-0542).
New models include two Zeners, five additional LED colors, PNP and
both N and P channel Level 1 MOSFETs. The simulator ties bulk to source
inside the current sensors. MOSFETs use Transient and Meter only.
The D and Q pins preserve their original order. Model names are selected
from typed lists. No model text or external model files are accepted.

### Measurements

ngspice 47, ideal sources, 27 °C. The Zener examples use 1 kΩ and
4.3 or 6.1 V peak sine drives. Reverse clamp peaks were 3.299999
and 5.099999 V. The 0–5 V pulse switch tests produced these VOUT ranges.

| Example | Minimum V | Maximum V |
|---|---:|---:|
| PNP | 0.00000000502 | 4.929601 |
| NMOS | 0.00713943 | 5.000000 |
| PMOS | 0.00000000501 | 4.992861 |

In the two-LED example, independent meter traces matched the anode
channels recorded by transient analysis. Peak currents were 3.15387
and 2.10282 mA for red and blue. Tk checks covered automatic playback,
pause and seek at 0.25, 0.75 and 1 ms, synchronized canvas fills,
timer cancellation and playback of recovered samples without ngspice.
The animation is a time-scaled replay after batch completion. The
0.1 mA threshold is illustrative. No optical calibration is claimed.

The local Semiconductor-lab.zip holds twelve .cforge projects with
Transient and Meter data. Each reopened through a withdrawn editor
with no simulator available. All 24 encoded captures matched. All
seven LED projects replayed. The accompanying 50-frame GIF plots one
measured cycle at two seconds per cycle. It is a separate data plot.

### Verification

Two portable tests initially failed because the new metadata changed
older exports. Empty LED channel lists are now omitted and the original
byte comparisons pass. A subsequent editor indentation error was fixed.
The build guard rejected the rc46 attempt because source changed.
Only the separate rc46b build is used below. Python 3.12 with PYTHONPATH=src.
The five regression commands in P8-C102 include the added tests.

```text
python -m pytest -q -p no:cacheprovider --capture=sys --tb=short tests/integration/test_transient.py tests/unit/test_schematic_ac.py tests/unit/test_portable.py -k "led or semiconductor or zener or transfer or models_never"
python -m pytest -q -p no:cacheprovider tests/gui/schematic_ac_checks.py -k "led_scope or semiconductor or library or component_examples or diode" --tb=short
python scripts/build_standalone.py --output rc46b --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc46b/CircuForge-0.5.42-x64-preview-Setup.exe --version 0.5.42 --previous rc45/CircuForge-0.5.41-x64-preview-Setup.exe --previous-version 0.5.41 --transfer-dir Standalone-0.5.42-led-studio
python planning/render_plan.py --output-dir rendered46
```

756 unit/integration and 173 withdrawn GUI tests passed (131 + 18 +
4 + 20). Four visible layout cases were deselected. These checks cover
widget state and timing. No visual inspection of the app was performed.
The three earlier 0.5.41 diode projects round-tripped unchanged after
whitespace normalization and reopened with no fabricated LED data.
The 1,201-point AC checks also passed on a PNP substitution and a
forward-biased Zener. The reverse knee was tested in time-domain runs.

The unsigned Windows preview passed fresh installation, upgrade from
0.5.41 and uninstall. A separate check_standalone.verify call with
0.5.39 as the previous installer passed too. The six transfer ZIP
entries passed CRC and the Persian guide matched. The frozen archive
contained the LED, probe and scope modules. Device traces and replay
were exercised against source, with the user's live installation unchanged.

Local Setup SHA-256
`22070503494afce68b5c45e4eda385b59a7f54e2306e81d668a66bf0c328afda`.
Local transfer ZIP SHA-256
`9ad9bbe785a057070583a51a2041bc42bc7c56c7bc1247e22e0afad42b4bf81b`.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52536722864)
and [Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52536722923)
passed on 07f0097. The CI upgrade started at 0.5.0. The CI and local
receipts agreed within 1e-11 relative or 1e-15 absolute tolerance
excluding the installer hash and upgrade origin.

## P8-C105 Diode models in 0.5.41

Runtime 201a9ab. [Guide and load assumptions](../docs/DESKTOP.md#diode-models-in-0541).
The simulation-only D symbol accepts three fixed junctions. The netlist
emits a single definition for each used type. The independent nodal
reference now keeps each diode's saturation current and ideality through
source masking. The NPN and default Silicon parameters are unchanged.

### Measurements

Python 3.12, PYTHONPATH=src and ngspice 47. For each model the integration
test solves the scalar 1 kΩ load line by bisection, checks small-signal
gain at 1 V DC on the clamp, then compares transient peak and current
on a half-wave circuit. It also checks anode/cathode current balance and
load current over the meter trace. The 1 kHz sine has 5 V peak and zero
offset. The observed clamp gains and rectifier peaks were:

| Model | Clamp V/V | Peak V | Peak mA |
|---|---:|---:|---:|
| Schottky | 0.03671969 | 4.693928 | 4.693928 |
| Silicon | 0.06524555 | 4.307082 | 4.307082 |
| Red LED | 0.9999952 | 3.153865 | 3.153865 |

The separate local Diode-lab.zip contains a plot and three half-wave
projects with their own AC, Transient and Meter captures. All nine
encoded arrays matched after export and import. With ngspice unavailable
in a fresh withdrawn editor, changing the selected model excluded stale
captures and Undo restored all three modes for each file.

21 focused tests passed. The five regression commands under P8-C102
include the new cases. The lab files and installed binaries stay local.

```text
python -m pytest -q --capture=sys -p no:cacheprovider tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/gui/schematic_ac_checks.py -k "diode or models_never or component_examples" --tb=short
python scripts/build_standalone.py --output rc45 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc45/CircuForge-0.5.41-x64-preview-Setup.exe --version 0.5.41 --previous rc44/CircuForge-0.5.40-x64-preview-Setup.exe --previous-version 0.5.40 --transfer-dir Standalone-0.5.41-diode-models
python planning/render_plan.py --output-dir rendered45
```

734 unit/integration and 168 withdrawn GUI checks passed, including the
focused tests. Four visible layout cases were deselected. No visual UI
inspection was performed. The generated roadmap matched all four files
and validated 222 tasks. The unsigned local preview passed fresh install,
upgrade from 0.5.40 and uninstall. A second check using the same command
with rc43, previous version 0.5.39 and no transfer directory also passed.
Both preserved layout and project bytes. The six ZIP entries passed CRC
and the Persian guide matched. The diode comparisons ran against source.

Local Setup SHA-256
`03e9bf7aa76dbb1a149840598a9e9bf087811a6d22b1b52af6e5b99625d48da4`.
Local transfer ZIP SHA-256
`89a7fdf1e5ceaf421c856556c5c31fa7f6692d5fd02eed5513cd734d84a76016`.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52531887375)
and [Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52531887562)
passed on 201a9ab. The CI upgrade started at 0.5.0. The CI and local
receipts agreed within 1e-11 relative or 1e-15 absolute tolerance
excluding the installer hash and upgrade origin.

## P8-C104 Live backup status in 0.5.40

Runtime d6a5815. [User guide](../docs/DESKTOP.md#backup-status-in-0540).
The panel shows snapshot time, file count and configured limit, total
snapshot bytes, destination free space, next scheduler check and the
earliest eligible copy time when applicable. The three-second refresh
keeps unsubmitted preferences and identifies a selection by path.
Closing the panel cancels its timer. When the last saved file disappears
the scheduler rechecks eligibility even without a new project edit.

24 focused checks passed after fixing disk usage for a library whose
directory does not exist yet. A separate real Tk event loop used a
withdrawn panel and a temporary C library with a temporary D destination,
15 minutes and 10 copies. It showed the first capture at 3.05 seconds,
one file, 0.04 MiB and 99.7 GiB free. Renaming only the temporary
destination simulated disconnection. Restore was disabled at 6.08 s
and available again at 9.12 s after restoring the directory name.
The unsaved 33-minute input and applied 15-minute interval survived.
No physical device was disconnected. No pixel review was performed.

Python 3.12 with PYTHONPATH=src and ngspice 47. The five P8-C102
regression commands include the expanded tests.

```text
python -m pytest -q tests/unit/test_backups.py tests/gui/backup_checks.py --tb=short -p no:cacheprovider --capture=sys
python scripts/build_standalone.py --output rc44 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc44/CircuForge-0.5.40-x64-preview-Setup.exe --version 0.5.40 --previous rc43/CircuForge-0.5.39-x64-preview-Setup.exe --previous-version 0.5.39 --transfer-dir Standalone-0.5.40-backup-status
python planning/render_plan.py --output-dir rendered44
```

727 unit/integration and 167 withdrawn UI checks passed (125 + 18 +
4 + 20), including the 24 focused checks. Four visible layout tests
were deselected. The unsigned local preview passed isolated fresh
installation, upgrade from 0.5.39, layout and project preservation
and uninstall. The six ZIP entries passed CRC, the Persian guide
matched the source and the local sidecars matched. The live test ran
against source. The generated files matched 221 validated roadmap tasks.

Setup SHA-256
`6a2cc31364c33455e006299672b5e097a9e78b57a49b28aa9ce3d266ff90340d`.
Transfer ZIP SHA-256
`d0cd373a448460341891e66a8795c4baa607472bbf65aa7c40dc06cc080a260b`.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52511561363)
and [Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52511561401)
passed on d6a5815. The CI upgrade started at 0.5.0. The CI and local
receipts agreed within 1e-11 relative or 1e-15 absolute tolerance
excluding the installer hash and upgrade origin.

## P8-C103 Backup settings in 0.5.39

Runtime 24c0d7e. [User guide](../docs/DESKTOP.md#backup-settings-in-0539).
The backup panel accepts a local parent folder, 1–1440 minutes and 1–100
copies. The original folder, 15 minutes and five copies remain the defaults.
The selected folder gets a per-library subdirectory. A write probe precedes
atomic settings replacement beside the database. Files in previous locations
stay untouched. When a selected drive goes offline, pending changes wait
for reconnection. The schedule runs while the application is open.

### Recovery evidence

The 20 focused checks include validation, write failures, restart,
offline retry, returning to local storage and isolation of two libraries.
Two extra Windows checks used temporary directories on C and D, withdrawn
Tk windows and disposable data. No actual project settings were changed.

1. Set the backup panel to a Persian path on D, one minute and one copy.
   With the project library on C, the first snapshot appeared after 2.94 s.
   After changing R1 to 7 kΩ, the second arrived 60.02 s later and replaced
   the first. After database damage and reopening, the persisted preferences
   located the D snapshot. Recovery restored the changed resistance and name
   and preserved the damaged original.
2. Open compare-pcb.cforge, remove and reinstate its copper, then back up
   locally and to D. After damaging the C database and restarting, restore
   from D and reopen through Projects. Timeline fingerprint, routed copper,
   generator presets, thermal settings and SHA-256 digests of all three
   measurement arrays matched. Returning to local storage showed the original
   local snapshot and left the D snapshot intact.

### Commands

Used Python 3.12, PYTHONPATH=src and ngspice 47. The five regression
commands under P8-C102 include the expanded backup test files.

```text
python -m pytest -q tests/unit/test_backups.py tests/gui/backup_checks.py --tb=short -p no:cacheprovider --capture=sys
python scripts/build_standalone.py --output rc43 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc43/CircuForge-0.5.39-x64-preview-Setup.exe --version 0.5.39 --previous rc42/CircuForge-0.5.38-x64-preview-Setup.exe --previous-version 0.5.38 --transfer-dir Standalone-0.5.39-backup-preferences
python planning/render_plan.py --output-dir rendered43
```

### Local acceptance

724 unit/integration and 166 withdrawn GUI checks passed (125 + 18 +
4 + 19). The focused checks are included. Four visible layout cases
were deselected. No visual inspection of the new controls is claimed.
The unsigned preview passed fresh installation, upgrade from 0.5.38,
project and layout preservation and uninstall. Cross-drive tests used
the source application. All six ZIP entries passed CRC, both sidecars
matched and the Persian guide matched the checkout. The generated
roadmap validated 220 tasks and matched all four checked-in outputs.

Local Setup SHA-256
`95321f3755792ce9230ed3ecb3624ba81d121c5f721490443e86d07a6d941f20`.
Local transfer ZIP SHA-256
`11a90783fcd1f43234d3994eace7e93afb24449b5541472fa35129f87ab9665b`.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52486238815)
and [Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52486238220)
passed on 24c0d7e. The CI upgrade started at 0.5.0. Both receipts agreed
within 1e-11 relative or 1e-15 absolute tolerance excluding the installer
hash and upgrade origin.

## P8-C102 Scheduled library backups in 0.5.38

Runtime d4a143b. [Recovery guide](../docs/DESKTOP.md#library-backups-in-0538).
The desktop checks three seconds after startup and every minute thereafter.
Changed libraries qualify after 15 minutes. Five local snapshots rotate
after publication. A background worker copies committed SQLite data via
the backup API, runs integrity and foreign key checks, and publishes a
timestamped file with a SHA-256 digest. The user can also request a copy.
Restore requires confirmation. It checks a private copy, refuses active
editors, journal files or observed changes and preserves the displaced
file before replacing it. Close other instances first. The change checks
do not provide an interprocess lock. Copies remain on the same disk and
contain private project data. Before-restore files stay outside rotation.

### Reproduction

Python 3.12, ngspice 47, PYTHONPATH=src. Only temporary test libraries
and withdrawn Tk windows were used. No screen or pixel verification.

```text
python -m pytest -q tests/unit/test_backups.py tests/gui/backup_checks.py --tb=short -p no:cacheprovider tests/unit/test_edit_history.py tests/unit/test_portable.py tests/unit/test_project_store.py tests/unit/test_measurement_store.py tests/gui/edit_history_checks.py tests/gui/autosave_checks.py tests/gui/measurement_recovery_checks.py -W error::pytest.PytestUnraisableExceptionWarning tests/unit/test_standalone.py tests/unit/test_revisions.py tests/unit/test_pcb_revisions.py --capture=sys
python scripts/build_standalone.py --output rc42 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc42/CircuForge-0.5.38-x64-preview-Setup.exe --version 0.5.38 --previous rc41/CircuForge-0.5.37-x64-preview-Setup.exe --previous-version 0.5.37 --transfer-dir Standalone-0.5.38-library-backups
python planning/render_plan.py --output-dir rendered42
```

110 focused checks passed. An earlier mixed run under default capture
passed 109 and failed while starting Tk for the live measurement fixture.
The reported tk.tcl file was present. The cause remains uncertain.
Windows CI keeps unit tests separate so GUI tests use tests/gui/pytest.ini.
The interval test advances a controlled clock across seven rotations.
A separate real Tk event loop observed the first automatic snapshot at
3.03 seconds. After replacing the test database with invalid bytes, all
12 distinct two-stage RC projects matched their original names and
drawings. The GUI test also recovered the timeline fingerprint, copper
and three measurement modes from compare-pcb.cforge after header damage.
Additional checks cover uncommitted writes, WAL, older fallback, failed
publication, manual backup, cancellation and concurrent modification.

The unsigned local standalone passed fresh install, upgrade from 0.5.37,
project and layout preservation and uninstall. Backup UI checks ran
against source. All six ZIP entries passed CRC and the Persian guide
matched the repository. Both local sidecar digests matched.

Setup SHA-256
`8a945dabc3ea553f620d4898357b1dc98f0365d3c32ef5a35fbe7d2a5fce9966`.
Transfer ZIP SHA-256
`7c213b69b98e1c41631d693a1c08e6b3eb5bb94b07c0dd6d39819b1f4557fcec`.

### Regression checks

The first local grouped UI run and [initial CI check](https://github.com/Omidf28/CircuForge/actions/runs/52479272380)
found an obsolete assertion expecting only the worker poll. Test commit
416fcae checks the exact pair of poll and backup timer IDs plus one
pending draw, then verifies no callbacks remain after closing. Runtime
files are unchanged. Final local results were 715 unit/integration and
165 withdrawn UI checks (125 + 18 + 4 + 18). Four visible layout cases
were deselected. The focused set above overlaps these totals.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py tests/unit/test_project_store.py tests/unit/test_portable.py tests/unit/test_revisions.py tests/unit/test_pcb_revisions.py tests/unit/test_revision_demo.py --tb=short -W "error:Attempt to set non-positive xlim" tests/unit/test_edit_history.py tests/unit/test_measurement_store.py tests/unit/test_backups.py
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/edit_history_checks.py tests/gui/autosave_checks.py tests/gui/measurement_recovery_checks.py --tb=short tests/gui/backup_checks.py
```

Direct roadmap output hit a file descriptor error. Rendering separately
validated all 219 tasks across nine phases. All four generated files
matched the workspace after applying the generated differences.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52479995500)
passed on 416fcae. [Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52479272313)
passed on d4a143b with upgrade from 0.5.0. CI and local receipts agreed
within 1e-11 relative or 1e-15 absolute tolerance excluding the installer
hash and upgrade origin. GitHub warned about Node 20 actions running on 24.

## P8-C101 Recover instrument data in 0.5.37

Runtime 9a1cb3a. [Recovery guide](../docs/DESKTOP.md#recover-measurements-in-0537).
The custom schematic library now saves the latest completed AC, Transient
and Meter measurements per editor, the selected waveform, all four
generator presets and applied thermal settings. Each recording includes
the schematic and generator used when measuring. A later electrical
edit hides incompatible data in Saved results and excludes it from
portable export. Undo can reveal that data again. A result arriving
after document replacement cannot attach to the new session, even if
both drawings are identical.

A successful measurement, applied heat settings or a valid generator
change triggers a save without adding a drawing history step. Generator
entries commit on Enter, focus loss or a 450 ms pause. Partial values
keep the last valid preset for that waveform. A crash before a pending
change commits can lose that change. Existing local revisions keep
their drawings and any history present. No instrument data is inferred
for legacy entries. Importing a portable file attaches its settings
and recordings only to its active local revision.

### Storage and verification

The current revision, timeline, settings and links to content-addressed
sample blocks commit in one SQLite transaction. The samples use the same
float64 layout, validation and derived metrics as portable files. No raw
SPICE text, executable paths or output directories are needed. Pruning
a draft removes its links, then deletes recordings without a remaining
reference. A damaged recording produces a warning and leaves other modes
accessible. Invalid settings trigger a warning and defaults.

The live recovery test ran AC, Transient and Meter on the two-stage RC
example with real ngspice. The Pulse drive used 1750 Hz and 33% duty.
The test applied 43 °C ambient, a 57 mW R2 rating and a 117 s cooling
interval, then the child process called os._exit(75). A fresh editor
opened a copy of only schematics.sqlite3 under a Persian path with an
unavailable simulator. All three sample digests matched. Reopening the
three viewers did not submit another job or add a revision. The existing
before-commit and after-commit process exit tests also check imported
recordings and instrument settings.

A separate storage exercise applied 112 successive network labels to
the routed compare-pcb.cforge fixture. The 50 retained autosaves and
active imported version referenced three distinct recordings through
153 links. Those payloads occupied 343,521 bytes in a 983,040-byte
database. Every retained recording matched the source samples. The
101-state timeline, integrity_check and foreign_key_check passed.
These sizes apply only to that fixture.

### Local acceptance and Windows preview

Used Python 3.12, PYTHONPATH=src and ngspice 47 with the four P8-C94
pytest commands below. Added tests/unit/test_edit_history.py and
tests/unit/test_measurement_store.py to the first and ran the GUI
command below separately. Final results were 707 selected unit/integration
checks and 163 withdrawn GUI checks (125 + 18 + 4 + 16), all passing.
Four unrelated visible layout tests were deselected. No screenshots,
mapped test windows or native input were used.

An earlier mixed run of 41 tests failed twice during Tk initialization
in the crash recovery fixture. Two reruns of that group passed, with
the original output capture and with --capture=sys. The precise cause
was not isolated. The fixture now collects old Tk callbacks on the main
thread, following the existing withdrawn editor fixture. Both crash
cases passed in the final grouped run.

```text
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/edit_history_checks.py tests/gui/autosave_checks.py tests/gui/measurement_recovery_checks.py --tb=short
python scripts/build_standalone.py --output rc41 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc41/CircuForge-0.5.37-x64-preview-Setup.exe --version 0.5.37 --previous rc40/CircuForge-0.5.36-x64-preview-Setup.exe --previous-version 0.5.36 --transfer-dir Standalone-0.5.37-measurement-recovery
python planning/render_plan.py --output-dir rendered41
```

The unsigned local preview passed isolated fresh installation, reinstall,
upgrade from 0.5.36 and both uninstalls. Project and layout bytes survived.
The installed runner reopened four timeline states and compared the three
recordings byte for byte, with generator and thermal settings intact.
The abrupt exit test ran against the source editor. Independent checks
verified source digest, installer and transfer hashes, ZIP CRC and Persian
guide. All three ZIP examples round-tripped through SQLite and back to
portable files in a Persian path without ngspice. Base64 contents matched
after normalizing whitespace.

Local Setup SHA-256
`a2937aabc2ce404a4e9f0f0b927c0a6fda4f4ae758b3ce659db7aa8821aa5dd2`.
Local transfer ZIP SHA-256
`74759ae79b6d77da856fd649ca42a84f514b9992830dfb18e74e09801f7ea93f`.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52476889012)
passed on 9a1cb3a with 370 checks across seven XML reports, including 59
in the history and storage group. No failures, skips or errors were recorded.
GitHub noted that two pinned actions targeting Node 20 ran on Node 24.

[Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52476889050)
passed on the same commit, including recovery in a fresh installation and
upgrade from 0.5.0. The CI and local receipts matched within 1e-11
relative or 1e-15 absolute tolerance apart from the installer hash and
upgrade origin. Both reported four states and all three autosaved modes.

## P8-C100 Autosaved Undo and Redo in 0.5.36

Runtime c82d8c3. [Recovery guide](../docs/DESKTOP.md#recover-a-draft-in-0536).
Each new custom editor revision can carry its own complete History list.
The SQLite row stores the active drawing and board with the compressed
timeline in the same transaction. The initial drawing, up to 50 autosaves
and manual checkpoints remain independent of the 100-operation limit.
Pruning an older row cannot break a retained timeline. A jump writes only
its destination. Opening a revision creates no new revision. Editing an
older revision still forks on the first write.

The additive nullable BLOB column supports previous libraries. The reader
limits both compressed and decoded input and checks the cursor against the
selected board and drawing. It validates copper for each distinct routed
state, with a cache of up to 101 immutable snapshots for repeated writes.
No timeline is inferred for an old revision. A damaged timeline leaves
the validated board and drawing available with a warning. Only the active
revision of a portable import receives the file's timeline. Local recovery
does not restore uncommitted text, gestures, simulation samples, generator
settings or thermal preferences. The RC practice board is separate.

### Abrupt exit checks

```text
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/autosave_checks.py --tb=short
```

Both tests passed in disposable Windows profiles. The editor opened the
routed two-stage board, cleared and restored copper, named a network,
rotated R2, changed R1 and disconnected a wire. It jumped to row three,
redid and undid once. A child process exited via os._exit(73) after
commit. A second test exited via os._exit(74) during a new branch after
inserting the next row and before committing. The child passed only a
revision ID and timeline digest to the test for comparison. Both recovery
runs opened the last complete row through Recover draft, matched the
digest, passed SQLite integrity_check, recovered three steps on each
side and visited all seven states through twelve Undo and Redo actions.
A subsequent branch discarded its own redo steps while the original
revision and history stayed intact. These tests cover process exit.
They do not simulate loss of power or damage to a physical disk.

In a separate three-process run on named-parallel-32.json (32 parts,
62 wires), the first editor committed 105 value changes, jumped to row 38
and exited abruptly. The second recovered 38 Undo and 62 Redo operations,
undid to the beginning, redid to the end and exited abruptly. The third
recovered all 100 Undo steps, jumped to rows 0 and 38 and round-tripped
the entire 101-state timeline through a portable export. The database
passed integrity_check. The 50 retained autosave timeline blobs totalled
580,883 bytes in that run.

A separate temporary library used the previous board-aware schema. It
kept the original board while importing the seven-state 0.5.35 sample.
A competing SQLite write lock produced an autosave warning without losing
the last committed revision. After release, the next successful edit
captured both changes. A fresh editor recovered the new five-step branch
and two Undo clicks brought back the previous board. No personal library
was opened.

### Local acceptance and Windows preview

Python 3.12, PYTHONPATH=src and ngspice 47. Used the four P8-C94 pytest
commands below, adding tests/unit/test_edit_history.py to the first.
The fifth command below includes both crash tests. All 699 selected
unit/integration checks and 158 withdrawn GUI checks (125 + 18 + 4 + 11)
passed, with four unrelated visible layout checks deselected. No screen
capture or global input was used.

```text
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/edit_history_checks.py tests/gui/autosave_checks.py --tb=short
python scripts/build_standalone.py --output rc40 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc40/CircuForge-0.5.36-x64-preview-Setup.exe --version 0.5.36 --previous rc39/CircuForge-0.5.35-x64-preview-Setup.exe --previous-version 0.5.35 --transfer-dir Standalone-0.5.36-autosave-undo-redo
python planning/render_plan.py --output-dir rendered40
```

The unsigned local preview passed fresh installation, reinstall, upgrade
from 0.5.35 and both isolated uninstalls. The saved project and layout
survived. The packaged app wrote and reopened four SQLite states including
a selective two-via restore. I checked the source digest, installer and
transfer hashes, ZIP CRC, Persian guide and three example file round trips
under a Persian path without ngspice. The abrupt exits used the source
editor. Installed checks wrote and reopened the database normally.

Local Setup SHA-256
`19fbf51ce56c5d89e6eef8611a0069cc2e59436e8e9836d6a5b2f05fd044382c`.
Local transfer ZIP SHA-256
`b3316d8ffc36c54683e57fdb082ac42aa74f4b40d52b3718311b1466a253f956`.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52401724282)
passed on c82d8c3. Seven XML reports recorded 362 checks, including
51 in the history group and both abrupt exit cases, with zero failures,
errors or skips. [Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52401724190)
passed on the same commit, including the separate crash tests and an
upgrade from 0.5.0. The receipt matched the local run within 1e-11
relative or 1e-15 absolute tolerance apart from the upgrade origin and
the independently built installer hash. Both runs recovered four
autosave states. GitHub noted that two actions targeting Node 20 ran
on Node 24.

## P8-C99 Portable Undo and Redo in 0.5.35

Runtime 118a1ff. [How to save and reopen](../docs/PORTABLE.md#undo-and-redo).
A custom project now carries the whole retained F9 timeline including
steps ahead of the arrow. The optional length-delimited JSON block sits
between the manifest and samples inside the existing digest. It has an
8 MiB limit within the 64 MiB decoded file limit. The cursor must select
the same schematic, routing settings and copper as the manifest. The
reader validates every distinct routed snapshot against its own board.
With zero edits the writer omits the block and length.

The editor restores both deques in place without replaying commands or
creating a local revision for every edit. Checkpoints, thermal settings
and compatible captures keep their existing scope. Review removed parts
and undone edits before sharing. The maximum is still 100 operations.
The separate practice board, unfinished edits and local SQLite recovery
do not supply portable Undo steps. Opening an older project starts a
new timeline. Use the exported file to resume one.

### Local verification

Python 3.12, PYTHONPATH=src and ngspice 47. Ran the four P8-C94 pytest
commands below, adding tests/unit/test_edit_history.py to the first,
then the panel command below. All 689 selected unit/integration checks
and 155 withdrawn GUI checks (125 + 18 + 4 + 8) passed. Four unrelated
visible layout cases were deselected. No desktop screenshots or
native input. The portable suite includes a 32-component drawing with
101 states, new checksums over invalid undo and redo boards, cursor
mismatches, oversize histories and legacy byte comparisons.

```text
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/edit_history_checks.py --tb=short
python scripts/build_standalone.py --output rc39 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc39/CircuForge-0.5.35-x64-preview-Setup.exe --version 0.5.35 --previous rc38b/CircuForge-0.5.34-x64-preview-Setup.exe --previous-version 0.5.34 --transfer-dir Standalone-0.5.35-portable-undo-redo
python planning/render_plan.py --output-dir rendered39
```

Separate restart check with ngspice unavailable and new temporary
profiles in two Python processes. In compare-pcb.cforge, clear and
restore the route, rename the first network Sense, rotate R2, change
R1 to 3k and disconnect J1.1 from R1.1. Jump to row 3 and export.
Only the new file was copied into the second working directory, with
a Persian filename. The second editor recovered all six action names,
three undo steps, three redo steps, 11 stored revisions, three sets of
samples, 24 traces and three vias. A resave before editing matched the
file byte for byte. Twelve single steps matched the expected snapshots
and SQLite. Four direct jumps restored identical KiCad board bytes.
An R1 edit to 5k branched successfully and left the original intact.

A separate stress check saved 101 routed states with distinct network
labels and cursor 52. The 592,865-byte file round-tripped. All 10,201
ordered pairs of cursor positions returned the right destination and
preserved the ordered snapshots and stack lengths.

### Windows verification

The unsigned local setup passed fresh install, reinstall, upgrade from
0.5.34 and both isolated uninstalls. The existing project and layout
survived. The frozen self-test also reopens two undo steps and one
redo step, visiting the selectively restored two-via board. Independently
checked source digest, installer and ZIP hashes, ZIP CRC, guide bytes
and byte round trips for all three bundled examples under a Persian
path without ngspice. The six-edit example is a separate local file.

Local Setup SHA-256
`c2987090cd88893fb9dcc5d1fb7ac9883ecb080f55aba1e421be1e2890fad6d3`.
Local transfer ZIP SHA-256
`c159cd0e17eaa4fe432c84c2706df5af814b0cea8646da11019ac3e143fe4bf5`.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52393535020)
passed on 118a1ff. Seven XML reports covered 344 tests with no failures,
errors or skips, including 33 checks in the history and portable group.
GitHub flagged two pinned actions targeting Node 20 that ran on Node 24.
[Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52393535012)
passed on the same commit, including the upgrade from 0.5.0. The receipt
matched the local run within 1e-11 relative or 1e-15 absolute tolerance
apart from the upgrade origin and the independently built installer hash.
Both runs reported two undo steps, one redo step and two remaining vias.

## P8-C98 Visual History in 0.5.34

Runtime source 2562163. [Guide](../docs/DESKTOP.md#history-panel-in-0534).
F9 opens the current editor's floating timeline. Operation names and
icons are derived from adjacent committed states. A compound edit has
one summary. The arrow identifies the cursor and muted rows remain
reachable until the next edit. Direct jumps move the same bounded stacks
as Undo and Redo and restore only the destination. Live steps stay local
to the editor session. Unfinished manual strokes remain in draft history.

### Local checks

Python 3.12, PYTHONPATH=src, ngspice 47. Repeated the four P8-C94 pytest
commands with tests/unit/test_edit_history.py added to the first. Ran
the additional panel suite separately. Results were 673 selected
unit/integration tests and 153 GUI file checks (125 + 18 + 4 + 6).
Four unrelated visible layout checks stayed deselected. Early sandbox
runs intermittently failed during Tk initialization while reading Tcl
resources. The grouped checks ran outside the sandbox with test windows
withdrawn. The CI panel suite uses its own Xvfb display.

```text
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/edit_history_checks.py --tb=short
python scripts/build_standalone.py --output rc38b --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc38b/CircuForge-0.5.34-x64-preview-Setup.exe --version 0.5.34 --previous rc37/CircuForge-0.5.33-x64-preview-Setup.exe --previous-version 0.5.33 --transfer-dir Standalone-0.5.34-history-panel-verified
python planning/render_plan.py --output-dir rendered38b
```

The automated row-click handler test uses a stub hit in a withdrawn
widget. A three-step jump added one autosave. Pending component values
and an active manual stroke blocked jumps. The reference board and 3D
model matched before and after jumping over a via edit. After 105 edits,
nine jump targets matched the recorded snapshots and SQLite. A separate
32-part sample check restored 62 wires, a lane change and a named network,
reapplied a disconnection and verified reset on opening a new document.

### Native Windows check

With explicit screen permission, temporary mapped app windows were
checked separately from the withdrawn suite. The source editor loaded
compare-pcb.cforge in a temporary profile. Tk button press and release
events at real Treeview cell coordinates navigated rows 2, 4, 1, 3 and
0, recovering 24 tracks and three vias. A second jump undid Clear copper.
The reference editor moved J1 from 7 to 7.1 mm, rotated it and jumped
between states 0 and 2. The custom board navigation required 906 of
1006 available pixels at 1020 × 620. Every reference toolbar control
was mapped and in bounds at 630 × 460. The toolbar required 545 of 606
pixels after the repair, down from 600 on Windows. App-only captures
of light and dark panels and both boards remain local. No global input
or desktop screenshots were used.

### CI and Windows transfer

[The initial CI run](https://github.com/Omidf28/CircuForge/actions/runs/52329048429)
on 456527e failed two Linux layout checks. The toolbar required 649
pixels with 606 available. Button widths and spacing were reduced,
keeping the minimum window size and test limits. Only the rebuilt
0.5.34 preview in the verified folder includes these changes.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52390476435)
passed on 2562163 with 73 grouped desktop checks, ten history checks
and 91 schematic checks. The local run passed but emitted a queued Tk
ThemeChanged message at teardown. Test-only commit 3905494 drains that
event before the fixture closes its interpreter, removes a duplicate
withdraw hook and checks the selected history row through both themes.
The ten history tests passed cleanly in a separate rerun.

The verified local unsigned installer passed fresh install, reinstall,
upgrade from 0.5.33 and both isolated uninstalls. The saved project and
layout survived. Independent checks matched the runtime source digest,
Setup and ZIP SHA-256, ZIP CRC and Persian guide. With ngspice unavailable
the three samples round-tripped from a Persian path in a separate process.

Local Setup SHA-256
`93f24e3fa778077cacd6f7419ec0142bc75427cdf9250e77c3d8472686fdaae4`.
Local transfer ZIP SHA-256
`3bfc14acfc04dee49237612b647b3f1d29e4381605d1c669785a1185b668b494`.

[Final history checks](https://github.com/Omidf28/CircuForge/actions/runs/52391364180)
passed on 3905494. Seven XML reports contained 321 checks, including
ten history checks, with zero failures, errors or skips. GitHub flagged
the deprecated Node 20 runtime on two pinned actions that ran on Node 24.
[Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52390476460)
passed on 2562163, upgrading from 0.5.0. The CI and local receipts
matched within 1e-11 relative or 1e-15 absolute tolerance except for
the upgrade origin and independently built Setup SHA-256.

## P8-C97 Unified edit history in 0.5.33

Runtime source b039f7d. [Desktop guide](../docs/DESKTOP.md#unified-undo-and-redo-in-0533).
A custom document keeps 100 live snapshots across its schematic and
board views. Restoring one recovers its drawing, footprint poses, routing
options and exact copper, invalidates stale worker results and records the
restored state in project autosave. A thermal proposal and its new route
are one operation. Undo also recovers a mixed via layout from a selective
restore. The reference practice board is a separate document with 50
committed steps and individual bend and via steps during a manual stroke.
Saved checkpoints remain separate from the in-memory undo stacks.
No provider calls or new routing algorithm.

### Verification

Python 3.12, PYTHONPATH=src and ngspice 47. Repeated the four P8-C94
pytest commands with tests/unit/test_edit_history.py added to the first.
Also ran the separate cross-view file shown below. The initial keyboard
test simulated two redo shortcuts but expected just one callback. Fixed
that test expectation and reran. Final results were 672 unit/integration
and 149 withdrawn UI checks (125 + 18 + 4 + 2). Four visible layout
checks were deselected. No screen capture or pixel QA.

```text
python -m pytest -q -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py -k "unified_history or thermal_placement_preview or compare_pcb_records or manual_copper_draw or pending_route or plane_stitches or pending_part_edit" --tb=short
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/edit_history_checks.py --tb=short
python scripts/build_standalone.py --output rc37 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc37/CircuForge-0.5.33-x64-preview-Setup.exe --version 0.5.33 --previous rc36/CircuForge-0.5.32-x64-preview-Setup.exe --previous-version 0.5.32 --transfer-dir Standalone-0.5.33-unified-edit-history
python planning/render_plan.py --output-dir rendered37
```

The withdrawn compare-pcb example restored the assembly copper labels,
all seven Gerber films and byte-identical KiCad output with 24 traces
and three vias. Opening a second copy left histories independent.
The two-via manual draft passed 40 undo/redo operations, committed as a
single change, then branched and cancelled cleanly. An additional local
stress check made 105 component edits and compared each of 100 undo and
100 redo states with its original snapshot. The latest SQLite state
matched. This limit is independent of the project's 50 rolling autosaves.

### Windows preview

Fresh install, reinstall, upgrade from 0.5.32 and both uninstalls passed
in isolated paths. The saved layout and project survived. The local
unsigned preview passed source digest, guide, CRC and checksum checks.
Three examples round-tripped from the six-member ZIP in a separate
Python process under a Persian path with the simulator unavailable.

Local Setup SHA-256
`c6148958e395179f3c7d46ed483294909c3fe2ca11c64b1580e9f572686a3bc4`.
Local ZIP SHA-256
`3dbfd5abdf90317aea4d9cf3eb192187e86ed9e9178d51898a3d0383fe055123`.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52313222296)
passed. The schematic XML contains 91 tests with zero failures, errors
or skips. [Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52313222248)
passed with its 0.5.0 upgrade. The downloaded receipt matched the local
one within 1e-11 relative or 1e-15 absolute tolerance except for the
independent Setup digest and upgrade origin.

## P8-C96 Inspect networks in 0.5.32

Source 75ff4ec. [Desktop guide](../docs/DESKTOP.md#inspect-a-pcb-net-in-0532).
Inspect isolates a changed net on the two comparison canvases. Previous
and Next move the row focus without editing the selection. The comparison
shows differences from left to right across both layers. The whole table
and all checked rows stay available. Switching to Preview measures only
the validated result. Finding related changes resets the filter so all
supporting rows can be reviewed. The old filter returns with Undo additions.

### Evidence

The four P8-C94 pytest commands below used Python 3.12, PYTHONPATH=src
and ngspice 47. Observed 669 unit/integration tests and 144 withdrawn
widget checks (122 + 18 + 4). Four visible checks remained deselected.
A separate withdrawn test iterated the Cartesian product of the four
checkpoints in compare-pcb.cforge. Across 16 ordered pairs, 36 changed
net views and 272 row visits it checked visible tracks against the
saved copper on Both, F.Cu and B.Cu, independently summed the lengths
and checked wraparound, highlights and unchanged source history.
The VOUT example went from 60.80 to 77.79 mm with one via on each side.
In a separate GND preview test four GND rows plus the checked board
option survived a filtered save. No mapped windows or pixel QA.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_pcb_revisions.py tests/gui/schematic_ac_checks.py -k "compare_pcb or completion" --tb=short
python scripts/build_standalone.py --output rc36 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc36/CircuForge-0.5.32-x64-preview-Setup.exe --version 0.5.32 --previous rc35/CircuForge-0.5.31-x64-preview-Setup.exe --previous-version 0.5.31 --transfer-dir Standalone-0.5.32-pcb-net-review
python planning/render_plan.py --output-dir rendered36
```

The focused test command passed nine tests. A withdrawn import of the
sample checked restoration of the VOUT filter on undo, then saved with
GND isolated. After reopening the portable copy, all 23 segments and
both vias matched the exported KiCad geometry. The companion VOUT plot
uses saved sample coordinates and is not a screenshot.

The unsigned local installer passed fresh install, reinstall, upgrade
from 0.5.31 and both uninstalls. Layout and project were preserved.
Verified local source digest, ZIP integrity, guide bytes and both
checksums. Three samples round-tripped in another Python process under
a Persian path with the simulator unavailable.

Local Setup SHA-256
`2d6d7a3c98388d1a82638a0c2ce94fb01db5f11d3b8d116160c0af1424461bd1`.
Local ZIP SHA-256
`47021c39dca2169f1e2820e98b24ba833a1e00dfa97fde47929079ac264fb67d`.

[KiCad and Windows handoff](https://github.com/Omidf28/CircuForge/actions/runs/52310485255)
passed with 91 tests and no skips, errors or failures in schematic-tests.xml.
[Windows standalone](https://github.com/Omidf28/CircuForge/actions/runs/52310485132)
passed with the 0.5.0 upgrade baseline. Receipts matched within 1e-11
relative or 1e-15 absolute tolerance except for the upgrade baseline
and independently built installer hash.

## P8-C95 Related PCB changes in 0.5.31

[Desktop guide](../docs/DESKTOP.md#find-related-pcb-changes-in-0531).
The request to continue selective PCB restore led to a cancellable search
for related rows on supported custom boards. The search uses existing
history and rejects any mismatch between the selected plus suggested
rows and the actual result. It reuses the full PCB validator. Clearing
the starting route is never suggested. It does not write until Save PCB
copy. Manual editing after a suggestion ends one-click undo.

For at most eight related additions and 48 total changes, try subsets by
size. Larger changes are grouped by affected networks, moved parts and
routing options. There is no global minimality or completeness guarantee.
Work yields between validation attempts. A single check may take longer
than the 12 ms scheduling target.

### Local checks

Application source a5d791f, updated Persian guide and native tests f202fe1.
Reused the four P8-C94 pytest commands below with PYTHONPATH=src, Python
3.12 and ngspice 47. Observed 669 unit/integration and 143 withdrawn
widget checks (121 + 18 + 4). Four visible checks remained deselected.
The [sample](../examples/compare-pcb.cforge) has nine changes between
the last two versions. The independent subset table found 13 valid
selections per direction including the empty selection. All 499 invalid
selections each way were completed with a minimum number of additions.
The largest addition count was seven going from zero stitches to two,
and six in reverse. Valid selections needed no suggestions.

A separate withdrawn widget exercise checked refusal to clear copper,
restored R2 with 24 supporting rows (183.24 to 213.47 mm), undid the
proposal and saved a separate single-stitch copy. Reopening the two
checkpoints preserved the source. The new GND stitch at (37.25, 35.50)
mm split one trace, changing 22 tracks to 23 and one via to two. Track
length stayed at 183.24 mm. Parsed KiCad nets, widths, layers, endpoints,
via positions, sizes and drills matched the reopened geometry. The local
illustration plots that geometry without the ground fill. No mapped
windows, screenshots or pixel QA.

```text
python scripts/check_pcb_completion.py
python scripts/build_standalone.py --output rc35 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc35/CircuForge-0.5.31-x64-preview-Setup.exe --version 0.5.31 --previous rc34b/CircuForge-0.5.30-x64-preview-Setup.exe --previous-version 0.5.30 --transfer-dir Standalone-0.5.31-pcb-restore-assist
python planning/render_plan.py --output-dir rendered35
```

The unsigned preview passed install, reinstall, 0.5.30 upgrade and both
uninstalls with the saved project and layout intact. The frozen app also
checked a four-addition stitch restore. The six-member ZIP passed CRC,
source digest and checksum checks. All three samples round-tripped in
a separate process under a Persian path with the simulator unavailable.
The extra assisted.cforge, assisted.kicad_pcb and assisted.png examples
are local companions outside the ZIP.

Local Setup SHA-256
`33aec2364de1a489b26507b1c7c30da3031d3f69c06cabf0cdb71a45c55cfb8e`.
Local transfer ZIP SHA-256
`7087aa1dfc64cb80c12a5f139201bc4356f7c764d4d01c4ee9d4ca0965de0e3e`.

### GitHub checks

[KiCad 9](https://github.com/Omidf28/CircuForge/actions/runs/52308251962)
passed on f202fe1. The schematic XML reports 91 tests with no failures,
errors or skips. Both single-stitch choices passed native geometry and
design rule checks before and after zone refill.
[Windows CI](https://github.com/Omidf28/CircuForge/actions/runs/52308252533)
passed on the same revision. The downloaded installation receipt matched
the local one within 1e-11 relative or 1e-15 absolute tolerance, excluding
the independently built Setup digest and baseline version (CI upgraded
from 0.5.0). The workflow publishes verification evidence only.

## P8-C94 PCB comparison and selective restore in 0.5.30

[Desktop guide](../docs/DESKTOP.md#compare-pcb-in-0530) and
[transfer sample](../examples/compare-pcb.cforge). The custom schematic
editor records available geometry, copper and via data at checkpoints,
including route and clear operations. Legacy history has no synthetic
tracks. The PCB comparison window offers common-scale drawings, layer
filters, net selection, independent positions and angles and a placement
only option. Committing saves a separate project with two snapshots.
Ordinary mixed restores must pass placement, width, spacing, via and
connectivity checks. Plane fill is derived from the final geometry.
The fixed reference practice editor is outside this history.

The sample has an original without copper and three routed checkpoints.
The latest vs the first routed state has 25 changes. In the latest vs
middle routed state, nine rows describe the two front ground splits,
two stitching vias and the stitching option. Across 512 subsets in each
direction, 13 per direction restored exactly. The other 499 per direction
were blocked. An early run on 09c681e admitted overlapping tracks on
one net. The final 3fe8523 fix rejects a long trace left over its own
split runs. Use the verified build only. The original installer and
reports predate the correction.

A separate withdrawn desktop check imported the sample, tested rotation
with and without copper, removed one GND stitch, previewed and saved a
new project. Its two checkpoints reopened with three then two vias and
24 tracks. Both source versions were preserved. The resulting desktop
KiCad board and fabrication ZIP matched direct exports byte for byte.
The preview PNG was plotted from actual saved geometry, with ground fill
hidden. No screenshots, mapped windows or pixel QA.

Tests used PYTHONPATH=src, Python 3.12 and ngspice 47. Paths abbreviated.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py tests/unit/test_project_store.py tests/unit/test_portable.py tests/unit/test_revisions.py tests/unit/test_pcb_revisions.py tests/unit/test_revision_demo.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python scripts/build_standalone.py --output rc34b --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc34b/CircuForge-0.5.30-x64-preview-Setup.exe --version 0.5.30 --previous rc33/CircuForge-0.5.29-x64-preview-Setup.exe --previous-version 0.5.29 --transfer-dir Standalone-0.5.30-pcb-revisions-verified
python planning/render_plan.py --output-dir rendered34
```

Final 3fe8523 results: 665 selected unit/integration tests and 141
withdrawn UI checks (119, 18 and four). Four visible layout tests were
deselected. Fresh install, reinstall, upgrade from 0.5.29 and both
uninstalls passed. The original layout and project survived. A separate
process without a simulator reopened all three ZIP examples under a
Persian path and compared the saved data. Six members, source digest,
Setup and ZIP hashes verified. The unsigned preview was built locally.
Local Setup SHA-256
`c61f4366e02902800e17d2efe50266f50efeaff55b0c652fd7fcdaca21df3b1f`.
Local ZIP SHA-256
`0bb55a6070c04be3fe88fde60e3a24235fead2135d08f51c21a441bc0e553ab5`.

[KiCad 9](https://github.com/Omidf28/CircuForge/actions/runs/52264392104)
reported 89 tests in schematic-tests.xml with zero failures, errors or
skips. The restored case checked R2 position and rotation, all track
layers and endpoints and both via geometries before and after native
zone refill. DRC found no errors, unconnected items or dangling vias.
[Windows CI](https://github.com/Omidf28/CircuForge/actions/runs/52264392110)
verified installation and upgrade from 0.5.0. The packaged application
restored a wire and independently removed one stitch. CI results matched
the local receipt within 1e-11 relative or 1e-15 absolute tolerance,
apart from upgrade origin and independently built Setup hash.

## P8-C93 Visual version comparison and selective restore in 0.5.29

Source 05dc6a6. [Comparison guide](../docs/DESKTOP.md#compare-versions-in-0529).
Pick any pair from the same project. Shared-scale drawings highlight parts
and wires, including added and removed connections. Choose individual fields
or connections, preview and save a separate project with a starting revision
and a new checkpoint. Invalid selections leave both inputs unchanged.
Selection is by part reference and unordered pin pair. A component that was
deleted and recreated with the same reference appears as edits to that reference.
History covers drawings and placement fields. Fresh result and routing work is
required in the copy. No screenshot or native visual QA.

The [separate comparison demo](../examples/compare-rc.cforge) contains
two revisions and the latest AC capture. The ZIP retains the two original
transfer fixtures. Across the 11 changes in each direction, 800 selections
per direction applied exactly and 1,248 were rejected for missing endpoints.
The matrix compares both the changes applied and the remaining differences.
In a separate withdrawn desktop run, clicking Compare versions, restoring
only R1 to 2.2k, previewing, saving and reopening a portable copy retained
the starting revision and no stale measurements. The original bytes stayed
unchanged. ngspice 47 measured the older parallel-resistor version at
340.357135609 Hz and the latest parallel-capacitor version at 373.576435470 Hz.
Restoring just R1 produced 222.396275353 Hz. The assumptions are an ideal
input and unloaded output. A different integration case checked all complex
AC samples against the two-stage response after restoring R1 and one wire
while keeping C2 at 47 nF.

The 32-part widget test detected unnecessary style reordering when restoring
a single capacitor value. The merge now preserves untouched style order.
Other checks cover changed labels and channels, reversed endpoints, pin
dependencies, stale selections, cell collisions, shorts, unreadable rows,
storage failure and an identical pair.

Commands used PYTHONPATH=src and Python 3.12. Local paths abbreviated.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py tests/unit/test_project_store.py tests/unit/test_portable.py tests/unit/test_revisions.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python -m pytest -q -p no:cacheprovider tests/unit/test_revision_demo.py --tb=short
python scripts/build_standalone.py --output rc33 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc33/CircuForge-0.5.29-x64-preview-Setup.exe --version 0.5.29 --previous rc32/CircuForge-0.5.28-x64-preview-Setup.exe --previous-version 0.5.28 --transfer-dir Standalone-0.5.29-revision-compare
python planning/render_plan.py --output-dir rendered33
```

Local results: 655 unit/integration checks plus two demo matrix tests,
117 editor/board/scope checks, 18 other UI and four layout checks.
Four visible layout tests were deselected. All new widget tests ran
withdrawn. The local preview is unsigned. Installation, reinstall,
upgrade from 0.5.28, two uninstalls and ZIP readback passed without
updating the owner's regular installation. The installed engine recovered
the seventh wire and kept the later resistor value. Both user files
survived. Local Setup SHA-256
`605db385014032cb9e3f7fd32e211c1a2e9b70f015f24d6786e5066fb6dc1944`
and transfer ZIP SHA-256
`55c0eda0185a6650bc6600c241107ce039fdd01ffa41730cb0dc45aeef20cac4`.

[Windows CI](https://github.com/Omidf28/CircuForge/actions/runs/52258877663)
and [KiCad checks](https://github.com/Omidf28/CircuForge/actions/runs/52258877651)
passed. The Windows receipt matched local results at 1e-11 relative or
1e-15 absolute tolerance except the independently built binary hash
and the upgrade starting point (0.5.0 on CI).

## P8-C92 Windows transfer preview 0.5.28

Build source 2b0a86a. The [Windows checker](../scripts/check_standalone.py)
now runs the packaged reader and writer during fresh install, reinstall
and upgrade. The installed program restores a history in isolated SQLite
storage and re-exports the full drawing, route, meter data and settings.
The checker compares the snapshot after normalizing Windows newlines.
It also requires three revisions, AC, Meter and Transient data, 24 segments,
41.5 °C ambient, 12 mW R2 rating and the All copper model.

Local setup, reinstall and upgrade from 0.5.27 passed. Both uninstalls
preserved only the two user files in the temporary installation directory.
The baseline and upgraded RC results were both 1591.4877459159616 Hz.
No changes were made to the owner's regular installation. No visible UI
test, public binary release or code signing. See [Windows preview](../docs/WINDOWS_STANDALONE.md).

The [transfer ZIP](../docs/PORTABLE.md) includes Setup, its checksum, the
Persian quickstart and both example file generations. Source digest,
ZIP integrity, sidecar and five member checks passed. An independent
process opened the extracted projects in a Persian-named directory with
the simulator disabled. Both crossed at 595.6198656523627 Hz from stored
data. Re-export matched both originals. For the history example, the
restored copper model predicted 41.51447 °C at R2 after 75 s, using
the archived meter data. This is an estimate, not a physical measurement.

Additional rollback check in a temporary database: import three revisions,
edit the oldest with R1 set to 2k, then inject a SQLite trigger to abort a
second import at its Autosave row. Reopening showed three original rows,
two independent edit rows and zero partial rows. PRAGMA integrity_check
returned ok.

Local SHA-256 values

- Setup `9f4c036f8c92fde4d0ed437ce06ddc8208c69df9c594f4f465782cbaf8ddce46`
- Transfer ZIP `0e8dadf2fb7f39ff0377f53a0e46f10e7d9085577585c155f288e8251cbc38b3`

Commands used Python 3.12, PYTHONPATH=src and ngspice 47. Paths abbreviated.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py tests/unit/test_project_store.py tests/unit/test_portable.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python scripts/build_standalone.py --output rc32 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc32/CircuForge-0.5.28-x64-preview-Setup.exe --version 0.5.28 --previous rc31/CircuForge-0.5.27-x64-preview-Setup.exe --previous-version 0.5.27 --transfer-dir Standalone-0.5.28-portable-history
python planning/render_plan.py --output-dir rendered32
```

648 selected unit and integration checks passed. Withdrawn widget runs
passed 114 editor/board/scope, 18 other and four layout tests. Four
visible tests were deselected. [Windows CI](https://github.com/Omidf28/CircuForge/actions/runs/52256097732)
passed the older 0.5.0 upgrade, both example generations and ZIP checks.
The receipt matched local values with 1e-11 relative or 1e-15 absolute
tolerance, excluding installer hash and upgrade origin. The independently
built binaries differ. CI Setup SHA-256 was
`2180a351229e02ae972b5ff9b2089b893c50b0993cb864e80b0709c7edea8c72`
and CI transfer ZIP SHA-256 was
`f87b05c1b4ff18446a1c102e3eb18283e103e5ca081df5e4161964fa3751a5b0`.
[KiCad and wheel checks](https://github.com/Omidf28/CircuForge/actions/runs/52256097649)
also passed, including the [updated guide](https://github.com/Omidf28/CircuForge/actions/runs/52256768965).

## P8-C91 Portable history and thermal settings

Source 259b0cd. [Windows transfer step](https://github.com/Omidf28/CircuForge/actions/runs/52185825852)
passed before installing ngspice. The laptop fixture loaded twice into distinct
SQLite projects, preserving UTC labels and drawings. Re-export matched the
original payload. Older snapshots remain readable. See [limits](../docs/PORTABLE.md).
No new installer release or visual inspection claimed.

Local selected suites passed 646 and 114 tests respectively. Withdrawn widgets
applied 39.5 °C, 45 mW, 123 s cooling and convection 17 before saving again.

```
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py tests/unit/test_project_store.py tests/unit/test_portable.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
```

## P8-C90 Portable circuit snapshots — 2026-12-28

[Transfer guide and file limits](../docs/PORTABLE.md) in d845f1d.
Ctrl+Shift+S writes a new CFORGE/1 snapshot. Opening from Projects &
recovery or the editor validates the envelope, drawing, deterministic
routing replay and stored data before creating a new editor. Saved results
are separate from new simulations. Local drawing history remains separate.

644 selected unit/integration and 136 withdrawn UI checks passed
(114 editor/board/scope, 18 main window, four layout). Four mapped layout
tests were excluded. No visible window or physical screen testing.
The portable tests cover truncation, version and checksum failures,
mismatched copper even with a new checksum, an empty sheet, simulation-only
circuits, stale measurements, three result viewers, no overwrite and
round-trip identity. A separate withdrawn editor run at 1750 Hz captured
all three modes with ngspice, routed the PCB, then checked exact equality
of the route and every pin-current sample after reloading.

The [laptop fixture](../examples/portable-ladder.cforge) uses the two-stage
ladder with R2 at (42.125, 21.25) mm rotated 90 degrees, the 500 mA preset,
rear ground copper and stitching. It carries 24 segments, three vias,
seven plane rectangles and three measurements. The pulse is 1250 Hz
at 35% duty. The AC crossing was 595.6198656523627 Hz. A second local
simulation-only example used all 32 parts and measured 1697.6499005837932 Hz.
Both files reloaded with all three measurements after a byte comparison
against the five members of the transfer ZIP. ZIP integrity passed.

Commands used PYTHONPATH=src, Python 3.12 and CIRCUFORGE_NGSPICE pointing
to ngspice 47. Temporary paths are abbreviated.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py tests/unit/test_project_store.py tests/unit/test_portable.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python scripts/build_standalone.py --output rc31 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc31/CircuForge-0.5.27-x64-preview-Setup.exe --version 0.5.27 --previous rc30b/CircuForge-0.5.26-x64-preview-Setup.exe --previous-version 0.5.26
python planning/render_plan.py --output-dir rendered31
```

Local installation, reinstall, upgrade from 0.5.26 and both uninstall
checks passed with the saved layout preserved. Source digest verified.
Installer SHA-256 matched the receipt and sidecar:
`7364dc7222a064a4cb7b2d8d0d1b54f13dfef3337a79dbe37a01a587241bc438`.
All four outputs matched the validated 207-task roadmap after normalizing
line endings.

[Windows preview and transfer](https://github.com/Omidf28/CircuForge/actions/runs/52184478700)
and [KiCad checks](https://github.com/Omidf28/CircuForge/actions/runs/52184478736)
passed on d845f1d. The Windows 2025 runner loaded the laptop fixture
before installing ngspice and re-saved matching data after normalizing
line breaks. CI preserved the layout during the upgrade from 0.5.0.
The CI receipt matched local checks excluding binary hash and upgrade
origin, allowing numeric differences of 1e-11 relative or 1e-15 absolute.

## P8-C89 Project history and recovery — 2026-12-28

[Local projects](../docs/DESKTOP.md#project-library-in-0526) in 569bbf5.
Home and Edit open the library. Applied changes commit locally in SQLite.
Each project keeps the original, manual checkpoints and up to 50 automatic
versions. Editing an earlier version or working from a stale window forks
a new project. JSON export remains independent. Recovery covers schematic
data including labels and PCB poses. It excludes uncommitted form fields,
instrument settings, output files and computed routes.

The 640 selected unit/integration checks and 135 withdrawn widget checks
passed. A subsequent five-test store run added one distinct abrupt-exit
regression, for 776 distinct checks overall. Four mapped layout tests
were excluded. No native screen inspection. Additional withdrawn checks
confirmed that three examples fit the preview at 840 × 510 in both themes.
Store tests cover concurrent sessions, rollback after a failed insert,
retention and corrupt revisions. The preview disables opening an invalid
revision while allowing another version to load.

A subprocess committed C15 = 220n in the named parallel circuit and exited
with os._exit(17). A separate reader recovered all 32 parts, 62 wires and
three wire styles. The recovered and directly edited drawings gave
identical complex ngspice responses. The measured crossing was
1571.8786121633004 Hz. The initial extra comparison to the exact continuous
cutoff 1571.9006725125466 Hz missed a 1e-5 relative check (0.0014034%
difference). Independent interpolation of the analytic response on the
same sweep gave 1571.8794959720183 Hz, agreeing within 1e-5. The full
complex response matched 1/(1+j2πfτ) at rtol 2e-5 with τ=62.5 × 1.62e-6 s.
No simulator tolerances changed.

Commands used PYTHONPATH=src, ngspice 47 and Python 3.12. The GUI suites
used a separate pytest 9.2.0 directory after the original temporary
environment lost files. The unit and build runs used a fresh environment.
Temporary paths are abbreviated below.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py tests/unit/test_project_store.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python -m pytest -q -p no:cacheprovider tests/unit/test_project_store.py --tb=short
python -m pip install pyinstaller==6.22.3 py7zr==1.1.4 matplotlib==3.10.9 numpy==1.26.4 scipy==1.17.1 pydantic==2.13.4 pytest certifi==2026.11.20
python scripts/build_standalone.py --output rc30b --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc30b/CircuForge-0.5.26-x64-preview-Setup.exe --version 0.5.26 --previous rc29/CircuForge-0.5.25-x64-preview-Setup.exe --previous-version 0.5.25
python planning/render_plan.py --output-dir rendered30
```

Initial local build rc30 failed the post-upgrade uninstall check. Its
manifest omitted certifi/cacert.pem and certifi/py.typed from rc29.
Rebuilt with the previous certifi version. The rc30b uninstall list
covers every rc29 entry plus sqlite3.dll and _sqlite3.pyd.
Local installation, reinstall, upgrade from 0.5.25 and both uninstall
checks passed with the saved layout preserved. The final source digest
matched. Verified installer SHA-256 against receipt and sidecar:
`99ac26227c73376dbad888f2c900c13a908c890d4d0953297d6fb103b0755531`.
The four roadmap files matched the validated 206-task render after
line ending normalization.

[Windows preview](https://github.com/Omidf28/CircuForge/actions/runs/52178759976)
and [KiCad checks](https://github.com/Omidf28/CircuForge/actions/runs/52178760296)
passed on 569bbf5. CI preserved the layout during the upgrade from 0.5.0.
The CI receipt matched local checks excluding binary hash and upgrade
origin, allowing numeric differences of 1e-11 relative or 1e-15 absolute.

## P8-C88 Schematic wire layout — 2026-12-28

[Controls and limits](../docs/SCHEMATIC.md#wire-layout-in-0525) in
336a3c0. The editor groups wire branches by electrical connectivity,
marks junctions and supports vertical dragging of horizontal runs to
row boundaries. N sets a display label anchored to the selected wire.
W clears manual channels while preserving labels. Neither command changes
the simulator netlist or routes PCB copper. The meter keeps its existing
pin-pair view. The row heuristic can still have overlaps on other sheets.

On the [named example](../examples/named-parallel-32.json) the drawing
contained 62 wires, three labels and 58 junction markers. The RETURN
branch to C15 uses channel 6. A separate withdrawn run compared the two
32-part examples with ngspice 47. Netlists were identical and all 1201
complex samples matched exactly, with a 1697.6499005837932 Hz crossing
for each. JSON reload matched the measured drawing. The local PNG was
rendered from canvas coordinates, not captured from a visible window.

636 selected unit/integration and 130 withdrawn widget tests passed
(108 editor/board/scope, 18 main window, four layout). Four mapped
layout cases were excluded. Two additional geometry tests verified
orthogonal endpoints and no shared centreline segments between distinct
nets at base cell size on both examples. The focused three-case run
included one repeat of the drag and undo test. The temporary pytest
installation was incomplete by then, so pytest 9.2.0 was restored in a
separate test-only directory and prepended to PYTHONPATH.

Use PYTHONPATH=src and CIRCUFORGE_NGSPICE pointing at ngspice 47.
Temporary paths are abbreviated below.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python -m pytest -q -p no:cacheprovider tests/gui/schematic_checks.py -k "parallel_branches or parallel_wire" --tb=short
python scripts/build_standalone.py --output rc29 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc29/CircuForge-0.5.25-x64-preview-Setup.exe --version 0.5.25 --previous rc28/CircuForge-0.5.24-x64-preview-Setup.exe --previous-version 0.5.24
python planning/render_plan.py --output-dir rendered29
```

Local installer SHA-256 verified against the sidecar and receipt:
`3319dbc5532276358f0973d7015f0b12f184202373ffb6f28bb5d82d0c1be103`.
The bundled reference circuit measured 1591.4877459159616 Hz on fresh
install, reinstall and upgrade. Upgrade preserved the layout and both
uninstall checks passed. The source digest matched. All four outputs
matched the validated 205-task roadmap after line ending normalization.

[Windows preview](https://github.com/Omidf28/CircuForge/actions/runs/52177045738)
and [KiCad checks](https://github.com/Omidf28/CircuForge/actions/runs/52177045764)
passed on 336a3c0. CI preserved the layout during the upgrade from 0.5.0.
The CI receipt matched local checks excluding binary hash and upgrade
origin, allowing numeric differences of 1e-11 relative or 1e-15 absolute.

## P8-C87 Full sheet and live connection checks — 2026-12-27

[Controls, limits and examples](../docs/SCHEMATIC.md#expanded-sheet-in-0524)
in 473fd31. F shows all 10 × 8 drawing positions. The meter scrolls to
the extended area. The schematic accepts up to 32 symbols and 64 wires.
The board remains 70 × 56 mm with up to 20 J/R/C footprints. New symbols
outside the original grid receive an initial board slot on supported
sheets. Check physical clearances before export.

The editor snaps the destination to the nearest pin and tests an immutable
candidate before saving it. Partial resolution allows unfinished nets
while rejecting hard shorts, duplicate wires and driver conflicts.
Simulation and export continue to require complete networks. Unwired
pins have orange outlines. This is a connectivity aid only.

The selected suites passed 635 unit/integration and 129 withdrawn
widget checks (107 editor/board/scope, 18 main window, four layout).
Four mapped layout cases were excluded. No native mouse or pixel QA.
A separate withdrawn walkthrough ran Meter with ngspice 47 for both
new examples, scrolled to the last row and column and picked V+ at
C2.1 and C15.1 respectively. Both selections matched.

The expanded ladder returned 595.6198656523627 Hz. Its PCB export was
byte-identical to the original unrouted board (5985 bytes). The 32-part,
62-wire parallel example returned 1697.6499005837932 Hz. With ideal
1 V AC excitation and infinite load each 1201-point complex response
matched its analytic model to 2e-5 relative tolerance. The ladder used
1/(1+3x+x²) with x=j2πf·10⁻⁴. The parallel filter used 1/(1+j2πfτ)
with τ=(1000/16)·15·10⁻⁷ seconds. Both example files reloaded equal to
the measured sheets.

Use PYTHONPATH=src and CIRCUFORGE_NGSPICE pointing at ngspice 47.
Temporary paths are abbreviated below.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python scripts/build_standalone.py --output rc28 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc28/CircuForge-0.5.24-x64-preview-Setup.exe --version 0.5.24 --previous rc27/CircuForge-0.5.23-x64-preview-Setup.exe --previous-version 0.5.23
python planning/render_plan.py --output-dir rendered28
```

Local installer SHA-256 verified against the sidecar and receipt:
`8a124d43499b4e67781960dc9c615271b985f1a7a7cd14048ee5fd99c7c835ac`.
The bundled reference circuit measured 1591.4877459159616 Hz on fresh
install, reinstall and upgrade. The upgrade preserved the layout and
both uninstall checks passed. The source digest matched. The four
roadmap files matched the validated 204-task render after line ending
normalization.

[Windows preview](https://github.com/Omidf28/CircuForge/actions/runs/52162277614)
and [KiCad checks](https://github.com/Omidf28/CircuForge/actions/runs/52162277637)
passed on 473fd31. The CI upgrade from 0.5.0 preserved the layout.
The receipt retrieved from the job log agreed with the local receipt
excluding binary hash and upgrade origin, with 1e-11 relative and
1e-15 absolute numeric tolerance.

## P8-C86 Interactive schematic editing — 2026-12-27

[Edit menu and mouse controls](../docs/SCHEMATIC.md#drawing-tools-in-0523)
in 8649103. Symbol quarter turns are separate from PCB pose. Group
movement, paste and deletion validate complete sheets before committing
one undo entry. Copy retains internal wires, values and symbol direction.
External wires and PCB poses stay with the source. The clipboard is
local to one editor. The canvas still has 5 × 4 cells. Save rotated
symbols for version 0.5.23 or newer. Older files open without changes.

The 632 selected unit/integration and 128 withdrawn widget tests passed
(106 editor/board/scope, 18 main window, four layout). During development
repeated Tk initialization failed intermittently while reading Tcl files.
The schematic checks now reuse a module interpreter with a fresh hidden
window per test. The final combined editor suite passed. Four mapped
layout cases remain excluded. No screen capture or native mouse testing.

Tests cover four turns of all symbols, netlist identity, a retained copper
snapshot after rotation and undo, pin-to-pin dragging with zoom and pan,
copy collisions, reference assignment and transformed placement. The
all-symbol rotation test ran the two-stage AC sweep after a change of
theme and undo. A separate [example](../examples/rotated-ladder.json)
turns C1 and C2 only. With a 1 V AC source, zero source resistance and
infinite load, ngspice 47 returned 595.6198656523627 Hz. The 1201 complex
samples matched 1/(1+3x+x²) for x=j2πf·10⁻⁴ at relative tolerance 2e-5.
The delivered JSON was reloaded and compared to the simulated sheet.

Use PYTHONPATH=src and CIRCUFORGE_NGSPICE pointing at ngspice 47.
Temporary paths are abbreviated below.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python scripts/build_standalone.py --output rc27 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc27/CircuForge-0.5.23-x64-preview-Setup.exe --version 0.5.23 --previous rc26/CircuForge-0.5.22-x64-preview-Setup.exe --previous-version 0.5.22
python planning/render_plan.py --output-dir rendered27
```

Local preview SHA-256 verified against the sidecar and receipt:
`70731bb5df78edaa31aec5a2f83a9b76556f187be79dc528b1f86d01704dd08a`.
The separate bundled reference circuit measured 1591.4877459159616 Hz
on fresh install, reinstall and upgrade. The upgrade preserved the
layout and both uninstall checks passed. The source digest matched and
the archive index included drawing_tools and schematic_edits. All four
roadmap outputs matched the validated 203-task render after line ending
normalization.

[Windows preview](https://github.com/Omidf28/CircuForge/actions/runs/52159721846)
and [KiCad checks](https://github.com/Omidf28/CircuForge/actions/runs/52159721766)
passed on 8649103. The CI upgrade from 0.5.0 preserved the layout.
The artifact download timed out. The receipt retrieved from the job
log agreed with the local receipt excluding binary hash and upgrade
origin, with 1e-11 relative and 1e-15 absolute numeric tolerance.
Only the local installer sidecar was independently checked.

## P8-C85 Visual parts library — 2026-12-27

[Library and inspector](../docs/SCHEMATIC.md#parts-library-in-0522)
in f5d1975. Use Ctrl+F from the editor, then filter by group, reference
letter, English or Persian name, alias or default value. The eight
symbols retain the original typed models. R, C and J have footprints.
Other models remain simulation-only. Presets and manual input share
the normal schematic validator. The wired count describes explicit
pin connections and does not establish circuit validity.

The 630 selected unit/integration and 124 withdrawn widget tests passed
(102 editor/board/scope, 18 main window, four layout). The new checks
cover symbol icons in both themes, category and search combinations,
compact and larger drag coordinates, cancellation, occupied cells,
undo/redo, fixed models, invalid and pending values. The test creates
the withdrawn window at the chosen dimensions before building its
children to avoid a one-pixel canvas. Pointer callbacks used synthetic
coordinates, with no native input, mapped windows or pixel QA. Four
mapped layout cases were excluded.

A blank drawing received J1, two resistors and two capacitors through
the library callbacks. Seven pin pairs were wired through the canvas.
The resulting sheet equaled two_stage() and its real ngspice AC report
passed the 595.6201 Hz crossing assertion at 1e-5 relative tolerance.

Use PYTHONPATH=src and CIRCUFORGE_NGSPICE pointing at ngspice 47.
Temporary paths are abbreviated below.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python scripts/build_standalone.py --output rc26 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc26/CircuForge-0.5.22-x64-preview-Setup.exe --version 0.5.22 --previous rc25/CircuForge-0.5.21-x64-preview-Setup.exe --previous-version 0.5.21
python planning/render_plan.py --output-dir rendered26
```

Local preview SHA-256 verified against the sidecar and receipt:
`64da94ae27b4105c7b56821291be7b6523fffa895260ae1dc93995bba636b89d`.
The bundled reference circuit returned 1591.4877459159616 Hz on fresh
install, reinstall and upgrade. The upgrade preserved the layout and
both uninstall checks passed. The source digest matched and the archive
index included part_library. All four roadmap outputs matched the
validated 202-task render after line ending normalization.

[Windows preview](https://github.com/Omidf28/CircuForge/actions/runs/52144708072)
and [KiCad checks](https://github.com/Omidf28/CircuForge/actions/runs/52144708011)
passed on f5d1975. The CI upgrade from 0.5.0 preserved the layout.
The CI installer hash matched its own sidecar. Receipts agreed
excluding the binary hash and upgrade origin, allowing numeric
differences up to 1e-11 relative or 1e-15 absolute.

## P8-C84 Studio themes — 2026-12-27

[Appearance and keyboard controls](../docs/DESKTOP.md#appearance-in-0521)
in 518e5d1. The Home and filter headers offer a theme button. F7 also
works inside custom schematic and board editors. The choice lasts for
the session. Icons drawn locally with Pillow accompany text labels.
The reference board, independent instrument windows and system dialogs
keep their existing appearance. Scientific layer and thermal colours
are unchanged.

The selected suites passed 630 unit/integration tests and 119 withdrawn
widget checks (97 editor/board/scope, 18 main window, four layout).
Four mapped layout checks were deliberately excluded. No visible
window or desktop screenshot review. Tests cover contrast for text,
accent, warning and muted colours on panel and field backgrounds,
icon reuse, pending input, selected parts, 3D orientation, copper,
Gerber visibility and chart zoom. A separate withdrawn run of the
default filter returned passed with real ngspice. The same Matplotlib
figure was saved in both palettes. The offline Persian guide parsed
with five sections.

Commands below use PYTHONPATH=src and CIRCUFORGE_NGSPICE pointing at
ngspice 47. Temporary paths are abbreviated.

```text
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python scripts/build_standalone.py --output rc25 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc25/CircuForge-0.5.21-x64-preview-Setup.exe --version 0.5.21 --previous rc24/CircuForge-0.5.20-x64-preview-Setup.exe --previous-version 0.5.20
python planning/render_plan.py --output-dir rendered25
```

Local preview SHA-256 verified against the sidecar and receipt:
`9b432b0ad3818c3943f56b604395242f8c7cff8d6b3edf53fcbb823310c497a9`.
Install, reinstall and upgrade returned 1591.4877459159616 Hz. Upgrade
preserved the layout. Both uninstall checks passed. The source digest
matched and the frozen archive index included studio_theme and PIL.ImageTk.
All four roadmap outputs matched the validated 201-task render after
line ending normalization.

[Windows preview](https://github.com/Omidf28/CircuForge/actions/runs/52142483725)
and [KiCad checks](https://github.com/Omidf28/CircuForge/actions/runs/52142483744)
passed on 518e5d1. The CI upgrade from 0.5.0 preserved the layout.
The independent CI installer hash matched its own sidecar. Receipts
agreed excluding the binary hash and upgrade origin, allowing numeric
differences up to 1e-11 relative or 1e-15 absolute.

## P8-C83 One board workspace — 2026-12-27

[Switching views and keyboard controls](../docs/SCHEMATIC.md#one-editor-in-0520)
in aeae8a5. The custom board now lives inside its schematic editor.
Placement, 3D and Gerber / DFM use the same board object. The selected
part follows the user back to the drawing. F8 hides the tools, with
separate preferences for the drawing and board in the current session.
The artwork view uses the full width automatically. Instruments,
measurement results and the fixed RC board still use separate windows.

The PCB drawing uses one uniform scale and centre offset, with drag
deltas converted back to mm. Repainting uses the accepted copper
snapshot rather than rerunning the router. Gerber production and
KiCad export still regenerate from validated inputs. The background
route completion path leaves pending form values alone. An edited
drawing invalidates a pending job even if Undo restores its identity.
Closing or replacing a board cancels its scheduled completion callback.

The 630 selected unit/integration tests and 117 withdrawn widget checks
passed (95 schematic, board and scope, 18 main-window, 4 geometry).
The layout checks exercise 1020 × 620 and 1260 × 900 board workspaces,
move a part by 5 mm with tools open and back by 5 mm with tools hidden
and check allocated positions in all three board tabs. Tests call
the resize handler with the actual widget allocation since native
Configure events need not fire for withdrawn windows. No pixel inspection
or mapped-window tests. The Persian guide has five offline sections.

A separate withdrawn walkthrough followed the Home shortcuts with
Persian guidance on. The RC ladder AC sweep, diode transient and
overload meter ran with ngspice 47. The overload route opened 3D and
seven Gerber layers without another window. Test circuit returned to
the meter tools. At the P8-C81 settings, 12 candidates gave 39.67 mm
and both resistor warnings. After applying the proposal, 3D retained
the top view, the Gerber snapshot matched the updated drawing, 11 local
checks passed and the drawing saved. This is not fabrication approval.

Use PYTHONPATH=src and CIRCUFORGE_NGSPICE for the source checks.
Local build paths shortened below.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k "guided or embedded_board" --tb=short
python scripts/build_standalone.py --output rc24 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc24/CircuForge-0.5.20-x64-preview-Setup.exe --version 0.5.20 --previous rc23b/CircuForge-0.5.19-x64-preview-Setup.exe --previous-version 0.5.19
python planning/render_plan.py --output-dir rendered24
```

Fresh install, reinstall, layout-preserving upgrade from 0.5.19 and
uninstall passed. The source digest matched. The local unsigned 0.5.20
installer SHA-256 matched the receipt and checksum file:
`4977da10904afc928db44e5f2a5b0e287a2d8f721722bd25e8fd75394916337c`.
No installer was published.

GitHub [Windows installer](https://github.com/Omidf28/CircuForge/actions/runs/52108892413)
and [KiCad reference](https://github.com/Omidf28/CircuForge/actions/runs/52108892386)
passed for aeae8a5. The CI upgrade used 0.5.0. The receipt matched
its own installer checksum. Excluding build hash and upgrade source,
the reports agreed within 1e-11 relative or 1e-15 absolute tolerance.

## P8-C82 Guided workbench — 2026-12-27

[Home and editor directions](../docs/DESKTOP.md#start-in-0519) for
508e369. The main task choices distinguish filter synthesis, a custom
schematic and the fixed reference board. Home preserves the current
filter session. Three examples open the appropriate tools without
starting a simulator job. The overload example matches the stored JSON.
The schematic has Draw, Test and PCB / 3D tabs, Ctrl+F part search
and context hints. The Persian option translates the Home guidance
and schematic tips. Controls and errors remain English. The separate
[offline Persian guide](../docs/QUICKSTART_FA.html) has four expandable
sections and no external assets. HTML nesting and section count checked.

[CircuitLoft](https://github.com/Amirmahdi-ABD/circuitloft) was reviewed
for examples, task separation, part search and language switching.
The Tk implementation and small diagrams are original. No external
code, 3D assets, remote fonts or new dependencies were included.

Tests passed for 630 selected unit/integration cases and 112 withdrawn
widget cases (92 editor, board and scope, 18 filter and result checks,
2 layout checks). The first filter pass reported 24 Matplotlib warnings
while clearing shared log axes. Both axes now reset together before
redrawing. All 110 non-layout widget checks passed again with this
warning treated as an error. The two layout cases checked allocation
in English and Persian at 1040 × 620 and 1280 × 900 on Home, with
1020 × 620 and 1260 × 900 editor windows. The first draft used stale
screen coordinates for unmapped widgets. The accepted checks use
direct child positions and parent dimensions. Legacy mapped cases were
excluded. No native window inspection, Persian glyph rendering check
or user experience approval is claimed.

Local commands with PYTHONPATH=src and CIRCUFORGE_NGSPICE set to
ngspice 47, with environment-specific paths shortened:

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/comparison_checks.py tests/gui/e24_checks.py tests/gui/feedback_checks.py tests/gui/loaded_rc_checks.py tests/gui/request_checks.py tests/gui/saved_design_checks.py tests/gui/tolerance_checks.py --tb=short -W "error:Attempt to set non-positive xlim"
python -m pytest -q -p no:cacheprovider tests/gui/layout_checks.py -k guided --tb=short
python scripts/build_standalone.py --output rc23b --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc23b/CircuForge-0.5.19-x64-preview-Setup.exe --version 0.5.19 --previous rc22/CircuForge-0.5.18-x64-preview-Setup.exe --previous-version 0.5.18
python planning/render_plan.py --output-dir rendered23
```

The initial rc23 build preceded the chart fix. Its source digest failed
verification and it was excluded. The rebuilt rc23b contained the new
Home and guidance modules, matched the final source digest and passed
fresh install, reinstall, upgrade from 0.5.18 with layout preserved
and uninstall. The installed self-test exercises the simulator and
exports. Navigation tests ran from source. The unsigned local preview
SHA-256 matched the receipt and sidecar file:
`e1c6d1bd46c0d54f0d98b04f97901d5cb3636160e59d8961dfcf59b46da1780a`.
No installer published.

An additional withdrawn walkthrough invoked all three Home shortcuts
with Persian guidance enabled. Real ngspice runs verified the ladder
AC response, rectifier transient and overload meter. The P8-C81
settings reproduced 39.67 mm and both overload alerts from the new
entry point. The first ad hoc console print used cp1252, so the
walkthrough was repeated with UTF-8 output to print the comparison arrows.

GitHub [Windows installer](https://github.com/Omidf28/CircuForge/actions/runs/52107127868)
and [KiCad reference](https://github.com/Omidf28/CircuForge/actions/runs/52107127895)
passed for 508e369. The CI installer upgraded from 0.5.0. Its receipt
matched its own checksum. Except for upgrade source and installer hash
the CI and local reports agreed within 1e-11 relative or 1e-15 absolute
tolerance. The two additional layout tests ran locally.

## P8-C81 Thermal placement — 2026-12-27

[Desktop instructions](../docs/SCHEMATIC.md#thermal-placement-in-0518)
for 025b5b1. Use the P8-C80 overload settings below, including 500 mA
routing preset, GND plane, stitching, 50 °C ambient and 60 s on / 60 s
off. The connector stays fixed. No optional locks in this run.

| Sampled metric | Original | Proposal |
| --- | ---: | ---: |
| Hottest modeled part | 116.3192 °C | 113.4967 °C |
| Hottest PCB cell across both faces | 61.8647 °C | 57.5476 °C |
| Trace length | 114.3970 mm | 39.6734 mm |
| Vias including stitches | 1 | 1 |
| First R1 crossing of 100 °C | 28.0371 s | 29.7626 s |
| First R2 crossing of 100 °C | 28.2294 s | 29.8685 s |

All 12 candidates evaluated. R1 moved from (21, 7) to (14, 14) mm
and R2 from (49, 7) to (14, 28) mm. Both remained at 0°. A separate
ngspice 47 run on the new drawing reproduced 312.491775 mW per resistor
with no change in electrical connectivity. Both still exceed 250 mW
and 100 °C. A shorter trace is not a remedy for electrical overload.

A separate sensitivity check translated both resistors together by
each nonzero pair of offsets in {−1, 0, 1} mm and rerouted each board.
All eight retained one via. Sampled part peaks ranged from 113.64 to
114.04 °C, PCB peaks from 58.21 to 59.53 °C and lengths from 36.61 to
42.79 mm. Grid alignment affects these uncalibrated results. With R2
locked at its original position a separate search retained that pose
and reached 115.84 °C, 61.02 °C and 105.91 mm.

Without a plane the same 500 mA run retained zero vias and reduced
the sampled board peak from 64.1151 to 59.3617 °C. Enabling the plane
without stitching gave 62.0535 to 57.5529 °C with zero vias. Repeating
the fully stitched search returned the same metrics. Starting from the
proposal, a new search retained it when no qualifying improvement was found.

On two_stage() with the same settings, the search removed one routing
via, keeping both ground stitches (3 → 2 total vias, 213.47 → 89.61 mm).
Capacitor ESR was unset. Only the modeled resistors supplied heat.
A regression now exercises this second case. No global optimality or
hardware thermal validation is claimed. The local comparison.zip contains
both layouts, generated KiCad boards, thermal archives and ngspice captures.
ZIP integrity, placement readback, footprint and via counts checked.
Native KiCad DRC on these two specific exports was not run.

Automated checks passed 629 selected unit/integration tests including
the additional ladder regression and 90 withdrawn Tk tests. The desktop
check covers cancel, preview, apply, undo and stale capture protection.
No native window review. Use PYTHONPATH=src and CIRCUFORGE_NGSPICE set
to ngspice 47. Shortened paths below.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short
python scripts/build_standalone.py --output rc22 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc22/CircuForge-0.5.18-x64-preview-Setup.exe --version 0.5.18 --previous rc21/CircuForge-0.5.17-x64-preview-Setup.exe --previous-version 0.5.17
python planning/render_plan.py --output-dir rendered22
```

Local fresh install, reinstall, upgrade from 0.5.17 with layout retained
and uninstall passed. The bundled solver reproduced all four metrics
and both thermal warnings. The frozen source digest matched. The
unsigned preview SHA-256 matched the local receipt and sidecar:
`007d1402e72031d837004a6074afa2dfd94aeae782b3d45f1c3785b9ff71cd19`.
No installer published.

GitHub [Windows preview](https://github.com/Omidf28/CircuForge/actions/runs/52104392179)
and [KiCad reference checks](https://github.com/Omidf28/CircuForge/actions/runs/52104392171)
passed for 025b5b1. The [second Windows run](https://github.com/Omidf28/CircuForge/actions/runs/52104798504)
passed with the additional two-stage regression in 23555d3. Both CI
checks upgraded from 0.5.0. Each sidecar matched its own build receipt.
Excluding installer hash and upgrade origin, both receipts matched the
local results within 1e-11 relative or 1e-15 absolute tolerance.

## P8-C80 Routed copper and two-sided heating — 2026-12-27

[Reproduce the overload](../docs/SCHEMATIC.md#routed-copper-in-0517)
with a38aa05. The routing preset was 500 mA with rear GND fill and
stitching. The snapshot contained eight traces, four fill rectangles
and one stitching via. A single ngspice 47 capture supplied the same
power to all four comparisons (5 V peak sine, 1 kHz, four cycles,
312.491775 mW per 10 Ω resistor). Use the 28 mm spacing, ambient,
timing and material settings from P8-C79 below.

Temperatures in °C at switch-off (60 s), with spatial maxima for each face:

| Model | R1 | R2 | Front | Back |
| --- | ---: | ---: | ---: | ---: |
| Bare stack | 118.3651 | 118.3651 | 65.5557 | 59.0479 |
| Traces + pads | 117.3428 | 117.4758 | 64.0715 | 58.4739 |
| Add plane | 116.3157 | 116.4270 | 62.0332 | 54.6616 |
| All copper | 116.3192 | 115.9260 | 61.8565 | 54.9724 |

With all copper, R1 and R2 reached 100 °C at 28.0371 and 28.2294 s.
The hottest cells continued heating after power-off. Bounded maximization
of each face maximum over 60–65 s gave 61.8647 °C at 60.211 s on the
front and 55.0293 °C at 62.058 s on the back. These uncalibrated
estimates do not establish hardware safety.

A separate raster sensitivity run changed only SUBDIVISIONS in memory.
At 40, 80 (default), 160 and 240 subdivisions per axis per cell the
front maxima at 60 s were 61.7895, 61.8565, 61.7853 and 61.7957 °C.
This is a geometry sampling check, not a thermal grid refinement study.
At 100 and 500 mA trace presets, runs without fill or without vias
gave exactly equal histories when enabling the corresponding absent
feature. Adding rear fill left the front coverage unchanged.

The 360 slab cells and two part temperatures were compared against
DOP853 integration of the same network. With a smaller reference
integration step and tighter solver settings the original tolerances
held (2e-7 °C and 1e-8 J energy balance). This checks solution accuracy
for the model, not the material assumptions. Each local CSV readback
matched all 601 rows of part and cell temperatures, with 364 columns
including time and power flag. ZIP integrity and 61 GIF frames checked.

Passed 625 unit/integration and 89 withdrawn widget tests. No native
window review. Use PYTHONPATH=src and CIRCUFORGE_NGSPICE set to ngspice 47.
Local build paths shortened below.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short
python scripts/build_standalone.py --output rc21 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc21/CircuForge-0.5.17-x64-preview-Setup.exe --version 0.5.17 --previous rc20/CircuForge-0.5.16-x64-preview-Setup.exe --previous-version 0.5.16
python planning/render_plan.py --output-dir rendered21
```

Local fresh install, reinstall, uninstall and upgrade from 0.5.16
passed with saved layout preserved. Source digest matched. The unsigned
0.5.17 installer SHA-256 matched the receipt and sidecar file:
`706cd4c5c1d084823f513689d554d51b1ff057e77d6fd9b1fad68bd26d0010ab`.
No installer was published.

GitHub [Windows preview](https://github.com/Omidf28/CircuForge/actions/runs/52102467822)
and [KiCad handoff](https://github.com/Omidf28/CircuForge/actions/runs/52102467761)
passed for a38aa05. The CI preview upgraded from 0.5.0. Its SHA-256
matched its own receipt and differed from the local build. Excluding
the build hash and upgrade origin, receipt fields agreed within
1e-11 relative or 1e-15 absolute tolerance for numbers.

## P8-C79 Heat spreading through the PCB — 2026-12-27

[PCB heat spreading](../docs/SCHEMATIC.md#pcb-heat-spreading-in-0516)
in d738bb0 is an optional comparison against the P8-C78 independent
component model. The solver uses 180 finite volumes and a node per
modeled package. The linear system C dT/dt + G T = P uses temperatures
relative to ambient. Symmetric capacity scaling and eigendecomposition
give the step and cooldown responses without an explicit time step.
The fraction assigned to the plate redirects part of the package's
conductance to adjacent cell centres. No extra conductance is added
to the package. A zero share recovers the independent response.

The overload comparison used separate ngspice 47 runs with 1 kHz,
5 V peak, four cycles and both resistors at 10 Ω. Power was identical
at 312.491775 mW per resistor. Both used ambient 50 °C, θ 200 °C/W,
τ 20 s, 60 s on and 60 s off. The illustrated 70 × 56 × 1.6 mm uniform
plate used 5 W/(m·K), 1.5 MJ/(m³·K), 10 W/(m²·K) per face and a 75%
board path. R1 was at (21, 7) mm. R2 moved from (49, 7) to (35, 7) mm.

| Separation | R1 reaches 100 °C | R1 at 60 s | PCB max at 60 s | PCB max at 120 s |
| --- | ---: | ---: | ---: | ---: |
| 28 mm | 28.2250 s | 116.5400 °C | 62.6025 °C | 53.8420 °C |
| 14 mm | 28.1036 s | 117.2025 °C | 64.0012 °C | 54.7040 °C |

Board peaks lagged switch-off. The largest exported cell temperatures
were 62.63088 °C at 60.6 s and 64.04525 °C at 60.8 s respectively.
A bounded scalar maximization over the 60 s cooldown located the
corresponding maxima at 60.5743 s and 60.7427 s.

A direct finite-volume stencil integrated with DOP853 reproduced
all 182 temperatures over the 601 sample times to 2e-7 °C absolute
tolerance. Integrated heat rejected to air plus stored energy agreed
with input energy to 1e-8 J. A synthetic unpowered neighbour at (35, 7)
mm first reached 51 °C during cooldown. The crossing search refines
sampled brackets, so short excursions between checks can be missed.
A separate sweep used all 81 combinations of conductivity (0.05, 5, 400),
capacity (0.1, 1.5, 10), air transfer (0.1, 10, 500) and contact share
(0, 75, 100). It checked finite values, monotone heating, symmetry and
agreement between sampled and point evaluations.

The local PCB-heat-examples.zip contains both captures, isolated traces
and coupled archives, plus a 61-frame playback and still. Archive checks
verified both drawings and all 601 × 184 entries by shape and temperature
readback. These uniform plate estimates omit copper geometry, vias and
thermal feedback to the electrical model. They are uncalibrated.

Automatic checks passed 623 unit/integration tests and 88 withdrawn
widget tests without skips. The board was rendered offscreen. No native
visual review was performed. Commands below use PYTHONPATH=src and
CIRCUFORGE_NGSPICE pointing to ngspice 47. Local input paths are shortened.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py tests/unit/test_board_heat.py tests/integration/test_board_heat.py --tb=short
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short
python scripts/build_standalone.py --output rc20 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc20/CircuForge-0.5.16-x64-preview-Setup.exe --version 0.5.16 --previous previous/CircuForge-0.5.15-x64-preview-Setup.exe --previous-version 0.5.15
python planning/render_plan.py --output-dir rendered20
```

Fresh install, reinstall, upgrade and uninstall passed locally. The
saved layout survived and the frozen source digest matched. The
unsigned local preview SHA-256 was
`6c8901bf23914131102ff07aaea084563f1d6cab1652686473e5d5e75c7d4ed4`.
No installer was published.

The [KiCad and wheel checks](https://github.com/Omidf28/CircuForge/actions/runs/52076255666)
and [Windows standalone checks](https://github.com/Omidf28/CircuForge/actions/runs/52076255600)
passed for d738bb0. CI upgraded from 0.5.0, compared with 0.5.15 locally.
The CI digest matched its own receipt. Both installers rendered 180
cells. Coupled results agreed within 2 × 10⁻¹² °C and 1 × 10⁻¹² s.

## P8-C78 Thermal transients and 3D temperature map — 2026-12-27

[Heating / 3D](../docs/SCHEMATIC.md#heating-and-cooling-in-0515) in
b8ce6bb projects the mean electrical losses from the meter recording
through independent first-order thermal models. The board view colors
the actual front package meshes and their labels. The substrate and
unknown losses have no temperature field. Simulation-only drawings
show curves. This is an uncoupled estimate with fixed ambient, without
board diffusion, pulse-rating checks or feedback into ngspice.

The [overload fixture](../examples/meter-overload.json) used a 5 V peak,
1 kHz sine and four cycles. ngspice 47 produced 312.491775 mW per 10 Ω
resistor. Assumptions were 200 °C/W, 20 s time constants, 50 °C ambient,
a 100 °C limit, 60 s on and 60 s off. The 250 mW power warning applies
during heating, independently of the delayed temperature crossing.

| Event | Time | Estimated R1 and R2 temperature |
| --- | ---: | ---: |
| Start | 0 s | 50.000 °C |
| Limit | 32.190864 s | 100.000 °C |
| Switch off | 60 s | 109.386745 °C |
| End | 120 s | 52.956692 °C |

SciPy solve_ivp independently integrated C dT/dt = P − (T − Ta)/θ
for 0.1 and 0.05 J/K. Both heating and cooling passed at 121 points
per interval within 2e-8 °C. The 10 s model crossed at 16.09543 s.
A short 10 s powered interval produced no temperature crossing.
A separate sweep checked monotonicity and crossings for the Cartesian
product of τ in {0.001, 1, 10, 20, 1000000}, on-time in {0.01, 1, 60,
86400} and cooling in {0.01, 60, 86400} seconds. Seven built-in examples
rendered offscreen at 0, 15 and 95 s. The local Heat-cycle.zip contains
the recording, model settings, a 601-row thermal CSV and a 61-frame
render from the same plot. ZIP readback and the switch sample passed.

Automatic local verification passed 601 unit/integration and 87
withdrawn Tk checks without skips. The GUI tests exercised slider and
mesh updates, export, invalid timing and timer cleanup. No live screen
inspection was performed. Use PYTHONPATH=src, CIRCUFORGE_NGSPICE set
to ngspice 47 and the build environment with the following commands
(input paths abbreviated).

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py --tb=short
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short
python scripts/build_standalone.py --output rc19 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc19/CircuForge-0.5.15-x64-preview-Setup.exe --version 0.5.15 --previous previous/CircuForge-0.5.14-x64-preview-Setup.exe --previous-version 0.5.14
python planning/render_plan.py --output-dir rendered19
```

Fresh install, reinstall, upgrade and uninstall passed locally. The saved
layout survived. The source digest matched the freeze stamp. The unsigned
local preview SHA-256 was
`397236a96d9ada4616d3c89004fd0c6908396f6df0674e4e00be364ce264d845`.
No installer was published.

[KiCad and wheel checks](https://github.com/Omidf28/CircuForge/actions/runs/52075017980)
and [Windows installer checks](https://github.com/Omidf28/CircuForge/actions/runs/52075017975)
passed. CI upgraded from 0.5.0 and verified its own installer hash.
Both receipts recorded the J1, R1 and R2 package meshes. Thermal results
agreed within 3 × 10⁻¹⁴ °C and the first crossing times within 3 × 10⁻¹⁴ s.

## P8-C77 DC ohmmeter, temperature estimates and power alerts — 2026-12-27

[Meter changes](../docs/SCHEMATIC.md#resistance-and-power-limits-in-0514)
in 5eee9ff use the V+ and V− contacts with the external sources unplugged.
The passive model collapses inductors, removes capacitors and eliminates
internal nodes by positive star-mesh updates. An active network is
reported as unsupported when both probes can reach active models.
The powered voltage and current traces are independent of this reduction.

Independent ngspice 47 DC sweeps with −1 and +1 mA test currents agreed
with the meter to within 2 ppm for series, parallel, unbalanced bridge
and RL fixtures. The series pair was 2 kΩ. The bridge was 1487.179487 Ω.
The [independent checker](../scripts/check_meter_resistance.py) uses
exact rational nodal inversion, seed 18 and 64 connected networks of
19 resistors each between 1 mΩ and 1 TΩ. The largest relative error
across 1,744 pairs was 4.727 × 10⁻¹⁶. The original strict equality test
for 20 Ω rejected the floating-point result 19.999999999999996 Ω.
The source and installer checks use 1e-14 relative tolerance there.

For the [overload example](../examples/meter-overload.json), the ideal
5 V peak sine through two 10 Ω resistors predicts 312.5 mW each.
The full four-cycle ngspice trace measured 312.491775 mW each.
Using the example 200 °C/W, 250 mW rating and 100 °C temperature limit
produced the following projections. Edited settings stay with a capture.
The original JSON is preserved when a new applied report is saved.

| Fixture | Ambient | Power per resistor | Estimated temperature | Alerts |
| --- | ---: | ---: | ---: | --- |
| 14 Ω + 14 Ω | 25 °C | 223.208 mW | 69.64 °C | Near limit |
| 10 Ω + 10 Ω | 25 °C | 312.492 mW | 87.50 °C | Power limit |
| 10 Ω + 10 Ω | 50 °C | 312.492 mW | 112.50 °C | Power limit and hot |

Temperature is a steady-state projection from average loss over the
capture. No transient thermal dynamics, mutual heating or temperature
feedback is included. D and Q use the existing static charge-free
models. C and L require explicit ESR or DCR for an I²R estimate.
U and sources have no modeled internal dissipation. No real component
temperature, rating, pulse tolerance or operating margin was verified.

The local Meter-thermal-examples.zip contains seven circuits, with
57 entries checked after ZIP readback. Its 25 °C and 50 °C scenarios
use 0.5 Ω ESR for C1 in the RC case and 1.5 Ω DCR for L1 in the RL case.
The other examples are the bridge, two dividers, rectifier and NPN switch.
Use the generator defaults, with Pulse on the switch.

Automatic checks passed 594 unit/integration and 86 withdrawn widget tests,
without skips. Tk checks exercised probe changes, separate part settings,
rejection of invalid edits, saved reports and clearing alerts. No visual
inspection of the running application was performed. Commands below use
the build environment, PYTHONPATH pointing to src, CIRCUFORGE_NGSPICE
pointing to ngspice 47 and shortened local input paths.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py --tb=short
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short
python scripts/check_meter_resistance.py
python scripts/build_standalone.py --output rc18 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc18/CircuForge-0.5.14-x64-preview-Setup.exe --version 0.5.14 --previous previous/CircuForge-0.5.13-x64-preview-Setup.exe --previous-version 0.5.13
python planning/render_plan.py --output-dir rendered18
```

Fresh install, reinstall, upgrade and uninstall passed with the saved
board preserved. Both overload warnings were present on both resistors.
The freeze stamp matched the runtime source digest. The local unsigned
installer SHA-256 was
`2adb3846bf65e12c430412d3a56b89fa23e4081dcaeaaaedb04218479b8734dc`.
No installer was published.

The [KiCad and wheel checks](https://github.com/Omidf28/CircuForge/actions/runs/52070967004)
passed on 5eee9ff. The [separate Windows runner](https://github.com/Omidf28/CircuForge/actions/runs/52070966999)
also passed, including upgrade from 0.5.0. Its checksum matched its own
installer receipt. Both runs returned 20 Ω and both warnings on R1 and
R2. Aside from the different build digests and upgrade baselines, the
receipts differed only by floating-point rounding, at most 3 × 10⁻¹⁴ °C
for temperature and 2 × 10⁻¹⁶ W for dissipation.

## P8-C76 Virtual multimeter and terminal power — 2026-12-27

[Meter usage](../docs/SCHEMATIC.md#virtual-multimeter-in-0513) in
84f5a71 covers pin and wire selection on a read-only snapshot. A single
bounded ngspice 47 transient run captures node voltages and zero-volt
sensor currents. A wire reading requires a unique path. A loop clears
the current display while voltage and part power remain available.
J1 represents the ideal source and common return. Watts are signed
terminal power, including changes in stored energy. U has no model of
internal supply losses.

The first implementation trapezoidally averaged instantaneous power.
The 16-cycle sawtooth and pulse divider tests failed with relative errors
of 0.03614% and 0.03107%. Integrating the product of interpolated voltage
and current on each interval fixed both without relaxing the 0.002%
limit. Only the corrected rc17b build is accepted. The four input shapes
passed. The full 20-symbol series ladder ran for 16 cycles with 41 pins.

The local Meter-examples.zip contains eight complete captures. Readback
checked the generated circuit text against the typed inputs, every
instantaneous power column against the exported voltage and current,
and mean power using a separate endpoint and slope formula. The largest
absolute sum of simultaneous terminal powers was below 7 × 10⁻¹⁶ W.
Across all eight, the largest relative difference in VOUT RMS against
separate uninstrumented `measure_transient` runs was below 1.32 × 10⁻⁷.
The comparison includes rounding in the scope's text table.

| Circuit | Drive | Samples | Selected measurements |
| --- | --- | ---: | --- |
| 1 kΩ / 1 kΩ divider | 2.5 kHz sine, 2 V peak, +1 V | 2008 | R1 0.86601781 V RMS, 0.500000 mA DC, +0.74998684 mW |
| Two-stage RC | Default sine | 2014 | R1 2.291202 V RMS, 2.291202 mA RMS, +5.249607 mW |
| Diode clamp | Default sine | 2008 | D1 +0.868822 mW |
| RL low-pass | Default sine | 2012 | R1 +12.450761 mW |
| NPN follower | Default sine | 2008 | Q1 +1.137518 mW |
| Op amp ×10 | Default sine | 2012 | U1 −124.959225 mW |
| Half-wave rectifier | Default sine | 2008 | D1 +0.868822 mW |
| NPN switch | Default pulse | 2058 | P1 −12.399869 mW, Q1 +0.336881 mW |

All rows use four cycles. The default sine is 1 kHz, 5 V peak and
zero offset. The default pulse is 1 kHz, 0–5 V and 50% duty.
The RC capacitors' mean powers over 4 ms give 184.239 and 289.121 nJ.
Final voltages independently imply 184.235 and 289.120 nJ via CV²/2.

Automatic local acceptance passed 564 unit/integration tests and 84
withdrawn widget tests without skips. There was no native visual review.
Commands below use the build environment's Python, the existing
CIRCUFORGE_NGSPICE setting and shortened local input paths.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py tests/unit/test_meter.py tests/integration/test_meter.py --tb=short
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py --tb=short
python scripts/build_standalone.py --output rc17b --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc17b/CircuForge-0.5.13-x64-preview-Setup.exe --version 0.5.13 --previous previous/CircuForge-0.5.12-x64-preview-Setup.exe --previous-version 0.5.12
python planning/render_plan.py --output-dir rendered17
```

Fresh install, reinstall, upgrade and uninstall passed with the saved
board preserved. The local unsigned preview SHA-256 was
`e1a014fd2ac1018fa30c5eada11a83a253fb7968f241a000bce4742fa617ee90`.
The source digest matched the freeze stamp. No installer was published.

The [KiCad and wheel checks](https://github.com/Omidf28/CircuForge/actions/runs/52069314896)
and [Windows installer checks](https://github.com/Omidf28/CircuForge/actions/runs/52069314824)
passed on 84f5a71. The CI installer checksum matched its own receipt.
All reported measurements were identical locally and in CI. Only the
installer digest and previous version (0.5.12 locally, 0.5.0 in CI)
differed between the two receipts.

## P8-C75 Recording length, trigger, scales and phase — 2026-12-26

[Scope controls](../docs/SCHEMATIC.md#scope-controls-and-phase-in-0512)
in 0e2eac5 support 4 to 16 complete input periods. The three-period
spectral window is unchanged. The detector compares every adjacent
pair and reports the start of the final matching run, requiring at
least three cycles. VOUT minus VIN H1 phase is wrapped to [−180°, 180°).
Missing or drifting fundamentals suppress the phase result. The trigger
operates on recorded data with linear crossing interpolation. Both
channels use a shared 10 × 8 grid with a zero-centered manual V/div.

The ngspice 47 two-stage ladder used 1 kHz, 2 V peak and +1 V offset.
For the pulse the duty cycle was 50%. Default parts were 1 kΩ and
100 nF. Six archived recordings reproduced the generated circuit,
raw table, CSV and spectral summaries after ZIP readback.

| Drive | Cycles | Stable from | Phase (degrees) |
| --- | ---: | ---: | ---: |
| Sine | 8 | 3 | −72.19988 |
| Triangle | 4 | unavailable | unavailable |
| Triangle | 8 | 3 | −72.19987 |
| Triangle | 16 | 3 | −72.19987 |
| Pulse | 8 | 2 | −72.19842 |
| Sawtooth | 8 | 3 | −72.19842 |

For the 8-cycle sine, rising 1 V crossings with a 2 ms window were
6.000000 and 6.200555 ms. The measured delay predicts −72.19990°.
The independent ladder reference uses arg(1 / (1 + 3x + x²)), where
x = j2πfRC. Tests used 0.005° tolerance at 1 kHz. An additional
16-cycle sine check ran at 10, 50, 100, 250, 500, 750, 1000, 1250,
1500, 2000, 2500, 3000, 5000, 10000 and 100000 Hz. Through 5 kHz
the absolute phase error stayed below 0.0006°. At 10 kHz the final
three periods passed but the error reached 0.03345°. At 100 kHz
the check withheld phase. Passing the cycle check does not guarantee
an exact steady-state result.

After a repeated Tk initialization error, the scope tests reused one
withdrawn interpreter with isolated child windows. The following groups
passed 532 unit/integration and 81 withdrawn widget tests. No visible
desktop inspection was performed.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py
python scripts/build_standalone.py --output rc16 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc16/CircuForge-0.5.12-x64-preview-Setup.exe --version 0.5.12 --previous previous/CircuForge-0.5.11-x64-preview-Setup.exe --previous-version 0.5.11
```

Fresh installation, reinstall, upgrade and uninstall passed in temporary
directories and preserved the saved layout. The unsigned local Setup
SHA-256 was `a3f7476d939559b628a6c171753c0bf05b5478c4bd61e3a3c274b8c63f975644`.
No public installer release was made.

The [KiCad and wheel checks](https://github.com/Omidf28/CircuForge/actions/runs/51995607905)
and [Windows installer checks](https://github.com/Omidf28/CircuForge/actions/runs/51995607888)
passed. Both reports recorded −72.19987163543544°, cycle 3 and a
6.25 ms rising crossing on the 8-cycle triangle fixture with a 1 ms
trigger window. Reports differed in the Setup hash, previous version
(0.5.11 locally, 0.5.0 in CI) and 4.44e-16 V of rounding in the separate
sine divider input RMS.

## P8-C74 Triangle, sawtooth and FFT — 2026-12-26

The [0.5.11 scope](../docs/SCHEMATIC.md#fft-and-thd-in-0511) at a5c7320
reports VIN and VOUT spectra for all four generator shapes. The first
period is excluded from spectral measurements. Linear interpolation
of the remaining three periods produces a coherent 30,000-point FFT
with 121 displayed bins including DC. These are resampled values.
The simulation still uses the original bounded adaptive time grid.
THD uses H2 through H40 relative to H1. Absent fundamentals and poor
cycle agreement produce a null result with a reason.

The 1 kΩ / 1 kΩ divider tests compare RMS amplitudes to the continuous
piecewise-linear Fourier series at 1 Hz, 2.5 kHz and 1 MHz. For peak
amplitude A, rise fraction r and harmonic n, the reference is
√2 A |sin(πnr)| / (π² n² r (1−r)). The triangle uses r = 0.5.
The sawtooth uses r = 0.995. Each channel passed 2 µV absolute
per harmonic and 0.001 percentage points for THD. A separate known
5% signal checked DC rejection, startup exclusion and nonuniform time.

| ngspice 47 recording | VIN THD | VOUT THD |
| --- | ---: | ---: |
| Triangle, divider, 2.5 kHz | 12.114225% | 12.114225% |
| Sawtooth, divider, 2.5 kHz | 78.558792% | 78.558791% |
| Triangle, two-stage RC, 500 Hz | 12.114225% | 5.243727% |
| Sawtooth, two-stage RC, 500 Hz | 78.558792% | 38.035110% |

All four use 2 V peak and +1 V offset. The archived 33 files include
the generated circuits, raw traces and data exports. Reopening the
ZIP reproduced all four netlists and waveform tables. Direct integration
of the linear segments against complex exponentials agreed with the
120 non-DC bins on each channel within 1.12 µV RMS and with THD within
0.000154 percentage points. The sine-driven default half-wave rectifier
gave 50.90687% VOUT THD. A separate 20,000-point Shockley load-line
solution predicted 50.90963%. Results are band-limited estimates,
sensitive to residual transients and simulator printing precision.

The following commands passed 516 unit/integration and 78 withdrawn
widget tests. The GUI checks opened the FFT viewer on both new waveforms
and read H3 on both channels. No visible window inspection was performed.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py
python scripts/build_standalone.py --output rc15 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc15/CircuForge-0.5.11-x64-preview-Setup.exe --version 0.5.11 --previous previous/CircuForge-0.5.10-x64-preview-Setup.exe --previous-version 0.5.10
```

Local fresh installation, reinstall, upgrade from 0.5.10 and uninstall
passed in temporary directories with preserved placement. The bundled
application produced the expected H1 and THD and rendered both spectra
offscreen. The unsigned local Setup SHA-256 was
`06603f0b266a8f85fbfa1143366690af425d0bc0969907232f4e47e3e435f047`.
No public installer release was made.

For the triangle-driven two-stage fixture at 1, 5, 10 and 100 kHz
the inter-cycle check withheld VOUT THD. At 500 Hz it reported the
value in the table. No longer settling interval was assumed.

The [KiCad and wheel checks](https://github.com/Omidf28/CircuForge/actions/runs/51994033527)
and [standalone Windows checks](https://github.com/Omidf28/CircuForge/actions/runs/51994033531)
passed. All four installed THD readings agreed exactly between the two
receipts. Only the Setup hash and previous version differed. The CI
upgrade baseline was 0.5.0.

## P8-C73 Function generator and scope meters — 2026-12-26

[0.5.10 controls and settings](../docs/SCHEMATIC.md#function-generator-and-meters-in-0510)
at ae76af9 support 1 Hz to 1 MHz, peak amplitudes from 1 mV to 10 V,
offsets keeping both extremes within ±10 V, and pulse duty from 1% to
99%. The generated circuit uses four periods with at most 1/500 period
per step. A frozen settings snapshot accompanies each recording.
A run stores the settings and channel readings in measurement.json.
Scope cursors and zoom leave full-capture readings unchanged.

Total RMS includes DC. Each interval uses the exact integral of a
linearly interpolated signal squared. Vpp uses recorded extrema.
For a sine of amplitude A and offset O, the mean square reference
is O² + A²/2. For pulse levels L and H, duty d and each edge lasting
0.005 of a period it is (1−d)L² + dH² − 0.005(H−L)²/3.
The runtime checks use a 1 kΩ / 1 kΩ divider with unloaded VOUT.

| Input | Samples | VIN RMS | VIN Vpp | VOUT RMS | VOUT Vpp |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sine 2500 Hz, 2 V peak, +1 V offset | 2008 | 1.732036 | 3.999976 | 0.866018 | 1.999988 |
| Pulse 400 Hz, 0–5 V, 25% | 2060 | 2.491653 | 5 | 1.245826 | 2.5 |

The ngspice 47 console prints six significant figures for negative
values and seven for positive values. A 1 mV sine at −2 V initially
failed input verification. The parser now allows half the final
printed unit plus the error due to rounded timestamps. The two-channel
test allows 7.5 µV for combined printing error, retaining the original
0.003% RMS and Vpp limits. Both sample ZIP traces matched their CSV,
netlist, saved settings and readings after reopening.

An extra 24 divider trials used NumPy default_rng(73), alternating
sine and pulse from index zero. Each trial drew frequency as
10 ** uniform(0, 6), amplitude uniform(0.1, 5), offset uniform(−4, 4)
and, for pulse only, duty fraction uniform(0.01, 0.99). The largest
relative errors across 48 channels were 1.307e-5 for RMS and 1.082e-5
for Vpp. These results apply to this fixture only.

506 unit/integration and 76 withdrawn GUI tests passed. No visible
window review is claimed. The build guard discarded a first build
because the precision correction changed source during freezing.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py
python scripts/build_standalone.py --output rc14 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc14/CircuForge-0.5.10-x64-preview-Setup.exe --version 0.5.10 --previous previous/CircuForge-0.5.9-x64-preview-Setup.exe --previous-version 0.5.9
```

The [KiCad and Windows wheel checks](https://github.com/Omidf28/CircuForge/actions/runs/51992848983)
and [standalone installer checks](https://github.com/Omidf28/CircuForge/actions/runs/51992848929)
passed. Fresh installation, reinstall, upgrade and uninstall preserved the
test layout. Reports agreed except for the Setup hash and upgrade baseline
(0.5.9 locally, 0.5.0 on CI). Local unsigned Setup SHA-256 was
`bc1eca71457ab432b3e6e79bf8c5a7d7b9af08fb04e427fb68e7c671832be894`.
No public installer was uploaded.

## P8-C72 Transient simulation and oscilloscope — 2026-12-26

Runtime 2fa6c49 adds [two editable examples and scope controls](../docs/SCHEMATIC.md#transient-oscilloscope-in-059).
The same typed component templates serve both analyses. P1 is a fixed
+5 V transient-only supply. Input presets are 1 kHz, ±5 V sine and
0–5 V pulse. Captures are four milliseconds long, with a 2 µs maximum
step and a ten-second simulation timeout. The parser checks the selected
input and complete time grid before writing waveform.csv. The UI shows
the actual sampled values and does not certify arbitrary circuit outputs.

| ngspice 47 capture | Samples | VOUT at 250 µs | VOUT at 750 µs |
| --- | ---: | ---: | ---: |
| Half-wave rectifier | 2008 | 4.30703356 V | −5.01 nV |
| NPN switch | 2058 | 70.39919 mV | 5 V |

The diode output peaked at 4.307082 V. All samples agreed with the
Shockley load-line calculation to 10 µV. All eight switch transitions
crossed 2.5 V, with the collector below 0.1 V at high input and above
4.99 V at low input. The edited 1 µF smoothing example ranged from
1.906585 to 4.304583 V in the last cycle. The 1 kΩ / 100 nF startup
response differed from the closed form by at most 51.1 µV. The local
console warned about missing spinit. All traces came from batch runs
with startup files disabled. Both archived CSVs matched the raw tables.

The following groups cover 481 unit/integration and 72 withdrawn GUI
checks, including cursor position, voltage difference, zoom and reset.
No visible window review is claimed.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_transient.py tests/integration/test_transient.py
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py tests/gui/scope_checks.py
python scripts/build_standalone.py --output rc12 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc12/CircuForge-0.5.9-x64-preview-Setup.exe --version 0.5.9 --previous previous/CircuForge-0.5.8-x64-preview-Setup.exe --previous-version 0.5.8
```

The first installer checker accessed the transient fields before the
application wrote its receipt. Commit 382a73b moved the comparison
after receipt loading and added the extra tests to the Windows job.
With that checker, fresh install, reinstall, upgrade from 0.5.8 and
uninstall passed locally in isolated directories. Saved placement
survived. Installed runs rendered the scope offscreen and reproduced
both sets of output levels. Local unsigned Setup SHA-256 was
`c7f7e05294dc318366c16cfcc140b592eeabb8b81d32852720dd89f08cd5d9f0`.
No public installer release was made.

[KiCad and Windows wheel checks](https://github.com/Omidf28/CircuForge/actions/runs/51956807052)
and the [corrected installer checks](https://github.com/Omidf28/CircuForge/actions/runs/51957084201)
passed. Local and CI reports matched except for the Setup hash and
upgrade baseline (0.5.0 on CI).

## P8-C71 Component models and AC verification — 2026-12-26

The [0.5.8 library](../docs/SCHEMATIC.md#component-library-in-058)
at 0debfd4 adds an ideal inductor, generic silicon diode, NPN transistor
and single-pole linear op amp. **Schematic… → Examples** opens editable
fixtures. Drawings with these components support simulation only. No
packages, PCB routing, fabrication or manufacturer equivalence are
inferred. Earlier J1/R/C drawings retain the v1 format and board workflow.

ngspice 47 ran all four examples from 1 Hz to 1 MHz. The independent
solver checks the complex ratio at every sample, including DC operating
point linearization for the two junction models. The native simulator
printed its standard spinit and out#branch warnings on this machine.
The output contained a complete frequency grid and matched the reference.

| Example | Points | Gain at 1 kHz | Phase at 1 kHz | Max relative complex error |
| --- | ---: | ---: | ---: | ---: |
| Diode clamp | 1201 | 0.06524555 | 0° | 8.86e-7 |
| RL low-pass | 1201 | 0.99803192 | −3.59527° | 4.17e-6 |
| NPN follower | 1201 | 0.85091790 | 0° | 7.24e-8 |
| Noninverting amplifier | 1201 | 9.99849979 | −0.57288° | 4.08e-6 |

The default bias is 1 V for D/Q. All 22 junction sweeps at 0.1 V
intervals from 0 to 1 V passed, as did a reversed diode, a second op
amp configured as a voltage follower, a 100 nF emitter load and an
edited 4.7 µH inductor. Reproduce the bias series in Python with
CIRCUFORGE_NGSPICE set to the verified console executable.

```python
from circuforge.domain.schematic_examples import diode_clamp, emitter_follower
from circuforge.simulation.ngspice import Ngspice
from circuforge.simulation.schematic import check_response

ng = Ngspice()
for factory in (diode_clamp, emitter_follower):
    for mv in range(0, 1001, 100):
        sheet = factory().with_bias(mv)
        response = ng.simulate_schematic(sheet).response
        check_response(sheet, response)
        print(factory.__name__, mv, abs(response.transfer[600]))
```

A mixed test run initially failed to initialize the second Tk interpreter.
The AC widget fixture now shares a withdrawn interpreter across isolated
windows and collects stale callbacks on the UI thread. The combined
48 checks then passed and passed three additional consecutive runs. Final groups passed 470 unit/integration and 69
withdrawn GUI tests. No visible UI inspection was performed.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/gui/schematic_ac_checks.py
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py
python scripts/build_standalone.py --output rc11 --makensis nsis-compiler/Bin/makensis.exe --spice ngspice-47_64.7z
python scripts/check_standalone.py rc11/CircuForge-0.5.8-x64-preview-Setup.exe --version 0.5.8 --previous previous/CircuForge-0.5.7-x64-preview-Setup.exe --previous-version 0.5.7
```

Fresh install, reinstall, upgrade from 0.5.7 and uninstall passed in
temporary directories. The layout survived. The bundled runtime reproduced
the four gains above, the loaded ladder and both board archive checks.
The local unsigned Setup has SHA-256
`db0d40ccb1f88b26ccb7da9a4cbc0422e93b0c2659f6f9e8e55b831e97f9b382`.
The separate local examples ZIP reopened with 26 files. Rechecking its
four CSV responses against the saved drawings passed. Neither archive
was published.

[KiCad and Windows wheel](https://github.com/Omidf28/CircuForge/actions/runs/51955560206)
and [standalone Windows](https://github.com/Omidf28/CircuForge/actions/runs/51955560287)
jobs passed. The downloaded Windows report agreed with local results
including all four model measurements. Only the Setup digest and the
previous version (0.5.0 in CI, 0.5.7 locally) differed.

## P8-C70 Custom board fabrication — 2026-12-26

The 0.5.7 preview at 2785bd0 provides a [Gerber / DFM tab](../docs/SCHEMATIC.md#export-fabrication-files-in-057)
for routed passive schematics. It reuses the RC artwork writer and viewer.
The assembly records use actual references, values, footprints and angles.
Local checks block invalid geometry and archive creation is exclusive.
Externally opened artwork stays read-only. Changing routing settings or
editing the drawing invalidates the current preview before export.

The following commands passed 442 unit/integration and 63 withdrawn widget
tests. No visible desktop QA or fabricator approval is claimed.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py
```

The [KiCad job](https://github.com/Omidf28/CircuForge/actions/runs/51953458734)
reported 105 project tests without skips or failures. Native tests
compared copper endpoints, widths and layers, drill locations and sizes,
component values, centroids and angles for two 500 mA stitched ladders.
The compact drawing used the original values. The second used R2 at
(42.125, 21.25) mm rotated 90°, R2 = 4.7 kΩ and C2 = 47 nF. Both
downloaded ZIPs matched local files byte for byte.

| Fixture | SHA-256 |
| --- | --- |
| Compact | `632dbd782eb41547d4985bfbf69a9aa1f49b02d42b03a0a77fcd6d6477ebf6c8` |
| Edited | `c21d96c1e659d9a528f6ab2d17778dd643a949a0c178c842554de86fe23b5e43` |

The 64 quarter-turn combinations described under P8-C69 were exported
locally and reopened. Each had seven readable layers, matching trace
geometry, drill counts, BOM values and angles, with 11 passing checks.
An additional high-pass drawing and ten-resistor divider exercised
other wiring and a two-digit part reference.

The wheel and [standalone Windows checks](https://github.com/Omidf28/CircuForge/actions/runs/51953458777)
passed. Local upgrade testing started with 0.5.6 and CI with 0.5.0.
The installed application exported the reference board and the rotated
ladder with its original values. Every ZIP member matched the source
implementation. Both receipts agreed except for the baseline version
and Setup hash. The saved layout survived upgrade and uninstall.
Local unsigned 0.5.7 Setup SHA-256 was
`c1ca75a06dd040a9dcd34fff6110aea1f314a85252f8dfec23adb88c5d8edf2a`.

## P8-C69 Ground planes and current presets — 2026-12-26

The 0.5.6 preview at cd6a4d9 adds optional connected rear ground copper
and stitching to passive boards. See the [desktop guide](../docs/SCHEMATIC.md#add-rear-ground-copper-in-056)
and [editable compact example](../examples/passive-stitched.kicad_pcb).
Current presets affect the width of VIN, VOUT and GND. These are
illustrative choices without an ampacity or temperature model. The
existing default route is unchanged. Ground stitching follows routing
and is excluded from the orthogonal comparison of layer changes.

Local verification passed 439 unit/integration tests and 62 withdrawn
GUI tests. This includes invalid and in-flight setting changes, stale
copper removal, mixed-width spacing, island removal, stitch sites and
PCB export after closing the board window. The renderer was exercised
offscreen. There was no native screen capture or visual desktop test.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_schematic_plane.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py
```

Repeating the P8-C68 rotation sweep below with J1 at X = 18 mm and
`RoutingOptions(ground_plane=True, stitch=True, current_ma=500)` gave two
stitches in all 64 cases. The local sweep checked widths, clearance from
foreign rear copper and vias, polygon area against the connected rectangles,
and zone and via counts on export. Fill ranged from 3763.0625 to 3782.5 mm².
This sweep used internal checks only.

The [KiCad 9 job](https://github.com/Omidf28/CircuForge/actions/runs/51952275257)
reported 72 schematic tests with no failures, errors or skips. It measured
the compact and rotated boards at the 500 mA preset before and after native
refill, save and reload. Both kept one GND zone, two GND stitches, one VOUT
via, 0.40 mm port traces and 0.25 mm N1 traces. There were no DRC errors,
open connections or dangling vias. Other warnings were allowed.

The wheel job and [standalone Windows checks](https://github.com/Omidf28/CircuForge/actions/runs/51952275249)
passed. The [installer procedure](../docs/WINDOWS_STANDALONE.md) used
0.5.5 locally and 0.5.0 in CI. The downloaded and local receipts matched
except for the baseline versions and Setup hashes. The rotated fixture
showed 3748.75 mm² of rear fill in the installed build. The saved layout
survived upgrade and removal. Local unsigned Setup SHA-256 was
`6911c4419c302339ba8a81e8edb3e7f954d9783d9a16a6b57e247ffb1a623054`.

## P8-C68 Shorter 45° routes for passive boards — 2026-12-23

The 0.5.5 preview at 86ab2f0 compares each drawing against the orthogonal
router before selecting copper. See [placement results and usage](../docs/SCHEMATIC.md#route-the-board-in-055).
The [current compact PCB](../examples/passive-routed.kicad_pcb) matches a
fresh routed export. The [prior PCB](https://github.com/Omidf28/CircuForge/blob/45dd571/examples/passive-routed.kicad_pcb)
remains available for comparison. No change to placement, netlist or
clearance was needed. The score charges 6 mm per via and both length and
via count are bounded by the valid orthogonal result when available.
Search remains heuristic. Board manufacturing checks remain out of scope.

The following local commands passed 344, 68 and 60 tests respectively.
The last command runs only withdrawn widgets. Earlier grouped execution
exposed Tk finalizers on the worker during a search. The UI now collects
stale objects before starting the thread and cancels pending polling on
close. The rerun promoted unraisable exceptions to errors.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py tests/unit/test_board_outline.py tests/unit/test_board_keepouts.py tests/unit/test_auto_placement.py tests/unit/test_board_size.py tests/unit/test_board_placement.py
python -m pytest -q -p no:cacheprovider tests/unit/test_fabrication.py tests/unit/test_ground_plane.py tests/unit/test_kicad_placement_check.py tests/unit/test_kicad_placement_import.py tests/unit/test_kicad_reference.py tests/unit/test_windows_handoff.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py
python -m pytest -q -W error::pytest.PytestUnraisableExceptionWarning -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py
```

An additional local sweep measured all 64 quarter-turn triples of J1, R2
and C2 on the compact board with J1 at X = 18 mm. The control reproduced
the per-case lengths and via counts recorded at 45dd571 before editing.
All 64 lengths decreased, from 6,997.25 to 6,295.01 mm in total. Via count
decreased in 35 cases and stayed equal in 29, from 92 to 32 in total.
This sweep used the internal geometry and connectivity checks. To repeat
from the project root in the installed environment, run the following Python.

```python
from itertools import product
from pathlib import Path
from circuforge.domain.schematic import Pose, Schematic
from circuforge.domain.schematic_router import length_mm, route_schematic

base = Schematic.load(Path("examples/passive-placement.json"))
for angles in product((0, 90, 180, 270), repeat=3):
    sheet = base
    for ref, angle in zip(("J1", "R2", "C2"), angles, strict=True):
        x, y = next(p.position_mm for p in sheet.parts if p.ref == ref)
        sheet = sheet.place(ref, Pose(x_mm=18 if ref == "J1" else x, y_mm=y, rotation_deg=angle))
    result = route_schematic(sheet)
    assert length_mm(result) < result.original_mm and len(result.vias) <= result.original_vias
    print(angles, result.original_mm, length_mm(result), result.original_vias, len(result.vias))
```

[KiCad and Windows wheel CI](https://github.com/Omidf28/CircuForge/actions/runs/51336277737)
passed. KiCad 9 measured the exported segments and via counts for the
compact, default and rotated R2 ladders before and after native save.
All six DRC checks had zero errors and zero open connections. Warnings
were allowed. These checks do not certify a board for manufacture.

[Standalone CI](https://github.com/Omidf28/CircuForge/actions/runs/51336277766)
and the [local installer procedure](../docs/WINDOWS_STANDALONE.md) passed.
The local upgrade used 0.5.4, CI used 0.5.0. The downloaded and local
receipts matched apart from baseline versions and installer hashes.
The rotated fixture measured 183.195959 mm, 11 diagonals and one via.
The bundled ngspice analysis measured 595.619866 Hz over 1,201 points.
The saved layout survived upgrade and removal. The local unsigned Setup
SHA-256 was `1ac21d77f333c636e438c591b3fe57e89596ebc73753973fca0eeafc6cf6c23f`.

## P8-C67 Two-layer routing for passive drawings — 2026-12-23

The 0.5.4 preview at 9dad2cd adds **PCB / 3D… → Autoroute**.
The [guide](../docs/SCHEMATIC.md) covers routing, rerouting after edits,
and the [compact example](../examples/passive-routed.kicad_pcb).
The router resolves actual pin nets, searches both faces and validates
continuous spacing and electrical connectivity before returning a result.
The worker discards results for changed sheets. JSON keeps placement only.
Routed KiCad export uses the same validated result as the 2D and 3D views.

Local checks passed 235 unit/integration tests and 59 withdrawn GUI checks.
The tests injected overlapping copper, a missing via and a via on a pad.
Each blocked export. No visible desktop session or native pixel QA was used.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py tests/unit/test_chain_routing.py
python -m pytest -q -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py
```

The compact ladder routed 86 mm over 15 segments with a single VOUT via.
Its sample matched a fresh export byte for byte. With the example's J1
anchor, 16 of 64 quarter-turn combinations of J1, R2 and C2 overlapped
R1 and were rejected. Moving J1 to X = 18 mm and repeating the Cartesian
sweep produced 64 checked exports. The counts for zero through three vias
were 17, 23, 3 and 21. This sweep used internal checks only.

The [native KiCad job](https://github.com/Omidf28/CircuForge/actions/runs/51333565430)
tested the original grid, compact layout and R2 at (42.125, 21.25) mm
rotated 90°. Each had zero DRC errors and zero unconnected items before
and after native save. Warnings were permitted. No manufacturing approval
or optimality claim is implied.

The Windows wheel job and [standalone CI](https://github.com/Omidf28/CircuForge/actions/runs/51333565556)
passed. The [standalone procedure](../docs/WINDOWS_STANDALONE.md) used
0.5.3 locally and 0.5.0 in CI. The receipts matched except for those
baseline versions and Setup hashes. Both verified 20 segments and four
vias for the rotated R2 fixture, measured 595.619866 Hz over 1,201 points
and preserved the saved layout through upgrade and uninstall.
Local unsigned Setup SHA-256 was
`9156960fe2e7aa321c5d673b785c85e6ac787e7a7100c784e8a1f8630a472514`.

## P8-C66 Custom placement and 3D assembly — 2026-12-22

The 0.5.3 preview at 225bd5e replaces the static schematic board snapshot
with a linked PCB editor. [Placement guide](../docs/SCHEMATIC.md).
The same front-side anchors and quarter turns feed the pad coordinates,
package meshes and KiCad export. Optional per-symbol placement overrides
remain separate from the symbol grid. Undo, redo and JSON save/reopen
preserve them. **Follow schematic** clears the selected override.

The local commands below passed 156 unit/integration and 58 withdrawn
widget checks with the trusted ngspice 47 console. Offscreen plots used
the actual assembly renderer. No native UI capture or pixel QA is claimed.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py tests/unit/test_package_measure.py tests/unit/test_package_mesh.py tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_standalone.py
python -m pytest -q -p no:cacheprovider tests/gui/schematic_checks.py tests/gui/schematic_ac_checks.py tests/gui/board_placement_checks.py
```

The [placed ladder](../examples/passive-placement.json) reproduced the
example PCB byte for byte. A local Cartesian sweep of four angles each
for J1, R2 and C2 exercised 64 JSON round trips and KiCad exports.
All 704 pad centres agreed with independent sine/cosine transforms and
the simulation netlist stayed unchanged. This tests placement and
connectivity. It does not validate routing or manufacturing for custom
boards. Packages are illustrative and the board is unrouted.

[KiCad and wheel CI](https://github.com/Omidf28/CircuForge/actions/runs/51074741008)
passed. The 28 schematic checks included native KiCad save and reopen
of R2 at 90° clockwise and J1 at 270°, checking coordinates and all nets.
[Windows Setup CI](https://github.com/Omidf28/CircuForge/actions/runs/51074740950)
also passed. The local check used the [standalone procedure](../docs/WINDOWS_STANDALONE.md)
with the previous 0.5.2 Setup. CI used 0.5.0. Both measured 595.619866 Hz
over 1,201 ladder samples, rendered all five package meshes and preserved
the existing layout after removal. Downloaded and local reports agreed
except for the baseline version and per-build Setup hash.
Local unsigned preview SHA-256
`881678e01e1bf6df45b30a5ce47cadcce13fc8dc58ea6636f0ed7f9bed4b811c`.
Distribution review remains open.

## P8-C65 Passive schematic AC simulation — 2026-12-21

The 0.5.2 development desktop at 824679d adds **Schematic… → Simulate AC**.
See [SCHEMATIC.md](../docs/SCHEMATIC.md) for the source and load, supported
inputs, output files and loaded ladder equation. Only validated R/C branches
and generated node names enter the AC template. The worker shares the
desktop job slot and checks complex ngspice data against nodal analysis.
Edited drawings cannot receive a stale plot. This scope excludes nonlinear
devices, arbitrary netlist input, transients and PCB parasitics.

The bundled 1 kΩ / 100 nF ladder produced 1,201 points with ngspice 47.
The measured crossing was 595.619865652 Hz against 595.620113116 Hz
analytically. Maximum absolute complex error against the loaded formula
was 5.33e-7 or less. The console logged missing spinit and an ignored
out#branch warning. The requested real and imaginary voltage columns were
complete. The first-order smoke test still returned 1591.487746 Hz.

With CIRCUFORGE_NGSPICE set to the trusted console these suites returned
62, 6 and 100 passes. The last suite emitted one Pydantic warning for an
intentionally invalid load. Tk windows stayed withdrawn.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic_ac.py tests/integration/test_schematic_ac.py tests/unit/test_schematic.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py tests/unit/test_standalone.py
python -m pytest -q -p no:cacheprovider tests/gui/schematic_ac_checks.py tests/gui/schematic_checks.py
python -m pytest -q -p no:cacheprovider tests/unit/test_desktop_model.py tests/unit/test_desktop_optional.py tests/unit/test_loaded_rc.py tests/unit/test_analytic_rc.py tests/unit/test_baselines.py tests/integration/test_analytic_rc.py tests/integration/test_baselines.py tests/integration/test_loaded_rc.py
```

Additional local sweeps verified the full R2 = 100 Ω, 1 kΩ, 4.7 kΩ, 1 MΩ
by C1 = 1 nF, 100 nF, 4.7 µF matrix against the unequal-component transfer.
An equal-resistor divider had zero crossings. A 1 µF series / 100 kΩ shunt
high-pass feeding the 1 kΩ / 100 nF low-pass crossed at 1.790896 and
1414.407344 Hz.

Local Setup SHA-256
`b55e7852fa52dd50b16403af1a8f7452439afa89f9d21e6f6c2decee6caf4af7`.
The standalone check used the prior 0.5.1 schematic build, preserving the
board on upgrade. Fresh, repeated and upgraded installations agreed.
Signing, public distribution and pixel QA remain open.
The [Windows standalone workflow](https://github.com/Omidf28/CircuForge/actions/runs/50815583813)
passed with a 0.5.0 baseline. The downloaded receipt matched all local
fields except the baseline version and build-specific Setup digest, which
matched the CI sidecar. [KiCad and Windows wheel](https://github.com/Omidf28/CircuForge/actions/runs/50815583999)
also passed.

## P8-C64 Passive schematic workbench — 2026-12-21

The [workbench guide](../docs/SCHEMATIC.md) describes the new development
desktop entry, two-stage example, explicit pin pairs, editable starting
placement and unrouted KiCad export. It is a separate path from simulation,
3D, routing and fabrication of the reference board. No custom network
simulation or linked KiCad schematic is implied.

At 8cfceaa the two commands below passed 83 unit and 55 withdrawn-widget
checks. A duplicate courtyard UUID for repeated footprint types was caught
and fixed. Round-tripping examples/passive-ladder.json reproduced the
committed board byte for byte. A separate withdrawn launcher check exercised
the desktop button, snapshot and unsaved close guard.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_schematic.py tests/unit/test_kicad_board.py tests/unit/test_kicad_project.py
python -m pytest -q -p no:cacheprovider tests/gui/board_placement_checks.py tests/gui/schematic_checks.py
```

[KiCad and Windows wheel](https://github.com/Omidf28/CircuForge/actions/runs/50813488274)
passed. The schematic command reported 21 passes including native readback
of a rewired board before and after saving. [Standalone CI](https://github.com/Omidf28/CircuForge/actions/runs/50813488369)
passed. All receipt fields except the build-specific Setup hash matched
locally. The 0.5.1 development preview remains unsigned. The local Setup
SHA-256 is `ded2f9c2690d507cb4e40566c7dbe2a394fe2c145f8af3b95c29a9ce94b37c00`.
The packaged modules were checked in the frozen archive. Silent install,
reinstall, upgrade from 0.5.0 and removal passed the reference runtime
checks. A separate update from the previous 0.5.1 preview matched the new
executable hash and preserved a saved schematic. No pixel QA claimed.

## P8-C63 Windows 0.5.1 preview — 2026-12-21

At d009d28 the Windows preview adds a nine-size circuit icon, executable
version resources and NSIS Modern UI welcome and finish pages. The launch
option defaults to off. Setup rejects unrelated occupied destinations
and incomplete installations. Local silent probes against a user file and
a lone uninstaller marker both returned 2 with contents unchanged.

The 59,991,829-byte unsigned local Setup has SHA-256
`8f9a0a0e5ad11ab68e32c0f9bcd1c865b07b03a0564921194366ab7d3e4739c2`.
The [standalone check](../docs/WINDOWS_STANDALONE.md) used the actual
0.5.0 preview 2 as the previous installer. Fresh install, reinstall,
baseline and upgrade measured 1591.4877459159616 Hz. Both removals
preserved the two-via board. Fresh and upgraded 0.5.1 matched on all
four optimizer reports and all 11 fabrication members. The short seeded
random and SciPy runs still missed the target. Grid and analytical passed.
The local inventory records 1,962 payload files. Distribution review,
signing and public release remain open. No display capture or live wizard
interaction was used. The artwork, PE resources and silent behavior were
checked separately.

With CIRCUFORGE_NGSPICE set to the extracted console, these commands
passed 55 and 73 tests respectively. The latter reported 24 Matplotlib
warnings about nonpositive log-axis limits during plot clearing.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_standalone.py tests/unit/test_fabrication.py tests/unit/test_cam_review.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py
python -m pytest -q -p no:cacheprovider tests/gui
```

The [KiCad and wheel workflow](https://github.com/Omidf28/CircuForge/actions/runs/50810892224)
passed both jobs. The wheel baseline remains 0.4.51.
The [standalone workflow](https://github.com/Omidf28/CircuForge/actions/runs/50810892288)
rebuilt the prior Setup from 3a01dbd and passed the 0.5.0 to 0.5.1 upgrade.
The downloaded receipt matched every local field except the Setup digest,
which was checked against its own sidecar. CI Setup SHA-256 was
`46848e0d57b3fd8d5789b8197f6b756e42f27b1fc0c264624ac99f43d1b4fbab`.

## P8-C62 Automated Windows Setup preview

[Standalone CI](https://github.com/Omidf28/CircuForge/actions/runs/50676199210)
passed at 3b5753b. The earlier 50675830770 run rejected the mirror
responses. Switching to HTTPS curl with verified fallback downloads
retained the original archive hash. [KiCad and wheel CI](https://github.com/Omidf28/CircuForge/actions/runs/50675830691)
passed at 2492891 before the workflow-only correction.

The [build and verification procedure](../docs/WINDOWS_STANDALONE.md)
passed locally and on Windows Actions. The downloaded receipt and checksum
agree. Local and CI setup hashes differ. These builds are unsigned.

- Local preview 2 SHA-256 `a3206a3f2e1f92213b13bbc477261dc8f0e83ba62eb33579d83e558cf832c7a4`
- CI Setup SHA-256 `78c5522ce2b202f12618d5a72ab951951520520d179978b6f1f6f92184d0b006`
- Both source hashes `965fd044466173fe92cec6a9df48b9f4f50fb8c8dea36b7749abced98d468bc6`
- Both 11-file fabrication ZIPs `4c6a8ece4613fb7a573a4115690b0a11c37ad1bd55db6b6ef7b6f9e0816416ff`

Each installed launch made 14 real simulator calls. Both fresh and repeated
install measured 1591.487746 Hz. Grid and analytic reached the reference
target. Random at 1444.755283 Hz and SciPy at 1849.279823 Hz missed it.
The PyInstaller _cdflib warning persisted but the SciPy search ran.
No performance claim follows from this short test. Silent removal preserved
the user fixture. No visual QA or cross-version Setup upgrade was performed.
Only checksums and test receipts are uploaded. Distribution review remains open.

Local commands with the extracted ngspice console configured, plus API test
dependencies for the second suite, produced 53 and 48 passes respectively.
One Pydantic warning accompanied the intentionally invalid load test.

```powershell
python -m pytest -q -p no:cacheprovider tests/unit/test_standalone.py tests/unit/test_fabrication.py tests/unit/test_cam_review.py tests/integration/test_ngspice.py tests/integration/test_search_failure.py
python -m pytest -q -p no:cacheprovider tests/unit/test_baselines.py tests/unit/test_analytic_rc.py tests/unit/test_optimization_cli.py tests/integration/test_baselines.py tests/integration/test_analytic_rc.py
```

## P8-C61 Windows x64 standalone preview — 2026-12-20

PR 8 subsequently merged to main at 9da224b. Run 50652846781 passed
both jobs and the v0.5.0 wheel release is public at 2fca7d6.
The separate local standalone preview keeps the 0.5.0 application version.
It uses Python 3.12.7, PyInstaller 6.22.3, NSIS from electron-builder
3.0.4.1 and the pinned ngspice 47 archive. See
[build and verification commands](../docs/WINDOWS_STANDALONE.md).

The first notice collection required six even with python-dateutil 4.0.0.
After correcting that assumption, package_setup resumed from the frozen
payload. The 59,813,423-byte installer SHA-256 is
`9875b82169b2dd45d2209964affc0a5bea3a75b84a8aa9917cb6967e76e97d9d`.
check_standalone.py passed both withdrawn widget launches and measured
1591.4877459159616 Hz on each installed run using the packaged simulator.
Same-version reinstall preserved the user file. Uninstall left only that file.
The targeted pytest command passed 18 tests. PyInstaller warned about a
missing scipy.special._cdflib hidden import. The RC sweep worked, broader
frozen optimizer coverage remains open. No new pixel QA, cross-version
upgrade, signing or publication of this installer is claimed.

## Windows 0.5.0 release candidate — 2026-12-20

[PR 8](https://github.com/Omidf28/CircuForge/pull/8) consolidates the
development history and refreshes the project guide. The prior README
is preserved in [RESEARCH.md](../RESEARCH.md). The board illustration
uses the two-via layout. The 3D SVG was exported from BoardPreview
with Tk withdrawn. No desktop capture or visible inspection was used.

Candidate 2fca7d612307b41ac3a8bf4b27ec093806585110 passed 1,159 local
core checks with two dependency warnings and 73 withdrawn GUI checks.
The README low-pass command measured 1591.487746 Hz with ngspice 47
against 1591.549431 Hz analytically.

[Run 50651731549](https://github.com/Omidf28/CircuForge/actions/runs/50651731549)
passed the native KiCad and Windows jobs, including upgrade from 0.4.51.
The two-via example had three footprint library warnings per report,
no errors, no opens and no parity differences before and after refill.
The downloaded package matched all internal digests and 80 runtime files.
The wheel reproduced the fabrication sample exactly.

The draft release targets the tested commit. Its Windows ZIP SHA-256 is
`c02b61209d62279b7f3228417d8fe8f4720017af82a83ecaca1395c4f6d1dca7`.
At handoff the PR and release remain drafts pending approval to update
main and publish. The public repository description and topics are live.

## Gerber viewer, assembly coordinates and local DFM — 2026-12-19

P8-C60 adds [Gerber / DFM](../docs/BOARD_PLACEMENT.md#inspect-gerber-and-dfm)
to Route. Read the current exported bytes or open a CircuForge ZIP
or GBR. File mode clears the live report. The viewer covers the
exporter's positive linear subset. **Export ZIP…** now includes
PickPlace.csv with pad centroids and DFM.csv with the local checks.
J1 is a top-side THT row centred at (7, -11.54) mm on the reference
board. C1 exports at 270° counterclockwise. Machine conventions and
factory limits still require separate confirmation.

Run `python -m pytest -q tests/unit/test_cam_review.py tests/unit/test_fabrication.py`.
The core run passed 1,159 checks with two dependency warnings and
overlapped a toolbar sizing fix. All 73 withdrawn desktop tests passed
on the corrected code. Run 50531394418 had exposed a 621 px toolbar
for 606 px of available space. The corrected test includes all three
net locks. No visible inspection or physical placement is claimed.

Gerbonara 1.6.3 matched the viewer's 488 objects across 28 films in
four cases via `python -m pytest -W error::SyntaxWarning scripts/check_fabrication.py`.
A separate sweep compared DFM and export across rc-manual, rc-chain,
rc-smart-detour and rc-ground-plane using every combination of track
width, clearance, via diameter and via permission. All 183 accepted
combinations produced parseable layers. All 297 rejected combinations
blocked output. These are fixed layouts tested under different rules.

[Run 50531726852](https://github.com/Omidf28/CircuForge/actions/runs/50531726852)
checked 57d5713 with 103 project, 25 board, 12 placement, 5 schematic
and 51 withdrawn board tests. All four [fabrication ZIPs](https://github.com/Omidf28/CircuForge/actions/runs/50531726852/artifacts/17326464342)
matched local files byte for byte. KiCad footprint pad centres and
orientations matched PickPlace.csv, including rotated J1.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/50531726852/artifacts/17327377820)
passed fresh installation and upgrade. ZIP SHA-256
`d4b2c9be808493f45b6bd4dcc41954f648e47fe8477db2036812374d28c97d8a`.
Internal hashes and all 80 runtime files matched. The downloaded
wheel passed 51 withdrawn board checks and its CLI reproduced the
default ZIP exactly.

## RC fabrication export — 2026-12-19

P8-C59 adds [Gerber + BOM](../docs/BOARD_PLACEMENT.md#export-gerber-excellon-and-bom)
to Route and `python -m circuforge.fabrication`. The ZIP contains
metric RS-274X artwork, Excellon PTH and optional NPTH files, and a
three-row BOM. The seven films in each sample cover both copper and
mask layers, front paste, front silk and the closed board profile.
Vias are tented. Paste is 1:1 and mask openings use zero expansion.
Silk is generated separately from the KiCad labels. Crowded labels
may be omitted. No physical fabrication or shop-specific approval
is claimed.

[Run 50503209960](https://github.com/Omidf28/CircuForge/actions/runs/50503209960)
verified bdec500. The native suites passed 102 project, 25 board,
12 placement, 5 schematic and 50 withdrawn board tests. PCBnew
comparisons checked track endpoints and layers, drill coordinates,
diameters, plating and BOM values. All three local ZIPs matched the
[CI archives](https://github.com/Omidf28/CircuForge/actions/runs/50503209960/artifacts/17316465197)
named rerouted-fabrication-default.zip, rerouted-fabrication-plane.zip
and rerouted-fabrication-mechanical.zip byte for byte.

Run `python -m pytest -q tests/unit/test_fabrication.py` for eight
regressions. The optional reader suite in `scripts/check_fabrication.py`
passed four cases with Gerbonara 1.6.3 and SyntaxWarning treated as an
error after moving G90 into the Excellon header. The default has three
1 mm plated drills. The ground plane example adds two 0.4 mm vias.
The mechanical example adds one separate 2.2 mm unplated hole. The
fourth case rotates J1 through 90 degrees.

All 72 withdrawn GUI tests passed without visible windows. The
[Windows development package](https://github.com/Omidf28/CircuForge/actions/runs/50503209960/artifacts/17315753100)
passed fresh and upgrade checks. ZIP SHA-256
`260edbd9293b24f88105a8f852852a874acd106f32f8917deaec764292766965`.
Internal hashes and all 77 runtime files matched. The downloaded wheel
passed another 50 withdrawn board checks.
The wheel CLI reproduced the two-via ZIP exactly. The complete local
core run passed 1,142 tests with two dependency warnings.

## Rear ground plane — 2026-12-19

P8-C58 adds [GND plane](../docs/BOARD_PLACEMENT.md#add-a-rear-ground-plane)
to Route, both previews and routed KiCad export. V11 records the
underlying layout version and the switch. Open [the example](../examples/rc-ground-plane.json)
for a two-via return. Both the default and two-via example have a
923.50 mm² cached zone before drill openings. The 0.25 mm grid can
exclude narrow channels. Existing GND traces remain required.

Run `python -m pytest -q tests/unit/test_ground_plane.py` for 20 tests.
Across a separate 120-profile geometry probe, 17,004 rectangles kept
clear of a synthetic rear diagonal, a foreign via and the board edge.
Another 180 synthetic probes with seed 58 checked area preservation
and margins on rectangular, rounded and L-shaped outlines.

The local core run passed 1,134 tests with two dependency warnings.
One withdrawn run detected a source change during acceptance. The
repeat passed 71 tests. The core run overlapped the contour fix.
After that fix, 170 relevant unit tests and three focused withdrawn
editor checks passed. No screen capture or visible window test was used.

Run 50487057627 exposed a 0.235 mm pad gap under the legacy stroked
fill convention and an incorrect expectation about reference export.
Run 50487291019 then exposed isolated copper in adjacent cached strips.
The exporter now disables stroke expansion and joins the boundaries
with zero-area cuts. The DRC threshold stayed at 0.25 mm.

[Run 50487627153](https://github.com/Omidf28/CircuForge/actions/runs/50487627153)
verified 2699220 with 99 project, 25 PCB, 12 placement, 5 schematic
and 49 withdrawn board checks. Both default and two-via ZIPs matched
local exports byte for byte. KiCad read one B.Cu /GND polygon before
and after native refill and save. Each of the four reports contained
three footprint library warnings and no errors, opens or parity issues.
Native refill can change the exact shape and area.

The [routed samples](https://github.com/Omidf28/CircuForge/actions/runs/50487627153/artifacts/17309488154)
include rerouted-plane-default.zip and rerouted-plane-vias.zip.
The [Windows development package](https://github.com/Omidf28/CircuForge/actions/runs/50487627153/artifacts/17309721222)
passed fresh installation and upgrade. ZIP SHA-256
`0a787648950c0c72588866a543f60e14b5b5bc31655bb367567cfdcc4ab709c2`.
Internal checksums and all 75 runtime files matched.
The downloaded wheel passed all 49 withdrawn board tests against native evidence.

## Chain movement, net locks and route shortening — 2026-12-17

P8-C57 extends [Shove](../docs/BOARD_PLACEMENT.md#protect-a-net-and-shorten-the-remaining-copper)
with a bounded second search. Up to six original spans can move once
each. Compare total copper length and prefer the local attempt on ties.
Lock a selected net to protect its tracks and vias in the editor.
V10 carries the locks. Unlocking the last net restores v8 or v9 on save.
KiCad receives the geometry. The editor's lock state stays in the JSON.

On [the sample](../examples/rc-chain.json), VIN displaces VOUT, which
displaces GND. Optimize reduced copper length from 62.980 to 57.562 mm
with VOUT locked. This is a local improvement on a deliberate detour.
Run `python -m pytest -q tests/unit/test_chain_routing.py tests/unit/test_shove.py`
for 32 checks. Across six fixed samples and 120 combinations of widths,
clearances, via diameters and permissions, 150 routes shortened and 108
valid routes stayed unchanged. Another 462 configurations failed the
input checks and retained their original copper.

A separate pointer probe on the default board drew VIN from (7, 9)
to x=9 through 16 in 1 mm steps and y=11 through 16 in 0.2 mm steps.
Of 208 proposals, 8 needed no movement, 111 moved VOUT, 36 moved VOUT
and GND, and 53 were blocked. All returned candidates passed clearance.

[Run 50062130527](https://github.com/Omidf28/CircuForge/actions/runs/50062130527)
verified f2a5df3 with 97 project, 25 PCB, 12 placement, 5 schematic and
48 withdrawn board tests. Both [native projects](https://github.com/Omidf28/CircuForge/actions/runs/50062130527/artifacts/17119409794)
matched local exports byte for byte. Before and after KiCad resave,
each report had only three footprint library warnings, no opens and
no schematic parity differences.

The core run passed 1,108 tests with two warnings. Six additional
rule sweeps passed separately. All 70 withdrawn GUI tests passed.
The [development package](https://github.com/Omidf28/CircuForge/actions/runs/50062130527/artifacts/17119807886)
passed fresh installation and upgrade. ZIP SHA-256
`f1212137ab969310ec3211e62fc1efb6f85677fa40d4257b5b1486ce841f1dfe`.
Internal checksums and all 74 runtime files matched. All 48 board
checks passed again with the downloaded wheel. No visible window or
physical mouse inspection was performed.

## Local Push & Shove — 2026-12-17

P8-C56 adds [Shove](../docs/BOARD_PLACEMENT.md#push-nearby-tracks-aside).
With the grid off, draw VIN from J1.1 through (12, 11.4) to R1.1.
VOUT bends from y=11.54 to y=12.04 in the [example](../examples/rc-shove.json).
The search preserves endpoints and layers, can replace three conflicting
segments per click and leaves pads and vias fixed. It does not propagate
recursively through other obstacles. The original track remains visible
under the preview until the stroke is committed.

The local core passed 1,095 tests with two warnings.
Run `python -m pytest -q tests/unit/test_shove.py` for 13 checks.
All 69 withdrawn GUI checks passed. An additional withdrawn exercise
tested all four combinations of Smart 45° and Shove at the waypoint.
Both Shove cases completed and undid the route. Both disabled cases
blocked the waypoint. No native input or visible window QA was used.

[Run 50060414335](https://github.com/Omidf28/CircuForge/actions/runs/50060414335)
verified edd8b08 with 95 project, 25 PCB, 12 placement, 5 schematic and
47 withdrawn board tests. KiCad found only three footprint library
warnings per report, with no open connections or parity differences
before or after saving. The [native ZIP](https://github.com/Omidf28/CircuForge/actions/runs/50060414335/artifacts/17120570882)
for the example matched the local CLI export using
`scripts/kicad_reference_project.py --registry examples/passive-registry-v1.json --layout examples/rc-shove.json --output rerouted-shove.zip --autoroute`.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/50060414335/artifacts/17120141283)
passed fresh installation and upgrade. ZIP SHA-256
`69e849c44000ffd3524c33b56f010a9531aea4068a3b168a0fe456715c44c30c`.
Internal checksums and all 74 runtime files matched. The downloaded
wheel passed 47 withdrawn board checks against KiCad evidence.

## Smart 45° and multiple manual vias — 2026-12-15

P8-C55 adds optional [pointer guidance](../docs/BOARD_PLACEMENT.md#guide-a-stroke-around-obstacles)
for new strokes on the active layer. The search tries two direct bend
orders and up to 512 queue entries on a 0.5 mm grid. Narrow or long
detours may need an extra waypoint. Free-angle drawing remains the
default. Dragging is still free-angle. Via toggles layers at a waypoint
up to eight times per board. Automatic routing retains its one-via limit.
V8 remains the format for zero or one via. V9 stores multiple vias.

The existing core suite passed 1,056 tests with two dependency warnings.
Run `python -m pytest -q tests/unit/test_smart_routing.py tests/unit/test_manual_routing.py`
for 26 new and 29 existing checks. All 68 withdrawn GUI tests passed with
RuntimeWarning promoted to error. No visible or physical mouse QA was performed.

| Editable example | Segments | Total mm | Accepted rule combinations |
| --- | ---: | ---: | ---: |
| [VIN around the keep-out](../examples/rc-smart-detour.json) | 10 | 54.249 | 54/120 |
| [GND with two vias](../examples/rc-smart-vias.json) | 10 | 54.704 | 27/120 |

Rechecking the fixed copper with all combinations of TRACK_WIDTHS,
CLEARANCES, VIA_DIAMETERS and both allow_via values rejected 99 cases
for VOUT clearance at R1.1 and 60 for disabled vias. Both default
examples reproduced the [KiCad project ZIPs](https://github.com/Omidf28/CircuForge/actions/runs/49633266613/artifacts/16923593766)
byte for byte using `scripts/kicad_reference_project.py` with
`--registry examples/passive-registry-v1.json --layout <example> --output <new.zip> --autoroute`.

[Run 49633266613](https://github.com/Omidf28/CircuForge/actions/runs/49633266613)
verified c393ea7 with 94 project, 25 PCB, 12 placement, 5 schematic and
46 withdrawn board tests. All four generated and resaved reports for
these examples had three footprint library warnings each and no errors,
opens or schematic differences. The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49633266613/artifacts/16922908660)
passed fresh and upgrade checks. ZIP SHA-256
`b17d4517ca7b907feb4eb3c64e15f2da54fb4fb0acd2e6ce07d7e0dccfeff533`.
Internal checksums and all 73 wheel runtime files matched. The downloaded
wheel passed another 46 withdrawn board tests against native evidence.

## Interactive copper editing — 2026-12-14

P8-C54 adds [Route](../docs/BOARD_PLACEMENT.md#draw-and-edit-copper)
to the board editor. Click pads and bends, drag a line or junction,
right-click a bend to straighten it, or switch to B.Cu through one via.
The v8 snapshot keeps up to 64 segments. Unfinished nets remain editable.
Only complete, connected copper that passes the local checks can reach
routed export. The same draft appears in the 2D and 3D views. Placement
edits keep tracks fixed. Auto route releases the snapshot in one undo step.

Run `python -m pytest -q tests/unit/test_manual_routing.py` for 29 tests.
The local core passed 1,056 tests with two warnings (FastAPI and Pydantic).
All 66 withdrawn GUI checks passed with RuntimeWarning treated as an error.
Three additional withdrawn editor runs reproduced the two examples and
connected all three nets from a blank draft, including both VOUT strokes.
No screen capture, physical mouse test or visible window inspection was used.

| Example | Segments | Length (mm) | Default via |
| --- | ---: | ---: | --- |
| [VIN detour](../examples/rc-manual.json) | 9 | 54.664 | None |
| [GND return](../examples/rc-manual-via.json) | 7 | 53.338 | (23, 18) mm |

The threshold probe swept five widths and four clearances with gaps
at and 0.001 mm on either side of the limit, on equal and opposite
layers. Only the 20 below-limit same-layer cases were blocked. A
second probe rechecked each fixed example under all 120 rule profiles.
The VIN example passed 54 profiles and the GND example passed 27.
There were 99 clearance rejections at R1.1 and 60 via-disabled rejections.
The checks use pad bounding boxes and require explicit endpoint
connectivity. Use KiCad DRC for a separate check.

In [run 49270664531](https://github.com/Omidf28/CircuForge/actions/runs/49270664531)
all 92 project and 44 withdrawn board tests passed. KiCad 9.0.9 verified
track endpoints, nets, layers, widths and the via before and after
saving. All four default reports contained three footprint library
warnings and no errors, opens or parity mismatches. Both
[routed samples](https://github.com/Omidf28/CircuForge/actions/runs/49270664531/artifacts/16743310333)
matched the local desktop ZIPs byte for byte. The 28 previous generated
projects stayed identical. The native return differed only in UUIDs.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49270664531/artifacts/16743260265)
from 21eba3c passed fresh installation and upgrade from 0.4.51.
ZIP SHA-256 `20f0693e5cd3762fbe68a2b772592be49eb6ebf05675fa07185bbb2dda6e2d2d`,
seven payload hashes and 72 runtime files matched. The downloaded wheel
passed 44 withdrawn board checks.
## Editable board outlines — 2026-12-14

P8-C53 adds [Size & shape…](../docs/BOARD_PLACEMENT.md#edit-the-board-outline)
with four L orientations, a rounded preset and direct corner editing.
The editor and KiCad share a single closed polygon of 3–64 vertices
with 0.001 mm coordinates. Rounded corners use 12 chords per quarter.
Custom layouts use v7. The separate pcbnew import script remains
rectangular. Use the desktop to reopen unrouted polygon boards.

| Example | Vertices | Default segments | Length (mm) | Minimum track edge gap over 120 settings (mm) |
| --- | ---: | ---: | ---: | ---: |
| [Rounded](../examples/rc-outline-rounded.json) | 52 | 8 | 53.149 | 6.750 |
| [L-shaped](../examples/rc-outline-l.json) | 6 | 8 | 53.149 | 3.873 |
| [Notched](../examples/rc-outline-notch.json) | 8 | 11 | 58.003 | 0.500 |

All 360 combinations of these layouts and the supported routing
settings completed on the front. An independent local check compared
every segment against all outline edges, including the track radius.
Only the defaults received native checks. A separate probe applied nine
outlines to a via-dependent placement with a drill and a keep-out.
Five outlines failed placement geometry. Of twelve profile trials on
the remaining four, eight completed with one via and four remained
unrouted. Conservative edge and shortcut checks can retain bends or
miss a feasible route.

Run `python -m pytest -q tests/unit/test_board_outline.py` for 29
regressions. The local core passed 1,027 tests with two warnings
(FastAPI and Pydantic). All 63 withdrawn GUI tests passed with
RuntimeWarning treated as an error. No visible window was tested.

In [run 49268136269](https://github.com/Omidf28/CircuForge/actions/runs/49268136269)
all 90 project and 41 withdrawn board checks passed. KiCad 9.0.9
preserved the edge endpoints, accepted the routed boards and saved
unrouted boards that reimported correctly. Each of six reports had
three footprint library warnings, no errors, opens or parity issues.
All three [routed projects](https://github.com/Omidf28/CircuForge/actions/runs/49268136269/artifacts/16741297185)
matched the local desktop exports byte for byte. All 25 earlier generated
projects stayed identical. The native return fixture differed only in UUIDs.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49268136269/artifacts/16740817917)
from 8da3026 passed fresh installation and upgrade from 0.4.51.
ZIP SHA-256 `10db8d735bb7cafa944b75108f9430a2ee4850bf9cfb41ee0570bb7eb861584c`,
seven payload hashes and 70 runtime files matched. The downloaded wheel
passed 41 withdrawn board checks.

## Mounting holes — 2026-12-14

P8-C52 adds [Holes…](../docs/BOARD_PLACEMENT.md#add-mounting-holes)
to the reference board editor. Use the [two-hole layout](../examples/rc-lowpass-holes.json)
with **Show copper**. It places H1 at (13, 10) mm with a 3.2 mm drill and
H2 at (36, 21) mm with a 2.2 mm drill. The default detour uses ten
front segments totalling 56.064 mm. The 0.75 mm square margin is a
design assumption. It does not establish screw or washer fit. KiCad
receives board-only NPTH footprints with front courtyards. The extra
copper margin is enforced locally. Use the desktop for reimport.

Run `python -m pytest -q tests/unit/test_mounting_holes.py` to check
the versioned layout, overlap handling, locked-part conflict, routing,
drill exchange and 3D mesh. The area tests subtract the actual 48-sided
openings on both faces. Each bore has 48 adjoining wall faces through
the full 1.6 mm thickness. A separate local sweep checked all 701 supported
diameters (1.00 through 8.00 mm by 0.01 mm) at (34.125, 15.378) mm.
Each margin width and top surface area matched the expected geometry.
The desktop PCB reader recovered each unrouted export. Only the two-hole
example received native KiCad checks. No pixel inspection or hardware test
is claimed.

All 120 routing rule combinations produced complete front routes on
the example. The local probe checked the distance from the track centre
to both reservations at intervals of 0.01 mm or less, including the
track radius and selected clearance. An additional 96 placement probes
combined the eight lock sets with three built-in profiles and four H1
centres. At the original H1 position, 21 routes shortened and three
remained unchanged. With H1 centred on R1, J1 or C1, 36 drafts were
repaired and 36 remained unrouted because the conflicting part was
locked. Both drills and all locked poses stayed fixed throughout.

In [run 49237266891](https://github.com/Omidf28/CircuForge/actions/runs/49237266891)
all 87 project and 38 withdrawn board checks passed. KiCad 9.0.9
confirmed the two non-plated drills, sizes, centres and absence of net
assignments before and after saving. The unrouted board reimported
successfully. The routed default example had five footprint library
warnings per report and no errors, opens or schematic parity issues.
The [routed sample](https://github.com/Omidf28/CircuForge/actions/runs/49237266891/artifacts/16727467182)
named `rerouted-holes.zip` matched the local desktop ZIP byte for byte.
The 24 previous generated projects stayed identical. The native return
fixture differed only in UUIDs.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49237266891/artifacts/16727956484)
from 56ba2f8 passed fresh installation and upgrade from 0.4.51.
ZIP SHA-256 `56a52363cca4c42dc5027c3544707e6ae7db14281f5cfbd995a5ac1392c95796`,
seven payload hashes and 68 runtime files matched. All 60 local
withdrawn GUI checks passed with RuntimeWarning treated as an error.
The downloaded wheel passed all 38 withdrawn board checks. The local core
suite passed 998 tests with two warnings (FastAPI and Pydantic).

## Two-layer keep-outs — 2026-12-13

P8-C51 adds [Keep-outs…](../docs/BOARD_PLACEMENT.md#reserve-space-on-both-layers)
to the board editor. Up to eight fixed rectangles constrain automatic
placement, traces on both faces, diagonal shortcuts and via positions.
Manual edits may leave a flagged draft. Invalid geometry blocks PCB
exports and failed searches leave no partial copper. Layouts with these
rectangles use v5 JSON. Older formats remain available without keep-outs.
Use the desktop to import unrouted keep-out boards. The separate pcbnew
placement script still rejects boards containing zones.

The [example layout](../examples/rc-lowpass-keepout.json) blocks the
rectangle from (12, 7) to (14, 13) mm. The default route changes from
53.006 mm to 57.435 mm across ten front segments. All 120 combinations
of supported track widths, clearances, via diameters and via permissions
routed this example on the front. The local probe sampled track centres
every 0.01 mm or less and checked radius plus clearance against the area.
Only the default example received native KiCad checks.

An additional 96 automatic placement cases combined all eight lock sets
and three profiles with four obstacles. All preserved locks and rectangles.

| Obstacle | Repaired | Shorter | Routed unchanged | Still unrouted |
| --- | ---: | ---: | ---: | ---: |
| J1 courtyard | 12 | 0 | 0 | 12 |
| R1 courtyard | 12 | 0 | 0 | 12 |
| Example | 0 | 21 | 3 | 0 |
| Full-height strip at X = 12.110–12.111 mm | 15 | 0 | 0 | 9 |

The strip cannot be crossed. Successful repairs moved free parts to
the same side. Run `python -m pytest -q tests/unit/test_board_keepouts.py`
for 22 regressions including rear tracks, via relocation and no-route cases.

The initial Linux GUI check measured 649 px for 606 px of available
width. Commit 536567a split the controls into two rows. The same limit
passed on the rerun. All 59 local withdrawn GUI tests passed with
RuntimeWarning treated as an error. No visible window was tested.
In [run 49144793346](https://github.com/Omidf28/CircuForge/actions/runs/49144793346)
all 86 project checks and 37 withdrawn board checks passed. KiCad 9.0.9
retained the two-layer rule area and the unrouted board reimported
after saving. Both routed reports had three footprint library warnings,
zero errors, no opens and no schematic parity issues. The desktop ZIP
matched the native fixture byte for byte. All 23 previous generated
projects were byte-identical and the native return differed only in UUIDs.

The final local core run passed 976 tests with two warnings. The
[Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49144793346/artifacts/16688782811)
passed fresh installation and upgrade from 0.4.51. ZIP SHA-256
`5dea5eea0058e60b6712785865cffceeb517434bebfe3110fafb7aaf71cb9a55`,
seven payload hashes and 67 runtime files matched. The wheel passed
37 withdrawn board tests including export of the
[routed sample](https://github.com/Omidf28/CircuForge/actions/runs/49144793346/artifacts/16688833901)
named `rerouted-keepout.zip`.

## Placement locks — 2026-12-13

P8-C50 adds [Lock for Auto place](../docs/BOARD_PLACEMENT.md#lock-components-for-automatic-placement).
Checked parts retain X, Y and angle during Auto place and Scale centres.
Manual edits remain available. Save a layout as JSON to keep the locks.
KiCad exports carry the resulting poses. Importing a PCB clears the locks.

Run `python -m pytest -q tests/unit/test_placement_locks.py` for 29 cases.
The local core suite passed 954 tests with two warnings. All 58 withdrawn
GUI tests passed with RuntimeWarning treated as an error. A separate
probe combined eight lock sets, four rotations, three routing profiles
and three square boards (10, 25 and 40 mm). All 288 preserved every
locked pose. There were 126 shorter routes and 63 repaired drafts.
Of 99 unchanged layouts, 81 remained unrouted.

The six [KiCad projects](https://github.com/Omidf28/CircuForge/actions/runs/49119508554/artifacts/16678387406)
named `rerouted-lock-*.zip` matched the desktop exports byte for byte.
On the 40 × 25 mm reference board the original 53.01 mm became
11.27, 14.04, 11.37, 30.39, 43.59 and 17.94 mm for locks J1, R1,
C1, J1+R1, J1+C1 and R1+C1 respectively. KiCad 9.0.9 checked the
poses and tracks before and after resaving. Each report had three
footprint library warnings, zero errors, zero opens and no parity issues.
All 84 project tests and 36 withdrawn board tests passed in
[build c7c62c7](https://github.com/Omidf28/CircuForge/actions/runs/49119508554).

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49119508554/artifacts/16678453077)
passed fresh installation and upgrade from 0.4.51. ZIP SHA-256
`0e43adedee9e0a1b528f2cbe8172bd75adc5e8523a94b5d1a76356880b69e673`,
seven payload hashes and 67 runtime files matched. The downloaded
wheel passed 36 withdrawn board tests. No visible window was tested.

## Automatic RC placement — 2026-12-13

P8-C49 adds [Auto place](../docs/BOARD_PLACEMENT.md#auto-place-the-rc-components).
The deterministic search checks up to 24 layouts using the active
board dimensions and routing profile. It prefers candidates anchored
at J1, rejects overlapping courtyards and accepts only complete routes.
A shorter route or a repair of an unrouted draft is one undo step.
Length includes planar copper segments on both layers. The search
does not guarantee a global minimum or mechanical fit.

| Board in mm | Before in mm | After in mm | Reduction |
| --- | ---: | ---: | ---: |
| 40 × 25 | 53.006 | 11.268 | 78.74% |
| 32 × 20 | 42.571 | 11.371 | 73.29% |
| 70 × 45 | 95.756 | 11.018 | 88.49% |

Start from the reference layout and use **Scale centres** for the two
resized cases. With default rules the three resulting desktop ZIPs
matched the native test archives byte for byte. In
[build 1865031](https://github.com/Omidf28/CircuForge/actions/runs/49115913014),
KiCad 9.0.9 independently measured all three new lengths before and
after saving. Each report contained only three footprint library
warnings, with no opens or parity issues. All 78 project checks and
35 withdrawn board checks passed. The previous 14 generated ZIPs
remained identical. The native return fixture differed only in UUIDs.

Run `python -m pytest -q tests/unit/test_auto_placement.py` for 17 checks.
A separate local sweep over all 120 routing rule combinations on the
40 × 25 mm reference layout found shorter complete front routes in
each case. The smallest illustrated package gap was 1.105 mm. Only
the default profile received native checks on the three new layouts.

The local core suite passed 925 tests with two warnings. The withdrawn
GUI suite passed 57 tests. Another probe repaired 48 fully overlapping
drafts on 10, 40 and 100 mm square boards at four rotations and four
positions. J1 translated in 33 repairs and kept its angle in every case.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49115913014/artifacts/16676893841)
retains version 0.4.52. Fresh installation and upgrade from 0.4.51
passed. ZIP SHA-256 `827790fd630645678d5894d6388b918d775f96d208096480738b2d34542034aa`,
seven payload hashes and 67 runtime files matched. The downloaded wheel
passed all 35 board checks with runtime warnings treated as errors.
Find the three `rerouted-auto-*.zip` projects in the
[routed samples](https://github.com/Omidf28/CircuForge/actions/runs/49115913014/artifacts/16677191493).

## Resizable RC outline — 2026-12-13

P8-C48 adds [Size…](../docs/BOARD_PLACEMENT.md#resize-the-board)
to the editor. Each rectangular side accepts 10–100 mm with up to
three decimals. Absolute placement is the default. **Scale centres**
moves pad centroids proportionally and limits courtyard extents to a
0.5 mm inset. Components retain their physical dimensions. A single
undo restores the outline and placements. The original 40 × 25 mm
board retains v1 and v2 persistence. Custom sizes use v3.

Run `python -m pytest -q tests/unit/test_board_size.py` for 13 checks.
The local core run passed 908 tests with two warnings. The first CI
run exposed a 652 px net row exceeding the Linux 606 px content width.
Moving dimensions to the window title and shortening the button fixed
the regression. The full withdrawn GUI suite passed 56 tests after
the fix with runtime warnings treated as errors.

A local sweep used widths 10, 20, 32, 40, 41.125, 70 and 100 mm and
heights 10, 16, 20, 25, 32.5, 45 and 100 mm in both placement modes.
All 98 layouts round-tripped through JSON. Geometry blocked 30 invalid
drafts without copper. All 68 valid layouts routed within their bounds
and round-tripped through unrouted PCB exports. This sweep checked local
geometry and does not extend native KiCad verification to every size.

[Build 806aa67](https://github.com/Omidf28/CircuForge/actions/runs/49114603693)
passed 75 project checks, 25 board import/export checks and 34 withdrawn
board tests. The 32 × 20, 50 × 32.5 and 70 × 45 mm scaled desktop
exports matched the three CI ZIPs byte for byte. KiCad 9.0.9 confirmed
each outline and footprint pose before and after resaving. All six
reports had no open connections, parity failures or DRC errors and
three footprint library warnings each. Both importers restored the
41 × 25.125 mm native unrouted board. The 11 existing generated ZIPs
still matched P8-C47. The native return fixture differed only in UUIDs.

Download the [routed examples](https://github.com/Omidf28/CircuForge/actions/runs/49114603693/artifacts/16676955312)
and [Windows development package](https://github.com/Omidf28/CircuForge/actions/runs/49114603693/artifacts/16676237311).
Fresh installation and upgrade from 0.4.51 passed. The 0.4.52 development
ZIP matched SHA-256 `1be11ffd1036e68acbc3904a06e753dea8ad6848827e3cfc8b7c43c9a98b59a6`.
Seven member hashes and 66 runtime files matched. All 34 board checks
passed against the downloaded wheel with runtime warnings treated as errors.

## RC package measurements — 2026-12-13

P8-C47 adds [pair measurements and body interference checks](../docs/BOARD_PLACEMENT.md#measure-spacing-and-check-collisions)
to the 3D preview. The dimension switch draws the board width and height.
The ruler reports planar pad-centroid spacing and the minimum 3D distance
between convex pieces of the illustrative packages. For each piece pair
the code tests relative translation against their Minkowski difference.
Contact and positive volume intersection are distinct. Courtyard warnings,
saved documents and route eligibility remain independent of the ruler.

Run `python -m pytest -q tests/unit/test_package_measure.py` for 25
analytic tests and `python -m pytest -q -W error::RuntimeWarning tests/gui/board_placement_checks.py -k 3d_`
for nine 3D checks. A first test assumption aligned the capacitor with
the recessed ceramic instead of the rotated end cap. The suite now
checks both the terminal and the 0.025 mm recess. All 55 local GUI
checks passed with windows withdrawn. Dimension overlays were inspected
using offscreen figures.

An independent local probe covered three component pairs and all 16
quarter-turn combinations per pair. With NumPy default_rng(47), keep
the first part at (12, 10) and offset the second uniformly by ±3 mm in
each axis. Maximizing the inscribed radius in the combined half-spaces
using linear programming agreed on 26 collisions. Minimizing squared
distance between two points subject to each piece's half-spaces with
SLSQP gave a maximum gap discrepancy below 1e-6 mm. These comparisons
validate arithmetic on the illustrative models only.

[Build 0dcb3af](https://github.com/Omidf28/CircuForge/actions/runs/49113310446)
passed 72 project tests and 33 board checks. All 11 exported ZIPs
matched P8-C46 byte for byte. The separate native placement return
project matched after normalizing PCB UUIDs.

Local core checks passed 895 tests with two warnings using the P8-C37
setup. Fresh installation and upgrade from 0.4.51 passed. The
[Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49113310446/artifacts/16676405111)
retains version 0.4.52. ZIP SHA-256
`e797b6e74af8d0ec18b7b954d754711836d264737149c45a91bd4609289bd442`,
seven member hashes and 66 runtime files matched. All 33 board tests
passed against the downloaded wheel with runtime warnings treated as errors.

## 3D camera controls — 2026-12-13

P8-C46 adds [full screen, part focus and three views](../docs/BOARD_PLACEMENT.md#inspect-a-part-or-change-the-camera)
to the RC preview. F11 affects the preview alone. Esc cancels a drag
before exiting full screen. The editor and preview share the same part
selection. Focus frames the rotated courtyard and height. Bottom flips
the X direction and disables editing. The isometric projection gives
equal lengths to the three unit vectors. Reset view fits the board.

Run `python -m pytest -q -W error::RuntimeWarning tests/gui/board_placement_checks.py -k 3d_`
for the seven focused checks. The local withdrawn suite passed 53 tests.
The window-manager attribute was mocked for full screen and the key
bindings were checked without mapping a window. Native full-screen
appearance and monitor switching were not tested.

Offscreen inspection found overlapping Z ticks in plan views and
clipped axis labels during focus. The preview now uses fixed margins
and hides axes in plan views and close-ups. An additional framing probe
placed each part at (17.5, 12.75) mm in each quarter turn. All mesh
vertices projected inside the axes after Focus for all 108 combinations
of three parts, four rotations, three view commands and three canvas
sizes (480 × 240, 760 × 440 and 1920 × 940).

[Build c659374](https://github.com/Omidf28/CircuForge/actions/runs/49091758808)
passed 72 KiCad project tests and 31 board tests. All 11 exported ZIPs
matched P8-C45 byte for byte. The separate native placement return
project matched after normalizing PCB UUIDs.

Local core checks passed 870 tests with two warnings using the P8-C37
setup. Fresh installation and upgrade from 0.4.51 passed. The
[Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49091758808/artifacts/16665919902)
retains version 0.4.52. ZIP SHA-256
`5edc27b7e079fa4063154b97999ca5e893f32b1359db81051c1724abd7fd90b3`,
seven member hashes and 65 runtime files matched. The downloaded wheel
passed all 31 board tests with runtime warnings treated as errors.

## Shaded RC packages — 2026-12-13

P8-C45 replaces the P8-C44 boxes with
[illustrative component surfaces](../docs/BOARD_PLACEMENT.md#preview-the-same-layout-in-3d).
R1 and C1 have distinct 0805 bodies and metal terminations. J1 has
three tapered posts and a chamfered base. Its tails and solder appear
under the board. Selection intersects the rendered front surfaces.
Courtyards still drive geometry findings. No manufacturer fit or STEP
export is implied.

Run `python -m pytest -q tests/unit/test_package_mesh.py` for 13 geometry
checks and `python -m pytest -q tests/gui/board_placement_checks.py`
for the withdrawn editor. Offscreen renders of both sides and close-ups
were inspected. No laptop window was captured or mapped.

An additional probe used the P8-C44 camera and rotation counts with
rounded pointer positions at the post tips and passive centres. At
700 × 500 pixels, 24 of 1,728 tip clicks missed. At 1,400 × 1,000 all
1,728 tips were picked. In both runs J1 occluded R1 at 15 of 576 poses.
The larger run agreed with unrounded picking on all 2,880 targets.

The [first build](https://github.com/Omidf28/CircuForge/actions/runs/49088268487)
passed CI. A local wheel replay exposed an intermittent Matplotlib 3.11
overflow while computing axis limits for mixed-size faces. Reusing an
existing evidence folder also hit the export overwrite guard. Use a
fresh fixture directory per replay. With fresh fixtures and
`-W error::RuntimeWarning`, two preview tests reproduced the overflow.

Commit d8f40ce registers the 3D collection with
automatic limits disabled. The camera sets explicit bounds. A regression
check rejects package calls to `auto_scale_xyz`. All 50 withdrawn GUI
checks passed with runtime warnings treated as errors. A further 160
offscreen renderings passed across four component rotations, five camera
elevations and eight azimuths. The before and after close-up PNG hashes
matched.

[Final build d8f40ce](https://github.com/Omidf28/CircuForge/actions/runs/49088805845)
passed 72 project checks and 28 board checks. All 11 exported ZIPs in
the [KiCad evidence](https://github.com/Omidf28/CircuForge/actions/runs/49088805845/artifacts/16665936239)
matched P8-C44 byte for byte. The separate native placement return
project differed only in PCB UUIDs after KiCad saved it.
Local core tests passed 870 checks with two warnings using the P8-C37
setup. Fresh installation and upgrade from 0.4.51 passed. The
[Windows 0.4.52 development ZIP](https://github.com/Omidf28/CircuForge/actions/runs/49088805845/artifacts/16666090941)
matched SHA-256 `25810c78ab9bd8d12fdcd7d5f66f4c89ef100b5ddd4c612fdbe6f025a516bd39`.
Seven payload hashes and all 65 runtime files matched. All 28 board
checks passed against that wheel with runtime warnings treated as errors.

## Direct 3D placement — 2026-12-13

P8-C44 adds [Edit parts](../docs/BOARD_PLACEMENT.md#move-and-rotate-in-3d)
to the RC preview. Orbit remains the default. A left drag previews a
snapped position until release. Right-click rotates by 90°. Both use the
editor's existing history and route refresh. The bodies remain illustrative.

[Build 8961edd](https://github.com/Omidf28/CircuForge/actions/runs/49087071753)
passed both jobs, including 72 project tests and 27 board checks. Local
core tests passed 857 checks with two warnings using the P8-C37 setup.
Withdrawn Tk tests passed 49 checks and a repeat against the downloaded
wheel passed 27 board checks. Run `python -m pytest -q tests/gui/board_placement_checks.py -k 3d_`
for the three new synthetic mouse tests. No visible-window inspection.

In a separate local check, drag J1 from (7, 9) to (12.25, 11.5) mm on
the 0.25 mm grid and right-click once. With a 14 × 10 inch figure,
elevation/azimuth/roll triples (90, −90, 0), (45, 70, 0), (57, −115, 23)
and (31, −67, 0) all reproduced
[`rerouted-J1-12.25.zip`](https://github.com/Omidf28/CircuForge/actions/runs/49087071753/artifacts/16664573508)
byte for byte. KiCad 9.0.9 reported only three library warnings both
before and after saving, with no opens or parity issues. The third pose
on a 7 × 5 inch figure dropped at (12.5, 11.25) due to integer pointer
coordinates. Zooming around the board centre can also move J1 offscreen.
Use the numeric fields for exact coordinates. A separate projection probe
passed 1,728 rounded centre picks and continuous displacement inversions
across three parts, four part rotations, four elevations, 12 azimuths and
three camera rolls.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49087071753/artifacts/16664379166)
retains version 0.4.52. ZIP SHA-256
`dc5759dc6956b0409319a19dcdb61bef6955dee94993c69ffe73fc2a3656266f`,
seven payload hashes and 64 runtime files matched. Fresh install and
upgrade from 0.4.51 reproduced the saved routing profile and four routed
archives. The upgrade retained the earlier layout hash.

## Saved RC routing profiles — 2026-12-13

P8-C43 supersedes P8-C42's session-only settings. Choose a profile in
**Routing…**, adjust any field and click **Apply**. **Save layout as…**
stores all four routing values in v2 JSON if any differs from its default.
Default settings retain v1 bytes. Reopening v1 restores defaults.
Use [the CLI](../docs/KICAD_REFERENCE.md#configure-routing-from-the-cli)
with `--layout` and `--autoroute` to replay saved values. Comparisons
still use placement geometry. Existing imports keep the active rules.

[Build e19e325](https://github.com/Omidf28/CircuForge/actions/runs/49086175173)
passed 72 project checks and 24 board checks. Reopening both
[profile JSON samples](https://github.com/Omidf28/CircuForge/actions/runs/49086175173/artifacts/16664835912)
reproduced the prior KiCad archives exactly. KiCad 9.0.9 found no opens,
parity issues or design violations before or after saving. Three library
warnings remain per report. The strict controls produced 6 and 10
clearance findings. In a separate local probe all 120 supported parameter
combinations round-tripped on the via-4 placement. Fifteen routed and 105
preserved the original failed route result. Only the two selected profiles
received the native checks.

Local tests using the P8-C37 setup passed 857 core tests with two warnings
and 46 withdrawn GUI checks. Fresh install and upgrade from 0.4.51 both
reproduced the via layout JSON with SHA-256
`335768ec23f6b00c59f9fc1b7ebf2126e1403229881f852fdc1047d49ccf098e`.
The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49086175173/artifacts/16665130435)
retains version 0.4.52. Archive SHA-256
`8ab4da11249179f766b2c3783026bcd771dfa5cbb37c2d72208c6ad08b3a2003`,
seven payload hashes and 64 runtime files matched locally. All 24 board
checks passed with the downloaded wheel. No visual inspection was performed.

## RC routing settings — 2026-12-13

P8-C42 adds [Routing…](../docs/BOARD_PLACEMENT.md#routing-settings) to
the RC editor. Track width, copper clearance, via diameter and front-only
routing apply to the current editor, both previews and routed export.
Placement JSON remains unchanged. Custom routed projects include the
KiCad Default net class. The drill stays at 0.40 mm and the board edge
clearance at 0.50 mm.

[Build 60eda2b](https://github.com/Omidf28/CircuForge/actions/runs/49017568882)
passed 61 project checks and 23 withdrawn board checks. KiCad 9.0.9
checked the [custom projects](https://github.com/Omidf28/CircuForge/actions/runs/49017568882/artifacts/16634609784)
before and after saving. The front-only case used 0.50 mm tracks and
0.40 mm clearance. The second case used 0.20 mm tracks and a 1.20 mm
via. All four reports showed zero opens, parity findings and design
violations, with three library availability warnings each. Setting the
clearance to 1 mm in test copies produced six and ten clearance findings.
Nine local exports matched native inputs. The seven default exports also
matched P8-C41 byte for byte.

The first upgrade check imported the new rules before 0.4.51 could
save its layout. The checker now imports them only during verification.
Fresh installation and upgrade from 0.4.51 passed and reproduced the
custom via project. The saved layout matched its earlier SHA-256.
The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49017568882/artifacts/16635112730)
retains version 0.4.52. ZIP SHA-256
`a0bda15b44c11fc0e67f5cb1407b6032419073c67145ba06ed7d38a764e4cef9`,
seven member hashes and 63 runtime files matched locally. The P8-C37
pytest setup passed 846 core and 45 withdrawn GUI checks. All 23 board
checks also passed against the downloaded wheel. No visual inspection
or fabrication validation was performed.

## RC 45° shortcuts — 2026-12-12

P8-C41 checks for shorter connections after selecting the grid route.
No change to the default reference ZIP, vias, or layer selection was
required. The [six edited project comparisons](../docs/KICAD_REFERENCE.md#shortening-edited-routes)
measure 315.00 → 270.92 mm and 55 → 35 bends across the P8-C40 and
P8-C41 PCB files. These are geometry measurements only.

[Build 0149578](https://github.com/Omidf28/CircuForge/actions/runs/49016088865)
passed 31 project checks and 22 withdrawn board checks. KiCad 9.0.9
verified diagonals on each routed layer. All twelve generated and
resaved reports for the six edited boards had zero opens, parity
findings and design violations. Three library warnings remain per
report. Both missing-via controls opened GND. The local ZIPs matched
all seven [native inputs](https://github.com/Omidf28/CircuForge/actions/runs/49016088865/artifacts/16633863437).

Replaying the seed-40 local probe against the earlier wheel and current
source produced shorter paths for 223 of 223 placements, fewer bends
in 198, ties in 25 and unchanged via counts. Segment distance checks
passed on these layouts. This probe did not run KiCad on every layout.

Local pytest using the P8-C37 setup passed 818 core tests with two
warnings and 44 withdrawn GUI tests. The downloaded 0.4.52
[Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49016088865/artifacts/16634183789)
matched SHA-256 `13d45ba7f5ceeafa7ea8159934c806047b84f4a41800e5c410346799f0c6c565`
and all seven payload checksums. Both fresh installation and upgrade
from 0.4.51 reproduced the edited header and via projects. All 22 board
checks passed with the downloaded wheel. No visual QA was performed.

## RC through-via fallback — 2026-12-12

P8-C40 extends P8-C39 to the back layer for the same seven pads. If the
front-only search fails, the last net can reach the plated header on
B.Cu through one 0.8 mm via with a 0.4 mm drill. Keep using **Show
copper**, **Export routed RC…** and the CLI `--autoroute` switch.
See [routing limits](../docs/KICAD_REFERENCE.md#reroute-an-edited-rc-layout).

[Build 97e0ef4](https://github.com/Omidf28/CircuForge/actions/runs/49015158089)
passed 24 project checks and 22 withdrawn board checks. The
[routed artifact](https://github.com/Omidf28/CircuForge/actions/runs/49015158089/artifacts/16634391822)
includes two placement JSONs, their editable ZIPs and DRC reports.
Both layouts failed the front-only search. KiCad 9.0.9 verified each
generated board and native resave with zero opens, parity findings or
design violations. Three library warnings remain per report. Removing
the via in each control produced one GND open and two dangling tracks.

All seven routed ZIPs matched local replay. The five earlier front-only
ZIPs also matched P8-C39 byte for byte. A local seed-40 geometry probe of
223 distinct layouts that passed courtyard checks retained all 221
front-only solutions and routed the other two with one via each.
Only these two new fixtures received native two-layer checks.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49015158089/artifacts/16634251957)
retains 0.4.52. The archive SHA-256 is
`0f6da688b380a30b3a0008a0c4b32f1b45379367c7c72b992b4ca50c6e5f756c`.
All seven payload checksums matched. Fresh install and upgrade from
0.4.51 reproduced `rerouted-via-4.zip` with SHA-256
`a5869498ca102f126185c81d832096ec69d3e4c15ba93a578f238b0a1c702679`.
Local pytest passed 811 core tests with two warnings using the P8-C37
commands below. All 44 withdrawn GUI tests passed and all 22 board checks passed
with the downloaded wheel. No visual inspection or fabrication check
was performed.

## Edited RC routing — 2026-12-12

P8-C39 supersedes the fixed-placement limit for **Show copper** and
**Export routed RC…**. The original board keeps its verified route.
The CLI retains the strict `--routed-reference` switch and adds
[`--autoroute` for saved layouts](../docs/KICAD_REFERENCE.md#reroute-an-edited-rc-layout).
Only the RC front layer is routed. The grid search can fail and leaves
the ordinary placement exports available for geometrically valid layouts.

[Build 32caa2d](https://github.com/Omidf28/CircuForge/actions/runs/49013986492)
passed 21 project checks and 21 withdrawn board checks. KiCad 9.0.9
verified pad connectivity, schematic parity and design rules before and
after a native save. Each report retained the three known missing
library warnings. The [four edited projects and reports](https://github.com/Omidf28/CircuForge/actions/runs/49013986492/artifacts/16633363885)
cover J1 at (12.25, 11.5) and (9.125, 11.25) rotated 90°, R1 at
(18, 8) rotated 180° and C1 at (4, 19) rotated 270°. Each fixture
changes one part. All four local CLI ZIPs matched the native inputs.

Using the local pytest setup below, 810 core tests passed with two
warnings, along with 43 withdrawn GUI tests. A separate local geometry
probe (seed 39, 150 placements) found 76 connected routes, 64 invalid
placements and 10 pad-edge rejections. Only the four selected edits
were checked by native KiCad. No visual inspection was performed.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49013986492/artifacts/16633208450)
retains version 0.4.52. Archive SHA-256
`24e555f2ed9448eb55c73a8f6f8a3428b29dc5c7c24fa294cc0246e6b2f2ad6c`
and all seven member hashes matched. Fresh installation and upgrade
from 0.4.51 reproduced the edited J1 (12.25, 11.5) project with SHA-256
`b55b6f51339b6d5e6033c6fbd1176ffcacdeaf7af23c4b24c1664726ed6e3d04`.
All 21 board checks passed with the downloaded wheel and native fixtures.

## Reference copper in both board views — 2026-12-12

P8-C38 adds **Show copper** to the original RC layout. The two views and
KiCad writer share one set of millimetre coordinates. The net selector
isolates one VIN, four VOUT or two GND segments. A change to a footprint
hides the copper until the original placement returns. Export mode
remains independent of the overlay.

[Build 79e337a](https://github.com/Omidf28/CircuForge/actions/runs/49013134159)
passed 21 withdrawn board and 16 KiCad project tests. KiCad 9.0.9 found
no open connections, parity findings or design violations before or after
saving. Three footprint-library warnings remain. Removing VIN produced
one open. The routed archive matched P8-C37 byte for byte.

Using the local P8-C37 pytest commands below, 809 core tests passed with
two warnings and all 43 withdrawn GUI tests passed. The new check compares
Tk segment coordinates and widths and 3D end caps against the PCB file.
A separate withdrawn draw-order check covered ±10°, ±45° and ±90° elevation
at ±45° and ±135° azimuth. No screen or visual inspection was used.

The [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49013134159/artifacts/16633501736)
retains version 0.4.52. Fresh installation and upgrade from 0.4.51
exercised the overlay and reproduced the routed ZIP. Local verification
matched archive SHA-256 `d21759cd560877501b650b746c57c580ce5103ca7ab8a773cf004fb95eee44f2`,
all seven payload checksums and the four changed runtime modules. All 21
board tests passed against the downloaded wheel with the native fixtures.

## Desktop routed RC export — 2026-12-12

P8-C37 adds **RC board… → Export routed RC…** to the development
desktop. This exports the fixed reference route only. After a move or
rotation, the action explains how to recover the original layout before
asking for a destination. The normal project and PCB actions still export
the current placement without copper. Routed files remain editable in KiCad.

Build `5ce0430` passed [GitHub Actions](https://github.com/Omidf28/CircuForge/actions/runs/49012049608).
The first Linux run detected a 632 px toolbar in 606 px of usable width.
Sizing Undo and Redo explicitly preserved the minimum window size.
All 20 withdrawn board tests and 16 KiCad project tests passed on the
corrected build. KiCad 9.0.9 reported no open connections, parity issues
or design violations before and after saving. Three missing footprint
library warnings remain. The missing VIN control produced one open.

Fresh install and upgrade from 0.4.51 both reproduced the
[routed project](https://github.com/Omidf28/CircuForge/actions/runs/49012049608/artifacts/16633201141)
with SHA-256 `0c91d3989cfbb4ba3d151dd8c328953df38974f5a8e2a7fe3735b90707baea4b`.
The downloaded [Windows development build](https://github.com/Omidf28/CircuForge/actions/runs/49012049608/artifacts/16633435679)
has ZIP SHA-256 `df6cb0b36576d394414d8a5917ec58154d0f4d2bc8e7a8f96426164901588e2b`.
The archive and seven payload hashes matched, as did both changed runtime
modules in the wheel. The build retains version 0.4.52. The earlier handoff
is unchanged. Widget checks ran without visual inspection.

Local verification used `python -B -m pytest -q -p no:cacheprovider`
with the four native KiCad integration modules handled in CI. All 809
core tests passed with two serializer warnings. The withdrawn Tk run
of `tests/gui` passed all 42 tests. Running `pytest -q -o pythonpath=
tests/gui/board_placement_checks.py` against the downloaded wheel and a
copy of the native fixtures passed all 20 checks. Set
`CIRCUFORGE_NGSPICE` to the installed executable and point TEMP and TMP
at the physical test directory. The redirected path caused Windows rename
errors in response bundle tests. A routed ZIP alone also lacks the native
placement fixtures needed when setting `CIRCUFORGE_KICAD_EVIDENCE`.

## Routed RC reference board — 2026-12-12

P8-C36 implements the owner's explicit approval to route the default
40 × 25 mm two-layer RC board. The optional `--routed-reference`
project export writes seven 0.25 mm front-copper segments across VIN,
VOUT and GND. It requires the original footprint positions and angles.

KiCad 9.0.9 found zero open connections, schematic-parity findings and
design-rule violations before and after a native save. Removing the VIN
track from a test copy opened exactly the J1.1–R1.1 connection. The
three runner footprint-library availability warnings remain in the raw
reports. The first run produced the routing reports but exited with a
native crash during test shutdown. The fixture now removes the net's
segment from its generated file. The final run passed all sixteen
project checks and nineteen desktop board checks. All 809 Windows core
and 41 withdrawn GUI tests passed.

The downloaded routed ZIP matched the checkout and installed Windows
wheel exports byte for byte. The Windows handoff passed a fresh install
and upgrade from 0.4.51, and its seven payload hashes matched.
Routed ZIP SHA-256 is
`0c91d3989cfbb4ba3d151dd8c328953df38974f5a8e2a7fe3735b90707baea4b`.
[Routed project and reports](https://github.com/Omidf28/CircuForge/actions/runs/48952207356/artifacts/16607631236) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48952207356) ·
[Export instructions](../docs/KICAD_REFERENCE.md#routed-reference-rc-project).

## CircuForge 0.4.52 Windows handoff — 2026-12-12

P8-C35 packages the reference board comparison map, placement geometry
findings and CSV export together with the Python 3.12 wheel, source,
quickstart and editable unrouted KiCad project.

CI verified fresh installation and upgrade from 0.4.51 source
`aa13166`. The two local runs with the downloaded wheel reproduced
both receipts. The upgraded environment reopened a layout saved with the
accepted 0.4.51 wheel and its bytes matched before and after upgrade.
All 808 Windows core tests, 41 installed withdrawn GUI tests and 19
native-job board checks passed. Two installed ngspice 47 simulations
passed and each measured 1,591.4877 Hz for the RC low-pass example.

Local replay reproduced the CI ZIP for `829b72d` and all seven payload
hashes matched. ZIP SHA-256 is
`0f1c64ee389dc9ce413200449f205d5de4a8dd33ce853b2bd8f51ed8528090d2`.
[Installation and upgrade](../docs/LOCAL_RELEASE.md#circuforge-0452-windows-handoff) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48951118075) ·
[Windows package](https://github.com/Omidf28/CircuForge/actions/runs/48951118075/artifacts/16606712763).

## Compare reference board placement findings — 2026-12-12

P8-C34 lists new, resolved and remaining board-edge and courtyard
findings in the **Placement geometry** panel of the comparison window.
The overlap identity follows the footprint pair when the overlap bounds
or file order change. The panel stays with the opened snapshot when
the editor is changed.

All 808 Windows core and 41 withdrawn GUI tests passed. The KiCad job
and the downloaded Windows wheel each passed all 19 board checks.
KiCad reported zero schematic parity findings and four expected open
connections. Fresh installation and upgrade from 0.4.50 checked the
clean result and a resolved board-edge finding. The install receipts
and all seven payload hashes matched after download. The 0.4.51 CI ZIP
for `4d24c06` has SHA-256
`b9c5428a84401195075d0bfbee5feb69d319faef83dc862851796cce2033415f`.
[Placement comparison instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48950204997) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48950204997/artifacts/16606158797).

## Finish Tk theme initialization in comparison checks — 2026-12-12

P8-C33 processes Tk idle work in the two short placement comparison
tests while their roots are live. Tcl tracing identified two initial
theme notifications that previously ran after those roots closed.
The repaired Windows suite passed all 41 withdrawn UI checks with no
stale theme notifications. Five board-group repetitions in one process
passed all 95 checks and produced no stale callbacks.

CI passed the 19 board checks, native KiCad parity, fresh installation
and upgrade from 0.4.50. The download matched both install receipts and
all seven payload hashes. Across builds, all 64 wheel entries had
identical contents and the ZIP entries carried the new source timestamp.
The CI ZIP for `6495014` has SHA-256
`0270ef715b0c101cbd056bb10a434064d5c0919f25e1934a2f19946eedffc28c`.
[Desktop cleanup guide](../docs/DESKTOP.md#verify-desktop-window-cleanup) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48949510199) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48949510199/artifacts/16605379940).

## Show both reference placements on the board map — 2026-12-12

P8-C32 adds a two-dimensional map above the comparison table. It shows
dashed baseline courtyards for changed parts, solid snapshot courtyards,
arrows for moved origins and pad-one markers. The map fits placements
that extend outside the board. Tests checked both scales and a
rotation-only change with coincident courtyard outlines.

All 807 Windows core and 41 withdrawn GUI tests passed. The KiCad job
and the downloaded Windows wheel each passed all 19 board checks.
KiCad reported zero schematic parity findings and four expected open
connections. Both fresh installation and upgrade from 0.4.50 checked
the movement arrows against the CSV. Both receipts and all seven
payload hashes matched after download. The 0.4.51 CI ZIP for
`d524d98` has SHA-256
`5009bcd008c80466a11bb1f111d6e64a780ac6a2e477896cec2bf4b5d8708f47`.
[Placement comparison instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48948395157) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48948395157/artifacts/16605528139).

## Compare reference board placements directly with KiCad — 2026-12-12

P8-C31 adds **Compare… → With KiCad file…** for a compatible standalone
PCB or a CircuForge KiCad project ZIP. The comparison validates the
reference board and preserves the draft, file contents and undo history.
The board tests also covered cancellation and malformed input.

All 807 Windows core and 40 withdrawn GUI tests passed. The KiCad job
and the downloaded Windows wheel each passed all 18 board checks.
KiCad reported zero schematic parity findings and four expected open
connections. Fresh installation and upgrade from 0.4.50 produced the
same CSV for both inputs. All three footprints and their differences
matched the native evidence. CSV SHA-256 is
`dfb585b531965ac1dd45e57e7d0c04faf49200595b4f7c466f93c58fa112b6ae`.
Both receipts and all seven payload hashes matched after download.
The 0.4.51 CI ZIP for `77598f1` has SHA-256
`ba5de51f2d5f101fed1224988ac821236d5146521f4b1c17bc1c7675a2308999`.
[Placement comparison instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48947673982) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48947673982/artifacts/16605308689).

## Save reference board placement comparisons as CSV — 2026-12-12

P8-C30 adds **Save CSV…** to the placement comparison window. The CSV
records both poses and signed changes from the displayed snapshot.
Checks covered decimal precision, signed turns, cancellation, edits
made after the comparison opened and refusal to overwrite an export.
All 807 Windows core and 39 withdrawn GUI tests passed. All seventeen
board checks passed in the KiCad job and from the downloaded Windows
wheel. KiCad reported zero schematic parity findings and four expected
open connections on the unrouted board.

Fresh installation and upgrade from 0.4.50 produced the same comparison
CSV as the KiCad job and local tests. CSV SHA-256 is
`140686da68f763106c5653f30efb99eeed9f5d56f141d404ae948f09276b68f4`.
Both receipts and all seven payload hashes matched after download.
The 0.4.51 CI ZIP for `8aee749` has SHA-256
`9276a4af34ddf938b397efed54a6c43bef41fda24055e7ffb758d5dec84f6d00`.
[Placement comparison instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48882087584) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48882087584/artifacts/16571998760).

## Compare reference board placements — 2026-12-12

P8-C29 adds **Compare…** for a saved layout or verified placement
report. The read-only table matches footprints by reference ID and
shows both placements and the signed change. The view is a snapshot
of the draft when the comparison opens. Tests verified reversed
ordering, decimal differences, and shortest turns, including the
180° convention. Comparison kept unsaved edits and undo history.
The native CI run passed all seventeen board checks and KiCad parity.
All seventeen board checks also passed from the downloaded Windows wheel.
All 806 Windows core and 39 withdrawn GUI tests passed. The fresh
installation and upgrade from 0.4.50 checked both baseline types.
The downloaded ZIP matched both installation receipts and all seven
member hashes. CI ZIP SHA-256 is
`5a16969a3b54d37d164b7b68f69af369255adcdeb636fc5f07d0ad3adfa55c2e`.
[Placement comparison instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48877388035) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48877388035/artifacts/16570940743).

## Verify and reopen a placement report — 2026-12-12

P8-C28 adds **Open report…**. It recomputes the report's fields from
the embedded typed layout. A consistent report restores an unsaved
draft, including its geometry warnings. Inconsistent fields, duplicate
keys, malformed JSON and files above 64 KiB are rejected before any
unsaved-draft prompt. The previous P8-C27 sample and the current
KiCad-verified report reopened to identical placements. All sixteen
CI board tests passed and KiCad reported zero schematic parity findings.
The final local run passed 805 core and 38 withdrawn Windows GUI tests.
The deep malformed input test checks rejection across JSON recursion limits.
All sixteen board tests also passed from the downloaded Windows wheel.
Fresh installation and upgrade from 0.4.50 both reopened the report
verified by KiCad. The Windows ZIP, both receipts and all seven
payload hashes matched after download. CI ZIP SHA-256 is
`0cfadd7d2ccb2234d76e67a5e71dd5d16e8a605eccadaca79813ed6c85f2ab3e`.
[Report instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48875120740) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48875120740/artifacts/16568298795).

## Export a reference board placement report — 2026-12-12

P8-C27 adds **Placement report…** for the current editor draft. The
versioned JSON contains the layout, courtyard bounds, pad positions,
dimensions, drills, net assignments and geometry findings. Reports can
record drafts with warnings while the KiCad export still checks geometry.
KiCad 9.0.9 matched the report's three placements and all seven pads.
All 800 Windows core tests and 37 withdrawn Windows GUI tests passed.
All fifteen board checks passed in CI and from the downloaded Windows wheel.
The local and CI reports matched byte for byte. The example SHA-256 is
`e7edb6e884206031d6891fb9d58e3a1dff67dc0a47141d4171156b1edefa67b3`.
The Windows fresh install and upgrade from 0.4.50 reproduced the
same report. The downloaded package matched both receipts and all
seven payload hashes. CI ZIP SHA-256 is
`ba83d456efde331e3dbfc0560eb56fb228280450ebf7811ce5e212e806b2e959`.
[Board editor instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48873782194) ·
[KiCad evidence and report](https://github.com/Omidf28/CircuForge/actions/runs/48873782194/artifacts/16569766026) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48873782194/artifacts/16568876340).

## Move reference board parts with arrow keys — 2026-12-12

P8-C26 gives the board canvas keyboard focus and scopes arrow keys to
that canvas. A key press moves the selected footprint from its current
coordinates by the grid interval or 0.1 mm with the grid off. Tests kept
the off-grid coordinate offset, exercised all four directions and
restored a geometry warning with undo. Native KiCad 9.0.9 verified the
header moved by snap drag and a keyboard step before rotation. The
unrouted result had zero schematic parity issues and four expected
open connections. All 799 Windows core and 36 withdrawn GUI tests passed.
The fourteen board checks passed in CI and from the downloaded Windows wheel.
Fresh Windows installation and upgrade from 0.4.50 both exercised
keyboard movement and reproduced the reference project bytes. The
downloaded CI package matched both receipts and all seven ZIP member
hashes. CI ZIP SHA-256 is
`e846402a2599b3d276363835925ea5adf3494e87d2cb5927eeff025fdd3df239`.
[Placement instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48871569842) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48871569842/artifacts/16566458904).

## Locate placement geometry warnings — 2026-12-12

P8-C25 marks footprints involved in overlaps or extending outside the board.
The 2D editor outlines the overlap area and keeps the label of an outlying
footprint near the board edge. The 3D preview shows the same findings and
tints the affected component bodies. A draft can be saved and reopened
with warnings. The export guard continues to check placement geometry.
Local fresh and upgraded Windows wheel installs both reported and
cleared the warning in both views and matched the reference KiCad exports.
All 799 Windows core tests and 35 withdrawn Windows GUI tests passed.
The first CI run was cancelled while waiting for KiCad dependencies.
The replacement run passed all thirteen installed board checks. KiCad
reported zero schematic parity findings and four expected open
connections on the valid exported placement.
The CI Windows package matched both installation receipts and all seven
payload hashes after download. ZIP SHA-256 is
`e72bdf35a481cfcfe1e7c757f0f5252a874004ce240dd81b34583158edd544b1`.
[Placement instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48840874192) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48840874192/artifacts/16553244612).

## Snap reference board drags to a grid — 2026-12-11

P8-C24 adds a 0.25, 0.5 or 1 mm drag grid with an Off setting. A whole
drag remains one undo step. Direct X/Y moves use the entered values,
and the editor preserves their displayed precision on subsequent edits.
Independent checks verified guide spacing at three canvas scales.
All 799 Windows core and 34 withdrawn Windows GUI tests passed. The
separate edit toolbar fixed the minimum-width overflow found in the
first Linux run. The final run passed twelve installed board checks.
KiCad 9.0.9 confirmed the snapped header at (12.25, 11.5) mm and
90 degrees clockwise with zero schematic parity findings and four
expected open connections.
All twelve board checks also passed from the downloaded Windows wheel.
Fresh installation and upgrade from 0.4.50 passed grid snapping and undo
and reproduced the native project bytes. An independent download verified
both receipts and all seven ZIP member hashes. CI ZIP SHA-256 is
`5c338af880446aee7ee75d227724f75995da7a5e48a8d232203c53c8de1e36fc`.
[Placement instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48838330003) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48838330003/artifacts/16550944464).

## Inspect placed net pads in 3D — 2026-12-11

P8-C23 synchronizes the 2D **Net** choice with the 3D preview. Pin labels
and markers follow the current pad centres through rotation and undo while
preserving the camera. Tests checked queued redraw cleanup and reopening
with a selected net. All 799 Windows core, 33 withdrawn GUI and eleven
downloaded-wheel board checks passed. KiCad 9.0.9 passed schematic parity
on the unrouted board. The fresh CI install and upgrade from 0.4.50
verified the three imported VOUT marker coordinates and reproduced the
same KiCad PCB bytes. The downloaded package validated both receipts and
all seven inner hashes. CI ZIP SHA-256 is
`eda5b7e57318b497baf198c87a30aa5554ab40b19a597b630999b5f5ce2626ea`.
[Preview instructions](../docs/BOARD_PLACEMENT.md#preview-the-same-layout-in-3d) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48836008338) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48836008338/artifacts/16551348475).

## Inspect nets in reference board placement — 2026-12-11

P8-C22 adds **Net** selection to the 2D board editor. VIN, VOUT and GND
show their pin IDs and highlight the corresponding pads and dashed guides.
The highlights follow moves, rotations, undo, redo and reopened layouts.
All 799 Windows core and 32 withdrawn Windows GUI tests passed. The
Linux minimum-width check initially found a two-pixel overflow at the
default selector state. A shorter guide label fit at minimum width and
all ten final installed board checks passed. KiCad 9.0.9 reported zero
schematic parity findings and four expected open connections.
All ten board checks also passed from the downloaded Windows wheel.
Fresh installation and upgrade from 0.4.50 highlighted the three VOUT
pins and reproduced the native PCB bytes after both import paths. A
separate download verified the two installation receipts and all seven
ZIP member hashes. The CI ZIP SHA-256 is
`ade8bfc87c9fac4945b1ab62e89c67cc8e1ffe66d6f8974c1d9566b1d50baf1a`.
[Board editor instructions](../docs/BOARD_PLACEMENT.md) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48829434996) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48829434996/artifacts/16547012640).

## Import a linked KiCad project ZIP — 2026-12-11

P8-C21 lets **RC board… → Import KiCad…** open either a reference PCB
or its linked project ZIP. The reader checks the three root members and
reads the PCB directly through the existing placement validator.
Malformed archives and rejected boards leave the active draft open.
KiCad 9.0.9 moved and rotated all three components in the linked board.
The ZIP containing that board reproduced the same placement and PCB
bytes. All 799 Windows core and 31 grouped Windows desktop tests passed.
Nine board checks also passed from the downloaded Windows wheel.
Both the fresh CI installation and upgrade from 0.4.50 reproduced the
native board when importing its ZIP. The independent download verified
the two installation receipts and all seven member checksums. The CI ZIP
SHA-256 is
`33ed7c1c05de3d67831361172125031c34ab013a2bfebe858f6269808fa0dbd3`.
[Import instructions](../docs/BOARD_PLACEMENT.md#bring-a-kicad-placement-back-to-circuforge) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48826105217) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48826105217/artifacts/16545256077).

## Import a KiCad board directly in the desktop — 2026-12-11

P8-C20 adds **RC board… → Import KiCad PCB…** for the reference
CircuForge and KiCad 9 board formats. The installed editor reads a board
without a separate KiCad Python installation. It validates the reference
geometry and pin assignments before asking whether to replace an
edited layout. An imported layout can be saved as new CircuForge JSON.
All 793 Windows core and 30 withdrawn Windows GUI tests passed. Native
KiCad CI passed 24 PCB tests and eight installed board editor checks.
All eight board checks also passed from the locally built Windows wheel.
Fresh and upgraded local installations imported the native-edited reference
board and reproduced its expected PCB SHA-256
`b0c91dadb2f66c45cf39a57b8af46fb07734b49b9502b74ad0388f3edfad6a70`.
The first CI run exposed a mismatch in an expected diagnostic. The next
run exposed an upgrade check that imported a symbol from the old editor.
Both issues were corrected and the successful native results were retained.
The final CI package passed direct import after fresh installation and
upgrade. A separate download matched the PCB hash in both installed
receipts and verified all seven ZIP member hashes. CI ZIP SHA-256 is
`a02d462992654e5e32cc9de58ace82b44bfd04326468ad21e65f09daecf91520`.
[Import instructions](../docs/BOARD_PLACEMENT.md#bring-a-kicad-placement-back-to-circuforge) ·
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48824159231) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48824159231/artifacts/16543659031).

## Recover reference board placements from KiCad — 2026-12-11

P8-C19 adds a checkout command that turns a KiCad-saved reference RC board
into CircuForge placement JSON. KiCad 9.0.9 moved and rotated all three
footprints on both standalone and linked boards, saved them, and verified
the re-exported positions and seven pads. The PCB suite passed 18 tests,
including six rejected changes to the reference board. All 787 Windows
core tests passed. The initial CI run waited on package setup and was
cancelled after the fresh runner passed the native checks.
The downloaded Windows wheel opened the recovered JSON in the board editor
and reproduced the same 3D header pin positions and PCB export bytes. The
re-export SHA-256 is
`b0c91dadb2f66c45cf39a57b8af46fb07734b49b9502b74ad0388f3edfad6a70`.
The ZIP passed fresh installation and upgrade from 0.4.50, with both
receipts and all seven member checksums independently verified.
[Import command](../docs/BOARD_PLACEMENT.md#bring-a-kicad-placement-back-to-circuforge) ·
[Native test run](https://github.com/Omidf28/CircuForge/actions/runs/48818831429) ·
[Native board and recovered JSON](https://github.com/Omidf28/CircuForge/actions/runs/48818831429/artifacts/16540736161) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48818831429/artifacts/16538709727).

## Protect unsaved reference board edits — 2026-12-11

P8-C18 marks unsaved placement edits and prompts before replacing a layout
or closing a board window or the desktop. Cancelling or failing to save
preserves the draft and its editing history. The guard runs after an active
desktop job finishes and protects every open board editor. All 787 Windows
core tests and 29 withdrawn Windows GUI tests passed. Native KiCad 9.0.9
reported zero schematic parity issues and four expected open connections.
Fresh installation and upgrade from 0.4.50 passed in CI, and all seven
board checks passed again from the downloaded Windows wheel. An independent
check verified both installation receipts and all seven ZIP member hashes.
The CI ZIP SHA-256 is
`c2d38b31577468adb6b1e3b16334c8c6ac70fa14852ee31ade3e03153eff64fd`.
[Placement instructions](../docs/BOARD_PLACEMENT.md) ·
[GitHub Actions run](https://github.com/Omidf28/CircuForge/actions/runs/48816137613) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48816137613/artifacts/16538147478).

## Undo and redo for board placement — 2026-12-11

P8-C17 adds Undo and Redo for the reference RC board. A complete drag,
coordinate move or rotation is one edit. Restoring a layout refreshes its
geometry status and 3D scene. Reopening a saved layout starts a new session
history. All 787 Windows core tests and 27 withdrawn Windows widget tests
passed. A separate check replayed 50 retained edits across all three
components. KiCad 9.0.9 validated the project exported after undo and redo
with zero schematic parity findings and four expected open connections.
The Windows CI build at `4f586db` passed fresh install and upgrade from
0.4.50. All five board checks passed again from the downloaded wheel.
Independent verification matched both installation receipts and the seven
ZIP member hashes. ZIP SHA-256 is
`2265498076bc00f78c101386321b3293b7c81aa3d2634389b840b7a207e5a1aa`.
[Placement instructions](../docs/BOARD_PLACEMENT.md) ·
[GitHub Actions run](https://github.com/Omidf28/CircuForge/actions/runs/48778466529) ·
[Windows CI package](https://github.com/Omidf28/CircuForge/actions/runs/48778466529/artifacts/16518099589).

## Windows handoff installation checks — 2026-12-11

P8-C16 adds fresh-install and upgrade checks to the Windows package job.
Run 48777149981 installed the wheel from the assembled ZIP in one clean
environment and upgraded a separate installation built from accepted 0.4.50
source. The board editor reopened the saved 0.4.50 layout, reproduced both
native-verified KiCad exports and closed the 3D preview with its callbacks
cleared. An independent download matched both install receipts and all seven
payload hashes. The tests used withdrawn Tk windows.
[Release instructions and evidence](../docs/LOCAL_RELEASE.md#windows-build-on-github-actions).

## Windows handoff on GitHub Actions — 2026-12-11

P8-C15 adds a Windows package job after native KiCad verification. Run
48775027605 produced matching wheels and ZIPs, rehashed all seven ZIP
members and installed the packaged wheel. An independent download matched
the SHA-256 receipt and the original KiCad sample and parity report.
The standalone CI package uses the current checkout and needs no local
predecessor. The previous-handoff rebuild still reproduces 0.4.51.
All 787 Windows core tests passed, including seven packaging tests.
[Workflow and artifact instructions](../docs/LOCAL_RELEASE.md#windows-build-on-github-actions) ·
[Successful run](https://github.com/Omidf28/CircuForge/actions/runs/48775027605).

## Rebuild the Windows handoff — 2026-12-11

P8-C14 moves Windows ZIP assembly into `scripts/build_windows_handoff.py`.
The command validates the predecessor checksums, wheel runtime files and
native KiCad report, and writes a new ZIP only after checking its contents
and optional expected digest. Windows reproduced 0.4.51 byte for byte
from inside and outside the checkout. Six targeted tests passed, including
rejection of stale checksums, mismatched wheel bytes, parity failures,
route geometry and case-insensitive filename collisions. All 786 Windows
core tests passed.
[Rebuild command and inputs](../docs/LOCAL_RELEASE.md#rebuild-a-windows-handoff).

## CircuForge 0.4.51 Windows handoff — 2026-12-11

P8-C13 packages reproducible KiCad exports and the desktop Tk teardown
repair. Fresh installation and upgrade from 0.4.50 exported byte-identical
default and edited projects against the native samples, and the upgraded
installation preserved a saved 0.4.50 layout. The release passed all 780
Windows core tests and 26 grouped installed interface checks. Both
installs verified callback cleanup and the 3D preview using withdrawn
windows.
[Package and install evidence](../docs/LOCAL_RELEASE.md#circuforge-0451-windows-handoff--2026-12-11) ·
[Native verification](https://github.com/Omidf28/CircuForge/actions/runs/48771125536).

## Grouped Windows Tk checks — 2026-12-11

P8-C12 cancels pending embedded Matplotlib draws and the desktop worker
poll during window teardown. The new regression failed on the previous
source with three callbacks left queued. All 26 Windows GUI checks
passed together. Twenty repeated board groups passed in a single
process, and four grouped checks passed from an installed Windows wheel.
The verification logs contained no stale Tcl callback errors. The
earlier native exit did not recur. All 780 Windows core tests passed.
[Commands and diagnosis](../docs/DESKTOP.md#verify-desktop-window-cleanup) ·
[Grouped widget and native KiCad checks](https://github.com/Omidf28/CircuForge/actions/runs/48770526123).

## Reproducible KiCad project archives — 2026-12-11

P8-C11 makes repeat exports of the same layout byte-identical. Windows
source, installed-wheel and Linux CI exports matched for both the default
layout and the moved and rotated header. KiCad 9.0.9 reported zero parity
findings and four expected opens. All 780 Windows regression tests and the
three isolated withdrawn-widget checks passed. A combined Windows Tk run
exited during the preview check, which passed in a fresh process.
[Usage and evidence](../docs/KICAD_REFERENCE.md#reproduce-a-project-export) ·
[Native verification](https://github.com/Omidf28/CircuForge/actions/runs/48768119631).

## CircuForge 0.4.50 Windows handoff — 2026-12-11

P8-C10 packages the desktop KiCad project exporter and native-verified RC
project. Fresh installation and upgrade from 0.4.49 passed with the same
54 runtime files. The upgraded editor reopened an unchanged 0.4.49 layout
and exported its moved and rotated header. Windows passed 779 tests and 27
installed ngspice calls. KiCad matched the schematic and the unrouted board
with zero parity findings and four expected opens.
[Package and installation evidence](../docs/LOCAL_RELEASE.md#circuforge-0450-windows-handoff--2026-12-11) ·
[Native verification](https://github.com/Omidf28/CircuForge/actions/runs/48765861527).

## Desktop KiCad project export — 2026-12-11

P8-C9 adds **RC board… → Export KiCad project…**. The installed package
includes the two validated reference passive entries. A withdrawn
editor exported the current, unsaved move and rotation of J1.
KiCad 9.0.9 verified its placement, zero schematic parity findings
and four expected opens. Widget tests exercised cancellation, geometry
rejection and output protection, including an installed wheel. The
Windows regression suite passed all 779 tests with ngspice, with the
native KiCad integrations run separately.
[Usage](../docs/KICAD_REFERENCE.md#linked-schematic-and-board-project) ·
[Native verification](https://github.com/Omidf28/CircuForge/actions/runs/48765078600).

## Linked reference RC project for KiCad — 2026-12-11

P8-C8 makes the editable schematic, unrouted two-layer PCB and project
descriptor available together in one ZIP. KiCad 9.0.9 matched all
three footprints and seven pads on both the default and rotated
layouts, with zero parity findings before and after native board save.
It identified an altered pad assignment and a changed resistance value.
Six project tests and 778 Windows regression tests passed. The project
export worked from an installed wheel on Windows.
[Usage](../docs/KICAD_REFERENCE.md#linked-schematic-and-board-project) ·
[Verified project and reports](https://github.com/Omidf28/CircuForge/actions/runs/48648298294).

## KiCad design-rule check for reference placement — 2026-12-10

P8-C7 adds `scripts/check_kicad_placement.py` and a JSON receipt
containing the board hash, native findings and verified open
connections per network. KiCad 9.0.9 reported four expected opens
and three footprint-library availability warnings for both the
reference and rotated placements. A valid courtyard placement with
silkscreen at the board edge failed the native rule check. All 12
checker tests passed. The Windows suite with ngspice passed 776 tests,
with native KiCad integrations run separately. The example remains unrouted.
[Usage](../docs/BOARD_PLACEMENT.md#check-placement-before-routing) ·
[Native verification](https://github.com/Omidf28/CircuForge/actions/runs/48634066523).

## Editable KiCad reference PCB — 2026-12-10

P8-C6 exports the current reference RC layout as a standalone
`.kicad_pcb` from the desktop or `scripts/kicad_reference_board.py`.
The unrouted example matches the 0.4.49 layout byte for byte after
export. KiCad 9.0.9 verified all four angles across two layouts and
preserved all seven pad memberships through native open, save and
reopen. An edit moved and rotated J1 in KiCad while keeping its nets.
The tests detected angle, pad-position and net mutations. The Windows
suite passed 767 tests and both withdrawn Tk checks passed.
[Sample PCB](../examples/rc-lowpass.kicad_pcb) ·
[Export instructions](../docs/BOARD_PLACEMENT.md#export-the-layout-to-kicad) ·
[Native verification](https://github.com/Omidf28/CircuForge/actions/runs/48629430600).

## CircuForge 0.4.49 Windows handoff — 2026-12-10

P8-C5 packages manual placement and the linked 3D preview from
`2c9b0b1`. All 763 Windows tests, 27 installed CLI/HTTP simulator
calls and 70 archive checksums passed. Fresh installation and
upgrade from 0.4.48 both passed the packaged-board walkthrough.
They reproduced the same saved scene and seven pad positions while
preserving the camera. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0449-windows-handoff--2026-12-10).

## Reference RC placement and 3D preview — 2026-12-10

The owner approved P8-H1 for the reference RC circuit and its two-layer
board. P8-C3 at `f643ee8` provides manual top-side placement on a
40 × 25 mm board. The layout stores positions and quarter-turn
rotations in millimetres. All three courtyard geometries and seven pin
memberships matched the source footprints and P8-C2 KiCad XML.

P8-C4 at `a4426ad` adds a 3D preview linked to the same placement.
Withdrawn widget tests verified dragging, rotation, geometry
feedback, save/reopen, the live preview and camera preservation.
The component bodies are labelled placeholders. All 763 local
regression tests passed. The previous KiCad integration remains
recorded under P8-C2. See [BOARD_PLACEMENT.md](../docs/BOARD_PLACEMENT.md)
and `Automatic_Acceptance/rc-placement-2026-12-10/final-proof.json`.

## KiCad reference schematic — 2026-12-10

P8-C2 is complete at `8167595`. The exporter produces one editable
1 kΩ / 100 nF low-pass with a three-pin signal connector. KiCad 9.0.9
exported the exact VIN, VOUT and GND pin memberships. The headless
integration rejected a disconnected capacitor pin and a VOUT/GND
connector swap. All 751 local regression tests passed, with the
KiCad-only case run separately on GitHub Actions.

The schematic and XML are archived with the
[verification run](https://github.com/Omidf28/CircuForge/actions/runs/48576782854).
See [KICAD_REFERENCE.md](../docs/KICAD_REFERENCE.md).
The P8 feasibility decision is the next roadmap gate.

## Phase 8 ideal passive registry — 2026-12-10

P8-C1 is complete at `30cf2ac`. The prototype defines a versioned
registry for ideal resistors, capacitors and inductors with nominal
SI values, pin mapping, simulator compatibility and license metadata.
ngspice-47 passed all 20 reference probes. An independent audit
checked 620 complex AC samples and found a maximum absolute error of
4.3133 × 10⁻⁷ against the 2 × 10⁻⁶ acceptance threshold.

All 747 tests and 27 installed CLI/HTTP simulator calls passed.
An isolated installation repeated the 20 probes using relative paths
and produced a blocked receipt for an unavailable executable.
See [PASSIVE_REGISTRY.md](../docs/PASSIVE_REGISTRY.md) and
`Automatic_Acceptance/passive-registry-v1-2026-12-10/final-proof.json`.
P8-C2 is the next task. The P8 feasibility decision still governs
the placement editor and 3D preview.

## Save visible-band JSON — 2026-12-10

P7-C82 adds **Save band JSON…** to interactive comparison plots.
It writes the current verified interval with signed peaks, recorded
limit checks and both response fingerprints. The CLI equivalent is
`response-bundle-export --format json --frequency-band-hz MIN MAX`.
JSON export without explicit bounds preserves the original report bytes.

Source `17e1ca5` passed 733 tests, 27 real installed CLI/HTTP calls,
three installed withdrawn Tk tests and eight installed comparison
scenarios. Six desktop reports matched the CLI and the explicit
A/B comparison. All six repacked and reverified with the original
measurements, and their original-report exports matched byte for byte.
Offline verification made zero simulator calls. All 46 runtime files
matched the commit, wheel and isolated installation. See
`Automatic_Acceptance/export-visible-band-json-2026-12-10/final-proof.json`.

## CircuForge 0.4.48 Windows handoff — 2026-12-10

P7-C81 packages visible-band inspection from source `a2f6a6b`.
All 733 tests, 27 installed CLI/HTTP simulator calls, eleven withdrawn
Tk tests and 69 archive checksums passed. Fresh installation and
upgrade from 0.4.47 each passed eight installed scenarios, six
visible-band summaries and twelve independent peak checks. Both
installations matched the 1200–1700 Hz sample in the quickstart.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0448-windows-handoff--2026-12-10).

## Inspect the visible comparison band — 2026-12-10

P7-C80 adds **Inspect visible band** in interactive comparison plots.
It reports the signed gain and phase peaks, their frequencies, aligned
sample count and the verdict for recorded limits. It uses the same
clipped interval as **Save visible band CSV…** and clears the summary
when the active tab or its limits change.

Source `827f063` passed 733 tests, 27 real installed CLI/HTTP simulator
calls, five installed withdrawn Tk checks and eight installed
comparison scenarios. Six displayed summaries and CSVs matched the
CLI. Twelve peaks were independently checked from the archived
waveforms. The checks covered passing, failing, absent limits and
disjoint sweeps. Offline inspection made zero simulator calls and all
46 runtime files matched the commit, wheel and isolated install. See
[DESKTOP.md](../docs/DESKTOP.md#explore-the-comparison-plots) and
`Automatic_Acceptance/inspect-visible-comparison-band-2026-12-10/final-proof.json`.

## CircuForge 0.4.47 Windows handoff — 2026-12-10

P7-C79 packages exact plot zoom from source `b04a022`. All 733
tests, 27 installed CLI/HTTP simulator calls, eleven withdrawn Tk
tests and 69 archive checksums passed. Fresh installation and upgrade
from 0.4.46 each passed seven plotting scenarios and five exact zoom
views. The quickstart and both installations reproduced the included
1200–1700 Hz table. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0447-windows-handoff--2026-12-10).

## Set exact comparison plot bounds — 2026-12-10

P7-C78 adds **Minimum (Hz)**, **Maximum (Hz)** and **Set range** in
interactive comparison plots. The fields follow the active tab and its
view history. Applying a valid range updates the gain and phase axes
of that tab. The same range can be saved using **Save visible band CSV…**.

Source `f907c4b` passed 733 tests, 27 real installed CLI/HTTP simulator
calls, five withdrawn Tk checks and seven installed comparison
scenarios. Five chart views accepted exact bounds. Four CSV intervals
matched the CLI byte for byte, including two set with the new controls.
All eight endpoint rows matched independent calculations from the
archived responses. Offline comparison checks made zero simulator
calls and all 46 runtime files matched the commit, wheel and install.
The isolated preview launcher passed two checks without opening a
window. See [DESKTOP.md](../docs/DESKTOP.md#explore-the-comparison-plots)
and `Automatic_Acceptance/precise-comparison-zoom-2026-12-10/final-proof.json`.

## CircuForge 0.4.46 Windows handoff — 2026-12-09

P7-C77 packages source `12e278f` with visible-band CSV export in the
desktop and explicit sub-bands in the CLI. All 733 tests, 27 installed
CLI/HTTP simulator calls, eleven withdrawn Tk tests and 69 archive
checksums passed. Fresh installation and upgrade from 0.4.45 each
passed seven plotting scenarios and four exact interval exports.
The quickstart reproduced the included 1200–1700 Hz table.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0446-windows-handoff--2026-12-09).

## Export a visible comparison interval — 2026-12-09

P7-C76 is complete at `316a54d`. **Save visible band CSV…** exports
the active plot tab's range within the verified comparison. The CLI
equivalent is `response-bundle-export --format csv --frequency-band-hz MIN MAX`.
Both compute the endpoint rows from the original AC measurements and
apply the archived difference limits to the selected interval.

All 733 tests, 27 installed CLI/HTTP simulator calls, five withdrawn
Tk tests and seven installed scenarios passed. Four CSV intervals
matched explicit A/B exports byte for byte and each of their eight
endpoints was checked independently. Disjoint sweeps remained viewable.
Exports preserved the chart zoom, selected frequency and existing files,
and made zero new simulator calls. All 46 runtime files matched the
commit, wheel and installation. The evidence is in
`Automatic_Acceptance/export-comparison-sub-band-2026-12-09/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#export-a-csv-sub-band).

## CircuForge 0.4.45 Windows handoff — 2026-12-09

P7-C75 packages source `036dc3c` with the synchronized comparison
frequency readout. All 732 tests, 27 installed CLI/HTTP simulator calls,
eleven withdrawn Tk tests and 68 archive checksums passed. Fresh
installation and upgrade from 0.4.44 each passed seven plotting scenarios
and six checked frequency selections. The portable sample and
offline HTML report retained their verified bytes.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0445-windows-handoff--2026-12-09).

## Inspect one frequency in a comparison — 2026-12-09

P7-C74 is complete at `396b27f`. Click a verified comparison plot
or enter a frequency in Hz to read the nearest aligned sample on
the log axis. Both tabs mark the selected frequency and show the
gain and phase for A, B and B minus A.

All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn
Tk checks and seven installed scenarios passed. Six selections
matched the CSV values and the markers across both tabs. Invalid
frequencies kept the prior readings, and active zoom preserved the
sample selection. Disjoint sweeps remain viewable. Offline access
used zero simulator calls and all 46 runtime files matched the commit,
wheel and installation. The evidence is in
`Automatic_Acceptance/inspect-comparison-frequency-2026-12-09/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#explore-the-comparison-plots).

## CircuForge 0.4.44 Windows handoff — 2026-12-09

P7-C73 packages source `e55b24d` with interactive comparison plots.
All 732 tests, 27 installed CLI/HTTP simulator calls, eleven withdrawn
Tk tests and 68 archive checksums passed. Fresh installation and upgrade
from 0.4.43 each passed seven plotting scenarios. Five chart views
matched the archived data and the aligned CSV. The quickstart also
reproduced the established offline reports.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0444-windows-handoff--2026-12-09).

## Plot a verified comparison interactively — 2026-12-09

P7-C72 is complete at `4472b8d`. **Compare response → Plot comparison
bundle…** opens response and signed B-minus-A charts with pan,
zoom, view history and reset. The difference tab uses the same
frequency grid as the CSV export. A recorded comparison band also
limits the overlay.

All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk
checks and seven installed desktop/CLI scenarios passed. Five chart
views matched every plotted sample against the archived traces or
the comparison CSV. The checks covered the 62-sample band, the
801-sample full sweep and two disjoint sweeps. Four invalid inputs
kept the last chart and export. Offline viewing used zero simulator
calls and all 46 runtime files matched the commit, wheel and install.
Evidence is in
`Automatic_Acceptance/plot-verified-comparison-bundle-2026-12-09/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#explore-the-comparison-plots).

## CircuForge 0.4.43 Windows handoff — 2026-12-09

P7-C71 packages source `0dcb074` with standalone HTML export and an
offline example. All 732 tests, 27 installed CLI/HTTP simulator calls,
ten withdrawn Tk tests and 68 archive checksums passed. Fresh
installation and upgrade from 0.4.42 each passed eight report scenarios
with five embedded charts matching separate PNG exports. The
quickstart reproduced the bundled HTML byte for byte.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0443-windows-handoff--2026-12-09).

## Export a standalone HTML comparison report — 2026-12-09

P7-C70 is complete at `4304a32`. **Compare response → Export comparison
from bundle → Shareable report (HTML)…** and
`response-bundle-export --format html` save the measured design summaries,
checked limits and embedded charts in one file. The report includes
the input ZIP SHA-256.

All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk
checks and eight paired installed desktop/CLI scenarios passed. Three
HTML reports matched the CLI, and all five embedded charts matched
separate PNG exports byte for byte. A disjoint comparison includes
the overlay and reports zero aligned samples. The file also passed
structural checks after being moved by itself. Concurrent saving retained
one complete report. Offline exports used zero simulator calls, and all
45 runtime files matched the commit, wheel and installation. Evidence is in
`Automatic_Acceptance/portable-comparison-html-2026-12-09/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#export-a-shareable-html-report).

## CircuForge 0.4.42 Windows handoff — 2026-12-09

P7-C69 packages source `588194a` with detailed bundle inspection in
the desktop and CLI. All 732 tests, 27 installed CLI/HTTP simulator
calls, ten withdrawn Tk tests and 67 archive checksums passed. Fresh
installation and upgrade from 0.4.41 each passed seven inspection
scenarios, with three verified summaries. The quickstart matched the
archived 62-sample comparison.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0442-windows-handoff--2026-12-09).

## Inspect a verified comparison — 2026-12-09

P7-C68 is complete at `97fba30`. **Compare response → Inspect comparison
bundle…** shows both designs, their measured and target cutoffs, the
signed cutoff difference, the aligned samples and the peak gain and
phase differences. `response-verify-bundle --details` returns the same
verified comparison values. The default receipt keeps its prior format.

All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk
checks and seven installed desktop/CLI scenarios passed. The three
accepted summaries matched the 62-sample band, the 801-sample
full sweep outside the phase limit and the disjoint sweeps with zero
aligned samples. Four invalid or inconsistent inputs did not open a
summary. The chart, zoom and last export were preserved. Offline
inspection used zero simulator calls and all 44 runtime files matched
the commit, wheel and installation. Evidence is in
`Automatic_Acceptance/inspect-portable-comparison-2026-12-09/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#inspect-the-verified-comparison).

## CircuForge 0.4.41 Windows handoff — 2026-12-09

P7-C67 packages source `44d7528` with original report saving in the
desktop and CLI. All 732 tests, 27 installed CLI/HTTP simulator calls,
ten withdrawn Tk tests and 67 archive checksums passed. Fresh installation
and upgrade from 0.4.40 each passed eight paired report scenarios,
three byte-identical repacks and a concurrent write. The quickstart
recovered the original JSON from the bundled sample byte for byte.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0441-windows-handoff--2026-12-09).

## Save the original comparison report — 2026-12-09

P7-C66 is complete at `fa2e10b`. **Compare response → Export comparison
from bundle → Original report (JSON)…** and
`response-bundle-export --format json` both save the archived report's
exact bytes after verifying the complete ZIP. The CLI receipt gives
the new destination and the report hash.

All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk
checks and eight paired installed desktop/CLI scenarios passed. Three
reports matched the original bytes, including a UTF-8 BOM, CRLF line
endings and a non-ASCII recorded filename. All three reports could
be verified and produce their original ZIPs again. Concurrent saving
left one complete file. The offline operations used zero simulator calls
and all 44 runtime files matched the commit, wheel and installation.
Evidence is in
`Automatic_Acceptance/save-bundled-comparison-report-2026-12-09/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#save-the-original-comparison-report).

## CircuForge 0.4.40 Windows handoff — 2026-12-09

P7-C65 packages source `86577ff` with direct export of tables and
plots from a verified comparison ZIP in the desktop and CLI. All 731
tests, 27 installed CLI/HTTP simulator calls, ten withdrawn Tk tests
and 67 archive checksums passed. Fresh installation and upgrade from
0.4.39 each passed nine desktop/CLI export scenarios. The quickstart
reproduced the bundled difference CSV and PNG byte for byte.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0440-windows-handoff--2026-12-09).

## Export a portable comparison from the desktop — 2026-12-09

P7-C64 is complete at `84d9c6b`. **Compare response → Export comparison
from bundle** opens a verified ZIP and saves a response overlay, an
aligned CSV difference table or a difference chart. The summary below
the chart shows the archived frequency band and limit verdict.

All 731 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk
checks and nine installed desktop/CLI scenarios passed. Four desktop
exports matched the CLI and archived references byte for byte, including
a full-sweep export with a recorded exceeded limit. Offline exports used
zero simulator calls. Rejected exports kept the chart, zoom, previous
export and existing files. All 44 runtime files matched the commit, wheel
and installed package. Evidence is in
`Automatic_Acceptance/desktop-export-bundle-comparison-2026-12-09/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#export-the-comparison-from-a-bundle).

## Export comparison plots and tables directly from a ZIP — 2026-12-09

P7-C63 is complete at `6dc87c4`. `response-bundle-export` verifies the
whole portable comparison and produces a response overlay PNG,
difference table CSV or difference plot PNG using the archived band
and difference limits. The offline command retains the measured
limit verdict, even when the limit was exceeded.

All 731 tests, 27 installed CLI/HTTP simulator calls and 13 installed
offline CLI cases passed. Five exports matched the explicit A/B
comparison byte for byte. Independent log-frequency interpolation
matched all 62 band rows and 801 full-sweep rows. Existing files and
the input ZIP were preserved. Two concurrent exporters left one
complete file. All 44 runtime files and the tests match the frozen
tested source `0d07e3d`. Evidence is in
`Automatic_Acceptance/export-response-bundle-comparison-2026-12-09/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#export-comparison-tables-and-plots-directly-from-the-zip).

## CircuForge 0.4.39 Windows handoff — 2026-12-09

P7-C62 packages source `3ddf615` with desktop and CLI workflows for
opening and saving original measured designs from a comparison ZIP.
All 730 tests, 27 installed CLI/HTTP simulator calls, nine withdrawn Tk
tests and 67 archive checksums passed. Fresh installation and upgrade
from 0.4.38 each passed eight installed desktop/CLI extraction scenarios.
The packaged quickstart recreated both measured ZIPs byte for byte.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0439-windows-handoff--2026-12-09).

## Save a measured design from the desktop — 2026-12-09

P7-C61 is complete at `01ccc4b`. **Compare response → Save design from
comparison bundle** saves the original design A or B archive after
verifying both measurements and the report.

All 730 tests, 27 installed CLI/HTTP simulator calls, five withdrawn
Tk checks and eight installed desktop/CLI scenarios passed. Three saved
ZIPs matched the originals, and two reopened measurements matched all
401 and 601 AC samples. Offline operations made zero simulator calls.
The displayed chart, last comparison export and existing files were
preserved. All 44 runtime files matched the commit, checkout, wheel and
installed package. Evidence is in
`Automatic_Acceptance/desktop-save-bundled-response-design-2026-12-09/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#save-a-design-from-a-comparison-bundle).

## Extract a measured design from a comparison ZIP — 2026-12-08

P7-C60 is complete at `9aa8555`. `response-bundle-extract` copies the
original design A or B ZIP after checking the complete comparison. Its
success receipt gives the design role, output path and SHA-256.

All 730 tests, 27 installed CLI/HTTP simulator calls and two withdrawn
Tk checks passed. Thirteen installed offline CLI scenarios covered both
designs, their byte-identical response CSV exports, rejected inputs and
one complete output under concurrent writes. All 44 runtime files matched
the checkout, wheel and installed package. Evidence is in
`Automatic_Acceptance/extract-bundled-response-design-2026-12-08/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#extract-a-measured-design-from-the-comparison-zip).

## Open a measured design from a comparison ZIP — 2026-12-07

P7-C59 is complete at `b94b9d1`. **Compare response → Open design from
comparison bundle** verifies both archived designs and the report before
showing the selected design A or B.

All 730 tests, 27 installed CLI/HTTP simulator calls and four withdrawn
Tk checks passed. Seven installed desktop checks included three opened
designs with matching cutoff and complete AC traces. Four refused loads
preserved the displayed measurements, zoom and last export. The checks
made zero simulator calls while reopening the archived designs. All 44
runtime files matched the checkout, wheel and installed package.
Evidence is in
`Automatic_Acceptance/open-bundled-response-design-2026-12-07/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#open-a-design-from-a-comparison-bundle).

## CircuForge 0.4.38 Windows handoff — 2026-12-07

P7-C58 packages source `f817711` with desktop and CLI creation and
verification of portable comparison ZIPs. All 730 tests, 27 installed
CLI/HTTP calls and 67 archive checksums passed. Fresh installation and
upgrade from 0.4.37 each passed seven creation and six receiver scenarios.
Both environments verified the bundled example and the quickstart
recreated it byte for byte.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0438-windows-handoff--2026-12-07).

## Create a portable comparison in the desktop — 2026-12-07

P7-C57 is complete at `79532a3`. **Compare response → Create comparison
bundle…** selects a report, the original A/B design ZIPs and a new
destination. A successful ZIP becomes the last response comparison export.

All 730 tests, 27 installed CLI/HTTP simulator calls and four withdrawn
Tk checks passed. Seven installed desktop outcomes matched the CLI. All
three written bundles matched the CLI byte for byte and verified again.
The offline checks used zero simulator calls and preserved the inputs,
displayed design and zoom. All 44 runtime files matched the checkout,
wheel and installed package. Evidence is in
`Automatic_Acceptance/desktop-package-response-bundle-2026-12-07/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#create-a-comparison-bundle).

## Verify a portable comparison in the desktop — 2026-12-07

P7-C56 is complete at `dc7efe3`. **Compare response → Verify comparison
bundle…** checks a received ZIP as soon as the desktop opens. Results
describe the archived inputs and report beneath the chart.

All 730 tests, 27 installed CLI/HTTP simulator calls and four withdrawn
Tk checks passed. Six installed desktop outcomes matched the CLI. Two
of those ran with no displayed design. Verification made zero simulator
calls and preserved the archived inputs, displayed design, zoom and last
export. All 44 runtime files matched the checkout, wheel and installed
package. Evidence is in
`Automatic_Acceptance/desktop-verify-response-bundle-2026-12-07/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#verify-a-comparison-bundle).

## Share a verified comparison as one archive — 2026-12-06

P7-C55 is complete at `e6f5395`. `response-bundle` packages the
verified comparison and its two original design ZIPs.
`response-verify-bundle` audits the archived measurements and recomputes
the recorded settings directly from the received ZIP.

All 730 tests, 27 installed CLI/HTTP simulator calls and 12 installed
offline scenarios passed. The relocated ZIP verified by itself and a
second packaging run reproduced it byte for byte. The original reports
and archives were preserved. All 44 runtime files matched the checkout,
wheel and installed package. Evidence is in
`Automatic_Acceptance/portable-response-bundle-2026-12-06/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#share-a-comparison-with-its-measurements).

## CircuForge 0.4.37 Windows handoff — 2026-12-06

P7-C54 packages source `906e03c` with desktop and CLI export of recomputed
reports. All 721 tests, 27 installed CLI/HTTP calls and 66 archive checksums
passed. Fresh installation and upgrade from 0.4.36 each passed seven save
scenarios and verified three copies. The quickstart reproduced the
62-sample report from the deliberately edited teaching example.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0437-windows-handoff--2026-12-06).

## Save a recomputed report from the desktop — 2026-12-06

P7-C53 is complete at `56c44cb`. **Compare response → Recompute report
results** offers **Save copy** for design folders and ZIPs. A successful
copy becomes the last response comparison export.

All 721 tests, 27 installed CLI/HTTP simulator calls and three withdrawn
Tk checks passed. Seven installed desktop cases matched the CLI and all
three exported reports passed a second verification. The offline checks
preserved the source files, chart and zoom and made zero simulator calls.
All 43 runtime files matched the checkout, wheel and installed package.
Evidence is in
`Automatic_Acceptance/desktop-export-recomputed-report-2026-12-06/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#save-a-copy-of-the-recomputed-report).

## Save a recomputed comparison report — 2026-12-06

P7-C52 is complete at `9294dc7`. The CLI
`response-verify --recompute --write-recomputed-report PATH` creates a
fresh comparison JSON from both matching recorded responses. Its exit
code describes the input report. The receipt names the new file.

All 721 tests, 27 installed CLI/HTTP simulator calls and two withdrawn
Tk regressions passed. Twelve installed offline scenarios covered
regenerating and verifying a 62-sample report, preserving an exceeded
limit, rejecting invalid inputs and keeping one complete file during
concurrent writes. All 43 runtime files matched the checkout, wheel and
installed package. Evidence is in
`Automatic_Acceptance/export-recomputed-report-2026-12-06/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#save-the-recomputed-report).

## Diagnose differences in a replayed report — 2026-12-06

P7-C51 is complete at `0980da4`. The CLI names each differing field
and includes the recorded and recomputed values. The desktop shows
the first two differences below the chart.

All 720 tests and 27 installed CLI/HTTP simulator calls passed. A
withdrawn Tk regression and nine installed desktop/CLI scenarios also
passed. Independent checks reproduced the true sample count and gain
peak from the bundled CSV and verified four structural differences.
The offline checks used zero simulator calls. All 43 runtime files
matched the wheel and installed package. Evidence is in
`Automatic_Acceptance/response-replay-diagnostics-2026-12-06/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#recompute-a-saved-comparison).

## CircuForge 0.4.36 Windows handoff — 2026-12-06

P7-C50 packages source `b1022df` with offline desktop and CLI report
recomputation. All 713 tests, 27 installed CLI/HTTP calls and 65 archive
checksums passed. Fresh installation and upgrade from 0.4.35 each reproduced
two desktop JSON exports and nine verification scenarios. The quickstart
reproduced nine exports and five verification commands. Four withdrawn Tk
checks and two launcher checks passed.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0436-windows-handoff--2026-12-06).

## Recompute comparison results from the desktop — 2026-12-05

P7-C49 is complete at `87bb37b`. **Compare response → Recompute report
results** checks a saved comparison using the displayed design and a
selected design folder or ZIP. The result names the affected fields
when the fingerprints match and the reported results differ.

All 713 tests, 27 installed CLI/HTTP simulator calls and four withdrawn
Tk checks passed. Nine installed desktop outcomes matched the CLI,
including archival reports with both within-limit and outside-limit
verdicts, an altered report and invalid settings. The desktop replay
made zero simulator calls and preserved the displayed design, zoom and
last successful export. All 43 runtime files matched the checkout,
wheel and installed package. Evidence is in
`Automatic_Acceptance/desktop-recompute-response-report-2026-12-05/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#recompute-report-results).

## Recompute saved response comparison results — 2026-12-05

P7-C48 is complete at `70aa3f8`. The CLI `response-verify --recompute`
uses the report's band and limits to check the saved comparison results.
An altered report with matching fingerprints returns exit 1 and names
the differing fields. The check makes zero simulator calls.

All 713 tests, 27 installed CLI/HTTP simulator calls and three withdrawn
Tk checks passed. Ten installed offline cases and four existing export
comparisons passed. Independent interpolation reproduced the 62-row
band and 801-row full report, including the 11° limit outcomes. All
43 runtime files matched the source, wheel and installed package. The
earlier timed-out test run is retained alongside the successful gate.
Evidence is in
`Automatic_Acceptance/recompute-response-report-2026-12-05/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#recompute-a-saved-comparison).

## CircuForge 0.4.35 Windows handoff — 2026-12-05

P7-C47 packages source `21486df` with desktop response verification.
All 706 tests, 27 installed CLI/HTTP calls and 65 checksums passed. Fresh
installation and upgrade from 0.4.34 each reproduced three desktop
verification outcomes and eight offline CLI verification cases. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0435-windows-handoff--2026-12-05).

## Verify comparison inputs from the desktop — 2026-12-03

P7-C46 is complete at `7c3a22a`. The desktop uses its displayed measurement
as design A and checks it with a selected comparison report and design B.
The result under the chart identifies which responses match.

All 706 tests, 27 installed CLI/HTTP calls and three withdrawn desktop
checks passed. Three installed desktop outcomes matched CLI verification
for the original pair, one replacement and swapped inputs. The check made
zero simulator calls and preserved the displayed chart, zoom and last export.
Evidence is in
`Automatic_Acceptance/desktop-response-verification-2026-12-03/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#check-a-report-against-its-saved-responses).

## CircuForge 0.4.34 Windows handoff — 2026-12-03

P7-C45 packages `2a21e43` with SHA-256 fingerprints and `response-verify`.
All 706 tests, 27 installed CLI/HTTP simulator calls and 65 checksums passed.
Fresh installation and upgrade from 0.4.33 each reproduced both desktop
reports and eight offline verification cases. The quickstart reproduced
nine exports and both verification outcomes. Three withdrawn desktop tests
and both launcher checks passed.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0434-windows-handoff--2026-12-03).

## Check the responses cited in a saved comparison — 2026-12-03

P7-C44 is complete at `5bda0ee`. The CLI `response-verify` command audits
two explicit saved inputs and compares their SHA-256 fingerprints with
the report. The receipt identifies mismatches per input. Exit 0 means
both match, 1 means a mismatch, and 2 indicates an invalid input.

All 706 tests and 27 installed CLI/HTTP simulator calls passed. Eight
installed offline cases confirmed four matches, two mismatches and two
rejections, with zero new simulation calls and the original files
preserved. Evidence is in
`Automatic_Acceptance/verify-comparison-responses-2026-12-03/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#check-the-input-responses-of-a-saved-report).

## Identify the responses used in a comparison — 2026-12-03

P7-C43 is complete at `740ad74`. JSON exports from the CLI and desktop
include a SHA-256 digest for each input sweep. The digest uses the full
recorded frequency, gain and phase samples in a specified binary encoding
that is independent of the selected band and archive layout.

All 699 tests, 27 installed CLI/HTTP simulator calls and one withdrawn
desktop regression passed. Independent hashing matched five installed
reports. The checks covered full and restricted ranges, reversed inputs,
repacked ZIPs and identical responses read from a folder and ZIP.
Evidence is in
`Automatic_Acceptance/response-comparison-fingerprints-2026-12-03/final-proof.json`.
See [report format](../docs/OPERATIONS.md#save-a-comparison-report-as-json).

## CircuForge 0.4.33 Windows handoff — 2026-12-03

P7-C42 packages source `6252170` with automated comparison exit codes
and quickstart examples. All 696 tests, 27 installed CLI/HTTP calls
and 65 checksums passed. Fresh installation and upgrade from 0.4.32
each reproduced both desktop reports and ten offline exit-code scenarios.
Nine quickstart exports, three withdrawn desktop tests and both launcher
checks passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0433-windows-handoff--2026-12-03).

## Enforce response comparison limits in scripts — 2026-12-03

P7-C41 is complete at `8b90d80`. The CLI supports
`--require-within-limits` with at least one requested limit. Exit 0 means
all requested limits pass. Exit 1 preserves the completed export and
receipt for exceeded limits or disjoint sweeps. Exit 2 denotes an input
or export error. The default exit behavior is preserved.

All 696 tests and 27 installed CLI/HTTP simulator calls passed. Ten installed
offline cases covered six exports across four formats and four rejected
requests. The 1–2 kHz report passed its 11° phase limit with exit 0. The
full-sweep report exceeded the same limit with exit 1. The disjoint CSV
retained its header and returned exit 1. Evidence is in
`Automatic_Acceptance/response-comparison-exit-2026-12-03/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#enforce-comparison-limits-in-scripts).

## CircuForge 0.4.32 Windows handoff — 2026-12-03

P7-C40 packages source `c7898de` with desktop and CLI JSON comparison
reports. The ZIP includes a band report and a full-sweep report for the
same archived pair and 11° phase limit. All 695 tests, 27 installed
CLI/HTTP calls and 65 checksums passed. A fresh install and upgrade from
0.4.31 each reproduced both desktop reports. Eight quickstart exports,
three withdrawn desktop tests and two launcher checks passed.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0432-windows-handoff--2026-12-03).

## Save a response comparison report from the desktop — 2026-12-03

P7-C39 is complete at `69887b5`. **Compare response** accepts a JSON
destination for folder and ZIP comparisons. The report retains the
selected band, signed peaks and limit verdict. **Open last response
comparison** opens the last successful export.

All 695 tests, 27 installed CLI/HTTP simulator calls and three withdrawn
desktop tests passed. The installed desktop reports matched the audited
CLI data for the 1–2 kHz band and full sweep, with zero simulator calls.
The checks covered disjoint sweeps, preserving existing files and keeping
the displayed design and zoom. Evidence is in
`Automatic_Acceptance/desktop-response-comparison-json-2026-12-03/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#save-a-response-comparison-report-as-json).

## Save a response comparison report — 2026-12-03

P7-C38 is complete at `47a773a`. The CLI saves the comparison receipt
with `--format json`, including the signed gain and phase peaks, optional
band and limit assessment. Standard output contains the same JSON.

All 695 tests and 27 installed CLI/HTTP simulator calls passed. The
fresh installation produced four offline reports with Matplotlib imports
blocked. The 62-row band report matched the packaged 0.4.31 assessment.
Full-sweep and disjoint reports were verified. Uncovered bands and
existing destinations were rejected. Evidence is in
`Automatic_Acceptance/response-comparison-json-2026-12-03/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#save-a-comparison-report-as-json).

## CircuForge 0.4.31 Windows handoff — 2026-12-02

P7-C37 packages source `283ec37` with desktop and CLI band selection.
The ZIP includes the 62-row 1–2 kHz comparison, its signed difference plot
and its phase-limit verdict. All 695 tests, 27 installed CLI/HTTP calls
and 63 checksums passed. A fresh install and an upgrade from 0.4.30
each reproduced five offline desktop and CLI comparisons. Seven
quickstart exports, three withdrawn desktop tests and both launcher
checks passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0431-windows-handoff--2026-12-02).

## Select a comparison band from the desktop — 2026-12-02

P7-C36 is complete at `52665af`. **Compare response → Limit to frequency
band** accepts two bounds in Hz. The desktop uses the same band rules as
the CLI and shows the band and any difference-limit verdict below the
chart. Incomplete coverage preserves the last successful export.

All 695 tests, 27 installed CLI/HTTP simulator calls and three withdrawn
desktop tests passed. Five offline desktop exports matched the installed
CLI and prior verified outputs byte for byte. The 62-row 1–2 kHz example
met the 11° phase limit across all three formats. A band between samples
included both endpoints. Turning off the band restored the 801-row
comparison and its outside-limit verdict. The displayed design and zoom
stayed in place. Evidence is in
`Automatic_Acceptance/desktop-response-comparison-band-2026-12-02/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#limit-a-comparison-to-a-frequency-band).

## Compare a selected frequency band — 2026-12-02

P7-C35 is complete at `4a3b6f3`. The CLI accepts `--frequency-band-hz MIN MAX`
for CSV, overlay, signed difference plots and optional difference limits.
The requested band must be covered by both sweeps. Both endpoints take
part in log-frequency interpolation, even between recorded samples.

All 695 tests, 27 installed CLI/HTTP simulator calls and one withdrawn desktop
regression passed. Eight installed offline exports and two coverage
rejections passed. An independent interpolation matched all 62 rows in
the 1–2 kHz mixed-grid example. Its phase peak was +10.84496° at 2000 Hz,
within 11°. The full sweep peaked at +11.53660° at 2884.032 Hz. The three
full-sweep exports matched the 0.4.30 reference files byte for byte.
Evidence is in `Automatic_Acceptance/response-comparison-band-2026-12-02/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#compare-a-frequency-band).

## CircuForge 0.4.30 Windows handoff — 2026-12-02

P7-C34 packages source `58f6386` with gain and phase difference limits in
the desktop and CLI. It includes two verified JSON receipts for the
801-point example. All 688 tests, 27 installed CLI/HTTP calls and 60
archive checksums passed. Fresh installation and upgrade from 0.4.29
each matched four offline desktop and CLI comparison artifacts. Six
quickstart exports, three withdrawn desktop tests and both launcher
checks passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0430-windows-handoff--2026-12-02).

## Apply response difference limits from the desktop — 2026-12-02

P7-C33 is complete at `b8c9377`. **Compare response → Apply difference
limits** enables optional gain and phase limits on any saved-design
comparison. The desktop uses the CLI assessment and shows the verdict,
signed peaks and frequencies below the chart. The displayed design and
its zoom stay in place.

All 688 tests, 27 installed CLI/HTTP simulator calls and three withdrawn
desktop checks passed. Four exports matched the installed CLI byte for
byte across all three formats. The checks covered identical responses at
zero limits, a result exceeding its gain limit, gain-only assessment and
disjoint sweeps. All 43 runtime files matched the frozen source, wheel
and installation. Evidence is in
`Automatic_Acceptance/desktop-response-difference-limits-2026-12-02/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#apply-gain-and-phase-difference-limits).

## Check saved-response difference limits — 2026-12-02

P7-C32 is complete at `8026a20`. The CLI accepts optional inclusive
gain and phase difference limits for CSV and both PNG formats. The JSON
receipt reports the signed peak, its frequency and the verdict for each
requested metric over the shared sweep. Disjoint sweeps report `no_overlap`.

All 688 tests, 27 installed CLI/HTTP simulator calls and one withdrawn
desktop regression passed. Eight installed offline comparisons verified the
three formats, stricter limits, reversed inputs, zero limits on identical
inputs, disjoint sweeps and the existing overlay. The 801-point mixed-grid
example met 10 dB and 12° limits and exceeded 9 dB and 11° limits. Its CSV
and difference PNG matched the 0.4.29 files byte for byte. The original
overlay also matched its reference file. Evidence is in
`Automatic_Acceptance/response-difference-limits-2026-12-02/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#check-gain-and-phase-difference-limits).

## CircuForge 0.4.29 Windows handoff — 2026-12-02

Local branch `codex/release-0.4.29` packages `5f5a991` with the signed
gain and phase difference plots. All 685 tests, 27 installed CLI/HTTP
calls and 58 archive checksums passed. Fresh installation and upgrade
from 0.4.28 reproduced the same desktop and CLI PNGs for all three saved
pairs. The quickstart reproduced the 801-point sample. The withdrawn
desktop tests and both launcher checks passed. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0429-windows-handoff--2026-12-02).

## Plot response differences from the desktop — 2026-12-01

P7-C31 is complete on `codex/desktop-response-difference-plot` at `9c2b04d`.
The **Compare response** menu can plot differences against a saved folder
or ZIP. It shares the CLI renderer and reopens the last successful export.

All 685 tests, 27 installed CLI/HTTP calls and two withdrawn desktop checks
passed. The installed desktop PNGs matched the CLI and the earlier
verified plots byte for byte for the 801-point mixed-grid pair, 601-point
identical pair and disjoint pair. The displayed design and zoom stayed in
place. The comparison made zero simulator calls. Evidence is in
`Automatic_Acceptance/desktop-difference-plot-2026-12-01/final-proof.json`.

## Plot gain and phase differences — 2026-12-01

P7-C30 is complete on `codex/response-difference-plot` at `9a4f12a`.
`response-compare --format difference-png` plots B minus A on the
same shared frequency grid as the CSV. Each peak marker shows the
signed value and frequency of the largest absolute difference.

The retry passed 685 tests, 27 installed CLI/HTTP calls and one
withdrawn desktop check. The initial integration run reused an
existing destination filename and correctly hit the overwrite guard.
Installed plots preserved the 801-row mixed-grid CSV, negated both
peaks when the input order was reversed, and reported null peaks when
the sweeps were disjoint. The default comparison PNG reproduced the
0.4.28 sample byte for byte. Offline comparisons made zero new
simulator calls. The accepted evidence is in
`Automatic_Acceptance/response-difference-plot-2026-12-01/retry/final-proof.json`.

## CircuForge 0.4.28 Windows handoff — 2026-11-30

Local branch `codex/release-0.4.28` packages `a74a744` with desktop and CLI
CSV difference export. All 684 tests, 27 installed CLI/HTTP calls and 57
archive checksums passed. Fresh installation and upgrade from 0.4.27
matched the desktop and CLI CSVs for three cases offline. The quickstart
reproduced the packaged 801-row example. The withdrawn desktop tests and
both launcher checks passed. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0428-windows-handoff--2026-11-30).

## Export response differences from the desktop — 2026-11-30

P7-C29 is complete on `codex/desktop-response-difference-csv` at `7105c87`.
**Compare response** accepts a PNG or CSV filename for the same audited
comparison. The open action follows the last successful file in either
format. The displayed measurement and zoom stay in place.

All 684 tests, 27 installed CLI/HTTP calls and four withdrawn widget
checks passed. A fresh installation reproduced the CLI and prior verified
CSV bytes for the 601-row archived pair, 801-row mixed-grid pair and
header-only disjoint pair. The packaged 0.4.27 comparison PNG also
reproduced byte for byte. The offline comparisons used zero simulator
calls. Evidence is in
`Automatic_Acceptance/desktop-difference-csv-2026-11-30/final-proof.json`.

## Export the difference between two saved responses — 2026-11-30

P7-C28 is complete on `codex/response-difference-csv` at `a75d48d`.
`response-compare --format csv` writes gain and phase for both designs and
the signed difference from A to B. It uses the union of the recorded
frequencies inside the common range and interpolates in log frequency.
A disjoint pair produces a header-only file.

All 684 tests, 27 installed CLI/HTTP calls and two withdrawn desktop
checks passed. Five installed comparisons were checked against an
independent calculation, including 801 rows from different grids.
The default PNG reproduced the 0.4.27 sample byte for byte. The offline
comparisons made zero new simulator calls. Evidence is in
`Automatic_Acceptance/response-difference-csv-2026-11-30/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#export-gain-and-phase-differences).

## CircuForge 0.4.27 Windows handoff — 2026-11-30

Local branch `codex/release-0.4.27` packages `9f69a56` with two-design
response comparison in the desktop and CLI. All 681 tests, 27 installed
CLI/HTTP calls and 56 archive checksums passed. Fresh installation and
upgrade from 0.4.26 reproduced the same comparison PNGs for three
archived cases offline. The quickstart replay, withdrawn desktop tests
and launcher checks passed. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0427-windows-handoff--2026-11-30).

## Compare responses from the desktop — 2026-11-30

P7-C27 is complete on `codex/desktop-response-comparison` at `479efbc`.
**Compare response** uses the displayed measurement as design A and lets
the user select a folder or ZIP for design B. It writes the shared CLI
chart in the background and keeps the current design and zoom. The last
successful PNG remains available after a failed attempt.

All 681 tests, 27 installed CLI/HTTP calls and six withdrawn widget
checks passed. A fresh installation produced byte-identical desktop and
CLI PNGs for three archived inputs with zero new simulator calls.
An initial combined widget run stopped at a Tk initialization error.
The accepted checks ran the two widget modules in separate processes.
Evidence is in
`Automatic_Acceptance/desktop-response-comparison-2026-11-30/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#compare-the-displayed-response-with-another-design).

## Compare two saved frequency responses — 2026-11-30

P7-C26 is complete on `codex/saved-response-comparison` at `d859c40`.
`response-compare` audits two saved designs and writes one PNG with gain,
phase and measured cutoff markers. Its JSON receipt keeps each target
status, the overlap of the recorded ranges and the signed cutoff change
from A to B. Each trace uses its original frequency grid.

All 681 tests and 27 installed CLI/HTTP calls passed. In a fresh
installation, four offline comparisons covered archived folder and ZIP
inputs, reversed order, different sample counts and disjoint sweeps.
The installed archived chart matched the source PNG byte for byte.
The comparison made zero new simulator calls, preserved existing
destinations and rejected damaged evidence. Evidence is in
`Automatic_Acceptance/saved-response-comparison-2026-11-30/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#compare-two-saved-frequency-responses).

## CircuForge 0.4.26 Windows handoff — 2026-11-30

Local branch `codex/release-0.4.26` packages `03a11b4` with the measured
gain and phase PNG export. All 679 tests, 27 installed CLI/HTTP calls and
55 archive checksums passed. Fresh installation and upgrade from 0.4.25
matched the PNGs from the CLI and desktop for five archived inputs
offline. Both quickstart exports, the withdrawn live desktop test and both
launcher checks passed. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0426-windows-handoff--2026-11-30).

## Measured frequency-response PNG — 2026-11-30

P7-C25 is complete on `codex/measured-response-png` at `4628188`.
**Save response…** accepts CSV or PNG. Use `response-export --format png`
for the full gain and phase chart with measured and target cutoff markers.
The CLI defaults to CSV.

All 679 tests and 27 installed CLI/HTTP calls passed. In a fresh
installation, five archived inputs, including two measured target misses,
produced byte-identical desktop and CLI PNGs. The generated charts had the
same pixels as the recorded PNGs. The checks used zero simulator calls and
preserved existing files. The source and installed live desktop tests
passed with withdrawn roots. Evidence is in
`Automatic_Acceptance/measured-response-png-2026-11-30/final-proof.json`.

## CircuForge 0.4.25 Windows handoff — 2026-11-30

Local branch `codex/release-0.4.25` packages `81eaeb5` with measured
frequency-response export from the CLI and desktop. All 678 tests, 27
installed CLI/HTTP calls and 54 archive checksums passed. Fresh installation
and upgrade from 0.4.24 matched the original response CSV for five archived
inputs offline. The quickstart example, withdrawn live desktop test and
both launcher checks passed. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0425-windows-handoff--2026-11-30).

## Measured frequency-response CSV — 2026-11-30

P7-C24 is complete on `codex/measured-response-csv` at `373c020`.
**Save response CSV…** exports every AC sample of the displayed
measurement. The CLI `response-export` accepts a saved design folder or
ZIP. Both write a new file and preserve the original target status.

All 678 tests and 27 installed CLI/HTTP calls passed. A fresh installation
matched 42 runtime files with source and wheel. For five archived inputs,
including two measured target misses, both export paths reproduced the
recorded response CSV byte for byte without ngspice. The checks covered
401- and 601-sample files, existing destinations and a damaged ZIP. The
separate live desktop test passed with its root withdrawn.

Evidence is in
`Automatic_Acceptance/measured-response-csv-2026-11-29/final-proof.json`.
See [CLI usage](../docs/OPERATIONS.md#export-a-saved-frequency-response)
and [desktop usage](../docs/DESKTOP.md#export-the-measured-frequency-response).

## CircuForge 0.4.24 Windows handoff — 2026-11-29

Local branch `codex/release-0.4.24` packages `9ae73b2` with both CLI and
desktop tolerance CSV export. All 677 tests, 27 installed CLI/HTTP calls
and 53 archive checksums passed. Fresh installation and upgrade from
0.4.23 reproduced the packaged 51-row CSV offline. The withdrawn live
desktop test and both launcher checks passed. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md#circuforge-0424-windows-handoff--2026-11-29).

## CLI tolerance CSV — 2026-11-29

P7-C23 is complete on `codex/cli-tradeoff-csv` at `f834471`.
`tolerance-budget --tradeoff-csv PATH` writes a new CSV and prints the
budget JSON. The default is 51 samples. The local 0.4.24 Windows handoff
includes both exports.

All 677 tests and 27 installed CLI/HTTP calls passed. In a fresh install,
the folder and ZIP produced the same default CSV, byte for byte with
the desktop export. The explicit five-row case, header-only case,
existing destination and invalid sample count passed. The offline
checks made zero simulator calls and used a withdrawn desktop window.
Evidence is in
`Automatic_Acceptance/cli-tradeoff-csv-2026-11-29/final-proof.json`.
See [CLI usage](../docs/LOADED_RC.md#compare-combinations-of-resistor-and-capacitor-tolerances).

## CircuForge 0.4.23 Windows handoff — 2026-11-29

Local branch `codex/release-0.4.23` packages `c662ebe` with the desktop
tradeoff CSV export. The 677-test suite, 27 installed CLI/HTTP calls
and 53 archive checksums passed. Both installations reproduced the
51-row CSV offline. The withdrawn live and launcher checks passed.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Desktop tolerance CSV — 2026-11-29

P7-C22 is complete on `codex/desktop-tradeoff-csv` at `626dd57`.
**Save tradeoff CSV…** writes both plotted percentages to a new CSV.
It exports the boundary independently of the selected pair. A nominal
miss produces a header-only file. The local 0.4.23 Windows handoff includes
the CSV action.

All 677 tests and 27 installed CLI/HTTP calls passed. The first full run
hit the 300-second test harness timeout. The retry used a longer
timeout and passed all checks. Withdrawn source and installed widget
tests verified that all 51 CSV rows matched the CLI, a reopened design
produced the same table, and an existing destination kept its bytes.
The offline checks made zero simulator calls. Evidence is in
`Automatic_Acceptance/desktop-tradeoff-csv-2026-11-29/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#check-component-tolerances).

## CircuForge 0.4.22 Windows handoff — 2026-11-29

Local branch `codex/release-0.4.22` packages `824d53f` with selection
from the tradeoff chart. The 677-test suite, 27 installed CLI/HTTP calls
and 52 archive checksums passed. Fresh and upgraded installations
preserved the chart limits and matched the clicked JSON to the CLI
offline. The withdrawn live test and launcher checks passed.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Select a pair on the desktop tolerance chart — 2026-11-27

P7-C21 is complete on `codex/desktop-tradeoff-selection` at `f1fb807`.
A left click inside the tradeoff axes fills both tolerance fields and
updates the prediction while retaining the displayed axes. The local
0.4.22 Windows handoff includes this feature.

All 677 core tests and 27 installed CLI/HTTP calls passed. A live
withdrawn widget test exercised Matplotlib mouse events for fitting and
out-of-target selections. It checked ignored right clicks, legend
clicks, out-of-range positions and a hidden chart. A fresh installation
recovered from an invalid field with a click, kept the archived nominal
miss outside target, and matched the selected JSON to the CLI. The
offline widget check made zero simulator calls and matched all 42
runtime files.

Evidence is in
`Automatic_Acceptance/desktop-tradeoff-selection-2026-11-27/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#check-component-tolerances).

## CircuForge 0.4.21 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.21` packages `6f5b63c` with the desktop
tolerance tradeoff chart. The 677-test suite, 27 installed CLI/HTTP
calls and 52 archive checksums passed. Fresh and upgraded installations
matched 51 chart points to the CLI and preserved measured samples
and zoom when switching views. The withdrawn live and launcher checks
passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Desktop component tolerance tradeoff — 2026-11-27

P7-C20 is complete on `codex/desktop-tolerance-tradeoff` at `21d232d`.
**Show tolerance tradeoff** plots the sampled boundary and the entered
R/C pair. The legend shows whether the predicted cutoff for that pair
fits the saved target. **Show frequency response** restores the measured
view and its zoom. The local 0.4.21 Windows handoff includes this feature.

All 677 core tests and 27 installed CLI/HTTP calls passed. A live
withdrawn widget test compared 51 chart points with the CLI. A fresh
installation matched the same coordinates from archived folder and ZIP
outputs, kept them after a failed ZIP import, and showed an empty
boundary for the archived nominal miss. Switching away and back kept
the measured samples and zoom. The installed checks made zero simulator
calls and matched all 42 runtime files. Evidence is in
`Automatic_Acceptance/desktop-tolerance-tradeoff-2026-11-27/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#check-component-tolerances).

## CircuForge 0.4.20 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.20` packages `74c9741` with
`tolerance-budget --tradeoff-samples` and its five-row JSON example.
The 677-test suite, 27 installed CLI/HTTP calls, eight ngspice corner
sweeps and 52 archive checksums passed. Fresh and upgraded installations
matched the folder and ZIP tradeoff tables offline. The withdrawn desktop
and launcher checks also passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## CLI component tolerance tradeoff — 2026-11-27

P7-C19 is complete on `codex/cli-component-tolerance-tradeoff` at
`bfa5f8c`. `tolerance-budget --tradeoff-samples N` pairs each sampled
resistance tolerance with the maximum fitting capacitor tolerance for
the saved design. The local 0.4.20 Windows handoff includes this command.

All 677 core tests and 27 installed CLI/HTTP calls passed. Eight
raw-audited ngspice sweeps checked both extremes 0.2 percentage points
below and above the C limit at the middle sampled R for loaded
low-pass and high-pass designs. Both corners passed below the boundary
and the slow corner missed above it.

The fresh installation reproduced the same 101-point table from the
saved folder and ZIP, returned an empty table for the archived nominal
miss, and rejected an unsupported sample count. Earlier JSON examples
matched after Windows line-ending normalization. The installed checks
made zero simulator calls and matched all 42 runtime files.

Evidence is in
`Automatic_Acceptance/cli-tolerance-tradeoff-2026-11-27/final-proof.json`.
See [CLI usage](../docs/LOADED_RC.md#compare-combinations-of-resistor-and-capacitor-tolerances).

## CircuForge 0.4.19 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.19` packages `017998a` with the common
R/C tolerance in the desktop and CLI. The 669-test suite, 27 installed
CLI/HTTP calls, eight ngspice corner sweeps and 51 archive checksums
passed. Clean and upgraded installations matched the desktop and CLI
results on saved designs. The withdrawn live test and launcher checks
also passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Common component tolerance limit — 2026-11-27

P7-C18 is complete on `codex/shared-component-tolerance` at `5c6970c`.
The desktop shows the largest common envelope for independently varying
R and C. `tolerance-budget --equal-limit` adds the same bound to the CLI
output. The local 0.4.19 Windows handoff includes this feature.

All 669 core tests and 27 installed CLI/HTTP calls passed. Eight raw-audited
ngspice sweeps checked the extreme corners 0.2 percentage points below and
above the common limit for loaded low-pass and high-pass examples.
Both corners passed below the limit. The slow corner missed above it.

Source and fresh-installed desktop checks used withdrawn windows. Three
offline CLI cases verified the new field and the saved unloaded example's
limit of about ±0.04996% for each component. The archived nominal miss
returned `null`. Default budget and legacy report JSON matched their
bundled examples after Windows line-ending normalization. All 42 runtime
files matched the source, wheel and installation.

Evidence is in
`Automatic_Acceptance/shared-component-tolerance-2026-11-27/final-proof.json`.
See [CLI usage](../docs/LOADED_RC.md#get-component-tolerance-limits-from-the-cli).

## CircuForge 0.4.18 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.18` packages `8d64782` with
`tolerance-budget` and its JSON example. The 651-test suite, 27 installed
CLI/HTTP calls and 50 archive checksums passed. Fresh and upgraded
installations each produced six offline budget reports and rejected
two invalid inputs. The withdrawn desktop and launcher checks passed.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## CLI component tolerance limits — 2026-11-27

P7-C17 is complete on `codex/cli-tolerance-budget` at `991242b`.
`tolerance-budget` audits a measured folder or ZIP and reports the current
cutoff interval and both conditional component limits. A limit of `null`
means even a fixed value for the component fails at the other component's
selected tolerance. The local 0.4.18 Windows handoff includes this command.

All 651 core tests and 27 installed CLI/HTTP calls passed. The fresh
installation produced six offline budget reports and rejected invalid
tolerance and a corrupt ZIP. The matching saved folder and ZIP produced
identical limits. Historical `tolerance-report` JSON matched byte for byte
after Windows line-ending normalization. All 42 runtime files matched the
source, wheel and installation. Evidence is in
`Automatic_Acceptance/cli-tolerance-budget-2026-11-27/final-proof.json`.
See [CLI usage](../docs/LOADED_RC.md#get-component-tolerance-limits-from-the-cli).

## CircuForge 0.4.17 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.17` packages `c61f991` with the desktop
resistor tolerance limit. The 650-test suite, 27 installed CLI/HTTP calls,
eight ngspice corner sweeps and 49 archive checksums passed. Both the
fresh and upgraded installations verified the two tolerance readouts
on saved designs without new simulator calls. The withdrawn live test
and launcher checks passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Desktop resistor tolerance limit — 2026-11-27

P7-C16 is complete on `codex/desktop-resistor-tolerance` at `412ae9f`.
The open panel shows the maximum resistor tolerance for the entered
capacitor tolerance. It reports if even 0% R fails or if the supported
range extends to the 20% input limit. The local 0.4.17 Windows handoff
includes this feature.

All 650 core tests and 27 installed CLI/HTTP calls passed. Eight raw-audited
ngspice sweeps checked the extreme corners 0.2 percentage points below and
above the computed R limits for loaded low-pass and high-pass designs.
Both corners passed below each threshold. Above each threshold, the slow
corner missed the target.

Withdrawn source and installed checks verified both readouts. On the saved
unloaded example at 0% C tolerance, the installed panel showed a resistor
limit of about ±0.0999%. The archived E24 miss had no feasible tolerance
even for nominal components. Offline inspection made zero simulator calls.
The historical JSON sample matched byte for byte, and all 42 runtime files
matched the source, wheel and installation.

Evidence is in
`Automatic_Acceptance/desktop-resistor-tolerance-2026-11-27/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#check-component-tolerances).

## CircuForge 0.4.16 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.16` packages `d48e76d` with the desktop
capacitor tolerance limit. The 627-test suite, 27 installed CLI/HTTP calls,
eight ngspice corner sweeps and 49 archive checksums passed. Fresh and
upgraded installations verified both numerical outcomes on saved designs
without running ngspice. The withdrawn live-widget test and launcher checks
passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Desktop capacitor tolerance limit — 2026-11-27

P7-C15 is complete on `codex/desktop-capacitor-tolerance` at `295fe35`.
The open tolerance panel estimates the largest symmetric C tolerance
that covers the saved target for the entered R tolerance. If even a
fixed C fails at one of the resistance corners, the panel says so.
The estimate uses the first-order equation with the saved source and load.
The local 0.4.16 Windows handoff includes this feature.

All 627 core tests and 27 installed CLI/HTTP calls passed. The numerical
tests covered 18 independently solved cases, a zero-limit boundary, and
four invalid values. Eight separately raw-audited ngspice calls measured
the extreme corners 0.2 percentage points below and above the computed
limits for loaded low-pass and high-pass examples. Both corners passed
below each limit. Above each limit, the slow corner missed the target.

Withdrawn widgets checked a live design and an isolated installation.
The installed panel estimated ±0.0999% on the saved passing example at
0% R tolerance. The archived E24 miss had no feasible C tolerance even
at 0% R tolerance. Offline use made zero simulator calls and reproduced
the earlier tolerance JSON sample byte for byte. All 42 runtime files
matched the source, wheel and installation.

Evidence is in
`Automatic_Acceptance/desktop-capacitor-tolerance-2026-11-27/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#check-component-tolerances).

## CircuForge 0.4.15 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.15` packages `8c9dd1c` with target and
cutoff intervals on the desktop chart. The 604-test suite, 27 installed
CLI/HTTP calls and 49 archive checksums passed. Fresh installation and
upgrade from 0.4.14 both checked clipping, zoom and the measured curves,
and matched three offline desktop exports to the CLI. The withdrawn live
widget test and launcher checks passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Desktop cutoff ranges on the chart — 2026-11-27

P7-C14 is complete on `codex/desktop-tolerance-chart` at `c3a464b`.
The open tolerance panel marks the saved target and predicted cutoff
intervals on gain and phase plots. Equal endpoints appear as a line.
Changing percentages keeps the chart limits and recorded curves. Invalid
percentages or closing the panel clears the annotations.

All 604 core tests and 27 installed CLI/HTTP calls passed. A withdrawn
widget check exercised a real ngspice measurement. The fresh-installed
check reopened stored pass and target-miss results, matched chart bounds
and exported JSON to the CLI, and verified clipping, zoom preservation and
the measured samples. Reopening, editing and exporting these results made
zero simulator calls. All 42 runtime files matched the source, wheel and
installation. The local 0.4.15 Windows handoff includes this feature.

Evidence is in
`Automatic_Acceptance/desktop-tolerance-chart-2026-11-27/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#check-component-tolerances).

## CircuForge 0.4.14 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.14` packages `df5a496` with desktop
tolerance JSON export. The 604-test suite, 27 installed CLI/HTTP calls and
49 archive checksums passed. Fresh installation and upgrade from 0.4.13
each reproduced three desktop exports that matched the CLI without new
simulations. The withdrawn live widget test and two launcher checks also
passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Desktop tolerance JSON export — 2026-11-27

P7-C13 is complete on `codex/desktop-tolerance-export` at `19ff862`.
**Save tolerance JSON…** writes the calculation for the displayed measured
design to a new file. It uses the same report fields and values as the CLI.
Invalid percentages disable saving. An existing file stays intact.
The local 0.4.14 Windows handoff includes this feature.

All 604 core tests and 27 installed CLI/HTTP calls passed. The withdrawn
source widget test covered a real measurement, cancellation, a missing
destination directory, an existing file and export from a reopened ZIP.
Three fresh-installed offline exports matched the CLI after normalizing
Windows line endings. They covered a stored target miss, the same retained
measurement after a broken ZIP, and a different measured pass from a
folder. The 42 runtime files matched the source, wheel and installation.
Evidence is in
`Automatic_Acceptance/desktop-tolerance-export-2026-11-27/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#check-component-tolerances).

## CircuForge 0.4.13 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.13` packages `4d4bf7a` with the desktop
component-tolerance panel. The 604-test suite, 27-call installed audit, a
new withdrawn live measurement, a fresh ZIP installation and an upgrade
from 0.4.12 all passed. The two reproducible builds matched, and all 49
checksums in the extracted ZIP passed. Both installations reproduced the
saved tolerance report offline. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Desktop component tolerances — 2026-11-27

P7-C12 is complete on `codex/desktop-tolerance` at `ec71f1b`.
**Show component tolerances** adds an offline preview to the measured
result. The panel derives cutoff bounds and target coverage from the saved
circuit. It keeps both the nominal measured outcome and the saved request.
The local 0.4.13 Windows handoff includes this panel.

All 604 core tests and 27 installed CLI/HTTP calls passed. The walkthrough
audited 18 raw calls and matched nine JSON traces. The withdrawn source
tests covered live measurements, invalid percentages and ZIP reopening.
The fresh-installed widget check reopened older ZIP and folder evidence,
preserved the previous display after a damaged ZIP, and made zero simulator
calls. The 42 runtime files matched byte for byte across source, wheel and
installation.

With ±1% R and ±5% C, the reopened loaded E24 example displayed
3338.05–3701.74 Hz against a target interval of 3496.5–3503.5 Hz. The
nominal result remained a measured target miss. Evidence is in
`Automatic_Acceptance/desktop-tolerance-2026-11-27/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md#check-component-tolerances).

## CircuForge 0.4.12 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.12` packages `5e8f91a` with the offline
component-tolerance command and a measured E24 example. The sample
tolerance report predicts 3338.05–3701.74 Hz. The 604 core tests and 27
standard installed calls passed, and all 49 ZIP checksums matched.

Clean and upgraded installations reproduced their saved waveforms and
generated tolerance reports with an unavailable simulator path. The
launcher and desktop checks stayed screen-independent.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Offline component-tolerance report — 2026-11-27

P7-C11 is complete on `codex/rc-tolerance-report` at `a9c5251`.
The CLI audits a saved design ZIP or directory and reports the analytic
cutoff interval for user-specified R/C tolerances. It carries the measured
nominal outcome and reports the interval's coverage of the saved target.

All 604 core tests and 27 standard installed calls passed. Nine installed
reports succeeded with an unavailable simulator path, and two invalid
requests were rejected. Four low-pass and four high-pass corner sweeps
were separately measured and raw-audited. In the saved E24 example, the
analytical endpoints were 3338.0463 and 3701.7384 Hz. The measured corners
were 3337.8486 and 3701.6073 Hz. All 42 runtime files matched their frozen
source and installed copies.

Evidence is in
`Automatic_Acceptance/rc-tolerance-report-2026-11-27/final-proof.json`.
See [tolerance report usage](../docs/LOADED_RC.md#check-component-tolerances-on-a-saved-design).

## CircuForge 0.4.11 Windows handoff — 2026-11-27

Local branch `codex/release-0.4.11` packages `4db22e2` with analytic
RC design for a specified source and load. The E24 example retained its
measured miss at 3510.5382 Hz. A separate continuous high-pass design
passed at 1500.0941 Hz. The 601 core tests, 27 standard installed calls
and six loaded-design interface calls passed.

Both independent wheels matched and all 48 ZIP checksums passed.
Clean and upgraded installations reproduced their measured waveforms
in desktop and CLI runs. The desktop tests stayed withdrawn.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Design RC with source and load resistance — 2026-11-27

P7-C10 is complete on `codex/rc-loaded-design` at `5db131d`.
The analytic workflow chooses a continuous or E24 R/C pair for the pole
of the specified resistive circuit and measures it once. The desktop
uses the same source and load settings in both modes.

The frozen checkout passed 601 tests without skips, the standard 27
installed CLI/HTTP calls, six loaded-design interface calls and one
direct `optimize` call. Four withdrawn desktop calls were raw-audited.
The continuous high-pass design measured 1500.0941 Hz and passed. The
E24 low-pass design measured 3510.5382 Hz and retained its miss against
3500 Hz. An independent check used 128 continuous cases and 128 E24
cases, including 52,246 nominal pairs. Two 0.4.10 archives reopened,
and all 41 runtime files matched the source and installed wheel.

Evidence is in
`Automatic_Acceptance/rc-loaded-design-2026-11-27/final-proof.json`.
See [loaded analytic design](../docs/LOADED_RC.md#design-with-a-specified-source-and-load).

## CircuForge 0.4.10 Windows handoff — 2026-11-26

Local branch `codex/release-0.4.10` packages `c7211eb` with the explicit
resistive source and load workflow. It includes `examples/measured-loaded-rc.zip`
and `example-loaded-rc-request.json`, alongside the continuous and E24 examples.
The loaded low-pass example passed at 2387.2213 Hz and a separate high-pass
example retained its measured miss. The frozen source passed 595 tests
without skips, 27 standard installed calls and six loaded interface calls.

Both wheels matched. All 46 listed ZIP checksums passed. The clean installation
reproduced the loaded sample, and the upgrade from 0.4.9 reproduced the earlier
E24 sample with its target miss. The desktop checks stayed withdrawn. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Simulate RC source and load resistance — 2026-11-26

P7-C9 is complete on `codex/rc-source-and-load` at `e4785c1`. Explicit
simulation handles a series source resistance and a parallel output load
for both RC topologies. It uses the modeled passband for the half-power
cutoff and checks the measured complex response. The desktop restores
these settings from saved requests and ZIPs. The existing automatic
design and comparison methods continue to use the unloaded model.

The frozen checkout passed 595 core tests without skips, the standard
27-call installed gate and six loaded CLI/loopback calls. The direct CLI
added one call. Two withdrawn desktop checks and three boundary cases
were separately raw-audited. The loaded low-pass example passed at
2387.2213 Hz. The high-pass example measured 1061.1017 Hz and retained
its miss against 1100 Hz. Both earlier continuous and E24 release ZIPs
reopened. All 41 runtime files matched the frozen source and installed
wheel. A negative test that intentionally bypasses typed model validation
emitted a Pydantic warning and correctly rejected the malformed input.

Evidence is in
`Automatic_Acceptance/rc-source-load-2026-11-26/final-proof.json`.
See [loaded RC usage](../docs/LOADED_RC.md).

## CircuForge 0.4.9 Windows handoff — 2026-11-26

Local branch `codex/release-0.4.9` packages `be7ffb5` with nominal E24 RC
selection and explicit simulation. The ZIP includes
`examples/measured-e24.zip` and `example-e24-request.json`. The 2300 Hz
example keeps its measured target miss, and an installed E24 high-pass
example passed.

The frozen source passed 573 tests without skips, 27 standard installed
CLI/HTTP calls and six E24 interface calls. Both wheel builds matched and
all 44 listed checksums passed. The clean install reproduced the exact
E24 waveform and the 0.4.8 upgrade reproduced the exact continuous waveform,
both in the desktop and CLI. A separate installed widget check rejected
a non-nominal manual input before simulation and measured the corrected
pair. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Nominal E24 RC design — 2026-11-26

P7-C8 is complete on `codex/rc-e24` at `56326f8`. Set
`spec.value_policy="e24"` in the typed request or choose **E24** in the
desktop **Component values** control. The proposal minimizes analytic
relative cutoff error over the in-range nominal pairs. ngspice measures one
pair and the result keeps the original target and tolerance. Explicit
simulation accepts nominal E24 pairs. Continuous search retains its domain.

The frozen checkout passed 573 core tests without skips and 27 standard
installed interface calls. The E24 walkthrough added six actual CLI/loopback
calls, with four raw audits and two matching JSON traces. One manual CLI
replay and two raw-audited withdrawn desktop checks also passed. All 40
runtime files matched their archived, wheel and installed bytes. The
installed low-pass example measured 2340.3989 Hz for a target of 2300 Hz
and stayed a target miss. The high-pass example passed. All 256 independently
enumerated cases matched the proposal's analytic error over 290834 nominal
pairs. The previous continuous example reopened successfully.

The first test fixtures reached the existing request time cap before the
E24 validation checks. The fixture fix used one permitted call and retained
all request limits. Final evidence is in
`Automatic_Acceptance/rc-e24-2026-11-26/verified/final-proof.json`.
See [E24 usage](../docs/ANALYTIC_RC.md#nominal-e24-component-values).

## CircuForge 0.4.8 Windows handoff — 2026-11-26

Local branch `codex/release-0.4.8` packages `871db55` with P5-C8,
**Use measured request**. Both the clean installation and upgrade from 0.4.7
restored exact settings and reproduced the earlier waveform through a separate
desktop run and CLI run. The 0.4.7 target miss and the measurement behind its
unsupported grid request remained visible. Opening, applying and saving
made zero simulator calls.

The frozen source passed 560 tests without skips and the 27-call installed
CLI/HTTP gate. Both wheel builds matched and independent extraction validated
all 42 listed checksums. Final installation and launcher checks were
screen-independent. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md) for the
archive, checksum and verification paths.

## Plan manual placement and a 3D board preview — 2026-11-26

The owner approved adding two optional roadmap tasks after the KiCad export
proof of concept and a positive P8-H1 decision. P8-C3 covers manual 2D placement
in CircuForge for one exported RC design, with drag, rotation, save and reopen.
P8-C4 uses the same placement data for an orbitable 3D preview and labels missing
component geometry. Both tasks are pending. The current deliverable is the
updated roadmap. Automatic routing and manufacturing validation remain outside
the prototype.

## Restore a measured request in the desktop — 2026-11-26

P5-C8 is complete on `codex/desktop-reuse-measured-request` at `f28d898`.
**Use measured request** restores the typed request from the current result,
including an opened folder or ZIP. Applying it preserves the measurement and
does not run ngspice. Saving writes the exact JSON request. Editing a field uses
the existing form defaults. Requests outside desktop limits stay viewable and
are rejected before modifying the form.

`scripts/accept_phase5.py` passed from the frozen source with 560 core tests,
27 installed CLI/HTTP calls, 18 raw calls audited and nine JSON traces matched.
All 39 Python package files matched the archive, wheel and clean installation.
One source and three installed withdrawn GUI checks passed. The focused source
and installed fixtures each verified three real calls, including an exact
high-pass waveform replay with the original target miss. A separate installed
CLI call from the restored 0.4.7 ZIP request reproduced all 601 samples at a
measured cutoff of 2299.913312912917 Hz. The example passed even after moving
the test copy of the ZIP once it was open. The final proof is
`Automatic_Acceptance/desktop-reuse-measured-request-2026-11-26/final-proof.json`.
Two earlier supplemental harness attempts are preserved: the first used a
workspace path alias that failed during test-copy relocation, and the second
placed the CLI's global simulator option after the subcommand. The release
handoff below remains the packaged 0.4.7 build.

## CircuForge 0.4.7 Windows handoff — 2026-11-26

Local branch `codex/desktop-design-zip` packages `bb4d8e2` as 0.4.7. The
bundle includes **Open design ZIP…** and one measured design in ZIP and folder
form. The 560-test core suite and 27-call installed CLI/HTTP gate passed. Two
independent wheels matched, and the unpacked ZIP matched all 42 listed digests.
A clean install reopened the bundled design and matched its folder and a fresh
CLI replay. An upgrade from 0.4.6 reopened an earlier API ZIP and kept its
measured target miss. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Open a measured design ZIP — 2026-11-26

Local branch `codex/desktop-design-zip` at `efb84f0` adds **Open design ZIP…**
for desktop and CLI bundles and loopback API exports. It checks a bounded
archive snapshot, reconstructs measured gain and phase, and cleans up its
temporary workspace. **Open ZIP folder** targets the original archive's
containing folder. A rejected ZIP leaves the current result available.

The frozen archive passed 24 focused and 560 core tests with zero skips. An
initial focused run spanned a code edit and correctly failed provenance
checking. The fixed-snapshot rerun passed. The installation completed 27 real
CLI/HTTP calls. Withdrawn widget tests passed ZIP opening, requests and HTML
comparison. Three older archives with nine recorded calls reopened without
new simulator calls or modifications. The measured target miss was retained.
See [desktop usage](../docs/DESKTOP.md#reopen-a-measured-design) and
`Automatic_Acceptance/desktop-design-zip-2026-11-26/final-proof.json`.

## CircuForge 0.4.6 Windows handoff — 2026-11-26

Local branch `codex/desktop-saved-design` packages `408966a` as 0.4.6 with
**Open saved design…** and a complete measured low-pass example. The 556-test
core suite and 27-call installed CLI/HTTP gate passed. The independent wheels
and their 39 runtime files matched, and all 41 listed ZIP digests matched.
The clean install reopened the example and the upgrade from 0.4.5 reopened a
measured target miss. The chart matched the recorded waveform in both cases.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md) for the ZIP and evidence.

## Reopen measured desktop designs — 2026-11-26

Local branch `codex/desktop-saved-design` at `77b360b` adds **Open saved
design…**. It recreates the chart and metrics from a bounded temporary
snapshot of a complete measured folder. It retains a measured pass or miss,
leaves the current form available and preserves the previous chart if the
import fails. Current-build acceptance still checks matching provenance.

Seven focused and 556 core tests passed without skips. The isolated
installation completed 27 real CLI/HTTP calls. Both withdrawn widget tests
passed. Five archived desktop, CLI and extracted API folders reopened in the
installed app, auditing 11 recorded calls without new simulator calls.
Changed waveform and status data were rejected even when the manifest matched
the edited file. See [saved measurements](../docs/DESKTOP.md#reopen-a-measured-design)
and `Automatic_Acceptance/desktop-saved-design-2026-11-26/final-proof.json`.

## CircuForge 0.4.5 Windows handoff — 2026-11-25

Local branch `codex/desktop-request-files` packages `80a49ca` as 0.4.5.
The ZIP adds **Load request…**, **Save request…** and a compatible design
request sample alongside the saved comparison. The 553-test core suite and
27-call installed CLI/HTTP gate passed. The two independent wheels and all
39 runtime files matched. The clean install and the upgrade from 0.4.4
replayed saved requests from the desktop and CLI with identical waveforms.
The upgraded result retained the earlier measured miss. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md) for the ZIP and local launcher.

## Desktop design request files — 2026-11-25

Local branch `codex/desktop-request-files` at `6c77359` adds **Load request…**
and **Save request…** to the existing RC form. Both use the same typed JSON
contract as the CLI. A loaded request keeps its exact settings until a circuit
field is edited. Saving uses the same staged writer as comparison HTML and
protects any existing file. Loading invalid or unsupported data keeps the
previous valid form.

The 46 focused tests and 553 core tests passed without skips. The isolated
install completed 27 real CLI/HTTP calls. Withdrawn source and installed tests
each ran one real design using the loaded request. The installed CLI replayed
that request and reproduced the waveform exactly with one further call. The
edited request made one additional call and retained its measured target miss.
The withdrawn comparison checks also passed on source and installed code.
See [desktop request files](../docs/DESKTOP.md#load-and-save-design-requests)
and `Automatic_Acceptance/desktop-request-files-2026-11-25/final-proof.json`.
The 0.4.4 handoff below records its separately packaged source.

## CircuForge 0.4.4 Windows handoff — 2026-11-25

Local branch `codex/desktop-open-comparison` packages `6bb2b8e` as 0.4.4.
The ZIP includes the new **Open last report** action and a saved comparison
to try. The 549-test core suite and 27-call installed CLI/HTTP gate passed.
Two independent builds produced identical wheels, and the unpacked ZIP matched
all listed digests. A clean install and an upgrade from 0.4.3 passed withdrawn
checks for Unicode report paths and separate design-folder actions after a real
design. The companion launcher passed its check mode without opening a window.
See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

## Open the last comparison from the desktop — 2026-11-25

Local branch `codex/desktop-open-comparison` at `3bedb0a` adds **Open last
report** after a successful export. The action opens the current session's
last successful HTML by an explicit click. It keeps the previous report
available after a failed export and keeps the design results folder separate.
If the saved HTML is gone, the app reports its path and retires the action.

The 549-test core suite and 27-call installed CLI/HTTP gate passed. Two
withdrawn export tests independently accounted for eight raw ngspice calls
used to prepare comparisons and measured designs. The installed action check
recorded the Windows handler paths for two Unicode filenames, preserved the
last report through a new raw-audited design, and checked the macOS/Linux
command arguments on Windows. No external app opened. Installed design and
controlled failure/retry checks also passed. Evidence is in
`Automatic_Acceptance/desktop-open-comparison-2026-11-25/final-proof.json`.
See [desktop usage](../docs/DESKTOP.md). The 0.4.3 ZIP below records its own source.

## CircuForge 0.4.3 Windows handoff — 2026-11-25

Local branch `codex/atomic-comparison-export` packages `4c1031f` as 0.4.3.
The final ZIP passed both a clean desktop install and an upgrade from 0.4.2.
Two process-exit checks in the upgraded installation left the HTML name
available for retry. The clean install preserved a competing report and
recovered three actual calls for offline export. A normal desktop close
completed the saved report first. The 549-test core and 27-call installed
interface gate passed. See [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md) for the
digest and the tested companion launcher on this workstation.

## Staged comparison exports — 2026-11-25

Local branch `codex/atomic-comparison-export` at `6a77f48` closes a temporary
sibling before publishing the HTML name. In the Windows checks, two concurrent
writers left one complete report. Process exit during writing or before
publication left the destination available for retry. A normal desktop close
waited for publication. The installed test of a competing destination preserved
its existing contents and three fresh raw ngspice calls for offline replay.

The acceptance run passed 549 core tests without skips, 27 real installed
CLI/HTTP calls and both withdrawn desktop checks. Eight archived reports
covering 849 saved attempts replayed to the same HTML. Two preliminary checks
hit a Windows junction error in the restricted test environment. Retrying the
same junction paths outside that restriction passed. The hard-link code path
and unsupported-link fallback were exercised on Windows. Evidence is in
`Automatic_Acceptance/atomic-comparison-export-2026-11-25/final-proof.json`.
See [comparison report behavior](../docs/COMPARISON_REPORT.md).

## CircuForge 0.4.2 Windows handoff — 2026-11-25

Local branch `codex/comparison-write-recovery` packages `ae93fea` as 0.4.2.
It carries the comparison input diagnostics below and handles write and close
failures so a partial report does not prevent retry after cleanup. Two tests
reproduced the stale-output bug. Four focused cases covered write/close failure,
replacement before cleanup and two writers targeting the same name. The 547-test
core suite and 27-call installed CLI/HTTP gate passed. Both a clean install
from the final ZIP and an upgrade from 0.4.1 passed the same-name retry check.
Use the [local handoff notes](../docs/LOCAL_RELEASE.md) for the ZIP and evidence.

## Saved-comparison error diagnostics — 2026-11-25

Local branch `codex/comparison-export-diagnostics` at `85533ca` identifies the
comparison summary, method report or raw AC log that prevents export. The
desktop and CLI use the same messages. A failed audit leaves the output path
free so it can be reused after selecting a complete comparison.

Four regressions reproduced the errors before the change. Seventeen focused
tests, 543 core tests without skips, 27 real installed CLI/HTTP calls and
both withdrawn desktop checks passed. All 38 runtime files matched the
archived source, wheel and installation. Eight archived reports with 849
saved attempts rendered byte for byte without new simulator calls. A separate
historical recheck passed for 3,060 saved Phase 3 and 1,536 saved Phase 4 calls,
matching the recorded benchmark outcomes and tolerance-study trial rows.
Evidence is under `Automatic_Acceptance/comparison-diagnostics-2026-11-25`,
including `tested-build.json` and `historical-audit.json`. The 0.4.1 handoff
below identifies the separately packaged release source.

## CircuForge 0.4.1 Windows handoff — 2026-11-25

Local branch `codex/desktop-comparison-export` packages `f07c416` as 0.4.1
with a full sample for the desktop export action. Both a fresh install from the
final ZIP and an upgrade from 0.4.0 passed. The 539-test source suite and 27-call
installed CLI/HTTP gate passed again. Both installed environments matched the
same 38 runtime files, and two independent builds produced identical wheels.
The withdrawn desktop check reproduced three 0.4.0 and five historical Phase 2
comparison reports, and refused an altered sample before writing. See
[LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md) for the archive digest and evidence.

## Desktop comparison export — 2026-11-25

[PR #5](https://github.com/Omidf28/CircuForge/pull/5) merged v0.4.0 source into
`main` at `764163fab96aa4cd92ec376ee680d9080aa46c88`. The merged tree matches
the reviewed head `4d9519a9c6de9032b1bb9774beb807d56871e102`.

Local branch `codex/desktop-comparison-export` adds an **Export saved
comparison…** action to the desktop. It uses the existing audited renderer,
shares the single job slot and preserves the last measured design. The 0.4.0
Windows handoff remains tied to the source below.

Source `f73b82963484087bb8100608e678da9d8b336c9a` passed 539 core tests with
zero skips and 27 fresh installed CLI/HTTP calls (18 raw audited and nine
JSON matched). Separate source and installed withdrawn widget checks passed.
They audited eight fixture calls and generated byte-identical HTML with zero
report-generation simulator calls. The installed desktop design checks audited
three further calls and preserved the observed manual target miss. Verified
118 archived Python files and 38 matching source/wheel/installed runtime files.
See [desktop operation](../docs/DESKTOP.md#export-a-saved-comparison) and
the local `Automatic_Acceptance/desktop-compare-2026-11-25/milestone.json`.
These checks used withdrawn widgets, with no native input or pixel inspection.

## CircuForge 0.4.0 Windows handoff — 2026-11-25

Branch `codex/v0.4.0` starts from merged main `e022504`. It bundles
P5-C3 failure evidence consistency and the one-command HTML export. The
accepted runtime comes from `a1f170b` and identifies itself as 0.4.0.
The source suite passed 539 tests without skips, the installed CLI/HTTP
walkthrough passed 27 real calls, and a further 78 comparison calls exercised
pass, measured miss and unverified outcomes. Three saved HTML replays
matched byte for byte. The source, wheel and install share all 38 runtime
files, and a separate build produced an identical wheel. The local ZIP and
its exact digest are in [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md).

An independent install from that final ZIP verified all eight member
checksums, reproduced the comparison with three calls and passed one
withdrawn desktop call. See `Releases/v040/zip-install-proof.json`.

## Local 0.4.0rc1 candidate — 2026-11-24

Branch `codex/v0.4.0rc1` combines the P5-C3 comparison report and the PR #3
desktop failure feedback. The candidate from source `9bcc9d9` passed 531
tests without skips, 27 live CLI/loopback HTTP calls, three withdrawn desktop
calls, one real retry after a controlled failure, and six fresh comparison
calls. The installed renderer reproduced a historical 192-call comparison.
After packaging, a second installation from the final ZIP reproduced the
example report with three calls and passed a one-call withdrawn GUI check.
All 38 runtime files matched source, wheel and both installs.
Read [LOCAL_RELEASE.md](../docs/LOCAL_RELEASE.md) for the exact archive digest
and the recorded recovery from a dependency-download timeout.

## P5-C3 local baseline comparison report — 2026-11-24

The owner asked Codex to advance the roadmap in complete batches. The local
prototype on `codex/local-comparison-report` renders a standalone HTML report
from `compare` output with independently audited measurements, target misses,
failure reasons, and the actual calls used by each method.
Acceptance: 531 tests without skips, 771 historical raw calls audited,
five source/installed HTML replays matching byte for byte, and six fresh
installed comparison calls for success and failure. All 38 runtime Python
files match the source archive, wheel and installation. The report command
uses saved data only. See [COMPARISON_REPORT.md](../docs/COMPARISON_REPORT.md).

The separate verified desktop feedback fix was pushed and opened as
https://github.com/Omidf28/CircuForge/pull/3 (reviewed head `3a4bf9c`).
The experiment data, model allowances and published v0.3.1 bundle retain
their original scope.

## Accepted screen-independent compact maintenance — 2026-11-23

Current continuation 2026-11-23: owner needs the laptop screen and explicitly
requested work outside the computer-use overlay. No native input/capture or
visible test window is permitted now. Closed only our own visible test process.
Do not resume Sky/CUA without new explicit owner permission. New
scripts/check_desktop_background.py invokes our own widgets with root withdrawn
throughout; actual metrics/busy/invalid/stale states are checked without OS input.
Source low/high-pass passes and manual high-pass target miss passed (three real
calls); installed -I low-pass passed (one real call). Existing fresh installed
runtime passed 521 tests and 27 real CLI/HTTP calls. Runtime modules unchanged.

Screen-independent acceptance policy phase5-desktop-background-v1 requires the
four earlier actual layout checks plus independently audited withdrawn source/
installed records, not screenshots. Visual/pixel QA is explicitly not claimed.
P5-C7/v0.3.1 passed phase5-desktop-background-v1: **525 current core tests in
143.17s** (JUnit 143.159s), no failures/errors/skips; **four separate earlier Tk
layout checks** (single-window fixture 1.78s), **113 matching Python hashes** and
**37 source/wheel/installed package files**. Source/installed withdrawn widget
states and all raw exports were independently audited. The accepted packet has
31 operational calls (22 raw audited, nine JSON matched); the earlier visible
compact call is separately audited in prior-visible-call.json: 32 maintenance
calls including it, with test fixtures separate. No science scores pooled.

Accepted record: external desktop-compact-2026-11-22/background-2026-11-23/
final-acceptance/acceptance.json. Current tests/hash map, source/installed UI-state
records and real exports are in that background directory. Earlier layout checks
are under layout-checks-v2 and unchanged fresh runtime evidence under fresh-install.
Final/interface/actual wheel SHA-256 independently matched:
54ec774faf90a5b705a4911a4b37b69741e4f5e414e497dc2aabc5d937e0e191.
Package source fingerprint:
86ea43dd59f368cd286331d0e0df04a1c9c99c5ae2bc576342190b6e9856e143.

Owner's next continues the selected local GUI as P5-C7/v0.3.1. Actual native
resizing of the old 0.3.0 window reproduced its clipped Run action at minimum
height; before-clipped.jpg is retained under external desktop-compact-2026-11-22.
Settings now use a scrollable viewport; Run/progress stay pinned and result text
wraps with the available width. Four real Tk component checks passed at
1040x620, 1040x760 and 1280x900 plus scroll routing. These are internal component
construction/layout checks, not OS-input automation or fake science. Default
core pytest does not require a display; explicit tests/gui/layout_checks.py does.

An initial repeated-root component attempt hit a Tk initialization error; the
theme file existed and the app-like single-root resize fixture passed all four
checks. Failed evidence was retained. Native compact screenshot policy remains
separate and was not used to pretend the final background checks were pixel QA.
Electrical tolerance/budgets are unchanged. P5-C7 is done; docs/DESKTOP.md gives
screen-free commands and limits. Historical science/0.3.0 packets remain intact.
No model cycle, remote push, broad dashboard or PCB is authorized. Report this
completed maintenance, keep the laptop screen free and do not reopen native
automation without a new explicit owner request.

## Accepted owner-selected desktop — 2026-11-22

After completing the bounded MVP/maintenance, asked for a concrete next scope.
Owner selected «رابط گرافیکی محلی ساده (پیشنهاد من)». P5-C6 implements only that
local desktop on codex/local-desktop-ui, version 0.3.0: Tk form, explicit ohm/nF/
percent conversion, existing safe DesignRequest engine, background single-job
one-call simulation, circuit diagram, measured gain/phase, target/error/status
and unique persistent JSON/CSV/PNG/ZIP outputs. Core/API never require Tk;
API version metadata now follows the package version. Full comparison dashboard
P5-C3, providers, PCB and publication remain outside this selection.

P5-C6 passed phase5-simple-desktop-v1. **516 tests in 126.36s** (JUnit suite
126.335s), zero failures/errors/skips; all **111 current Python hashes** match.
All **37 package files** match source/wheel/fresh installation. Windows Computer
Use drove three actual source GUI runs: low/high-pass analytic passes and manual
high-pass target miss (1 kΩ/100 nF vs 2300 Hz measured 1591.654910 Hz, 30.7976%
target error). Busy/progress, stale-result labeling, invalid-input rejection and
normal close were observed; no owner UX review is claimed.

Fresh isolated installation passed 509 tests (156.02s) and the existing real
27-call CLI/HTTP walkthrough. The installed desktop was launched with Python -I
and its actual button produced one measured low-pass pass. Four GUI calls total
(three source, one installed) are separate from unit fixtures and the 27 API/CLI
calls. **31 total operational calls: 22 raw audited, nine JSON matched**; test
fixtures are separate. Final evidence root is external
Automatic_Acceptance/desktop-ui-2026-11-22, accepted record
**final-acceptance-v3/acceptance.json**. Current full-suite/hash map is under
current-checker-tests-v3; installation/509-test evidence remains under fresh-install.

Initial read-only desktop gate correctly blocked a capture-format mismatch:
Windows screenshot bytes are JPEG, while initial .png names/checker assumed
PNG. Original bytes/drafts and first-check-blocked.json are preserved. Native
byte-identical .jpg copies are under screenshots/. Checker now validates native
JPEG/PNG, dimensions, integrity and matching suffix. A second draft incorrectly
labeled a screenshot digest as the wheel hash due to a reused variable. Original
final-acceptance-v2 is superseded-invalid-provenance; v2-provenance-defect.json
documents it. Separate package-proof handling and ten gate tests now cover these
cases; do not use either draft as acceptance.
Only scripts/accept_desktop.py and its unit test changed after fresh installation;
all 37 runtime modules and installed source remain unchanged. Current 516-test
evidence and source map were used for the final audit alongside the still-matching
runtime installation. Recorded/fresh-install/actual wheel hashes independently
match: 41f32d78ae95f2a5b0b1e961f565a1237ec6f2dbae94de6061344874313de8a2.
Package source fingerprint:
7c983eed84135d5b4a64212dda568cfe4d5c84d7607013cee1280e11646588ae.

P5-C6 is done. Reproduction and exact checker arguments are in docs/DESKTOP.md.
The installed desktop remains available for local use; earlier v0.1/v0.2 records
and bundles stay historical. No model, remote push, deployment or broader
dashboard/PCB scope is implied. Report this completed owner-selected feature.

## Accepted remaining caller-path repairs — 2026-11-22

Owner's latest `next` continues bounded script maintenance as P7-C7. Phase
2/3/4/5/7 acceptance and the installed Phase 5 walkthrough also passed relative
paths across a child cwd boundary. Resolve their typed output/manifest/evidence/
source paths in the caller before starting children. Five filesystem/process
regressions reproduced missing JUnit first; new plus existing failure/skip
protections now pass (31 tests, 1.57s). Fixture audits deliberately raise a
blocked result, never substitute for successful science.

Actual full-suite/fresh-install CLI/HTTP verification and the direct installed
relative-source/output walkthrough passed `local-gate-caller-paths-v1` under
external Automatic_Acceptance/gate-caller-paths-2026-11-22. **480 tests in 136.87s
(pytest total; JUnit suite 133.576s), zero skips/errors/failures**. Fresh
`accept_phase5.py --output 'fresh install'` produced 27 actual interface calls;
the installed `-I` direct walkthrough with relative source `examples` and output
`relative walkthrough` produced 27 more. Total **54 calls, 36 raw CLI/ZIP audited,
18 JSON traces matched**. Each walkthrough retained two example passes and one
intentional target miss; server/temp cleanup passed. All 102 Python hashes stayed
unchanged, and 33 package files match source/wheel/fresh installed bytes.

P7-C7 is complete. Source fingerprint stays
68e902d97160e487ca29e1fa49806810d073aef1e749cd13c4b3de6c4c221cf3;
rebuilt wheel SHA 59fb63fdcb5d2ed36e78281b820c26c00713fa50e890a1da098d445f44be874f.
No Phase 2/3/4/6/7 scientific experiment or model cycle was reopened. Runtime
modules and old source-bound bundles are unchanged; no remote publication.
See docs/OPERATIONS.md for exact scope and artifacts. Report this bounded result.

## Accepted checker path regression — 2026-11-22

Owner's latest `next` continues bounded local maintenance as P7-C6. The analytic
acceptance script passed caller-relative output/manifest paths unchanged to
children running from ROOT, causing missing/misplaced evidence outside the
checkout. Three orchestration regressions reproduced it; resolving both paths
before any child execution fixes all three (0.69s). These tests use explicitly
labeled process fixtures, not simulated scientific acceptance.

A fresh full acceptance passed from external
Automatic_Acceptance/analytic-paths-2026-11-22 with relative manifest
inputs/physics-onecall-v1.json and relative output 'verified results': **475 tests
in 144.011s, zero failures/errors/skips, 101 unchanged Python hashes and 384
raw-audited real calls including exact numerical replay**. Child paths are
absolute in the caller directory. First/replay times 16.812/16.844s; each method
spent 48 calls/run and rejected 12 infeasible inputs at zero calls. Analytic
passed 42 free-domain/six fixed trials; classical methods passed six fixed and
retained 42 misses, as before. P7-C6 is complete.

Package modules and installed wheel are unchanged (33 files byte-matched); source
fingerprint stays 68e902d97160e487ca29e1fa49806810d073aef1e749cd13c4b3de6c4c221cf3.
Old 472-test/100-source acceptance and the 60b1ff9 bundle remain tied to their
original snapshot, not the new checker/test hashes. Original bundle checksum
was checked unchanged. No new install, model request, topology or publication
is claimed. See docs/ANALYTIC_RC.md; do not reopen consumed provider cycles.

## Current v0.2 local handoff — 2026-11-22

Owner's latest `next` continued the accepted local deliverable as P7-C5, without
expanding the physics/model scope. Packaged exact accepted commit
60b1ff9c31cfc3e99d294260b6dbfbbc44b2317a into external
Releases/CircuForge-0.2.0-local-60b1ff9-20261122-py312.zip: **704988 bytes**,
SHA-256 d2454298cec0709724d480610c02545979557b9c41ae2a551e37b0e6020350c6.
162 source files, 33 matching wheel/installed package files and all 100 accepted
source/script/test hashes checked. Eighteen outer members, CRC/safe paths/common
credential scan/byte comparisons passed; native PowerShell independently checked
the 17 checksummed members. Three quickstart blocks parse. Zero new tests,
simulations, model requests or uploads during packaging; original 472-test and
384-call acceptance remains tied to that exact snapshot, not a new experiment.

Includes wheel/constraints/source, analytic request, actual one-call CLI ZIP,
comparison plot/summaries, unmodified acceptance records and a Python 3.12 guide.
Raw full benchmark datasets stay separate. Original JUnit is retained outside
the bundle because scanner-test parameter names contain dummy credential
signatures; an explicitly labeled suite-count/hash summary is included instead.
The earlier preparation directories are preserved; use the final ZIP/hash above.
Historical v0.1 ZIP hash remains unchanged. See docs/LOCAL_RELEASE.md.
Current branch remains codex/physics-guided-rc; no new remote publication.

## Active post-MVP numerical follow-up — 2026-11-22

The latest `next` continues the previously recommended local physics-informed RC
improvement on codex/physics-guided-rc. P7-C4 is a separate bounded follow-up to
the accepted v0.1 MVP, not PCB or a new model/Freebuff cycle. Version 0.2.0 adds
analytic_rc to existing optimize/design/API paths, with one actual measured call
and preserved simulator/reference/target checks. Original compare/baseline runs
and datasets are unchanged. Prior 438-test/MVP evidence remains historical and
must not be relabeled as acceptance of this changed source.

Frozen examples/physics-onecall-v1.json hash-pins the 20-case normalized v2 source:
same domains/sweeps/targets/tolerances, derived one-call/five-second settings,
three seeds and four methods. Two actual runs used 384 benchmark calls under a
500-call combined cap; test fixtures are separate. The analytic method uses privileged
known physics and its seed repetitions are deterministic controls. No general
optimizer/hardware claim follows from a win. Full automatic acceptance passed:
472 tests in 142.587s, no skips/errors/failures, 100 unchanged Python source/test/
script hashes, all 384 raw calls audited and exact numerical replay. Per run each
method used 48 calls and rejected 12 infeasible requests at zero calls. Analytic
passed 42/42 free-domain plus 6/6 fixed-control trials; each classical method
passed only 6/6 fixed controls, preserving all 42 free-domain misses. Artifacts:
Automatic_Acceptance/physics-onecall-2026-11-22. Source fingerprint:
68e902d97160e487ca29e1fa49806810d073aef1e749cd13c4b3de6c4c221cf3.
Fresh isolated wheel CLI/HTTP verification also passed with three additional
actual calls (two raw audited, one JSON matched), identical installed source
fingerprint and 33 matching package files. The 2300-Hz example measured
2299.913312912917 Hz (0.00377% error), one call per interface, successful cleanup.
Wheel SHA bc572be74a244f14cddb96ac2dda607ce5c5805fc51e9001b0669e012218c295.
P7-C4 is done locally; do not push this new branch without publication scope.
The old v0.1 handoff bundle stays unchanged. No new model/Freebuff allowance or
P8/PCB/advanced expansion was started. See docs/ANALYTIC_RC.md.

## GitHub MVP synchronization — 2026-11-22

Owner requested «نمیخوای گیت هاب پروژه رو اپدیت کنی؟», authorizing the current
reviewed MVP update. Fetched refs; remote main was unchanged initial 20ef58f and
an ancestor of reviewed local head 4f4f91f. Scanned all 375 unpublished reachable
blobs across 28 commits (6069923 bytes), no common credential/path findings.
Verified all 93 code/test hashes still match the actual 438-test acceptance;
no tests, model calls or simulations were rerun for publication.

Published codex/local-mvp-handoff and opened
https://github.com/Omidf28/CircuForge/pull/1 into main. The resulting main merge
is tracked by that PR's GitHub record. Normal push/PR flow, no force-push or
remote overwrite. Source publication excludes raw artifacts, environments,
downloaded tools, credentials and model weights; the release ZIP stays local.
No deployment, new provider cycle, optional PCB or advanced-agent work is implied.
Earlier 'initial main only/local features' notes below describe their dated
milestones and are superseded by this explicitly requested publication.

## Local source/wheel/demo handoff — 2026-11-22

Owner requested `next` after local MVP acceptance, then asked for the recommended
direction. Prepared a reversible local handoff from clean accepted commit
`1ea9bd2`, without starting optional PCB/frontend/provider work. Bundle:
external Releases/CircuForge-local-mvp-1ea9bd2-20261122-py312.zip, **791661 bytes**,
SHA-256 538f18e0a93b8918fc7a0edbc071b026d54f2933e4dec97e9edb0b35fbf0807a.
It contains source ZIP, validated wheel, actual demo, tested constraints, original
acceptance/JUnit, quickstart and per-file manifests/checksums.

Verified 151 tracked archive files, all 93 accepted source/test hashes and all
31 wheel package files against source; no common credential signatures or
private/generated/unsafe archive paths. CRC and every outer member checked.
No new tests/simulations/model calls were needed for this unchanged accepted code;
438 tests remain the dated MVP acceptance. Python/ngspice/dependencies/raw datasets
are not bundled. See docs/LOCAL_RELEASE.md. No remote push/deployment.

Inspected installed NumPy/SciPy metadata: the tested pins require Python >=3.12.
Final quickstart explicitly targets Python 3.12 (tested 3.12.7); the generic
source >=3.11 declaration does not make these pins compatible with 3.11. Retained
the earlier draft, corrected guide/manifest in a separate final package and
verified all final checksums/ZIP members again without changing source/wheel bytes.

Historical recommendation, implemented later as P7-C4 above: improve ideal-RC numerical design with an explicit
physics-based proposal and real verification before adding a GUI, because many
free-domain baseline trials miss the original target tolerance. This is a
recommendation, not an implemented new method or a changed benchmark. Preserve
the existing experiments and define the next bounded comparison separately when
the owner selects that direction. P8/PCB and all consumed model/Freebuff cycles
remain unstarted/closed respectively.

## Local research MVP accepted — 2026-11-22

On codex/p7-captured-demo, P7-C3 and phase7-local-research-mvp-v1 passed:
**438 tests in 158.31s without skips**, accepted scientific/report/install evidence
and unchanged hashes for all 93 checked source/test files. Captured three actual
installed Python -I CLI examples: **nine real independently raw-audited SPICE
calls**, two example passes and one preserved target miss. Five annotated frames
form a **75-second looping GIF**, explicitly captured-output replay rather than
a live screen recording. Exact source/stdout/frame/GIF/claim checks passed.

Legacy P7-H1's engineering demo/claim verification is deferred as superseded by
tested automatic P7-C3. No completed human review or owner CV approval is claimed;
draft portfolio wording is unsubmitted and personal use remains the owner's choice.
The local MVP gate is accepted; P8/PCB/advanced agents remain unstarted, and no new
model/development-agent allowance, remote push or deployment is authorized.

Evidence: external Automatic_Acceptance/phase7-local-mvp-2026-11-22/{acceptance.json,
tests.xml,tests.log}; demo/transcripts/raw frames/draft claims are in
p7-captured-demo-2026-11-22. See docs/PHASE7.md for exact commands. The final gate
re-audited the nine demo calls rather than generating them again; full-suite
fixture calls are separate. Package fingerprint remains 0e320d6e4188c9b3a52b23a3da4f278d9103043b3c07e58f1159f305724a7796.
No code/tests changed during acceptance. Source/Git stay on C; artifact junction
is unchanged. GitHub visibility is public but only initial main is online; later
feature branches stay local pending separate owner push approval.

## Current scientific gate — 2026-11-22

Owner answered `next` to the explicit prepared two-request/120-second/two-SPICE
local-only supplement. Enabled that single packet, preserved the pre-run source
snapshot, then executed once: **two model requests, one real SPICE attempt,
62.656 seconds, 4608 reserved tokens, 256 known reported tokens, no unknown usage,
zero provider cost**. The low-pass observation was invalid; the high-pass candidate
exactly repeated R=560/C=6.8e-8 and measured 4179.600653363 Hz. Physics passed;
target failed by 81.72176754%. No source changes occurred during execution.

Independent phase6-local-supplemental-replay-v1 passed: four original matched
comparisons plus two separately authorized returned observations/one exact valid
candidate. Source hashes and original ledgers/deadline/unknown usage/misses remain
unchanged; original standalone policy remains blocked. No comparison rescoring or
model-efficacy claim. P6-C2 and the composite Phase 6 engineering gate accepted.
The supplement is now closed, no more requests; after-status showed no loaded
models. **29 targeted tests passed in 2.95s** after approval-lifecycle/report updates.
See docs/P6_REPLAY_SUPPLEMENT.md and external
Automatic_Acceptance/local-replay-supplement-2026-11-22/acceptance.json.

Research report now includes separate supplement evidence via --replay-supplement;
the checked-in report/summary was regenerated read-only. Final P7 still awaits
the demo/claims gate; P7-C3 is the next bounded automatic technical task. No human
CV review, remote push, deployment, PCB or new development-agent cycle is inferred.

## Earlier prepared replay supplement — historical pending state

Owner requested continued project work on 2026-11-22. Prepared
examples/local-replay-supplement-v1.json with inference_approved=false and no owner
response: only two original pilot replays, <=2 requests/4608 reserved tokens/
120 seconds/2 SPICE attempts, zero spend, pinned existing local llama3, CPU2/GPU0.
scripts/replay_local_trial.py has a smaller persistent budget and refuses pending
permission before any simulator/model access. scripts/audit_local_replay.py checks
saved replies/raw new traces and the immutable original source linkage; the runner
cannot accept its own scientific gate. Existing windows/timeout/counters and
comparison scoring are preserved. No live supplement has run.

Preparation: **364 unit tests passed in 19.33s**; after final unknown-usage and
envelope/deadline checks, **28 targeted replay/report tests passed in 2.14s**. A restricted
mock-HTTP unit attempt stalled in Windows asyncio setup; only its identified
test processes were stopped and it was rerun with local-socket permission.
No installed model or ngspice was used by those preparation tests. The resource
question was pending at that point; actual subsequent approval/execution is
recorded above. See docs/P6_REPLAY_SUPPLEMENT.md. P6/P7 were then blocked.

Report-format follow-up: normalized Matplotlib SVG trailing whitespace, checked
clean diffs and directly regenerated the chart from its saved summary. It matched
the versioned SVG exactly without model/simulator calls. Source/input data and
scientific results were unchanged.

## Current engineering/report milestone — 2026-11-22

On codex/p7-research-evidence, completed P7-C1 documentation and P7-C2 reporting
within their explicit P5/P3/P4 task prerequisites. The final P7 release remains
blocked on P6; no gate or expired resource policy was bypassed.

P7-C1: corrected the architecture's stale planned contracts to actual source,
added the implemented-flow diagram and local operation/API/troubleshooting guide.
Existing phase5-local-interface-v1 checker freshly passed **408 tests without
skips in 120.41s**, built a wheel, installed a new isolated environment and ran
CLI/real loopback HTTP under Python -I: **27 actual SPICE calls**, **18 raw CLI/ZIP
calls audited**, **nine JSON traces matched**, intentional target miss retained,
server stopped and temporary storage empty. Evidence:
external Automatic_Acceptance/p7-clean-install-2026-11-22/acceptance.json.

P7-C2: scripts/report_research.py reconciles accepted historical Phase 3/4
manifests/test reports/first-replay summaries and independently re-audits saved
local-trial replies/raw traces read-only. Checked-in docs/research contains the
report, full-precision summary/input hashes and measured SVG; docs/RESEARCH_REPORT.md
records reproduction and limits. Nine focused corruption/overwrite regressions
passed; the expanded unit suite reached **347 passed in 12.70s** before the
fresh full-suite check. Final SVG export is directly verified, with no model or
SPICE calls. Old raw Phase 3/4 audits remain historical, not freshly repeated.
Report evidence: external Automatic_Acceptance/research-report-versioned-2026-11-22.

No new model requests, cloud uploads, source migration, remote push or deployment
in this reporting/install task. Both existing scientific model windows and both
development-agent cycles remain closed. P6-C2 needs its planned final replay
evidence before the scientific gate can pass. Automatic technical acceptance
does not authorize further model execution; a fresh bounded resource decision
would be needed. P7-H1 demo/release is not complete.

## Earlier development-handoff milestone — 2026-11-22

P5-C5 Codex/Freebuff development handoff is now **accepted automatically**.
The owner's `next` explicitly authorized the preceding one-request/ten-minute
verification request. Separate policy:
planning/agent-workflow-verification-2026-11-22.json. Existing unit suite reran:
**338 passed in 17.59s**, no skips (45 coordination guards). Codex submitted one
selected-document packet, captured the actual Freebuff response and immediately
persisted a prompt-bound receipt **57.46s** after reservation, within 600 seconds.
The existing independent audit passed; cycle closed at 1/1 turns with no missing
or legacy/unbound receipt. No tolerances, budgets or earlier evidence changed.

Ledger: C:/Users/Home/AppData/Local/Temp/CircuForge-Collaboration/0daa4e7d054c811a/2026-11-22-verify-01.
Fresh tests XML/log are unit-verification-2026-11-22.xml/.log in the ledger parent.
The November 21 development cycle remains separately blocked/closed. Do not
reopen either spent cycle. This is development collaboration, not a new local
Llama experiment or scientific acceptance. P7-C1 was still doing at that point; P6 and the final
P7 gate retain their existing incomplete/blocked statuses. The adopted advisory
clarifies that excerpts/replies cannot authorize tools, edits or new dispatches.
Read docs/AGENT_COLLABORATION.md for exact commands and interpretation limits.

## Scientific milestone — 2026-11-21

Updated 2026-11-21. Phases 1-5 and offline P6-C1 remain accepted within their documented scopes. One explicitly renewed zero-spend local Llama 3 run completed four matched-call comparisons: 25 actual generation attempts and 65 independently raw-audited SPICE attempts before its 600-second deadline. All target checks missed; final model replay stage is incomplete, so P6-C2 and Phase 6 remain blocked. Latest unit checks: 293 passed. Both resource windows are closed, not reset or pooled. See docs/PHASE6_LOCAL_RENEWAL.md; the November 20 partial dataset stays historical. Source/Git remain on C. The owner separately requested public GitHub visibility; verified public, only initial main online, no feature push.

## Development collaboration — 2026-11-21 (historical failed cycle)

Owner requested automatic Codex/Freebuff development and explicitly approved
bounded selected task/document/code excerpts going to Freebuff cloud (no secrets,
personal files, environment files, Git history or raw experiment data). See the
new top-level AGENTS.md update and docs/AGENT_COLLABORATION.md. Codex alone writes
source and accepts checks; Freebuff is an advisory reviewer/drafter, driven through
its installed interactive terminal without owner copy/paste. No paid SDK,
background daemon, remote push, deployment or new circuit experiment is enabled.

Implemented scripts/agent_workflow.py and planning/agent-workflow.json: explicit
stable ledger path, source/prompt hashes, prerequisite and consent checks,
pre-dispatch persistent reservations, strict turn/time caps, serialized actions,
untrusted advisory receipts, stop accounting and independent handoff audit.
Final unit suite: **338 passed in 13.26s**, including 45 coordination regressions,
no skips; unit-checked.xml/unit-checked.log in the fixed ledger parent.
Two real Freebuff advisories were received, controls improved and README issues
corrected after rejecting unsupported advice. Original cycle used 2/3 turns and
is closed. Its final audit **blocked** because DOC-R1 was recorded 63 seconds
after the original 600-second deadline. Do not reset or silently rerun it.
At this milestone P5-C5 was blocked; P7-C1 is doing (documentation increment, not clean-install
acceptance). P6 and final P7 scientific gates retain their existing statuses.

Ledger: C:/Users/Home/AppData/Local/Temp/CircuForge-Collaboration/0daa4e7d054c811a/2026-11-21-docs-01.
The response captures are explicitly labeled terminal excerpts with TUI redraws,
not verbatim reconstructed model messages. The later explicitly approved
November 22 verification is separate, as documented above. Use this exact
ledger location when inspecting the original failed cycle.

## Historical completed milestones

- P0-C1: installable Python package, pytest, executable discovery/preflight, missing-binary behavior.
- P0-C2: real fixed-template low-pass sweep, exit 0, 601 AC samples; evidence/lowpass-2026-11-18/.
- P1-C1: typed SI specs for RC low/high-pass, explicit source/load, bounds/feasibility/resource limits, continuous value policy and rejection tests.
- P1-C2: isolated fixed-template subprocess adapter; startup files and shell disabled; timeout, logs, output guard, failure and real integration tests.
- P1-C3: complex AC response, magnitude/phase and half-power cutoff verified against analytic responses for four R/C fixtures per topology, with amplitude normalization.
- P0-H1/P0-H2/P1-H1: owner explicitly confirmed review and acceptance on 2026-11-19; scope and exact response are recorded in docs/DECISIONS.md.
- P2-C1/C2/C3: measured objective, constrained evaluation, seeded random/grid/SciPy, strict budgets/cache and per-call evidence. Full suite: 154 passed. See docs/PHASE2.md for the five-case equal-budget comparison, including target misses.
- P2-C4: fail-closed automatic acceptance under owner delegation; 170 full-suite tests passed without skips, 771 fresh calls checked against raw data/physics/accounting, with 3 design passes and 12 misses retained. See docs/AUTOMATIC_ACCEPTANCE.md.

- P3-C1/C2/C3: versioned curated manifest, normalized duplicate rejection, multi-seed equal-budget harness and fail-closed automatic replay/physics acceptance. See docs/PHASE3.md. V1's structural redundancy is documented and corrected in v2 without mixing results.

- P4-C1/C2/C3: typed independent uniform tolerances, separate training/holdout streams, matched-call nominal/robust measured objectives, empirical quantiles/pass rates and automatic raw/replay acceptance. See docs/PHASE4.md.

- P5-C1/C2/C4: shared typed design request/result, measured CLI/API engine, JSON/CSV/PNG/checksummed ZIP, bounded loopback-only HTTP and automatic fresh-install walkthrough. See docs/PHASE5.md. Optional P5-C3 is deferred per START_CODEX.md.

- P6-C1: offline provider-neutral proposal interface, explicit JSON candidate validation, bounded request/token/cost/rate/concurrency accounting, conservative unknown-usage handling and fail-closed task acceptance. See docs/PHASE6.md. The later local P6-C2 trial has partial data, not a completed ablation.

- P6-H1: actual owner decision «تأیید آزمایش فقط محلی با همین سقف‌ها», followed November 21 by `next` to an explicit fresh-run request with unchanged caps. Only existing pinned local llama3, zero provider cost, <=32 requests, <=73728 reserved tokens, <=600 seconds, two CPU threads/no GPU and <=80 SPICE attempts per authorized window. Both time windows have ended. Neither authorizes more inference, paid/cloud calls, downloads, push or deployment.

The starter's first-slice measured bisection remains separate from the generic Phase 2 random/grid/SciPy baselines. A local FastAPI service is included; frontend, advanced agents and PCB work remain deferred.

## Evidence

Exact commands, environment, corrected failure and implementation limits: docs/DEVELOPMENT.md. Newcomer setup: README.md.

Current P6-C1 evidence: external Automatic_Acceptance/p6-c1-2026-11-20/acceptance.json, tests.xml/tests.log and both topology reports/raw evaluations. Policy p6-c1-offline-contract-v1 passed **319 tests in 131.88 seconds**, no skips, plus **4 fresh independently audited SPICE calls**. See docs/PHASE6.md. Synthetic usage reports are not actual model-token or billing measurements.

Latest adapter/auditor verification: **293 unit tests passed in 12.78 seconds**,
with no real model or ngspice calls in that unit run. Renewed local-trial
integrity passed over **25 generation attempts/65 raw-audited SPICE attempts**.
Four matched-call trials completed; all target checks missed. One final replay
attempt timed out, second unrun, zero completed replay observations; overall
comparison acceptance remains blocked_incomplete. This is not a fresh full-suite
result replacing the historical 319-test P6-C1 acceptance. See
docs/PHASE6_LOCAL_RENEWAL.md for exact commands, external XML/log/raw evidence and
the separately preserved November 20 dataset.

Initial Phase 1 suite: **63 passed**; its final review suite reached **122 passed**. Phase 2 baseline implementation reached **154 passed** and its automatic gate **170 passed** with 771 fresh comparison calls. Phase 3 automatic acceptance has **198 passed**, no skips, plus **3060 fresh final-dataset calls** across two exact numerical replays. Phase 4 acceptance has **234 passed**, no skips, plus **1536 fresh real calls** across two exact numerical replays. Current Phase 5 acceptance has **279 passed**, no skips, with a fresh installed CLI/HTTP walkthrough: **27 actual calls**, **18 raw calls audited**, **9 JSON traces matched**. Commands and Phase 1 evidence are in docs/DEVELOPMENT.md; Phase 2 results are in docs/PHASE2.md and docs/AUTOMATIC_ACCEPTANCE.md.

- Low-pass measured 1591.487745916 Hz vs analytic 1591.549430919 Hz: 0.003876% error.
- High-pass measured 1591.612597494 Hz: 0.003969% error.
- Search target 2300 Hz reached 2300.380616684 Hz: 0.016549% error, 12 of 24 calls.
- Acceptance tolerance 0.1%; sweep 100 points/decade, 1 Hz–1 MHz. Genuine JSON/CSV/netlists/logs saved under evidence/.

## Review acceptance and next tasks

2026-11-21: owner answered `next` to the explicit request for one fresh local-only
trial with the same 32-request/600-second/80-SPICE/zero-provider-cost/two-CPU-thread
ceilings. The old allowance stays closed; the separate renewal packet is
examples/local-proposal-trial-renewal-2026-11-21.json, now closed after execution.
Its evidence is separate from the incomplete 2026-11-20 run. Owner also explicitly requested
public repository visibility; GitHub now reports public for Omidf28/CircuForge.
Only initial main 20ef58f is online; no feature branch was pushed. See
docs/VERSION_CONTROL.md. These are permission/visibility updates, not acceptance
of an unexecuted or incomplete comparison.

Current renewal: 25 generation attempts, 57600 reserved tokens, 3079 known
reported tokens plus one unknown-usage timeout, 65 independently raw-audited
SPICE attempts and four complete matched-call trials. Seventeen accepted
proposals/seven invalid candidates/one provider error are retained. No source
or numeric policy changed during execution. Final replay is incomplete; integrity
passes while overall acceptance remains blocked_incomplete. The earlier
7-request/15-SPICE trial remains historical in docs/PHASE6_LOCAL_RESULTS.md.
Neither allowance can be reused. A fresh bounded resource decision is needed
for further model execution; no manual technical review is required.

P0-H1, P0-H2 and P1-H1 are done based on the owner's explicit response «بازبینی کردم و Phase 1 را تأیید می‌کنم». Accepted defaults: ideal zero-ohm source, infinite load, ideal continuous components and 0.1% target tolerance. Four distinct R/C cases per topology are provided. This is owner acceptance, not a claim of independent second-person or hardware verification.

The latest owner instruction removes manual technical-review requirements. P2-C4, P3-C3, P4-C3 and P5-C4 automatic gates passed; legacy human technical tasks are deferred as superseded. Optional P5-C3 dashboard is deferred per START_CODEX.md. P6-C1 passed; P6-H1 authorized only the recorded bounded local-model windows. P6-C2 has complete matched-call comparison data but remains blocked because planned replay checks did not complete. Do not infer a new model time window, paid traffic, advanced tool agents, PCB, push or deployment approval. Public visibility is separately documented in docs/VERSION_CONTROL.md.

Initial simulator absence and package mirror issue were resolved with official portable ngspice and PyPI. No local simulator blocker remains. Linux is documented but unverified. Active source and Git history are in `C:/Users/Home/Documents/ChatGPT/Implement CircuForge`. Python output creation under Documents remains blocked in this managed session; ignored tools, execution evidence and the isolated test environment remain in the authorized visualization workspace. Source ZIP excludes tools/dependencies/build products and raw simulation data; install from README on other machines.

## Plan maintenance

Canonical sources: planning/context.json, planning/phase-tasks.json. Run python planning/render_plan.py for HTML/Markdown/JSON/CSV. Renderer now permits actual statuses and requires evidence for done tasks. Browser defaults to canonical status/evidence but keeps local overrides, which still require export for sharing.

## Milestone log

- 2026-11-21: owner answered `next` to a fresh local-only run under unchanged caps. On codex/p6-local-trial-renewal executed once with no continuation/source changes: **25 model attempts, 65 real SPICE attempts, four matched-call comparisons**. All target checks missed. Final replay timed out at the 600-second limit; second unrun. Independent raw/proposal/usage integrity passed; 57600 reserved tokens, 3079 known reported tokens and one unknown-usage request retained. **293 unit tests passed in 12.78 seconds**, no model/simulator calls in that unit run. Tightened replay audit to reject provider errors as completed checks; exported and visually checked descriptive CSV/PNG. P6-C2/full gate remain blocked, renewal packet closed. Earlier dataset remains separate. Owner also requested public repository visibility: GitHub readback public/private=false after common-credential scan of initial remote history; only main 20ef58f online, no new push. See docs/PHASE6_LOCAL_RENEWAL.md and docs/VERSION_CONTROL.md.

- 2026-11-18: read planning-only package, implemented offline core; simulator initially missing, integration visibly skipped.
- 2026-11-18: provisioned official ngspice-47, verified low-pass, fixed print-quantization monotonicity check; 51 tests passed; saved genuine demo evidence.
- 2026-11-18: added high-pass after low-pass passed, bounded measured search, replay/budget/CLI tests; 63 passed; updated task statuses/evidence and generated plans. Human reviews remain open.
- 2026-11-18: owner requested Git/private GitHub setup and continued Phase 1 work. Prepared main, Python/Node/credential/artifact ignores and a staged credential pre-commit check. Suite now has 71 passing tests, including 8 credential-scanner tests. GitHub CLI is not authenticated; repository creation/connection awaits owner sign-in. No push is authorized until explicit approval. No Phase 2 product code was added; next code changes use a codex/ feature branch.
- 2026-11-18: created initial commit `20ef58f` on main with the credential hook enabled. Continued Phase 1 on `codex/p1-pipeline-hardening`: persisted explicit metric-error evidence for unbracketed cutoffs and verified the entire returned AC frequency grid. Added actual noninteger-decade ngspice regression cases and synthetic grid-corruption tests. Latest suite: **78 passed**. GitHub sign-in/remote creation and explicit push approval remain pending; nothing has been pushed.
- 2026-11-18: GitHub login confirmed as Omidf28; created private https://github.com/Omidf28/CircuForge and connected origin. Verified `isPrivate: true` and empty remote refs with `git ls-remote origin`. Local Phase 1 hardening is committed as `a20044f` on its feature branch. Initial main commit `20ef58f` is ready for push; explicit owner push approval is still pending. No code has been pushed. Automated Phase 1 acceptance remains verified (78 tests); human electrical reviews remain open, and Phase 2 is not started.
- 2026-11-18: owner explicitly approved the initial push. `git push -u origin main` succeeded; verified remote main is `20ef58fe266cee5837ed27f24ce6b60d60951c78` and repository remains private. Only initial main was pushed; follow-up work on `codex/p1-pipeline-hardening` remains local. No force-push or remote overwrite. Git/GitHub setup is complete. Phase 1 numerical acceptance remains verified, with human electrical review tasks still open.
- 2026-11-18: imported complete local history into the previously empty active `Implement CircuForge` workspace; original copy retained. Created `codex/p1-search-failure-evidence`. Added structured partial-search failures and call accounting, with eleven controlled regression tests: **89 passed**. Repaired mojibake in generated development prose. Python output creation under Documents remains environment-blocked, so execution evidence/cache use the authorized visualization workspace. No feature branch push; human reviews and Phase 2 remain open.
- 2026-11-18: added version/command and zero-preflight-call failure evidence plus a genuine first-run/next-launch-failure regression. Built/installed the package in a fresh virtualenv with NumPy 2.5.5/Pydantic 2.14.3; installed CLI demos passed and full suite reached **97 passed**. Prepared and executed eight real electrical fixtures across four distinct cutoff scales per topology; all passed, maximum cutoff error 0.005891%. Human review packet is docs/PHASE1_REVIEW.md; raw evidence is in the visualization workspace's Phase1_Verification/fixtures. Human task statuses remain todo. No Phase 2 work, feature-branch push or remote overwrite.
- 2026-11-18: user selected Phase 1 review only. Reproduced a one-sample sweep validation gap with genuine ngspice, then on continuation fixed it by requiring at least two samples. Eight unit regressions and two genuine two-sample circuit integrations added; **107 passed**, no skips. The reported review finding is resolved. Human review tasks remain open, Phase 2 is not started and no feature branch is pushed.
- 2026-11-18: reproduced and corrected tolerance-blind target feasibility. Fixed and varying component bounds now accept a target when achievable and accepted cutoff intervals intersect, including touching boundaries. Eleven unit cases and four genuine low/high-pass direct/search CLI cases added; **122 passed**, no skips. Rounded fixed-component example provided. Human reviews remain open and Phase 2/push remain unstarted.
- 2026-11-19: reconciled the Phase 1 technical review and acceptance evidence. The minimum-sample finding is resolved by `f9cb8c4`, and tolerance-aware feasibility by `8fa2d1b`. Last executed suite remains 122 passed; it was not rerun for this documentation-only review. Corrected the current source/output locations in this handoff. P0-H1/P0-H2/P1-H1 still require actual human review; Phase 2 remains deferred under the owner's review-only instruction.
- 2026-11-19: owner explicitly stated that the Phase 1 circuit/result review was completed and approved. Recorded the exact response in docs/DECISIONS.md; marked P0-H1/P0-H2/P1-H1 done with evidence and P0/P1 gates passed. No runtime change or new test run. Phase 2 and feature-branch pushes remain outside this approval.
- 2026-11-19: subsequent owner instruction next continued the roadmap into local Phase 2 on codex/p2-baselines. Completed objective/budget/cache evaluation, random/grid/SciPy and optimize/compare CLI. Full suite: **154 passed**, no skips. Five real seed-42 comparisons matched actual method budgets (64 on four free domains, 1 on fixed), 771 total AC calls. All measurements verified but free-case designs missed 0.1%; fixed case passed. Raw outputs: visualization workspace Phase2_Verification/seed-42. P2-H1 pending, Phase 3 untouched, no push.
- 2026-11-19: technical Phase 2 review checked objective/cache/budget paths and reports. No additional blocking defect was identified in reviewed paths. Five analytically constructed diagnostic candidates were independently simulated and all passed the original 0.1% tolerance, establishing target reachability for these cases. Their five calls are separate from the unchanged 771-call baseline comparison. Review packet: docs/PHASE2_REVIEW.md; raw diagnostics: external Phase2_Verification/diagnostics-2026-11-19. Runtime code unchanged, no full test rerun; last suite remains 154 passed. P2-H1 owner decision, Phase 3 and push remain pending.
- 2026-11-19: owner instructed that manual review should not be needed. Added scripts/accept_phase2.py and a versioned fail-closed raw-evidence/physics/budget audit, with corrupt-data and failed/skipped-test regressions. Executed complete acceptance: **170 tests passed**, no skips; **771 fresh comparison calls audited**, 3 target passes/12 misses preserved. Marked P2-C4 done and P2 gate passed automatically; P2-H1 deferred as superseded, without inventing human review. Updated AGENTS.md with the delegation. No Phase 3 or push; no old evidence overwritten.

- 2026-11-19: completed local Phase 3 on codex/p3-reproducible-benchmarks. Initial v1 numerical run passed, then a structural check found three scale-equivalent pairs; preserved it as superseded evidence and added normalized-duplicate regression checks. V2 bounds were frozen before rerunning unchanged seeds/budgets/thresholds. Final gate phase3-reproducibility-v2 passed: **198 tests without skips; 20 cases, 3 seeds, 180 trials/1530 calls per run; 3060 audited calls including exact replay**. Per run 18 fixed-control passes, 126 free-domain misses, 36 expected infeasible rejections and zero simulation failures. Built/installed the package and independently checked 13 existing call artifacts using Python -I, without new SPICE calls. P3-C1/C2/C3 done, P3-H1 deferred/superseded automatically; Phase 4 and push remain unstarted. Evidence: external Automatic_Acceptance/phase3-v2-2026-11-19; details/commands in docs/PHASE3.md.

- 2026-11-19: completed local Phase 4 on codex/p4-tolerance-robustness. Prespecified independent uniform R +/-1% and C +/-5%, two RC cases, seeds 7/42 and unchanged 0.1% target tolerance. **234 tests without skips; 768 calls/run and 1536 raw calls audited including exact replay**. Each method used 64 training +32 holdout calls per trial; robust search had fewer nominal proposals because perturbations were charged. Robust q95 improved in one pair and worsened in three; every selected nominal design missed target, and both methods had 3/128 descriptive holdout passes. No general robustness or hardware-yield claim. Plot/report and automatic replacement P4-C3 verified; installed package independently audited one existing 96-call trial with zero new SPICE calls. Corrected legacy UTF-8 prose in the handoff/Phase 3 report. Phase 5 and push remain unstarted. Evidence: external Automatic_Acceptance/phase4-final-2026-11-19; details/commands in docs/PHASE4.md.

- Final verification: removed extra EOF whitespace, reran the entire 234-test/1536-call acceptance against the final source fingerprint and rebuilt/checked the installed package. Final evidence is Automatic_Acceptance/phase4-final-2026-11-19; the earlier run is retained separately without pooling scores. No numerical configuration or outcomes changed.

- 2026-11-19: completed local P5-C1/C2/C4 on codex/p5-local-cli-api. Shared typed design CLI/API exports measured JSON/CSV/PNG and checksum-linked ZIP, preserves target misses/failures, enforces local/body/compute/concurrency guards and removes API temporary artifacts. **279 tests without skips**; built a source-byte-preserving wheel and installed it into a fresh isolated environment with pinned tested top-level dependencies. Python -I CLI and actual loopback HTTP agree: **27 calls total, 18 raw CLI/ZIP calls audited, nine JSON traces matched**, two passing reference examples/one preserved target miss per interface. Server stopped and scratch directory empty. P5-H1 superseded automatically; optional P5-C3 deferred as no frontend is authorized/needed for this gate. Sandbox Windows asyncio socketpair initially blocked; traceback identified the environment limit and local-socket tool permission resolved it. Evidence: external Automatic_Acceptance/phase5-2026-11-19; full commands/install paths/outcomes in docs/PHASE5.md. Phase 6, spending, deployment and push remain unstarted.

- 2026-11-20: resumed source development on C after project migration was canceled. On codex/p6-offline-proposal-contract, completed only P6-C1: typed offline provider contract, explicit bounded JSON candidates and conservative request/token/cost/rate/concurrency accounting. Automatic p6-c1-offline-contract-v1 passed **319 tests in 131.88 seconds without skips** plus **four freshly raw-audited real SPICE calls**. Eight fixed offline requests retained two topology rejections, two duplicate cache hits, two reference passes and two deliberate misses. No actual LLM/provider calls, paid traffic or model efficacy claim. P6-C2 is blocked/unrun with explicit P6-H1 permission dependency, and the Phase 6 gate remains pending. Evidence: external Automatic_Acceptance/p6-c1-2026-11-20; see docs/PHASE6.md. Source/Git stay on C; ancillary artifacts retain their existing C-path junction to D. No migration cleanup, deployment or remote push was performed in this coding task.

- 2026-11-20: prepared zero-spend local proposal in a4808d4, then owner explicitly approved the existing pinned llama3 trial with 32-request/73728-reserved-token/600-second/80-SPICE ceilings and two CPU threads. On codex/p6-local-ollama-trial implemented optional HTTPX loopback adapter, persistent global counters, bounded controller and independent auditor. First out-of-bounds pilot was retained across one explicit controller continuation without resetting counters/deadline; five conservative seconds were added to elapsed accounting. The original window ended after **7 model requests/15 actual SPICE attempts**, with one unknown-usage timeout. **289 unit tests passed in 9.90 seconds**; independent final audit passed all 15 raw responses and the usage/proposal ledger. Zero target passes and zero complete matched-call trials; P6-C2 and Phase 6 remain blocked, no efficacy conclusion. Recorded source epochs/final execution snapshot, closed the spent allowance and confirmed no loaded Ollama models afterward. No paid/cloud traffic, download, advanced tool agent, migration cleanup, push or deployment. Evidence: external Automatic_Acceptance/local-llama3-trial-2026-11-20; details in docs/PHASE6_LOCAL_RESULTS.md.
