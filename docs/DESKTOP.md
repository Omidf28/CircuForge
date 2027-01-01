# Simple local desktop

## Live breadboard controls in 0.5.53

Open **Examples → NE555 LED flasher → Test → 3D breadboard**.
Select **Current** and click A20 to see LED current, then choose **Live**.
Controls work in both the angled and top views.

* Drag the W1 dial horizontally. Each two display pixels change the
  setting by one percentage point. Pause for 180 ms to request an
  ngspice preview. Release to keep the new value as one undoable edit.
  Esc or losing focus cancels a drag. At 40% the reference flashes at
  1.310 Hz. Drag 50 pixels right to reach 65% and about 0.901 Hz.
* Click S1 to open or close it. Opening it disables the flasher.
  Click again to restart it. The switch setting persists in the draft.
* Hold B1 to press it. Wait for **Preview** and **OFF**. Releasing
  restores the saved button setting and the previous measurement.
  The momentary press never enters the undo history or autosave.

These measurements use separate transient runs from initial conditions.
Each timer run covers four seconds. Pausing a drag requests the latest
setting, and late results from superseded settings are ignored. The
panel can reuse a completed preview on release. The simulation worker
handles one job at a time. Unfinished circuits can be edited before
simulation. **Apply to schematic** remains a separate action.

## Breadboard recovery in 0.5.52

1. Finish an edit in **Test → 3D breadboard**. **Autosaved** means the
   local project library committed it. This works before applying the
   board to the schematic, even with empty or incomplete drawings.
   Choose **Set value** to commit typed values. Connect both endpoints
   to finish a jumper.
2. After an interruption, open **Projects & recovery**. Select the project
   and version, then **Resume breadboard**. Alternatively choose **Recover
   draft** and return to **Test → 3D breadboard**. Earlier versions open
   independently and further edits start a copy.
3. Check the placement, wiring, colors, probe contacts, camera angles,
   undo/redo cursor and last valid measurement. Replaying saved data does
   not start ngspice. Run it again to check the current circuit.

An interrupted write leaves the previous committed version available.
If **Save failed · retry** appears, check free space and click that button.
Save a portable copy if the local library remains unavailable. A damaged
trace can be recalculated. If the draft itself is unreadable, the schematic
remains available and you can select an earlier version.

The last 50 automatic revisions per project share the existing retention
limit with schematic edits. Each board retains up to 100 undo/redo edits.
Use a named checkpoint for a milestone. Library backups include these
drafts. Autosave leaves the original .cforge file untouched.

## Breadboard projects in 0.5.51

**Test → 3D breadboard → Top** opens the saved draft when available.
Otherwise CircuForge lays out the current schematic. An empty schematic
opens an empty board. To start over on a populated board, click **Blank
board**. Undo restores the previous layout. The underlying schematic
stays unchanged until you choose **Apply to schematic**.

### Build a flasher

1. Follow the [socket list](../examples/breadboard-flasher.json) in order.
   The first list gives reference, first lead and value. Choose **Signal
   ports J1 → Place part** and click G19. Place the supply at D30.
   Place pin 1 of the NE555 at F14. Its eight leads straddle the gap.
2. Choose the part type and set the value before clicking **Place part**.
   Use 10k for R1 at H22 and R2 at D23. Complete all 15 parts in order.
   Each click assigns the next available reference. To edit a placed
   part, select its reference at the end of the same list and use
   **Set value** or **Remove part**. Removing a part unplugs its jumpers.
   To change between a diode and an LED adapter, remove and replace it.
3. In **Wire** mode, each jumper entry gives two sockets and a color.
   Select Red and connect +6 to A14. Finish the remaining 25 jumpers.
   The first contact on a rail is numbered 1. Strips with no component
   lead cannot serve as intermediate junctions. Each strip takes one lead.
4. **Run ngspice** should show about 1.31 Hz with W1 at 40%, S1 closed
   and B1 released. Choose **Current** and click A20 for LED current.
   Choose **V+** and click J16 for the output relative to ground.

### Save and resume

**Save .cforge** or the editor's **Save portable project** writes both
the schematic and an independent board, including unfinished wiring.
Choose a new filename. Open that file and return to **Test → 3D
breadboard**. The same terminal locations, jumper endpoints and colors,
component values, viewing angles, probes and up to 100 undo/redo edits
return. A saved measurement replays locally. Run ngspice to recalculate.
Editing the circuit clears the old capture. Saving never runs a simulator.

**Apply to schematic** transfers complete, validated parts and wires in
one schematic edit and invalidates changed copper routing. If the schematic
changed during editing, **From schematic** reloads it. Breadboard Undo
can recover the previous draft. Closing just the board keeps it available
in the editor. Version 0.5.51 needs a portable file across sessions.
Local autosave includes the board from 0.5.52. Drawing JSON omits it.
Files without breadboards retain the earlier format. Open files containing
the new fields in version 0.5.51 or newer.

## Breadboard tools in 0.5.50

Choose **Examples → NE555 LED flasher → Test → 3D breadboard → Top**.
Start with the default placement for these socket numbers.

1. Choose **Move** and drag R1 from G22 to H22. Green markers show a
   valid drop. Red markers warn of conflicts. Jumpers follow the part's
   connected strips. Slide the timer along the center gap.
2. Choose **Wire**. Right-click A29 (A30 from 0.5.51) to unplug the positive jumper.
   Click +6 then A14. Right-click J21 and connect −6 to J14.
   Every upper rail contact shares P1.1 (+5 V in this example).
   Every lower rail contact shares J1.3 (ground). The positive rail
   needs P1. These ideal rails have no breaks. Check any physical board
   separately.
3. Select the J26–A20 jumper and set **Wire color** to Green.
   The next jumper uses that color too. Undo and redo cover both
   moves and color edits within the 100-step breadboard history.
4. Run ngspice. Choose **V+** and click J16 for timer output relative
   to ground. Use **V−** to choose a different reference. Try +6 as
   the positive probe to check the steady 5 V supply.
5. Choose **Current** and click A20 for current entering LED pin D1.1.
   The reading belongs to the component terminal on the strip. It
   cannot isolate current in an individual jumper. Move over the trace
   to inspect samples. The meter reports mean, RMS and peak-to-peak
   values for the capture. Switching probes reuses the same simulation.
   **Clear probes** returns to wiring mode.

The default four-second capture gave 3.799 V RMS at J16 and 2.392 mA
RMS at A20. In 0.5.50 only **Apply wiring** followed by a project save keeps
electrical changes. Socket choices, positions, colors, probe selections
and breadboard history stay in the open window.

## Breadboard in 0.5.49

Open **Examples → NE555 LED flasher → Test → 3D breadboard**.
Use **Top** to wire from above or **3D** for an angled view. Hover
over a socket to see its pin, value and availability. Each numbered
column contains two independent terminal strips. A–E share one connection
and F–J share another. The timer bridges the gap, with pin 1 at F14.

1. Choose **Run ngspice**. W1 starts at 40% and D1 blinks at 1.310 Hz.
2. Right-click the jumper end at A20. The open D1.1 terminal prevents
   simulation. Click A20 and J26 or drag between them. Run again.
3. To try a slower blink without turning W1, remove A24–A2, A3–A4 and
   B4–J15. Add A24–A4, A3–A2 and B2–J15. Run again. The opposite
   end of the potentiometer now sets the resistance, giving 0.961 Hz.
4. **Apply wiring** copies the valid connections to the schematic as one
   undoable edit. Save the project to keep them. Changes to wiring clear
   existing PCB routing. Close the window to discard unapplied work.

Select a jumper from the list to highlight it and use **Delete** to
unplug it. **Esc** drops a pending endpoint. **Clear wires** lets you
start with the same components and no jumpers. The breadboard has its own
100-step undo and redo history. If you change the underlying schematic,
reopen the breadboard before applying edits.

### Scope

Add parts in the schematic editor. Placement on this 300-socket board
is automatic. Supported adapters cover J1, P1, R, C, diodes including
LEDs, W, S, B and one DIP-8 NE555. The board needs space for each
adapter and a free socket for every jumper endpoint. Wire between
populated strips. Unused columns cannot act as intermediate junctions.
Version 0.5.49 predates the separate supply rails. R and C use virtual carriers.

The simulator uses the typed schematic, with ideal connections and no
breadboard parasitics. Timer captures restart with a four-second window.
Other circuits use the generator settings. The temporary result drives
the lamp and readout. To save new instrument traces, apply the wiring
and use the schematic instruments. A reopened project recreates socket
locations from the saved pin pairs. Exact jumper shapes, individual
socket choices and breadboard history stay local to the window.

## Live dial preview in 0.5.48

In the 3D flasher, drag W1 horizontally and pause for 180 ms without
releasing the mouse. The shared worker starts a fresh transient once free.
Moving again replaces the pending value. Only the latest requested trace
can update the LED. Each run starts with a fresh oscillator state.

* Release to keep one edit in History. If the matching preview is ready
  or running, the editor reuses it. A quick drag with no preview runs on release.
* Press **Esc** while holding the dial to restore its starting value and
  any previously displayed trace. A cancelled job can finish in the background.
* Preview files are temporary. Saved projects retain the committed capture.
  Choose **Run** after release to retain raw results in the results folder.

Both **3D assembly** and **Test → Live controls** measure the first LED.
**On** is the median time above 0.1 mA. **Duty** is the median percentage
of each period above that threshold. Crossings use linear interpolation
on the actual sample times. The first interval and incomplete cycles are
excluded. With fewer than three rising edges, the panel omits both numbers.
**Peak** includes startup and reports the highest forward current.

| W1 | Frequency | On | Duty | Peak |
| --- | ---: | ---: | ---: | ---: |
| 0% | 4.803 Hz | 138.7 ms | 66.6% | 3.14 mA |
| 40% | 1.310 Hz | 416.2 ms | 54.5% | 3.14 mA |
| 100% | 0.627 Hz | 832.3 ms | 52.1% | 3.14 mA |

## Interactive 3D flasher in 0.5.47

Open **Examples → NE555 LED flasher**, then **PCB / 3D → 3D assembly**.
Choose **Run** for a new four-second trace. Previously captured results
play when opening a saved project. Use **Top** for easier picking.

* Drag the blue W1 dial horizontally. The gold pointer follows the mouse
  over 300°. Release to apply one edit. Two horizontal
  pixels change the wiper by one percentage point. Left speeds up D1.
* Click S1 to toggle the slide switch. The open position holds RESET low.
* Hold the red B1 pushbutton for RESET. Release to restart if S1 is closed.
  Allow the capture to finish while holding to measure the off state.
* Drag elsewhere to orbit. The underside and parts blocking the view
  prevent accidental clicks through the assembly.

Wiper and switch edits preserve the existing copper and support Undo.
A button press is temporary. Each new capture restarts the oscillator.
The readout measures blink frequency from LED current. Frame rate depends
on the host, so use the readout for timing.

| Ref | Generic through-hole pattern | Pin order |
| --- | --- | --- |
| T1 | DIP-8, 7.62 mm row spacing, 2.54 mm pitch | GND, TRIG, OUT, RESET, CV, THR, DIS, VCC |
| W1 | 100 kΩ linear trimmer, three inline pads at 2.54 mm pitch | A, wiper, B |
| S1 | Two-terminal SPST slide, 5.08 mm pitch | 1, 2 |
| B1 | Two-terminal normally open button, 5.08 mm pitch | 1, 2 |

Each uses 1.7 mm pads with 1 mm holes. The generated component meshes
and controls are local to CircuForge. KiCad receives the footprints,
nets and any routed copper. Check a real part's dimensions and pinout
before ordering a board, particularly for four-legged tactile switches
and trimmers with staggered pins.

## NE555 LED flasher in 0.5.46

Open **Examples → NE555 LED flasher** in the schematic editor, then
**Test → Live controls**. Start at 40% and watch the red LED beside
the voltage trace and on the schematic. The first pulse lasts longer
while the timing capacitor charges from its initial state.

| Control | Try this | Expected result |
| --- | --- | --- |
| W1 | Drag left to 0%, then right to 100% | Blink rate changes from about 4.8 Hz to 0.63 Hz |
| S1 | Clear **Switch closed** | RESET goes low and the LED stays dark |
| B1 | With S1 closed, hold the button or press Space while focused | The LED goes dark until release |

The wiper and switch update the drawing. A held button temporarily overrides
the drawing for that capture. Save the project with **B1 released** to
reproduce the idle state. Reopen the panel after editing the drawing.

The panel waits 180 ms after slider movement and uses the shared worker
for a fresh four-second capture with a timer present. Capacitor charge
and oscillator phase restart on each run. Playback follows elapsed time,
looping complete pulses when available. The first LED's 0.1 mA crossings
set the displayed rate. Three rising edges are needed to discard startup.
For slow circuits with too few edges, use **Transient** and set a longer
capture via the generator. Its default millisecond window is too short
for this example. With no LED, the panel measures OUT at 2.5 V.

### Electrical assumptions

T1 uses GND, TRIG, OUT, RESET, CV, THR, DIS, VCC in pin order.
Connect GND to J1.3 and VCC to P1 (+5 V). The educational model uses
a 5 kΩ / 10 kΩ divider, thresholds CV/2 and CV, a hysteretic latch,
a 0.7 V reset threshold and 5 Ω switches for OUT and DIS. It omits
vendor timing, output saturation, current limiting and temperature effects.
W is a linear 100 kΩ track with 1 Ω minimum end resistance. S and B
use 1 Ω closed and 1 GΩ open. These parts support transient and meter
simulation. Their thermal behavior is uncalibrated. The PCB footprints
listed above are available starting with 0.5.47.

R1 is 10 kΩ. R2 adds 10 kΩ in series with the wiper and C1 is 10 µF.
Estimate the steady period as `ln(2) × (R1 + 2 × (R2 + Rw)) × C1`.
The 100 MΩ R6 couples VIN weakly to RESET to retain the input port.
The generator sets the capture window. The RC network sets the blink rate.

## Powered op amps in 0.5.45

Choose **Examples → 5 V buffer**. The example connects the output to
the inverting input and drives a 10 kΩ load. The non-inverting input
receives VIN. Connect the supply return to J1.3 and supply +5 V at P1.

1. Select U1 in **Draw**, choose **Op amp DIP-8** or **Op amp SOIC-8**
   and press **Apply**. Changing the package clears the old copper.
2. In **Test**, use **Transient** with a 1 kHz sine, 4 V peak and 2.5 V
   offset to see clipping. This is a simulation stress case. Keep physical
   inputs within the chosen device's specified limits.
3. Use **Meter** to probe the supply current at U1.5. The probe IDs use
   schematic terminal order. The physical pad numbers differ.
4. Choose **PCB / 3D → Autoroute · 45°** and open **3D assembly**.
   The dot identifies pad 1. Save a portable project to keep measurements
   and copper. KiCad exports include pads, pin-one mark, nets and copper.
   The 3D meshes are drawn within CircuForge.

| Terminal | Probe | Physical pad |
|---|---|---|
| Non-inverting input | U1.1 | 3 |
| Inverting input | U1.2 | 2 |
| Output | U1.3 | 6 |
| V− (GND) | U1.4 | 4 |
| V+ (+5 V) | U1.5 | 7 |
| Unconnected | — | 1, 5, 8 |

The teaching DIP uses 2.54 mm pitch, 7.62 mm row spacing and 1 mm holes.
The SOIC uses 1.27 mm pitch and 1.5 × 0.6 mm pads. Check pin functions,
dimensions, operating limits and required external components against the
actual part datasheet before fabrication.

AC assumes linear operation, 100 dB open-loop DC gain and a 10 Hz pole.
With P1 present, AC requires that it feed only amplifier V+ terminals.
Transient and Meter clamp the output to the rails and account for sourced
and sunk load current. This idealized model omits quiescent current,
output resistance, current limiting and common-mode limits. It cannot
predict device heating. The original **Op amp ×10** example retains its
three-terminal model. To convert it, select a package, add P1 and wire
both supply terminals. To remove a package, first reset any manual
placement with **Follow schematic** and disconnect its supply wires.

## Radial inductors in 0.5.44

Open **Examples → RL low-pass** or load [the placed drawing](../examples/radial-rl.json).
Run **Simulate AC**. With an ideal source, no external load, 10 mH in series
and 1 kΩ to ground, the expected cutoff is R/(2πL), about 15.915 kHz.
For a time-domain check, choose **Pulse** and run **Meter**. Probe L1.1.
The winding current rises toward 5 mA with a 10 µs time constant.

Open **PCB / 3D**. Select L1, adjust its position and rotate it.
Run **Autoroute · 45°** and open **3D assembly**. The square pad is pin 1.
In the example this is VIN. The opposite pad connects to VOUT. The two
pins are nonpolar. Save a portable project to retain the copper and
measurements. The JSON drawing stores the placement only.

| Teaching package | Dimensions |
|---|---|
| Body | 8 mm diameter, top 8.2 mm above the board |
| Pads | 5.08 mm pitch, 1.7 mm copper, 1 mm plated holes |
| Courtyard | 9 × 9 mm |

The illustrated turns stay the same when the inductance changes.
The ideal simulation omits winding resistance, saturation and parasitics.
Check the chosen part's datasheet before fabrication. The mesh is local
to CircuForge. KiCad receives the editable footprint, nets and copper.

## Semiconductor boards in 0.5.43

1. Choose **Examples → Alternating LEDs**. Run **Test → Transient**.
2. Open **PCB / 3D**. Drag a part or edit its position and use **Rotate 90°**.
   The square pad is pin 1. Selecting a device shows its terminal names and nets.
   Changes to placement clear the copper. Run **Autoroute** after the last move.
3. Open **3D assembly**. With the scope open, pause or seek there.
   At 0.25 ms D1 is red, at 0.75 ms D2 is blue. Both are dark at 1 ms.
   Closing the scope while viewing the assembly leaves the board paused
   at the same instant. Press **Play** to continue on the board.
4. Save a portable project with the capture to replay offline in 0.5.43 or later.
   If you changed a component value or rewired the circuit, run Transient again.
   Playback uses the last matching capture, including its generator settings.
   It uses the same 0.1 mA forward-current threshold as the schematic.

### Through-hole teaching footprints

| Part | Pins in numerical order | Pitch | Assembly cue |
|---|---|---|---|
| Silicon, Schottky, both Zeners | A, K | 7.62 mm | Band at K |
| Six LED colors | A, K | 2.54 mm | 5 mm dome, flat rim at K |
| NPN, PNP | C, B, E | 2.54 mm | Rounded case with pin 1 dot |
| NMOS, PMOS | D, G, S | 2.54 mm | Vertical tab and pin 1 dot |
| P1 | +5 V | Single post | External feed with return at J1.3 |

All use 1 mm plated holes and 1.7 mm pads. KiCad boards embed pad geometry,
nets and courtyards. The illustrative meshes are drawn inside CircuForge.
The simulation's source-to-body tie is internal to the three-terminal MOSFET.
The 20-part board limit still applies. Powered op amps are available from 0.5.45.
Check actual pinout, pad size, lead spacing, case clearance and electrical
ratings against the part datasheet before fabrication. Local DFM and KiCad
checks cannot establish a vendor match or optical brightness.

## Semiconductors and LED playback in 0.5.42

Open the schematic editor. Choose **Examples → Alternating LEDs** and
run **Test → Transient**. A 1 kHz, 5 V peak sine drives a 1 kΩ resistor
and two opposing LEDs. Once ngspice completes the time sweep, the scope
starts looping the recorded currents at two seconds per input cycle.
The cursor follows simulation time. Pause and drag the slider, or
click the waveform to inspect a particular time. Press **Play** to
continue. The matching schematic and the scope indicate each LED's
state. Closing the scope stops the animation.

With the default drive, D1 (red) conducts at 0.25 ms and D2 (blue)
conducts at 0.75 ms. Both indicators turn off at the zero crossings.
Each anode has a separate ideal zero-volt current probe. The ON
threshold is 0.1 mA of forward current. Color and ON/OFF represent a
display convention, with no prediction of luminous intensity. The
indicators use interpolated, measured samples. For very brief pulses,
pause and inspect the trace since playback can skip narrow events.

The CSV includes one anode current column per LED, in amperes.
New transient recordings keep these channels in the local library
and portable files. Reopen **Edit → Saved results → Transient** to
replay offline. Older recordings without currents still open. Rerun
Transient once for LED playback. Use 0.5.42 or later for new files.

### Choose a model

Place a component, select it, choose a model and press **Apply**.
PCB support starts in 0.5.43. These
fixed teaching models approximate electrical behavior at 27 °C.

| Library symbol | Models | Pin order |
|---|---|---|
| D | Silicon, Schottky, Zener 3.3V or 5.1V, Red, Orange, Yellow, Green, Blue or White LED | Anode, cathode |
| Q · BJT | NPN, PNP | Collector, base, emitter |
| M · MOSFET | NMOS, PMOS | Drain, gate, source. Bulk tied to source |

**Zener clamp** connects the cathode to VOUT through the load line.
Set the sine amplitude to 4.3 V for the 3.3 V part or 6.1 V for the
5.1 V part, with zero offset. The 1 kΩ resistor sets about 1 mA at
the specified reverse voltage. At negative peaks the diode conducts
forward. Use Transient or Meter for breakdown. The 0–1 V AC bias
control is for small-signal response.

**PNP switch**, **NMOS switch** and **PMOS switch** start with a
0–5 V pulse. The PNP and PMOS source current from the positive rail
when VIN is low. The NMOS pulls VOUT toward ground when VIN is high.
Try Meter on terminal 1 to inspect the current direction. MOSFETs
support Transient and Meter. AC analysis of MOSFETs is unavailable.

The BJT pair uses complementary polarity with BF 100, BR 1 and IS
1e-14 A. The simple Level 1 MOS models use thresholds ±1.5 V,
KP 20 mA/V², W/L 10 and channel-length modulation 0.01/V. LED models
use ideality 2 and illustrative saturation currents. Switching speed,
safe operating limits and thermal behavior of specific commercial
parts require different device models.

## Diode models in 0.5.41

1. Open **Half-wave rectifier** or search for **Schottky**, **LED** or
   **شاتکی** in the parts library. All searches lead to the shared D symbol.
   Placing a new D starts with Silicon. Pin 1 is the anode and pin 2 is
   the cathode for all three choices.
2. Select **D1**, choose **Diode model → Schottky** or **Red LED** and
   press **Apply**. Schottky has a hooked cathode bar. The LED has two
   outward arrows. The model name appears under the symbol.
3. Run **Transient** and **Meter** with a 1 kHz, 5 V peak sine and no offset.
   Probe J1.2 relative to ground and current entering D1.1. Compare peaks
   on the same 1 kΩ load. Changing the model hides incompatible recordings.
   Undo restores the earlier recordings if no new measurements replaced them.

| Model | Saturation current (A) | Ideality | Output peak (V) | Anode peak (mA) |
|---|---:|---:|---:|---:|
| Schottky | 1e-7 | 1.1 | 4.694 | 4.694 |
| Silicon | 1e-14 | 1 | 4.307 | 4.307 |
| Red LED | 1e-18 | 2 | 3.154 | 3.154 |

These ngspice results use the built-in half-wave circuit at 27 °C. The
lower assumed forward drop of the Schottky model leaves more voltage
across this load. **Simulate AC** instead measures incremental gain at
the selected DC operating point. At 1 V the LED model carries little
forward current. Use Transient for large-signal rectification.

These illustrative exponential junctions have no vendor calibration,
breakdown rating, junction capacitance, light output, temperature feedback
or part-specific package data. Existing Silicon drawings keep
their original model. Open projects using the new models in 0.5.41 or later.

## Backup status in 0.5.40

Open **Projects & recovery → Library backups**. The panel updates every
three seconds while open. It shows the latest snapshot in local time,
the number of copies and configured limit, their combined file size
and free space on the active volume. The total excludes separately
preserved before-restore files. Changing the copy limit can leave more
files than the limit until the next verified backup.

**Next check** is when the desktop plans to inspect the library for
changes. **Earliest copy if changed** is the end of the current waiting
interval. A check before that time can leave the files unchanged.
Opening the panel reads file metadata. It does not run an integrity
check or create a snapshot. **Back up now** still bypasses the interval.

If the destination goes offline the list clears and restoration is
disabled. Reconnect the drive to resume. A refresh preserves typed
settings and follows a selected file when new snapshots appear. If the
selected file rotates out, select another file before restoring.
The scheduler now checks that the last saved file still exists before
skipping an unchanged library. If it is gone, the usual interval and
duplicate checks apply to the remaining files.

## Backup settings in 0.5.39

1. Open **Projects & recovery → Library backups**. Select **Browse** and
   choose an existing folder, for example `D:\CircuForge Backups`.
   Each library gets its own `CircuForge-<id>` subfolder there.
2. Set **Every** to 1–1440 minutes and **Keep** to 1–100 copies.
   Select **Apply settings**. The panel shows the active folder. A failed
   write leaves the previous configuration in use. Use **Back up now**
   to check the destination immediately.
3. To return to the original folder, use **Default** then **Apply settings**.
   This preserves the chosen interval and count. To see older snapshots,
   select their original parent folder and apply again.

The default interval is 15 minutes and the default count is five. The
app checks once per minute while open. Manual saves bypass the interval.
Changing the destination leaves previous copies in place. After a
successful backup the active folder keeps the newest requested number.
Even a verified duplicate can trigger pruning after lowering the count.
Files saved before a restore are separate from this limit.

Preferences and the library identifier live in `backup-settings.json`
beside `schematics.sqlite3`. Keep this file when moving the library.
The settings survive a damaged database or a rollback. If the file is
unreadable, automatic backups pause until settings are applied again.
Recreating lost settings assigns a new identifier. Keep a separate copy
of the settings to reconnect to a previous custom subfolder.

If the chosen parent is unavailable, reconnect the drive or apply another
location. The app retries pending changes while open. It does not switch
to C automatically. Choose a private folder with enough free space.
Drive letters can refer to partitions on the same physical device.

## Library backups in 0.5.38

Open **Projects & recovery → Library backups** for local timestamps,
file sizes and the last backup status. **Back up now** bypasses the
interval. Select **Refresh** to see changes immediately.
The desktop checks after three seconds and then every minute while open.
It takes the first snapshot of a nonempty library when eligible, then
waits for the configured interval between automatic snapshots. Identical
copies share one slot. No background service runs after exit.

If the library becomes unreadable, close all circuit editors and other
instances. Open the same panel from Home, select a time, choose
**Restore library** and confirm. The entire library returns to that
time, including saved drafts, PCB data, edit histories and measurements.
For a single edit or project use **Recover draft** or **Restore a copy**
instead. If a backup fails verification, select an older one. For a busy
library or pending SQLite recovery, close the app and restart it. Leave
SQLite journal files intact.

By default the installed app stores snapshots in
`%LOCALAPPDATA%\CircuForge\Projects\Backups`. Each snapshot is a full
SQLite copy, verified with integrity and foreign key checks before
publication. Recovery checks its SHA-256 and database structure in a
temporary file before replacement. This detects accidental damage.
Keep the folder private. Checks do not authenticate the file or validate
every saved drawing. The original database is preserved as a separate
`before-restore-*.sqlite3` file outside rotation. Keep space for the
temporary copy and the previous database. Local snapshots share the
same disk and exclude external files and output folders. Keep separate
[portable exports](PORTABLE.md) on another device for disk failure.

## Recover measurements in 0.5.37

1. On a custom schematic, run **Simulate AC**, **Transient** or **Meter**.
   Wait for the measurement to finish. A completed measurement triggers
   a local save even when the drawing has not changed.
2. After restarting, open **Projects & recovery**. Select the project and
   choose **Recover draft** or **Open project** for a checkpoint.
3. In the schematic, choose **Edit → Saved results**. Open a mode to
   inspect the saved data without starting ngspice. The viewer writes
   a fresh output folder from the recovered samples.

The generator remembers the selected waveform and all four presets.
Press **Enter**, leave the field or pause typing for 450 ms to save valid
settings. An incomplete preset keeps its last valid values. In the meter,
apply changes to temperature and power limits. Use **Recalculate** to
keep changes to heating time, cooling time and board material. Each
measurement retains the drive used to record it even if you change
the generator later.

An electrical change hides incompatible results. Try changing R1, then
undoing that edit. The earlier results are available again if they are
still the latest captures for their modes. To see a superseded capture,
open a revision that retained it. Instrument changes do not add F9 rows.

The local library shares identical sample data between revisions and
checks each recording when reopening it. If a recording is damaged,
the editor identifies the affected mode and opens the other results.
Damaged settings trigger a warning and load defaults. Check the thermal
limits before using a recovered meter in that case. Older local revisions
without instrument data still open. Reimport a previously exported
[portable project](PORTABLE.md) to recover any data stored in that file.

## Recover a draft in 0.5.36

1. Reopen CircuForge and choose **Projects & recovery** on Home.
2. Select your project marked **Draft** and click **Recover draft**.
   If your latest save was a checkpoint, choose **Open project**.
3. Press **F9**. The arrow marks the saved step. Click a row or use
   **Ctrl+Z** and **Ctrl+Y** on the canvas. The board and the drawing
   share the same timeline. Opening a revision leaves its timestamp
   and version list unchanged.

An applied edit, Undo, Redo or jump saves the drawing, placement, routing
settings, copper and history together. If the program stops during a
write, recovery opens the last completed save. Click **Apply** to commit
a typed component value. Unapplied text and unfinished gestures cannot
be recovered.

The 50 most recent autosaves each keep the full History list available
when they were written, up to 100 operations plus the current state.
Checkpoints keep their own lists too. Open an older revision with
**Restore a copy**. Editing it branches to a separate project.
Older database entries without a timeline still open with empty Undo
and Redo controls. If the timeline alone is damaged, the editor warns
you and opens the validated drawing and board without those steps.

This applies to custom schematics and their PCB views. Use a
[portable file](PORTABLE.md) for a separate copy or a transfer
between computers.

## Resume edits in 0.5.35

Use **Ctrl+Shift+S** to save a new `.cforge` file from a custom
schematic. The file includes the entire [History panel](#history-panel-in-0534)
at that moment. The save dialog shows the number of Undo and Redo steps.
Open the file through **Projects & recovery → Open .cforge…**.
Press **F9** and check the arrow. The original keyboard shortcuts and row
clicks work immediately, including the muted steps ahead of the arrow.

For example, rotate R2 on the board and change R1 on the schematic.
Undo once before saving. When you reopen the file, the board is rotated
and the original R1 value is active. Redo reapplies the value. Undo twice
to restore the earlier board and copper. See [portable files](PORTABLE.md#undo-and-redo)
for limits and what to check before sharing.

## History panel in 0.5.34

Press **F9** in the schematic or board editor, choose **Edit → History…**
in the schematic, or click **History** on the board. The reference board's
3D preview shares its editor's panel. Leave the panel open as you work.
Press **Escape** in the panel to close it.

1. Open [compare-pcb.cforge](../examples/compare-pcb.cforge).
   Rotate R2 on the board, return to the schematic and edit R1's value.
2. In **History**, click the rotation row. The rotation remains applied
   and R1 returns to its previous value. The arrow marks the current step.
   The muted rows below remain available. Click the R1 edit to move forward.
3. Click the earliest row to recover the original placement and copper.
   A direct jump writes only the destination to project autosave.
   A new edit from here replaces all steps ahead.

The panel names committed operations from changes between snapshots.
A value edit shows the previous and new values. Rotation rows show the
resulting angle. Use the arrow keys and **Enter** to select a destination
from the keyboard. **Ctrl+Z**, **Ctrl+Y** and **Ctrl+Shift+Z** also work
inside the panel. A grouped change such as a placement with new
copper occupies one row. Finish
or cancel a manual trace before jumping. Individual unfinished bends
and vias use the existing draft Undo and Redo controls.

Step numbers are relative to the earliest state still in memory. The
oldest row advances when the limit is reached. The panel follows the
active document in its own editor window. For local drawing checkpoints
use **Projects & recovery**. The custom editor panel
follows the light or dark theme. Switch with **F7** in the main editor.

## Unified Undo and Redo in 0.5.33

Use **Undo** or **Ctrl+Z** to go back one change. Use **Redo**,
**Ctrl+Y** or **Ctrl+Shift+Z** to go forward. Click the canvas first
if you were typing. The shortcuts leave text entry and combo boxes alone.
Apply or cancel any pending part value before stepping through changes.

### Try it with a routed project

1. Open [compare-pcb.cforge](../examples/compare-pcb.cforge) in
   **Projects & recovery**. Choose **Board**. The latest checkpoint
   has 24 tracks and three vias including two ground stitches.
2. Select R2 and rotate it. Its new pose invalidates the old route.
   Return to **Schematic** and change a component value with **Apply**.
3. Undo once to undo the value change. Undo again to restore the
   previous placement and all copper. Check the result in **Board**.
   Redo in the board editor repeats these changes in the original order.
4. Undo both edits and choose **Clear copper**. That new edit discards the
   two redo steps. Undo the clear to restore exactly the saved tracks.

Each custom editor keeps up to 100 changes across both views. Routing,
clearing, changing routing presets and applying a thermal placement
participate in the same history as schematic edits. A successful route
is one step. Restoring a snapshot does not rerun the router or ngspice.
Undo and redo also update project autosave. Results and instrument
settings stay separate. **Save portable project…** preserves the current
board, saved versions and, since 0.5.35, the undo and redo stacks.

The [reference RC practice board](BOARD_PLACEMENT.md) is a separate
document with its own 50-step history. Its 2D and 3D windows use the
same shortcuts. While drawing a manual trace, undo and redo step through
bends and vias. Finish on a pad to commit the whole trace as one change,
or press Escape on the canvas to discard the draft.

## Inspect a PCB net in 0.5.32

Open [compare-pcb.cforge](../examples/compare-pcb.cforge), then go to
**Projects & recovery → Compare PCB…**. Keep the newest checkpoint on
the left and choose the third entry from the top on the right.

1. Choose **VOUT** under **Inspect**. The two canvases isolate its copper
   while keeping the parts visible. The table retains all rows. Only
   networks with changed tracks or vias appear in the menu.
2. Use **Previous** and **Next** to step through the 15 VOUT changes.
   Navigation wraps, focuses a row and shows both layers so a changed
   back track remains visible. Choose **Show layer** to isolate one side.
3. Read **Versions** as right minus left. VOUT changes from 60.80 mm to
   77.79 mm with one via on each board. **All nets** shows the entire
   board and includes placement and option rows in navigation.
4. Select **Use** on an edit or use **Select net** for the whole network.
   **Preview result** switches the comparison to the validated copy.
   Its **Preview** numbers describe the selected changes alone. When
   a network has no selected changes it drops out of the preview menu.

Inspection never checks or unchecks rows. **Save** includes all selected
edits across all networks, even ones outside the current view. **Find
related** switches to **All nets** so you can check its additions.
**Undo additions** restores your previous net and layer filters.

Track lengths include both layers, excluding via barrels and plane area.
An unrouted checkpoint has zero saved length. The displayed difference
uses unrounded lengths. A shorter run alone does not establish that the
two boards have equivalent electrical performance.

## Find related PCB changes in 0.5.31

Open the [PCB history sample](../examples/compare-pcb.cforge) from
**Projects & recovery → Open .cforge…**. Reopen Projects, select the
imported project and choose **Compare PCB…**. Each pane shows the total
length of track centerlines in millimeters on both layers, excluding
via barrels. Layer filters only change visibility.

* **Add a single ground via.** Choose the second version from the top
  on the left and the newest on the right. Click **Use** for either
  GND via. Saving is blocked because the starting trace has no split
  there. Click **Find related**. It adds the stitching option, removes
  the old run and adds two shorter runs. The right preview now has 23
  tracks and two vias, including the original signal via.
* **Recover R2's angle and copper.** Start with the latest version and
  choose the third entry from the top on the right. Select **Rotation**
  for R2 and click **Find related**. The result includes R2's position
  and the changes on N1 and VOUT. The oldest entry has no saved copper.

Manual selections show **[x]** and suggested additions show **[+]**.
Use **Cancel search** while checking, or **Undo additions** to return
to the manual selection and previous layer. Editing the selection
yourself takes over the current rows and ends one-click undo.
Only **Save PCB copy** writes the new project. You can still use
**Placement only** for an explicitly unrouted copy.

The button is available for an invalid partial selection. Suggestions
use only differences between the two saved boards. They never autoroute
or clear all copper to make a selection pass. When there are at most
eight related additions and 48 differences, the search tries smaller
subsets first (at most 255 trials). Otherwise it checks groups of affected
nets, placements and routing options. Grouped suggestions may include
extra changes or miss a valid combination. If none is found, the original
selection remains available for manual editing.

## Compare PCB in 0.5.30

Open [compare-pcb.cforge](../examples/compare-pcb.cforge) using **Projects &
recovery → Open .cforge…**. Reopen Projects, select the imported project
and click **Compare PCB…**. The left drawing is the base. Choose the
version to take changes from on the right. Both show the top view of
the same two-layer custom board. Switching versions clears your selection.
The example contains an unrouted original followed by three checkpoints.

* **Remove one stitch.** Compare the latest version (24 segments, three
  vias) against the preceding checkpoint (22 segments, one via). Select
  the **Use** cell for either GND via. Preview the result. The right board
  now has two vias. **Save PCB copy** keeps all 24 tracks. Open **Board**
  in the new editor to inspect the result in 2D, 3D or Gerber.
* **Restore a whole net.** Click a track or via to find its row. Choose
  **Select net** to add all changed segments and vias of that net. Check
  the routing options separately. **Show layer** filters the drawings,
  leaving selections on both layers intact. Solid lines show F.Cu and
  dashed differences show B.Cu. Add, Remove and Change are relative to
  the left board. Moving a track or via gives removal and addition rows.
* **Restore placement.** Choose the first routed checkpoint on the right
  to see R2 in its original position. XY and angle are independent.
  Select the related copper too, or use **Placement only** with only
  position and angle rows selected to discard all copper in the new
  copy. Then autoroute that copy. Neither source version is edited.

The track list identifies each segment by network, layer and endpoint pair.
Reversing endpoints does not count as an edit. Changing width requires
matching the routing preset. Overlapping runs on a single net and layer
are blocked, including a long track over the same track split by a stitch.
Thermal placement optimization expects an autorouted baseline. Keep your
manual combination as a checkpoint before clearing and rerouting a copy.

Only compare supported custom passive boards with matching references.
Routed versions require matching pin networks. Conflicts, unconnected
tracks or invalid stitches block saving. A GND pour is recalculated
from the resulting geometry. Review clearance and fabrication checks
before using a design. The separate reference-board editor has its own
layout files and is outside this project history.

Routing and clearing copper record revisions. **Ctrl+S** on the drawing
keeps a checkpoint. Use **Ctrl+Shift+S** to transfer history. Earlier
versions without archived tracks show **No saved copper**. The comparison
never reroutes an older drawing to fill gaps.

## Compare versions in 0.5.29

Open **Projects & recovery**. Choose a project with at least two versions,
select an older drawing and click **Compare versions…**. Both selectors
can use any revision in this project. Start with the latest on the left
and take selected changes from the right. The two charts share a scale.

1. Click a highlighted symbol or wire to find it in the list. Select a
   row to emphasize the corresponding drawing item. Green adds to the
   starting drawing, orange removes and blue changes an existing item.
   Action and value columns give the same information in text.
2. Click the **Use** cell or press **Space** on a row. Select values,
   schematic cells, rotation, PCB poses, wire connections, labels,
   routing lanes and VIN bias separately. Cell numbers start at one.
   A footprint on Automatic follows its drawing cell.
3. Turn on **Preview result** to compare the proposed result against the
   starting version. Turn it off to see the source again. Switching either
   version clears selections. Missing endpoints, occupied cells, invalid
   labels and electrical shorts block the copy. Select related changes
   together. Incomplete drafts can be saved for further wiring.
4. **Restore into new copy** saves the starting drawing and restored
   checkpoint as a separate project and opens the result. Both input
   versions and any open editors stay unchanged.

Try [portable-history.cforge](../examples/portable-history.cforge).
Compare the last checkpoint with the first to see R2 change from 1k to
5k. The middle and last snapshots have identical drawings.

For an example with component and wiring changes, download
[compare-rc.cforge](../examples/compare-rc.cforge) separately. Compare
**Compare RC branches** with **Parallel resistor**. Select only R1's
value to take 2.2 kΩ while keeping the two capacitors in parallel at
the output. Run AC in the copy. The measured crossing should move
from about 373.58 Hz to 222.40 Hz with the ideal generator and no load.

Parts match by reference. Wires match by unordered pin pairs. Rewiring
an endpoint gives a removal and an addition. Automatic paths can change
when a symbol moves without changing the pin pair. Schematic comparison
creates an unrouted copy. Use **Compare PCB…** to restore copper instead.
Run measurements again and review thermal settings in either copy.

## Transfer a circuit

Version 0.5.28 includes retained revisions and applied thermal
settings. Use matching builds for [extended snapshots](PORTABLE.md).

Choose **Edit → Save portable project…** to take the current circuit,
board and recorded results to another computer. Open the file with
**Projects & recovery → Open .cforge…**. See the [transfer guide](PORTABLE.md)
for the difference between portable files and local drawing history.

## Project library in 0.5.26

Choose **Projects & recovery** on Home or in the schematic **Edit** menu.
Select a project, then a timestamp to preview that version. **Refresh**
updates the list if another window has changed a project. Projects are
ordered by latest write. Opening a schematic JSON adds a local copy.

* Applied schematic changes, including undo and redo, save immediately.
  Press **Apply** after typing a component value. **Ctrl+S** in the
  schematic names a project and keeps a checkpoint. **Save as…**
  exports a separate JSON file without replacing an existing file.
* After an interrupted session, select **Draft** and **Recover draft**.
  Older versions open with **Restore a copy**. The first subsequent edit
  creates a separate project. This also protects newer work if two
  editors started from the same version.
* Each project keeps its initial drawing, the latest 50 automatic
  versions and manual checkpoints. The title reports a failed save.
  If this happens check free space and try **Ctrl+Shift+S** before closing.
  An unreadable version can be skipped by selecting an earlier one.

The installed Windows app stores the local library at
`%LOCALAPPDATA%\CircuForge\Projects\schematics.sqlite3`. Close the app
before copying the database for backup. Saved drawings include applied
part values, wires, labels and PCB poses. A saved board also includes
its available tracks, vias and ground fill. From 0.5.37 onward, the library
keeps the latest recording per mode and applied instrument settings.
Raw output folders, uncommitted fields and camera angles stay separate.

## Appearance in 0.5.21

Choose **Dark** on Home or in the filter designer. Press **F7** in either
window or the custom editor to switch all open workspaces together.
Choose **Light** or press **F7** again to switch back. Each launch starts
in light mode. **F8** still hides the editor tools independently.

The filter chart keeps its measured data and zoom. You can switch while
typing or inspecting custom placement, 3D or Gerbers without losing a
selection or editing copper. Heat scales and layer colours retain their
meaning. Separate instrument windows, the fixed reference board and system
dialogs keep their own styles. Toolbar icons sit alongside their labels.
The GUI extra includes Pillow to draw the icons locally.

## Start in 0.5.19

| Goal | Start on Home | Next step |
| --- | --- | --- |
| Find R and C for a cutoff | Open filter designer | Set target and bounds, then run a measured design. |
| Draw your own circuit | Open schematic | Edit the loaded example or choose New for an empty sheet. |
| Inspect the reference RC board | Open reference board | Try the placement, routing and manufacturing tools. |
| Revisit a measured filter | Open folder… or Open design ZIP… | Inspect the stored measurement without rerunning SPICE. |

From the filter designer, **Home** keeps the form and last measurement
in memory. A schematic opens separately. Use its **PCB / 3D** tab for
your own drawing. The reference PCB always starts with the fixed circuit.

Choose **راهنمای فارسی** for Persian task descriptions on Home. Newly opened
schematics inherit the setting and have their own switch for the guidance
line. Button names, errors and measurement readouts remain in English.
No account, translation service or internet connection is needed.

The three example shortcuts open editable circuits without starting a
simulation. **RC ladder** opens the frequency tools. Choose **Simulate AC**.
**Diode** opens the waveform controls. Choose **Transient / Oscilloscope**.
**Overload** opens the board tools. Follow the [routed heat example](SCHEMATIC.md#routed-copper-in-0517).

The older instructions below describe earlier releases. In this preview
open the filter designer before working with a filter request.

The owner selected this bounded local graphical interface on 2026-11-22.
It calls the same measured design engine as the CLI. Tkinter provides the window
and existing Matplotlib provides the chart; there is no web server or model in
this flow. The local comparison report opens as a standalone HTML file.

## Verify desktop window cleanup

Run the withdrawn-window checks together from a checkout with Tk,
the test dependencies and ngspice available.

```powershell
python -m pytest -q tests/gui
```

Windows runs of the former version queued Matplotlib idle draws and a
desktop poll after their windows had closed. When another test started
processing events, Tcl tried to run commands for destroyed widgets.
The desktop now cancels the poll when the root is destroyed and cancels
the idle draw when an embedded chart closes. The short placement test
also lets Tk finish its initial theme notification before teardown.
The GUI suite captures Python streams while keeping native file
descriptors intact. Runs that used pytest's file-descriptor capture
occasionally failed to read Tk's initialization files on this Windows host.

A new test failed on the former source with three callbacks still
queued. The fix passed all 26 Windows widget checks in one process,
80 board checks across 20 repetitions in another process and four
board checks from an installed Windows wheel. No stale Tcl callbacks
appeared in those logs. The earlier native Windows exit `0xc0000008`
did not recur, so its direct cause remains unconfirmed.

When adding withdrawn widget checks, process Tk's initial theme
notification with `root.update_idletasks()` after building the editor.
The short comparison checks otherwise leave the initial notification
queued when they destroy the root. A later test that processes events
can then log `ttk::ThemeChanged` against the destroyed interpreter.

## Export a saved comparison

In the [local Windows handoff](LOCAL_RELEASE.md), choose **Export saved
comparison…** in the app header. Select the bundled `examples/saved-comparison`
folder or a folder created by `compare`, then choose a new `.html` filename.
Keep the saved comparison's JSON and raw call files together so the report can
check the underlying evidence.

The export uses the same [audited report generator](COMPARISON_REPORT.md) as
the CLI. It reads saved results without running ngspice. It shares the desktop's
single background job slot with circuit design, preserves the last measured
design and chart, and refuses to overwrite an existing file. The message below
the results shows the saved path or the reason the export failed.

In 0.4.4, **Open last report** appears after the
first successful export. It opens the most recent HTML saved in the current
session with the operating system's default handler. Opening requires a click.
The button is temporarily disabled during a
job. After a failed export, the previous report remains available. If the
file was moved or removed, the app shows its saved path and hides the action
until another report is saved. **Open results folder** still refers to the
circuit design output.

Version 0.4.2 identifies damaged input files in the export message. If a storage
error leaves an incomplete file from the current attempt, the exporter checks
its identity before cleanup. After successful cleanup, you can retry with the
same filename. The previous design stays available during a retry.

In 0.4.3 on Windows, the exporter completes a temporary file before publishing
the HTML name. An interruption before publication leaves the HTML name available
for retry and may leave a `.circuforge-report-*.tmp` file. A normal close waits
for an active export to finish.

Automatic verification of `f73b829` passed 539 core tests without skips and
the fresh-install walkthrough with 27 real CLI and loopback HTTP calls.
`tests/gui/comparison_checks.py` passed both from the source archive and from
the installed wheel with withdrawn Tk widgets and simulated file selections.
The two checks audited six saved comparison calls and two prior design calls.
Both produced HTML identical to a direct render. A separate installed widget
check audited low-pass and high-pass passes and a retained manual target miss.
All 38 packaged Python files matched the archive and installation. Evidence is
in `Automatic_Acceptance/desktop-compare-2026-11-25/milestone.json` in the local
artifact workspace. Native dialogs and pixel layout were outside these checks.

## Screen-independent maintenance — v0.3.1

P5-C7 fixes a reproduced layout defect: at v0.3.0's minimum window height, the
Run button could be clipped. Settings now scroll within their own panel,
Run/progress remain pinned, and result text wraps with available width. Four
real Tk component checks passed at 1040×620, 1040×760 and 1280×900, including
scrolling all settings into view without hijacking chart-wheel events. An
initial repeated-interpreter test attempt hit a Tk initialization error; the
actual single-window lifecycle fixture passed all four checks. Failed evidence
was retained. The ordinary core suite does not collect these display-only checks.

On 2026-11-23 the owner requested that the laptop screen remain free. Native
input/capture stopped, and only our task-owned test window was closed. Current
functional verification uses `scripts/check_desktop_background.py`: it creates
our own Tk widgets, immediately withdraws the root before event processing,
and asserts it remains unmapped throughout. It invokes widget commands directly;
there is no OS mouse/keyboard input, screen capture or visible test window.
The scientific response PNGs it writes are plots, not window screenshots.

The checker exercises disabled inputs/duplicate submission, busy/completed
states, displayed metrics against independently raw-audited physics, stale-result
notices and invalid-input rejection without allocating another run. Source
low/high-pass analytic cases passed; manual high-pass retained its target miss.
The installed `-I` low-pass check also passed. Native pixel/visual QA was not
completed after the owner's preference changed, and is not claimed by this gate.

`phase5-desktop-background-v1` passed: **525 core tests in 143.17s** (JUnit
143.159s), zero skips/errors/failures; **four separate layout checks**; **113
matching Python source/script/test hashes** and **37 matching package files**.
The unchanged runtime's fresh installation retained its 521-test/27-real-call
CLI/HTTP evidence. The final packet contains four withdrawn-widget calls plus
those 27 interface calls: **31 actual calls, 22 raw audited, nine JSON matched**.
An earlier visible compact low-pass call before the screen-free request is
separately audited in `prior-visible-call.json`: **32 operational calls total**
including that interrupted sequence; test-fixture calls are separate. No scores
were pooled and no extra model/provider cycle was run.

Current external evidence root: `Automatic_Acceptance/desktop-compact-2026-11-22`.
Accepted record: `background-2026-11-23/final-acceptance/acceptance.json`;
current suite/hash map: `background-2026-11-23/current-tests/`; source/installed
withdrawn UI states and raw exports: `background-2026-11-23/source/` and
`installed/`; earlier four layout checks: `layout-checks-v2/`. Original failure,
native partial captures and prior version packets are retained as historical.
Package fingerprint:
`86ea43dd59f368cd286331d0e0df04a1c9c99c5ae2bc576342190b6e9856e143`.
Wheel SHA-256:
`54ec774faf90a5b705a4911a4b37b69741e4f5e414e497dc2aabc5d937e0e191`.
Final/installation/actual archive hashes were independently compared.

To check widgets without displaying a window (Tk support still required):

```text
python scripts/check_desktop_background.py --output /new/background-check --ngspice /path/to/ngspice
```

Use the fresh installed interpreter with `-I`, `--require-installed` and
`--only-lowpass` for the installed check. To audit an equivalent evidence packet:

```text
python scripts/accept_desktop.py --interface-evidence /evidence/fresh-install --tests-evidence /evidence/background/current-tests --source-hashes /evidence/background/current-tests/source-before.json --layout-evidence /evidence/layout-checks-v2 --background-evidence /evidence/background/source --installed-background /evidence/background/installed --output /new/background-acceptance
```

The native screenshot-based policies are retained separately. Background
acceptance does not pretend to satisfy their pixel-inspection step. Normal
`python -m circuforge.desktop` still opens the user-facing application when the
owner chooses; only our verification mode stays hidden. No native automation
will resume without a new explicit owner request.

## Install and open

Use an environment with Python Tk support and the optional `gui` extra. The
verified workstation has Windows 11, Python 3.12.7 and Tcl/Tk 8.6. Linux/macOS
desktop behavior has not been verified. The ordinary CLI/API never imports Tk.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e '.[gui]'
$env:CIRCUFORGE_NGSPICE='C:\path\to\Spice64\bin\ngspice_con.exe'
.\.venv\Scripts\python -m circuforge.desktop
```

The installed `circuforge-desktop` command opens the same app. Choose a results
folder with Browse, or supply `--output-root C:\your\results`. Supply `--ngspice`
to override the environment/PATH console executable. The default results root
is `CircuForge-Runs` in your home directory. No files are created until you run
a valid design and simulator preflight succeeds. Dependencies/ngspice must be
installed separately; this is a Python desktop app, not a bundled executable.

If Tk is absent or the display cannot be opened, the GUI exits with a dependency/
display error and status 2. The CLI remains usable. Matplotlib is optional for
core imports; installing `[gui]` supplies the plotting dependency.

## Load and save design requests

In 0.4.5, **Load request…** reads a request from the
CLI or a previous run's `request.json`. The form shows the filter, target,
tolerance and component values. **Run measured design** and **Save request…**
use the full loaded request, including its sweep, source amplitude, seed and
timeout, until you edit a circuit field. An edit uses the form's sweep and
defaults. Changing the results folder or simulator path keeps the loaded
request active.

The desktop accepts the same typed request format with its existing local
limits of `simulate` or `analytic_rc`, one call, at most two seconds per call
and at most 1,001 AC samples. The [analytic RC example](../examples/design-analytic-rc.json)
fits these limits and is included as `example-request.json` in the ZIP.
An invalid file leaves the current form in place.
**Save request…** writes a new JSON file without running a simulation or
replacing an existing file. Results and executable paths stay in the desktop
settings. Run a saved file from the CLI with the same simulator:

```text
python -m circuforge design --request request.json --output measured-run
```

## Reopen a measured design

In 0.4.6, choose **Open saved design…** and select `examples/saved-design`
from the ZIP or the folder of a completed desktop or CLI `design` run. You
can also select an extracted design export from the loopback API. Keep the request, manifest,
report and raw evaluation files together. Open a measured pass or target miss
with complete, verified calls. Diagnostic-only results stay accessible as saved
files.

In 0.4.7, **Open design ZIP…** opens the bundled `examples/measured-design.zip`,
a complete measured `bundle.zip` from the desktop or CLI, or a measured ZIP
from the loopback API.
It checks the archive and reconstructs the result in a disposable workspace.
**Open ZIP folder** opens the original ZIP's containing folder. Archive
loading uses an 8 MiB ZIP limit, 8 MiB per member, and 64 MiB total expanded
content. A damaged or unsupported ZIP leaves the previous result in place.

The desktop checks the saved raw evidence and manifest, then reconstructs
the chart and shows the recorded status and call count. It reads a bounded
temporary snapshot and opens the existing results folder from **Open results
folder**. The operation makes zero new simulator calls and leaves the form
ready for its current request. An invalid selection keeps the previous chart
and metrics available.

Older measured exports use their saved version information. The independent
current-build acceptance command continues to require matching build provenance.

### Use the request from a measurement

In 0.4.8, select **Use measured request** next to the chart's
results-folder action. The current measurement supplies its original typed
request, whether it came from a run, an opened folder or an opened ZIP. This
fills the form and preserves the displayed chart and measured outcome. From
there, **Save request…** writes the exact request to a new JSON file, and
**Run measured design** makes a new measurement in a separate folder.

The original sweep, seed, source amplitude and timeout are kept until a circuit
field is edited. Changing a circuit field uses the form's defaults for the next
request. The desktop validates requests against its one-call limits before
applying them. If a measurement came from an unsupported optimizer or exceeds
those limits, it stays viewable and the form shows the reason the request could
not be applied.

Automatic verification of `f28d898` passed 560 core tests and 27 real installed
CLI/HTTP calls. Withdrawn source and installed widget checks each audited a
high-pass measurement, its exact one-call replay and a grid measurement whose
request exceeded the desktop's supported methods. Both replays retained the
target miss. The installed check also restored a request from the 0.4.7 example
ZIP, then reproduced all 601 frequency samples in a separate CLI run.
Opening, applying and saving the request made zero simulator calls.

### Check component tolerances

In 0.4.13, after a measured run or opening a measured folder or ZIP, click
**Show component tolerances** below the chart. Enter R and C tolerances
as symmetric percentages from 0 to 20. The fields start at ±1% for R
and ±5% for C.

The panel shows the predicted cutoff range, the saved target range,
whether all, part, or none of the prediction falls within the target, and
the worst-case error relative to the target frequency. It uses the displayed measurement's
circuit and target, including its source and load. Editing the design form
prepares the next run. Edits to the tolerance fields update the prediction
without running ngspice or changing the saved files.

The measured badge and chart still show the nominal result. The prediction
uses the [same first-order model as the CLI](LOADED_RC.md#check-component-tolerances-on-a-saved-design),
with fixed source and load and the two component tolerances applied
independently.

In 0.4.15, the open tolerance panel also marks both
intervals on the gain and phase charts. Gray shows the saved target interval
and blue shows the predicted cutoff range. A predicted interval with identical
endpoints is drawn as a line. The markers describe cutoff frequencies.
The chart keeps its frequency scale and the recorded curves when you change
percentages. Invalid input or closing the panel clears the interval markers.

In 0.4.16, the panel also shows **C tolerance limit
at this R**. It estimates the largest symmetric capacitor tolerance that
keeps the whole predicted cutoff range inside the saved target, using the
entered resistor tolerance and fixed source and load. If the resistance
corners already fall outside the target with C fixed, the panel explains
that even 0% C tolerance fails. The displayed limit is rounded. Enter
a candidate tolerance to check its predicted range and coverage.

In 0.4.17, **R tolerance limit at this C** performs
the reciprocal check using the entered C tolerance. The panel reports when
even 0% R fails, or when ±20% R still fits. The latter is the limit of the
supported input range. Both limits apply to the saved circuit and its
source, load and target. Evaluate an actual pair of percentages to check
the predicted interval for that pair.

In 0.4.19, **Equal R and C tolerance limit** gives
the largest common tolerance for both components on the saved circuit.
Each component can vary independently within that same percentage.
This readout is independent of the two entered percentages. Their
predicted cutoff range is still shown above the limits.

In 0.4.21, **Show tolerance tradeoff** replaces the
frequency-response view with a chart of the saved circuit's tolerance
boundary. The axes are percentages and the boundary uses the same 51
samples as `tolerance-budget --tradeoff-samples 51`. Shading helps read
the sampled boundary. The selected pair's marker and legend use its exact
predicted cutoff interval to show whether it fits the target.
If the nominal cutoff already falls outside the target, the chart shows
that there is no feasible boundary. **Show frequency response** brings
back the measured view and zoom. Opening the chart and editing tolerances
make no new simulator calls.

In 0.4.22, click inside the tolerance tradeoff chart
to set both percentage fields. The marker, cutoff interval and saved JSON
use the selected pair. The chart keeps its current view during selection.
The fields display the selected percentages rounded to six significant
digits. Enter them directly when you need an exact value or a percentage
outside the current chart view.

In 0.4.23, **Save tradeoff CSV…** writes the plotted
boundary as `resistance_percent` and `maximum_capacitance_percent` columns.
Use a new filename. The CSV includes the sampled boundary regardless of
the selected pair. For a design with no feasible boundary, it contains
only the header.

In 0.4.14, select **Save tolerance JSON…** to keep the
panel's current calculation in a new file. The JSON follows the CLI report
format and retains the measured outcome, the chosen percentages as fractions,
and both frequency ranges. Use a new filename for each set of percentages.
Cancel leaves the report on screen and any existing file is preserved. Saving
is available while a measured design and valid percentages are displayed.

### Export the measured frequency response

In 0.4.25, **Save response CSV…** copies the measured
AC samples to a new file after a run or after opening a saved design folder
or ZIP. It exports every sample at the original frequency, even if the chart
is zoomed or shows the tolerance tradeoff. The columns are frequency in Hz,
real and imaginary transfer, gain in dB, and phase in degrees.

Completed measurements remain exportable when they missed the target.
Export uses the displayed measurement without starting ngspice. Choose
a new filename to keep existing files intact. See the [CLI equivalent](OPERATIONS.md#export-a-saved-frequency-response).

In 0.4.26, **Save response…** accepts a `.csv` or
`.png` filename. PNG renders the full measured gain and phase curves,
with markers for the measured and target cutoffs. The chart uses the
original sweep even when the desktop view is zoomed or shows tolerances.

### Compare the displayed response with another design

In 0.4.27, open or run a measured design and choose
**Compare response** below the chart. The displayed measurement is design A.
Choose **Compare with design folder…** or **Compare with design ZIP…** to
select design B, then enter a new PNG filename.

CircuForge checks design B and draws both recorded gain and phase sweeps
in the background. The desktop keeps the current chart, zoom and form
settings while creating the comparison. This works without ngspice.
Use **Open last response comparison** in the same menu to open the last
successful export. See the [CLI equivalent](OPERATIONS.md#compare-two-saved-frequency-responses).

In 0.4.28, enter a `.csv` filename to export the
gain and phase differences from A to B. A `.png` filename saves the
chart. The CSV uses the shared frequency range and the same log-frequency
interpolation as the CLI. If the frequency ranges are disjoint, the file
contains only the header. **Open last response comparison** opens the most
recent successful export in either format.

In 0.4.29, **Plot differences with design folder…** and
**Plot differences with design ZIP…** create the signed gain and phase chart
from the shared frequency range. The chart marks both peak differences.
The displayed design is A and the selected design is B. Save to a new PNG
filename and use **Open last response comparison** to open it. This uses
the same offline renderer as `response-compare --format difference-png`.

### Apply gain and phase difference limits

In 0.4.30, with a measured design open, choose **Compare response → Apply difference
limits**. Enter a maximum absolute gain difference in dB, a maximum absolute
phase difference in degrees, or both. Blank fields skip their checks. Limits
are finite, nonnegative and inclusive. Zero requires identical values for
that metric on the shared sweep.

Choose any folder or ZIP comparison and save to a new file. Below the chart,
the app shows whether the differences are within the limits. For each
requested metric it shows the signed difference from A to B at the peak and
its frequency. If the sweeps share no frequencies, the app reports that the
limits could not be checked. The verdict applies to the shared frequency range.

Uncheck **Apply difference limits** to make comparisons without applying
the fields. The values stay available until the app closes. The displayed
design and zoom stay in place, and the saved CSV or PNG retains its usual
format. See the [CLI equivalent](OPERATIONS.md#check-gain-and-phase-difference-limits).

### Limit a comparison to a frequency band

In 0.4.31, open a measured design and choose **Compare response → Limit to frequency
band**. Enter the start and end in Hz, then choose a folder or ZIP
comparison. Both saved sweeps must cover the entire band. The CSV and
both chart formats include the band endpoints, with interpolation in log
frequency where needed.

Use **Apply difference limits** alongside the band to check gain or phase
within that interval. The app shows the band and any verdict below the
chart. The displayed design and its zoom stay in place. If coverage is
incomplete, the app explains the error and keeps the last successful export.
Uncheck **Limit to frequency band** to return to the whole shared range.
See the [CLI equivalent](OPERATIONS.md#compare-a-frequency-band).

### Save a response comparison report as JSON

In 0.4.32, choose **Compare with design folder…** or **Compare with design ZIP…**
from **Compare response**, then select **JSON report** or enter a new
`.json` filename. The report includes both measured design summaries,
the signed gain and phase peaks and any active band and limit verdict.
Since 0.4.34, the report includes a SHA-256 fingerprint for each recorded
response so you can match the report to the same sweeps later.
Use **Open last response comparison** to open the saved report. The export
uses the saved sweeps and makes no new simulator calls.
See the [CLI equivalent](OPERATIONS.md#save-a-comparison-report-as-json).

### Check a report against its saved responses

In 0.4.35, open the measured response that served as design A. In **Compare response**,
choose **Verify report with design folder…** or **Verify report with design ZIP…**.
Select the comparison JSON report and then choose design B. The app shows
whether each response matches the fingerprint recorded in the report.
The check uses the full recorded sweeps and runs without ngspice. It keeps
the chart, zoom and last successful comparison export available.
See the [CLI equivalent](OPERATIONS.md#check-the-input-responses-of-a-saved-report).

#### Recompute report results

With design A displayed, choose **Compare response → Recompute report
results**, then **With design folder…** or **With design ZIP…**. Select
the saved comparison JSON and then choose design B.

When both response fingerprints match, the app recalculates the results
using the band and limits recorded in the report. It shows whether the
results agree and identifies any differences under the chart. A report
can agree with the recalculated results and record an exceeded limit.
When results differ, the status shows the first two specific differences,
including the recorded and recomputed values for changed fields. The
CLI receipt lists every difference.
The check runs offline and keeps the displayed design, zoom and last
successful comparison export available.
[CLI equivalent](OPERATIONS.md#recompute-a-saved-comparison).

#### Save a copy of the recomputed report

Choose **Compare response → Recompute report results → Save copy with
design folder…** or **Save copy with design ZIP…**. Select the comparison
JSON, choose design B, then give the copy a new `.json` filename.

The copy uses the band and limits from the report. After both response
fingerprints match, the app saves the recalculated results and displays
any differences it found in the original. The copy becomes available
through **Open last response comparison**. Cancelling or encountering
an error preserves the last successful export. The original files and
the displayed chart stay in place.
[CLI equivalent](OPERATIONS.md#save-the-recomputed-report).

#### Create a comparison bundle

Choose **Compare response → Create comparison bundle…**. Select the saved
comparison JSON, the two measured design ZIPs in A/B order, and a new
destination ZIP. The action is available before opening a design.

The desktop saves the archive after both responses and the recalculated
results match the report. An inconsistent report shows the differences.
The successful archive is available through **Open last response
comparison**. The report and design ZIPs are preserved.
[CLI equivalent](OPERATIONS.md#share-a-comparison-with-its-measurements).

#### Verify a comparison bundle

Choose **Compare response → Verify comparison bundle…** and select a ZIP
created by `response-bundle`. This action is available as soon as the
desktop opens. It checks both archived responses and recalculates the
report from the data in the ZIP.

The result below the chart shows which archived responses match and
whether the recalculated results agree. An invalid archive shows the
validation error. The check works offline and preserves any displayed
design, chart zoom and last comparison export.
[CLI equivalent](OPERATIONS.md#share-a-comparison-with-its-measurements).

#### Inspect the verified comparison

Choose **Compare response → Inspect comparison bundle…** and select a ZIP.
Once it verifies, a separate window shows both measured and target cutoffs,
the signed B-minus-A cutoff difference, the comparison frequency range,
aligned samples, and the peak gain and phase differences. If the report
specified limits, the window shows their verdict.

The summary refers to the ZIP named in its title. An inconsistent or invalid
ZIP shows the verification error below the chart. Inspection works offline
and requires no displayed design.
[CLI details](OPERATIONS.md#read-verified-comparison-details).

#### Explore the comparison plots

Choose **Compare response → Plot comparison bundle…** and select the
portable ZIP. The **Responses** tab overlays both measured gain and
phase traces. The **Differences (B − A)** tab shows the signed
differences on the same frequency grid as the exported CSV.

Each tab has pan, zoom, previous-view and reset controls. The
comparison uses the archived band when one was selected. Disjoint
sweeps show both measured responses with a no-overlap message.
The plots are built offline after verification and leave the
currently displayed design and its zoom in place.

For an exact zoom, enter **Minimum (Hz)** and **Maximum (Hz)** and
choose **Set range** or press Enter. Use increasing positive bounds
within that tab's original view. The fields follow the active tab
and its navigation history. The same range applies to both gain and
phase in that tab.

Click a plot, or enter **Frequency (Hz)** and choose **Inspect**, to
select the nearest aligned sample on the logarithmic frequency axis.
The readout shows the gain and phase for A, B and B minus A. The
frequency marker follows the selection in both tabs and keeps the
current zoom. Turn off Pan or Zoom before selecting by click.
The readout is available over the shared frequency range.

Choose **Inspect visible band** to see the peak gain and phase
differences with their signs and frequencies, the sample count and the
verdict for any recorded limits. Changing the view or tab clears
the summary. Use **Save visible band CSV…** for the difference table
or **Save band JSON…** for the signed peaks, recorded limit checks
and response fingerprints. Exports clip the view to the verified comparison
range and include both endpoints using the recorded responses.
A view outside the shared range needs to be moved or reset.
[CLI option](OPERATIONS.md#export-a-csv-sub-band).

#### Open a design from a comparison bundle

Choose **Compare response → Open design from comparison bundle → Design
A…** or **Design B…**, then select the received ZIP. The app verifies the
complete comparison before displaying the selected archived design. Its
chart, component values and cutoff come from the original measurement.
**Open ZIP folder** locates the received file.

The check is offline and requires only the comparison ZIP. A damaged or
inconsistent bundle leaves the current design and last comparison export
available.

#### Save a design from a comparison bundle

Choose **Compare response → Save design from comparison bundle → Design
A…** or **Design B…**. Select the received comparison ZIP, then choose a
new destination ending in `.zip`. The app checks both archived designs
and the report before saving a byte-for-byte copy of the selected design.
It reports the full destination below the chart. Open the saved file
with **Open design ZIP…** or attach it on its own to share the measurement.

The action works without ngspice or an open design. It keeps the current
chart and last comparison export available. Use a new filename if a file
already exists at the selected destination.
[CLI equivalent](OPERATIONS.md#extract-a-measured-design-from-the-comparison-zip).

#### Export the comparison from a bundle

Choose **Compare response → Export comparison from bundle** and select the
response overlay, difference table or difference chart. Choose the received
ZIP and a new output filename. The audit checks the complete ZIP, then
uses the archived frequency band and any recorded difference limits.
The result and its limit verdict appear below the chart.

Choose **Original report (JSON)…** from the same menu to save the verified
report exactly as it appears in the ZIP. Its recorded settings and output
name are preserved.

Choose **Shareable report (HTML)…** to save both design summaries, the limit
verdict and embedded charts in one offline HTML file.

**Open last response comparison** opens the saved CSV, PNG, JSON or HTML. The action is
available before opening a design and leaves the current measurement and
chart intact. A comparison with a recorded exceeded limit can be exported
when the audit reproduces that result.
[CLI exports](OPERATIONS.md#export-comparison-tables-and-plots-directly-from-the-zip) ·
[CLI report copy](OPERATIONS.md#save-the-original-comparison-report) ·
[CLI HTML report](OPERATIONS.md#export-a-shareable-html-report).

## Design and inspect

In 0.4.10, **Simulate R/C** includes
**Source R · Ω** and **Load R · Ω**. The measured result shows the modeled
source, load and reference passband gain. [Loaded RC model](LOADED_RC.md).

Version 0.4.11 makes the source and load fields
available in **Analytic design** as well. It selects R and C for the target
cutoff with either **Continuous** or **E24** selected.

1. Choose low-pass or high-pass. Enter cutoff in **Hz** and allowed error in
   **percent**. `0.1` means 0.1%, matching the original 0.001 relative tolerance.
2. In 0.4.9, choose **Continuous** or **E24** under **Component values**. In
   **Analytic design**, enter R bounds in **ohm** and C bounds in **nF**.
   The existing continuous ideal-RC proposer generates one candidate and one
   actual ngspice sweep measures it. E24 chooses the nominal in-range pair
   that minimizes the analytic cutoff error. Infeasible or invalid bounds are
   rejected.
3. In **Simulate R/C**, enter the actual resistor in ohm and capacitor in nF.
   The fixed candidate is measured even if it misses the target. Domain bounds
   are the existing physical R/C limits, not a claimed optimizer search domain.
4. Run measured design. Inputs are disabled while the background job runs; the
   window remains responsive. Each run allows one actual simulator attempt,
   <=2 seconds for that simulation and <=1001 frequency samples. Preflight and
   file/plot export take additional time. No automatic retries occur.
5. Inspect measured cutoff, relative target error, call count, circuit values
   and measured gain/phase. The chart marks target and measured cutoff.
   **PASSED**, **TARGET MISSED** and **SIMULATION FAILED** are distinct outcomes.
   A completed run without a measured response lists diagnostic JSON and ZIP
   in the saved-results footer.
   A failed preflight/export is shown as a run error, not a successful circuit.
6. Open results folder to inspect the ordinary raw/exported evidence. Every run
   gets a new unique subdirectory; prior results are not overwritten.

Editing inputs marks the retained chart/metrics as the last saved result until
another run completes. Starting a new run clears the old chart/metrics. Invalid
input never starts a job; an existing chart remains explicitly labeled as old.
Closing during a job waits for the current bounded simulation/export to finish.

## Physics and scope

The model is ideal first-order RC with zero-ohm source, infinite load and
continuous ideal components. The diagram is the supported topology, not a PCB
or schematic editor. Both analytic and manual modes still use the existing
allowlisted template, complex-response parser, independent RC reference check,
target tolerance and raw evidence exports.

The GUI chooses a focused sweep around the target (and the known RC reference
for manual components), spanning roughly two decades each side and limited to
the existing frequency/sample bounds. A target may land exactly on an AC sample,
so extremely small displayed error is a grid-aligned numerical result, not a
general accuracy claim. This is separate from historical benchmark sweeps and
does not change or pool their outcomes. No hardware performance is claimed.

## Historical v0.3.0 verification

Targeted tests cover conversion, bad/nonfinite/infeasible inputs, background
single-job enforcement, failure delivery, optional Tk imports and actual
low/high-pass/missed-target raw audits. The real window has also been operated
with Windows Computer Use: two analytic passes, one measured manual target miss,
busy and stale-result states, invalid input and normal close were observed.
Screenshots are actual app captures, not mockups. This is agent verification;
no completed owner UX review is claimed.

P5-C6 passed `phase5-simple-desktop-v1` on 2026-11-22:

- Current full suite: **516 passed in 126.36 seconds** (JUnit suite 126.335s),
  zero failures/errors/skips; all **111 Python source/script/test hashes** match.
- Fresh isolated installation passed its 509-test suite and real CLI/HTTP
  walkthrough: **27 simulator calls**, 18 raw CLI/ZIP audited, nine JSON matched.
  Later changes affected only the acceptance checker and its tests. All **37
  runtime package files** still match source, wheel and installed bytes.
- Actual button-driven GUI runs: **four simulator calls**, independently audited
  from raw responses/exports. Three used source and one used the fresh installed
  interpreter with `-I`. Invalid input created no fourth source run.

| Origin | Filter / mode | Measured cutoff | Status | Calls |
| --- | --- | ---: | --- | ---: |
| Source window | Low-pass / analytic | 2300 Hz | passed | 1 |
| Source window | High-pass / analytic | 2300 Hz | passed | 1 |
| Source window | High-pass / 1000 Ω, 100 nF | 1591.654910 Hz | target_missed | 1 |
| Installed window | Low-pass / analytic | 2300 Hz | passed | 1 |

The manual case retained its approximately 30.7976% target error. The original
CLI/API deliberate miss also remained a miss. Combined operational evidence is
**31 actual calls: 22 raw audited and nine JSON matched**; test-fixture calls
are separate. No model request or historical benchmark rerun is implied.

Evidence is external under `Automatic_Acceptance/desktop-ui-2026-11-22`:
`fresh-install/`, `current-checker-tests-v3/`, `visible-runs/`,
`installed-visible-runs/`, native `screenshots/`, and the accepted
**`final-acceptance-v3/acceptance.json`**. The source fingerprint is
`7c983eed84135d5b4a64212dda568cfe4d5c84d7607013cee1280e11646588ae`;
wheel SHA-256 is
`41f32d78ae95f2a5b0b1e961f565a1237ec6f2dbae94de6061344874313de8a2`.
Final record, fresh-install record and actual wheel hashes were independently
compared. The metadata checker never launches a model or simulator.

The initial capture check blocked because native JPEG bytes had been named
`.png`. Original drafts were retained; `.jpg` copies are byte-identical, with no
image editing/transcoding. A second draft's wheel-hash field incorrectly held
an image digest; it is explicitly superseded in `v2-provenance-defect.json` and
must not be used as acceptance. Regression tests cover native image formats,
corrupt/mislabeled captures and wheel provenance. Only final v3 is accepted.

To repeat the read-only final audit with an equivalent fresh evidence packet:

```text
python scripts/accept_desktop.py --interface-evidence /evidence/fresh-install --tests-evidence /evidence/current-checker-tests-v3 --source-hashes /evidence/current-checker-tests-v3/source-before.json --gui-evidence /evidence --installed-gui /evidence/installed-visible-runs --output /new/desktop-acceptance
```

`accept_phase5.py` creates the fresh installation/interface evidence; the actual
desktop supplies GUI runs and native window captures. The checker independently
audits numerical exports, package bytes and current tests, refusing skipped,
stale or incomplete evidence. Screenshot encoding/dimensions/integrity/hashes
are checked; visual semantics were inspected by the agent through Windows
Computer Use, not claimed as automatic pixel recognition or owner UX approval.
Original v0.1/v0.2 scientific evidence and release bundles remain source-bound.
