# KiCad reference RC schematic

P8-C2 exports one editable single-sheet KiCad schematic with a 1 kΩ
resistor, a 100 nF capacitor and a three-pin signal connector. R1 and
C1 use revision 1 of the two matching Phase 8 registry entries.
The symbols are embedded and the signal names use local labels.
The schematic has no assigned footprints.

| Net | Expected pins |
| --- | --- |
| VIN | J1.1, R1.1 |
| VOUT | J1.2, R1.2, C1.1 |
| GND | J1.3, C1.2 |

With CircuForge installed from this checkout, write the schematic to
a new path and open it in KiCad's Schematic Editor.

~~~powershell
python scripts/kicad_reference_rc.py export --registry examples/passive-registry-v1.json --output rc-lowpass.kicad_sch
python scripts/kicad_reference_rc.py verify --schematic rc-lowpass.kicad_sch --output connectivity.json
~~~

Verification calls `kicad-cli sch export netlist --format kicadxml`
on a temporary copy. It compares all component values and pin
memberships against the table above. The JSON report records the
KiCad version, file hashes and original XML. Use `--kicad-cli` to
specify the executable if it is outside PATH. An unavailable CLI
produces a blocked receipt.

KiCad 9.0.9 exported the expected three networks and seven pin
memberships. The integration test detected an open wire at C1.1
and swapped VOUT/GND connector pins. The workflow retains an
editable schematic and the raw XML in its connectivity report.
The scope is schematic connectivity. The P8 feasibility decision
governs the placement editor and 3D preview.
[Verification run](https://github.com/Omidf28/CircuForge/actions/runs/48576782854).

## Linked schematic and board project

The project exporter puts the editable schematic, unrouted two-layer PCB
and KiCad project file in one ZIP. It assigns standard footprints to the
schematic symbols and stores their IDs in the matching PCB footprints.
The PCB uses KiCad's root-sheet net names `/VIN`, `/VOUT` and `/GND`.

In the desktop, choose **RC board…**, then **Export KiCad project…**.
The ZIP uses the current placements, including moves and rotations
made since the layout was last saved. The desktop supplies the two
reference parts from its bundled registry.

The Windows source and installed-wheel desktop tests exported an
edited J1 and exercised cancellation, invalid placement and output
protection. KiCad 9.0.9 opened the files from the ZIP produced by the
withdrawn editor in CI and verified J1 at (12.25, 11.5) mm with its
90° clockwise rotation, zero parity findings and four expected opens.
The three footprint-library availability warnings remain in the report.
[Desktop export verification](https://github.com/Omidf28/CircuForge/actions/runs/48765078600).

The checkout also provides a command-line exporter. Omit `--layout`
for the default board or pass a saved placement JSON.

```powershell
python scripts/kicad_reference_project.py --registry examples/passive-registry-v1.json --output rc-lowpass-project.zip
Expand-Archive -LiteralPath rc-lowpass-project.zip -DestinationPath rc-lowpass-project
```

Keep the three extracted files together and open `rc-lowpass.kicad_pro`
in KiCad. The project keeps the component placement and the schematic
associations. Its four connections remain open until the board is routed.

### Reproduce a project export

On the development branch, exporting the same placement to different ZIP
paths produces byte-identical files. The linked schematic uses stable
identifiers and the archive uses fixed metadata. Moving or rotating a
component changes the PCB member and preserves the linked schematic and
project descriptor.

The default and edited layouts matched byte for byte between Windows
command-line exports, an installed Windows wheel built from `70d9ef3`
and Linux CI. The Windows and Linux desktop editors also matched for the
edited layout. KiCad 9.0.9 found zero schematic parity issues and four
expected opens on the native samples. The tests still detected deliberately
changed pad assignments and resistor values.
[Native verification and sample files](https://github.com/Omidf28/CircuForge/actions/runs/48768119631).

## Routed reference RC project

Choose **RC board… → Export routed RC…** in the current checkout or
use `--routed-reference` to export the default 40 × 25 mm two-layer
board with copper connecting VIN, VOUT and GND. The route uses seven
0.25 mm segments on the front copper layer. The `--routed-reference`
flag requires the reference footprint positions and orientations.

The editor and the exporter use the same pad centres and bends.
[Show copper](BOARD_PLACEMENT.md#inspect-the-reference-copper) follows
the net selection in both views. Routed export always includes all three nets.

```powershell
python scripts/kicad_reference_project.py --registry examples/passive-registry-v1.json --routed-reference --output rc-lowpass-routed-project.zip
Expand-Archive -LiteralPath rc-lowpass-routed-project.zip -DestinationPath rc-lowpass-routed-project
kicad-cli pcb drc --schematic-parity --severity-all --format json --output routed-drc.json rc-lowpass-routed-project/rc-lowpass.kicad_pcb
```

Open `rc-lowpass.kicad_pro` in the extracted folder to inspect or edit
the copper. The native test checks connectivity, parity and design rules
both before and after a KiCad save. It also removes the VIN
track from a test copy and checks that KiCad reports the missing link
between J1.1 and R1.1.

KiCad 9.0.9 reported zero open connections, zero schematic-parity
findings and zero design-rule violations on both complete boards.
The three footprint-library availability warnings from the CI runner
are retained in the reports.
[Routed project and DRC reports](https://github.com/Omidf28/CircuForge/actions/runs/48952207356/artifacts/16607631236) ·
[Native verification](https://github.com/Omidf28/CircuForge/actions/runs/48952207356).

### Reroute an edited RC layout

Save the placement JSON in the editor, then run the following from the checkout.

```powershell
python scripts/kicad_reference_project.py --registry examples/passive-registry-v1.json --layout edited.json --autoroute --output edited.zip
Expand-Archive -LiteralPath edited.zip -DestinationPath edited
kicad-cli pcb drc --schematic-parity --severity-all --format json --output edited-drc.json edited/rc-lowpass.kicad_pcb
```

This command accepts [resized v3 layouts](BOARD_PLACEMENT.md#resize-the-board).
The board outline, pad-edge checks, trace search and via search use the
saved dimensions. Use **Export KiCad project…** for an unrouted project
that you can reimport. Keep one rectangular Edge.Cuts outline starting at
(0, 0), with positive dimensions from 10 to 100 mm per side.

The desktop **Export routed RC…** action uses the same algorithm.
With default settings the original placement retains the seven verified segments. Edited
layouts start with orthogonal 0.25 mm tracks on a 0.25 mm grid. Endpoints
snap inside pads. A* connects each next pad to the existing tree for
its net, avoiding other pads and routes. The search tries all six net
orders and scores complete candidates by length plus 0.25 mm per
segment. The model reserves 0.25 mm between different nets and
0.5 mm from copper to the board edge, using rectangular pad bounds.

The search covers only J1, R1 and C1 on this board. If all six front
orders fail, the router revisits orders that completed two nets on F.Cu.
It connects the remaining surface pads on F.Cu, searches outward for a
free through via and routes from the via to the matching plated J1 pin
on B.Cu. The default via has a 0.8 mm diameter and a 0.4 mm drill. It must clear
all pads, other nets and the board edge. Existing front-only solutions
take priority over every two-layer candidate.

The fallback permits at most one via. Search failure does not prove a
layout is impossible. A failed search leaves no partial archive. Run KiCad DRC for
each new layout before relying on it. The desktop does not run native DRC.

### Configure routing from the CLI

The [routing settings](BOARD_PLACEMENT.md#routing-settings) also work with
`--autoroute`. By default this uses the values from the layout file.
`--profile` replaces all four settings for this export. Individual flags
then override those values. Use `--profile Default` to start from the
original settings. The source layout is unchanged.

```powershell
python scripts/kicad_reference_project.py --registry examples/passive-registry-v1.json --autoroute --layout saved.json --output restored.zip
python scripts/kicad_reference_project.py --registry examples/passive-registry-v1.json --autoroute --profile "Wide front only" --output front.zip
python scripts/kicad_reference_project.py --registry examples/passive-registry-v1.json --autoroute --layout edited.json --profile "Narrow with via" --width-mm 0.30 --output custom.zip
python scripts/kicad_reference_project.py --registry examples/passive-registry-v1.json --autoroute --width-mm 0.50 --clearance-mm 0.40 --front-only --output wide.zip
python scripts/kicad_reference_project.py --registry examples/passive-registry-v1.json --autoroute --layout edited.json --width-mm 0.20 --via-mm 1.20 --output narrow.zip
```

Changing width or clearance runs the grid search even on the original
placement. Custom routed projects include the width, clearance, via
diameter and drill in KiCad's Default net class. The front-only option
limits the generated copper. It does not lock the rear layer in KiCad.
Unrouted exports and default routed archives retain their original format.

### Shortening edited routes

After selecting the grid route, the router tries direct or one-bend
connections using horizontal, vertical and 45° segments on the same
layer. It preserves pad terminals, branches and vias. It checks the
entire proposed segment against nearby copper using projections on the
horizontal, vertical and two diagonal axes. A proposal must shorten the
run without adding segments. The checks are conservative and some right
angles can remain. The original reference board bypasses this step.

The following measurements compare P8-C40 and P8-C41 exported PCB files.
Lengths sum the straight segment centre lines in millimetres and exclude
vertical travel through vias. A bend is a non-collinear pair of tracks at
a two-track endpoint on the same net and layer. Branches are excluded.

| Edited placement | Length before | Length after | Bends before | Bends after |
| --- | ---: | ---: | ---: | ---: |
| J1 (12.25, 11.5), 90° | 57.75 | 47.79 | 9 | 6 |
| J1 (9.125, 11.25), 90° | 67.25 | 57.44 | 9 | 6 |
| R1 (18, 8), 180° | 62.75 | 56.60 | 7 | 5 |
| C1 (4, 19), 270° | 47.50 | 41.06 | 10 | 5 |
| rerouted-via-3 | 43.00 | 36.12 | 12 | 8 |
| rerouted-via-4 | 36.75 | 31.92 | 8 | 5 |
| **Total from unrounded lengths** | **315.00** | **270.92** | **55** | **35** |

KiCad 9.0.9 checked all six edited layouts before and after saving.
Each board contained diagonal segments on every routed layer and
passed connectivity, schematic parity and design checks. Three missing
library warnings remain per board. These results concern layout geometry
only. They do not establish better electrical performance.

### Check schematic and PCB parity

Run the native parity check with the board and schematic in the same folder.
The JSON report lists the schematic parity findings and the open connections.

```powershell
kicad-cli pcb drc --schematic-parity --severity-all --format json --output parity.json rc-lowpass-project/rc-lowpass.kicad_pcb
```

KiCad 9.0.9 matched three footprints and seven pad memberships on the
default and rotated placements. All symbol links survived a native
board save and reopen. Both placements had zero schematic-parity
findings and four expected open connections. A changed pad net and
a changed resistor value each produced a parity finding. All six
project tests and 778 Windows regression tests passed. An installed
Windows wheel also exported the three-file ZIP from outside the checkout.
[Tested project and reports](https://github.com/Omidf28/CircuForge/actions/runs/48648298294).

References
[KiCad schematic file format](https://dev-docs.kicad.org/en/file-formats/sexpr-schematic/) and
[KiCad CLI reference](https://docs.kicad.org/9.0/en/cli/cli.html).
