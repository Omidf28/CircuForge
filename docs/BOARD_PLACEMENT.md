# Reference RC placement prototype

The owner approved P8-H1 on 2026-12-10 for the reference 1 kΩ / 100 nF
RC circuit. The prototype uses a 40 × 25 mm rectangular board with two
copper layers and top-side placement.

Open **RC board…** in the CircuForge desktop, or run
`python -m circuforge.desktop.board_editor`. Drag a part, or select it
and edit its coordinates. **Rotate 90°** rotates the selected part
clockwise about its footprint origin. The origin of the board is its
upper-left corner. X increases right and Y increases down, in mm.

**Save layout as…** writes a versioned JSON layout. **Open layout…**
restores the component identities, pin mapping, positions and rotations.
The design ID determines the three fixed footprints and their nets.
The editor accepts drafts with geometry issues and reports them,
including rotated courtyards outside the board and overlapping
courtyard rectangles. Layout JSON stores placement data. Dashed lines
are guides for the logical nets.

R1 and C1 use the standard 0805 resistor and capacitor footprints.
J1 uses the three-pin 2.54 mm through-hole vertical header.
Courtyard extents, pad dimensions, pad centres and drill diameters
were checked against the pinned KiCad footprint library. All seven
pad-to-net assignments matched the accepted P8-C2 XML netlist.
[R1 footprint](https://github.com/KiCad/kicad-footprints/blob/7ebfa6b23cc292a56f751b7b5f4a0e12eeef69dd/Resistor_SMD.pretty/R_0805_2012Metric.kicad_mod) ·
[C1 footprint](https://github.com/KiCad/kicad-footprints/blob/7ebfa6b23cc292a56f751b7b5f4a0e12eeef69dd/Capacitor_SMD.pretty/C_0805_2012Metric.kicad_mod) ·
[J1 footprint](https://github.com/KiCad/kicad-footprints/blob/7ebfa6b23cc292a56f751b7b5f4a0e12eeef69dd/Connector_PinHeader_2.54mm.pretty/PinHeader_1x03_P2.54mm_Vertical.kicad_mod).

## Preview the same layout in 3D

Choose **3D preview…** in the board editor. Drag in the preview to
orbit and use the scroll wheel or the zoom buttons to zoom. **Reset
view** fits the current layout. Moving, rotating or reopening a layout
updates the scene while preserving the camera.

The scene uses the same millimetre coordinates, pad centres and
rotated courtyard extents as the placement editor. The board is drawn
with a 1.6 mm thickness. The translucent component bodies are
footprint-based placeholders with illustrative heights. The preview
supports geometry review of the reference circuit.
