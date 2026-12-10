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

References
[KiCad schematic file format](https://dev-docs.kicad.org/en/file-formats/sexpr-schematic/) and
[KiCad CLI reference](https://docs.kicad.org/9.0/en/cli/cli.html).
