# Wire a passive circuit

In the development desktop, choose **Schematic…**. The initial example
has two 1 kΩ resistors in series between VIN and VOUT. A 100 nF capacitor
connects each stage output to GND. Start with the included
[drawing](../examples/passive-ladder.json) or inspect the corresponding
[editable KiCad board](../examples/passive-ladder.kicad_pcb).

## Measure gain and phase in 0.5.2

Choose **Schematic… → Example → Simulate AC**. The desktop runs one
ngspice job at a time. It reads the ngspice executable and results folder
from the main window. In the standalone build, leave the executable field
empty to use the bundled console unless an environment override is set.
Apply any edited value first. If you change the circuit while the job
runs, the saved data belongs to the earlier snapshot. Simulate again
to plot the updated circuit.

The source is an ideal 1 V AC input with zero source resistance at J1.1.
J1.2 is unloaded and J1.3 is ground. The sweep covers 1 Hz through 1 MHz
at 200 points per decade. The plot shows VOUT/VIN in dB and phase in
degrees. Move over either curve to read a measured sample. Dashed lines
mark crossings of −3.0103 dB relative to VIN. A general passive circuit
can have multiple crossings or none. This level is a half-power cutoff
for the example with unity DC gain. It is not a passband-relative cutoff
for an attenuating divider.

**Open results folder** shows the drawing snapshot, generated circuit.cir,
response.csv, measurement.json and the simulator logs. The measurement
file is written only after the complex AC samples pass the nodal check.
The output is generated from validated connections and numeric component
values. The editor does not accept SPICE commands. Supported values span
1 mΩ to 1 TΩ and 1 fF to 1 F using the notation below. A circuit connected
from VIN to VOUT only through ground has no signal path and is rejected.

For the included ladder let x = j·2πf·RC. The second stage loads the
first, giving H = 1 / (1 + 3x + x²). At half power, (2πfRC)² equals
(√53 − 7) / 2. With both resistors at 1 kΩ and both capacitors at
100 nF, the predicted crossing is 595.620113 Hz. ngspice 47 measured
595.619866 Hz using log-frequency interpolation. The 1 kHz sample
was −5.932126 dB at −72.199393°.

## Edit the example

1. Select R2, enter `4.7k`, then press Enter or **Apply value**. Drag R2
   to another grid position. The wires stay attached to its pins.
2. Select a wire in the side list and choose **Delete selected**. The
   status line identifies an open pin if the circuit is incomplete.
3. Click one green terminal and then the other to reconnect. Click a
   connected terminal again as the start of a new wire to make a branch.
   A crossing alone never joins two wires. Esc cancels a pending wire.
4. Choose **Preview PCB** to inspect the current placement. The dashed
   lines are connection guides. Reopen the preview after edits.
5. Use **Save as…** for a drawing you can reopen, even if unfinished.
   **Export KiCad PCB…** creates a separate board. Pick a new filename
   for each save. Board export does not save the drawing.

## Build a high-pass network from scratch

Click **New**. Select **Header**, then click an empty cell on the left.
Add a capacitor and a resistor the same way. For each passive the left
pin is 1 and the right pin is 2. J1 has VIN, VOUT and GND from top to bottom.

| First pin | Second pin |
| --- | --- |
| J1.1 | C1.1 |
| C1.2 | R1.1 |
| R1.1 | J1.2 |
| R1.2 | J1.3 |

The resulting board has C1 in series and R1 between output and ground.
Try **Undo** or **Redo** to step through changes. Deleting a part also
removes its wires. Undo restores them together.

## Limits of this preview

The 5 × 4 grid maps to a 70 × 56 mm board at 14 mm pitch. Each passive
uses an 0805 footprint. J1 is a vertical three-pin 2.54 mm header. Values
are positive decimals in ohms or farads. Use k or M for resistors and
p, n, u or m for capacitors. Values are transferred as KiCad labels.

The editor checks for disconnected pins, shorted passives or ports,
and isolated groups. The ideal simulation does not check part ratings,
parasitics or tolerances. Only explicit pin pairs determine nets. Internal nets are
named N1, N2 and so on. The PCB has no routed copper. Continue placement,
routing and design-rule checks in KiCad.

The JSON is a CircuForge drawing. The export does not include a linked
KiCad schematic. Custom networks cannot be opened in the separate fixed
RC board editor. Earlier 0.5.0 and 0.5.1 builds lack the custom AC command.
