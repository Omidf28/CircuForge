# Wire a passive circuit

In the development desktop, choose **Schematic…**. The initial example
has two 1 kΩ resistors in series between VIN and VOUT. A 100 nF capacitor
connects each stage output to GND. Start with the included
[drawing](../examples/passive-ladder.json) or inspect the corresponding
[editable KiCad board](../examples/passive-ladder.kicad_pcb).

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
and isolated groups. It does not validate electrical performance or part
ratings. Only the explicit pin pairs determine nets. Internal nets are
named N1, N2 and so on. The PCB has no routed copper. Continue placement,
routing and design-rule checks in KiCad.

The JSON is a CircuForge drawing. The export does not include a linked
KiCad schematic. Custom networks cannot yet be simulated in CircuForge
or opened in its separate fixed RC board editor. The published 0.5.0
wheel and the original 0.5.1 preview predate this feature.
