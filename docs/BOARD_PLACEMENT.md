# Reference RC placement prototype

The owner approved P8-H1 on 2026-12-10 for the reference 1 kΩ / 100 nF
RC circuit. The prototype starts with a 40 × 25 mm rectangular board with two
copper layers and top-side placement.

Open **RC board…** in the CircuForge desktop, or run
`python -m circuforge.desktop.board_editor`. Drag a part, or select it
and edit its coordinates. **Rotate 90°** rotates the selected part
clockwise about its footprint origin. The origin of the board is its
upper-left corner. X increases right and Y increases down, in mm.

Set **Grid (mm)** to 0.25, 0.5 or 1 to snap dragged footprint origins
to that interval from the board origin. Closely spaced lines are drawn
at a wider multiple of the selected interval. Choose **Off** for free
dragging. **Move** uses the values entered in **X (mm)** and **Y (mm)**
directly, including when the grid is enabled. The grid is a per-window
setting.

Click the board or Tab to its focus outline, then use the arrow keys
to move the selected footprint. Each key press shifts it by the grid
interval, or by 0.1 mm with the grid off. Movement starts from the
current coordinates and each move can be undone.

Use **Undo** and **Redo** to step through up to 50 layout changes,
including placement and committed copper edits. The shortcuts are
**Ctrl+Z** and **Ctrl+Y** or **Ctrl+Shift+Z** in both 2D and 3D.
During manual routing these act on individual bends and vias until
the stroke is committed. A drag counts as one move on release.
After undoing a change, a new edit discards the redo steps. Opening a saved
layout starts a new history. Saving keeps the current history in the editor,
and the JSON contains the current placement.

**Save layout as…** writes a versioned JSON layout. **Open layout…**
restores the board size, component identities, pin mapping, positions, rotations
and applied routing settings.
The window title marks edits that differ from the last saved or opened
layout. Before replacing an edited layout or closing the board or desktop,
choose **Yes** to save to a new JSON file, **No** to discard the edits, or
**Cancel** to continue editing. A cancelled or failed save leaves the draft
open. Exporting KiCad files does not save the editable JSON layout.

The design ID determines the three fixed footprints and their nets.
The editor accepts drafts with geometry issues and reports them,
including rotated courtyards outside the board and overlapping
courtyard rectangles. Pink outlines and an exclamation mark identify
the affected footprints. A dashed rectangle shows the overlap area.
When a footprint is far outside the board, its warning label stays
near the relevant edge. The 3D preview shows the same warnings and
tints the affected component bodies. Move or rotate the indicated
parts until the warnings clear before exporting to KiCad.

Layout JSON stores placement data. Dashed lines between pads are
guides for the logical nets.

Use **Placement report…** to save the current draft as a versioned
JSON report. It records the board size, footprint positions and rotations,
courtyard bounds, pad centres and nets, and any geometry findings.
Bounds are listed as `[min_x, min_y, max_x, max_y]` in board millimetres.
The report's geometry status covers footprint placement. Use
**Save layout as…** for an editable CircuForge layout file.
Use **Open report…** to verify a report and restore its embedded layout
as an unsaved draft. The app recomputes the board, courtyard, pad and
geometry fields from the embedded coordinates before prompting about
any unsaved edits. A consistent report can restore a draft that has
placement warnings.

Choose **Compare… → With saved layout…** or **With placement report…**
to compare the current draft with a JSON baseline. Use **With KiCad file…**
to compare directly with a supported `.kicad_pcb` or a CircuForge KiCad
project ZIP. The same reference-board validation used for import applies.
The table shows the
baseline, a snapshot of the current placement, and their differences for
each footprint. Positive X and Y differences point right and down.
The angle is the shortest signed turn from baseline to current, with
clockwise positive and a half-turn shown as +180°.
In the map above the table, a dashed outline marks a changed footprint's
baseline position and a solid outline marks its snapshot position. Arrows
point from the old origin to the new one. Pad 1 markers make a half-turn
visible even when the footprint outline is symmetric. The map includes
footprints that extend past the board outline.
The **Placement geometry** panel lists new, resolved and remaining
out-of-bounds or courtyard overlap findings. An overlap between the
same two footprints remains a finding even when the overlap area changes.
Use **Save CSV…** in the comparison window to save that snapshot with one
row per footprint and numeric columns for both poses and their differences.
Choose a new filename to keep existing exports intact.

Choose **VIN**, **VOUT** or **GND** in the **Net** selector to see its
pin IDs and highlight the corresponding pads and dashed guides. The
highlight follows component moves, rotations and restored layouts.
Select **All nets** to see every guide. Changing the selected net
leaves the saved layout and KiCad export data intact.

R1 and C1 use the standard 0805 resistor and capacitor footprints.
J1 uses the three-pin 2.54 mm through-hole vertical header.
Courtyard extents, pad dimensions, pad centres and drill diameters
were checked against the pinned KiCad footprint library. All seven
pad-to-net assignments matched the accepted P8-C2 XML netlist.
[R1 footprint](https://github.com/KiCad/kicad-footprints/blob/7ebfa6b23cc292a56f751b7b5f4a0e12eeef69dd/Resistor_SMD.pretty/R_0805_2012Metric.kicad_mod) ·
[C1 footprint](https://github.com/KiCad/kicad-footprints/blob/7ebfa6b23cc292a56f751b7b5f4a0e12eeef69dd/Capacitor_SMD.pretty/C_0805_2012Metric.kicad_mod) ·
[J1 footprint](https://github.com/KiCad/kicad-footprints/blob/7ebfa6b23cc292a56f751b7b5f4a0e12eeef69dd/Connector_PinHeader_2.54mm.pretty/PinHeader_1x03_P2.54mm_Vertical.kicad_mod).

## Routing settings

Choose **RC board… → Routing…** in the development desktop. Select
values in millimetres and click **Apply** to show the updated copper in
the editor and any open 3D preview. **Cancel** discards the pending
changes. **Defaults** fills in the original values for you to apply.

Use **Profile** to fill in all four fields. Editing a field changes
the label to **Custom** unless the values match another profile.

| Profile | Track width | Clearance | Via diameter | Back layer |
| --- | ---: | ---: | ---: | --- |
| Default | 0.25 | 0.25 | 0.80 | One via if needed |
| Wide front only | 0.50 | 0.40 | 0.80 | Disabled |
| Narrow with via | 0.20 | 0.25 | 1.20 | One via if needed |

These are starting values for the RC routing search. Check your board
manufacturer's design rules separately.

| Control | Choices | Default |
| --- | --- | --- |
| Track width | 0.20, 0.25, 0.30, 0.40, 0.50 | 0.25 |
| Copper clearance between nets | 0.20, 0.25, 0.30, 0.40 | 0.25 |
| Via diameter | 0.80, 1.00, 1.20 | 0.80 |
| Allow vias between layers | On or off | On |

Clear the checkbox to keep all traces on F.Cu. This disables the via
diameter selector. The drill stays at 0.40 mm and the edge clearance at
0.50 mm. If no complete route fits, the editor displays guides and
blocks routed export. Try a different placement or change the settings.

After **Apply**, use **Save layout as…** to keep the settings. The
unsaved-change indicator includes settings even when no part moved.
The file records the values, so changing a profile later cannot alter a
saved design. Open the JSON with **Open layout…** to restore it.

At 40 × 25 mm, default settings keep the original v1 file format.
Older v1 layouts always restore defaults. Other routing settings use v2.
Custom dimensions without locks use v3 and preserve all four routing settings.
Layouts with placement locks use v4 unless keep-outs require v5 or
mounting holes require v6. Polygon outlines require v7, including when
locks, keep-outs or holes are present. Manual copper takes precedence
and uses v8 for zero or one via and v9 for two to eight vias.
Any locked net selects v10, including boards without vias.
Enabling the rear ground plane wraps the underlying version in v11.
These formats include size and routing settings.
Placement reports and imported KiCad files carry size and placement
into the editor and retain its current rules.
**Export routed RC…** writes copper and the custom net class to a KiCad
project. The layer limit applies to CircuForge routing only.

## Auto place the RC components

Choose **RC board… → Auto place** below the position controls.
CircuForge compares up to 24 arrangements of R1 and C1 along the pin
row of J1. It points the two VOUT terminals toward one another, tries
both sides of the header and checks several offsets. With no locks it keeps J1
fixed whenever candidates fit there. If none fit, the group may slide
inside the board while keeping the connector angle. The search uses
the current size and routing rules. The manual drag grid does not
constrain the generated positions.

Each candidate must fit inside the outline, have no overlapping
courtyards and route completely. Generated positions use a 0.5 mm
courtyard inset. Locked positions still undergo pad clearance checks. The score
is the sum of straight and diagonal track lengths in mm across both
layers. It excludes vertical via barrels. The search compares actual
routes and can miss a better arrangement outside its candidate set.
Inspect mechanical clearances separately and run KiCad DRC on your
export before using a custom layout.

If an improvement is found, **Show copper** turns on and the status
line reports the original and new lengths. A draft without a route
can be repaired if a candidate passes. Ties and unsuccessful searches
keep the original placement. **Undo** restores all three parts in one
step. Use **Save layout as…** or **Export routed RC…** to keep a result.

### Lock components for automatic placement

Under **Lock for Auto place**, tick any combination of J1, R1 and C1.
For example, tick J1 and R1 to let only C1 move. Then click **Auto place**.
The checked parts keep their exact X, Y and rotation even if the search
would otherwise shift the group to fit. When a passive is locked and
J1 is free, the search can reposition J1 relative to the locked passive.
An all-locked board or an impossible set of locks keeps the original
layout. Clear a checkbox to release that part.

**Scale centres** also skips locked parts. Explicit manual moves and
rotations in the editor and preview still work. The new position then
becomes the fixed position for the next automatic operation. **Undo**
and **Redo** include lock changes as separate steps.

**Save layout as…** preserves the locks. Placement reports also include
them. Older layouts open with all parts free. With no keep-outs,
removing the last lock restores the applicable v1–v3 save format. KiCad export carries the
resulting positions and rotations. The automatic placement checkboxes
are local to CircuForge and a KiCad import starts with all parts free.

## Add mounting holes

Open [the example](../examples/rc-lowpass-holes.json) with **Open layout…**
or add two holes to the original board as follows.

1. Choose **RC board… → Holes… → New**. Enter centre X **13**, Y **10**
   and diameter **3.2** in mm, then click **Apply**.
2. Repeat with X **36**, Y **21** and diameter **2.2**. Coordinates start
   at the upper left. X increases to the right and Y increases downward.
3. Turn on **Show copper** and open **3D preview…**. The two openings
   pass through the substrate. Each bore has 48 facets in the preview.
   KiCad receives a circular drill at the specified diameter.
4. Select **H1** or **H2** under **Holes…** to change the centre or
   diameter, or choose **Delete**. Deleting a hole renumbers the others.
   **Undo** and **Redo** restore a whole change at once.

Up to eight holes are supported. Use 1–8 mm diameters with up to two
decimal places and centre coordinates with up to three. Each dashed
square adds 0.75 mm beyond the hole on all sides. These squares must
fit inside the outline and cannot overlap one another. They stay fixed
when scaling component centres. Placement checks use the full square,
and tracks and vias on either layer must also clear it by the routing
clearance. A draft conflict blocks board export. Verify screw heads and
washers separately. Use a larger **Keep-outs…** rectangle if needed.

**Save layout as…** preserves holes with locks, keep-outs and routing
settings. On a rectangular board without custom vertices, removing the
last hole restores the applicable v1–v5 format.
KiCad exports use unconnected board-only non-plated through-hole (NPTH)
footprints with a front courtyard showing the square. The routing margin
is enforced in CircuForge. It does not create a KiCad copper rule area.
The desktop can reimport these footprints from an unrouted reference
board. Keep their references consecutive from H1 and use zero rotation.
The separate pcbnew placement script expects the original three parts.

## Reserve space on both layers

For a working example, choose **Open layout…** and select
[rc-lowpass-keepout.json](../examples/rc-lowpass-keepout.json). Enable
**Show copper** to inspect the detour. To recreate it from scratch,
start with the reference placement and follow these steps.

1. Open **RC board… → Keep-outs…** and choose **New**.
2. Enter **Left**, **Top**, **Right** and **Bottom** in mm from the top
   left of the board. X increases rightward and Y increases downward.
   Try **12, 7, 14, 13** on the original board. This reserves a 2 × 6 mm
   rectangle across the original VIN and VOUT paths.
3. Press **Apply**, then **Show copper**. The traces bend around the marked
   area. Check both faces in **3D preview…**. Dashed connection guides
   can cross a keep-out because they represent connectivity only.
4. Reopen **Keep-outs…** and choose **K1** to edit it or press **Delete**.
   Each applied change supports **Undo** and **Redo**.

Use up to eight distinct rectangles with up to three decimal places.
Include the required mechanical margin in the rectangle. This reserves
space without drilling a hole or modeling a fastener. The coordinates
stay fixed during **Scale centres**. A resize cannot clip a keep-out.

The editor flags a component courtyard crossing a keep-out. You can
save that draft or move the component manually. **Auto place** tries
legal layouts while respecting locked components. When no candidate
fits around an unlocked header and no parts are locked, it can try
moving the group beside a keep-out. A search can still fail. Conflicts
block PCB export and incomplete routes block routed export.

The router includes the track or via radius and the current clearance
on both copper layers. It checks diagonal shortcuts against the same
rectangles. Save the layout as JSON to preserve the rectangles, locks
and routing settings together. Removing the final keep-out restores
the applicable v1–v4 save format when there are no holes or custom vertices.

Both PCB and project exports include KiCad rule areas that prohibit
tracks, vias, pads, copper pours and footprints on F.Cu and B.Cu.
The desktop can import these rectangles from an unrouted board.
Partial restrictions, arbitrary polygons, filled copper and routed
boards are outside the placement import format.

## Edit the board outline

Open **RC board… → Size & shape…**. Choose an outline and press **Apply**.
For a quick example, use **Open layout…** to load one of these files.

| Example | How to reproduce it on a 40 × 25 mm board |
| --- | --- |
| [Rounded](../examples/rc-outline-rounded.json) | Choose **Rounded** and enter a 4 mm radius. |
| [L-shaped](../examples/rc-outline-l.json) | Choose **L · Bottom right** and enter cut width 10 and height 8 mm. |
| [Notched](../examples/rc-outline-notch.json) | Open this eight-corner outline and enable **Show copper** to inspect the detour below the notch. |

**Rounded** uses 12 straight segments per quarter turn, with coordinates
rounded to 0.001 mm. KiCad receives the same segments. Use a radius of
at least 0.5 mm and less than half the shorter side. For an L shape,
choose any corner. Keep both cut dimensions smaller than the corresponding
board dimensions. **Rectangle** removes the custom vertices.

Choose **Edit edges** to work directly on the canvas. Drag an amber corner
to move it or drag a cyan midpoint to add a corner. Midpoints appear on
edges at least 24 screen pixels long. Right-click a corner to remove it.
Each valid release takes effect immediately. Use **Undo** or **Redo**
for individual edits and **Close** to return to moving parts. The grid
applies to drag coordinates. **Esc** cancels an uncommitted drag.

Keep one closed loop with 3–64 corners spanning the width and height.
Edges must be at least 0.05 mm long. Self-intersections, touching edges,
redundant collinear corners and cuts through a keep-out or drill margin
are rejected. A cut through a component courtyard leaves a flagged draft.
Move the part or try **Auto place** before exporting. Diagonal shortcuts
require room for the entire segment bounding box and edge margin. This
conservative check can retain bends near an inside corner.

The desktop accepts one closed chain of straight KiCad **Edge.Cuts**
lines in an unrouted reference board. Individual lines can be reversed
or reordered. Arcs, multiple loops and internal cut-outs are unsupported.
Use the desktop for polygon import. The separate pcbnew placement script
expects a rectangular outline.

## Resize the board

Click **Size & shape…** beside **Show copper**, enter width and height in mm
and click **Apply**. Each side supports 10 to 100 mm with up to three
decimal places. These limits bound the routing grid. The two copper
layers, 1.6 mm illustrated thickness and upper-left origin stay fixed.
The title shows the applied dimensions.

**Keep shape** scales the current outline along each axis. Unequal
scaling also stretches rounded corners. Select **Rounded** again to
set a new uniform radius. Changing size keeps absolute footprint positions by default. Enable
**Scale centres** to move unlocked pad centroids proportionally in X and Y.
For unlocked J1 this moves the middle pin proportionally. Each moved courtyard stays
at least 0.5 mm inside the edges in this mode. The packages, pin pitch,
rotations and copper widths keep their physical dimensions. Scaling
does not resolve overlaps. Move conflicting parts or undo the resize
if the editor shows geometry findings.

**Undo** reverses the size change and all resulting moves together.
An open preview fits the new outline. **Show copper** recomputes an
automatic route or checks existing manual tracks against the current
rules. An invalid draft can be saved as JSON.
Routed export requires valid geometry and a complete route.
The comparison map shows a dashed previous outline when sizes differ.
The CSV continues to describe part changes only.

## Draw and edit copper

Choose **RC board… → Route**. Keep **All nets** selected to see all
nearby copper. The editor starts with the displayed tracks. Choose
**Start blank** to draw everything yourself. This is one undo step.

### Draw a connection

1. Click a pad on F.Cu, then click intermediate points to add bends.
   Finish on another pad of the same net. Pad clicks snap to the pad
   centre. Other clicks use the active grid or 0.01 mm with the grid off.
2. To reproduce the [VIN detour](../examples/rc-manual.json), start
   at J1.1 and click near (9, 7) and (16.09, 7) mm. Finish at R1.1.
   The first completed stroke replaces the old VIN route and preserves
   the other nets. The original remains visible while drawing.
3. VOUT has three pads. Connect J1.2 to R1.2, then R1.2 to C1.1. The
   second stroke adds to the incomplete net. Starting a new connection
   on an already complete net replaces that net when you finish.
4. For the [rear GND example](../examples/rc-manual-via.json), start
   at C1.2, place a bend near (23, 18) mm and press **Via**. Continue
   on B.Cu to J1.3. Only the header has through pads. Press **Via**
   at a new bend to switch back to F.Cu for a surface mount pad.
   Manual routing permits up to eight vias across all nets when enabled.
   Automatic routing still uses at most one.

### Guide a stroke around obstacles

Enable **Smart 45°** in **Route**. Move the pointer from a pad toward
another pad to preview horizontal, vertical and diagonal tracks.
Green indicates F.Cu and blue indicates B.Cu. A red preview blocks
the click. Click to fix an intermediate point or finish on a pad.
**Back** removes all bends generated by the last click or the last
layer change. Dragging existing tracks still uses free angles.

* Open [the VIN example](../examples/rc-smart-detour.json), click
  J1.1 at (7, 9) and move to R1.1. The preview goes around the keep-out.
* To reproduce [the GND example](../examples/rc-smart-vias.json), click
  C1.2, then (23, 18), **Via**, (11, 18), **Via** and J1.3. The middle
  section runs on B.Cu. Keep the grid off for these coordinates.

The search tries both shortest bend orders, then explores a 0.5 mm
grid from the last point for up to 512 queue entries. It stays on the
selected layer and leaves other nets fixed. It can miss narrow gaps
or long detours. Try an intermediate point, change layers or turn off
**Smart 45°**. The same clearance and connectivity checks apply.

**Back** or Backspace removes the most recent drawing step. **Cancel**,
Esc or right-click cancels the pending stroke. Finish or cancel it
before saving. To erase one net, select it in **Net** and use
**Clear net**. Hidden nets still participate in clearance checks.

### Push nearby tracks aside

Enable **Route → Shove** before drawing. On the default board, leave
the grid and **Smart 45°** off. Click J1.1 at (7, 9) and move to
(12, 11.4). The original VOUT line stays visible while the amber
preview bends around the pointer. Click there, then finish on R1.1.
Compare with the [saved example](../examples/rc-shove.json).

**Back** restores the previous waypoint and its surrounding tracks.
**Cancel** discards the stroke and its proposed changes. After finishing,
**Undo** restores both nets together. Disabling Shove affects future
clicks. Existing track drags still use the regular clearance checks.

Each click can reroute up to six segments on the same layer. The editor
compares a local detour with a second attempt that can displace further
tracks. It picks the shorter valid result and prefers local movement on
ties. Each original segment moves at most once. Endpoints, vias and
pads stay fixed. Replacement segments use 45° guidance and stay within
the 64-segment board limit. With **Smart 45°**
enabled, the editor can also detour the new stroke if a shove fails.
A red preview blocks the click. Try another waypoint or layer.

### Protect a net and shorten the remaining copper

With **Route** active, select a routed net under **Net** and press
**Net lock**. Locking the first net captures the displayed
route as manual copper. Return to **All nets** to see the whole board.
The lock protects that net's tracks and vias from edits, shoves and
optimization. Unlock all nets before **Start blank** or **Auto route**.
Component locks are separate. Moving a part can still disconnect a pad.
Route locks belong to CircuForge layouts and do not constrain editing
in KiCad.

Open [the chain example](../examples/rc-chain.json). It was drawn
from J1.1 via (12, 15.1) to R1.1 with Shove enabled, Smart 45° off
and the grid off. VIN pushed VOUT, which displaced GND. VOUT was
then locked. Press **Optimize** to shorten the complete board from
62.980 mm to 57.562 mm. **Undo** restores the earlier route.

Optimization tests shorter horizontal, vertical and diagonal connections
between existing points. It preserves pad contacts, branches, layer
changes and locks. It applies only a shorter result that passes the
board checks. This local search can leave further improvements available.

### Add a rear ground plane

Choose **RC board… → Route → GND plane** on a complete route. Select
**All nets** or **GND** and turn on copper visibility. The green area
shows the rear pour. The editor reports its polygon area in mm² before
subtracting drill openings. Use the bottom view in the 3D preview to
see the plane. Selecting VIN or VOUT hides it. Undo and Redo include
the plane setting. Try the [two-via example](../examples/rc-ground-plane.json).

The fill follows the outline on a 0.25 mm grid with a 0.5 mm edge
margin. It avoids keep-outs, hole reservations, non-ground through
pads, foreign vias and rear signal tracks. The fill retains only strips
connected by shared edges to the GND pin J1.3. Conservative clearances
can exclude narrow gaps. Existing GND traces stay in place. Incomplete
or invalid routes have no pour and cannot be exported as routed copper.

**Save layout as…** stores the option and recomputes geometry when
opened. **Export routed RC…** embeds the filled B.Cu zone in the
editable KiCad project. Unrouted exports remain free of copper.
KiCad recalculates the zone with its own rules when refilled, so the
boundary and area can change. Recheck clearances and mechanical margins
after refilling. The preview does not predict electrical performance.

### Inspect Gerber and DFM

Open **RC board… → Route → Gerber / DFM**. The current board view
reads the same Gerber bytes as the exporter. It refreshes after a
committed edit, Undo, Redo or a routing profile change. Finish any
in-progress stroke before reviewing the final geometry.

Use the layer checkboxes to isolate copper, paste, mask, outline or
silk. The view is from the top, including B.Cu. Switch off F.Cu to
inspect B.Cu below it. Drag to pan, use the wheel or + and − to zoom,
and choose **Fit** to reset. Drill files are separate from the artwork.

**Open ZIP / GBR…** previews a saved CircuForge archive or a single
layer. The reader accepts the exported 4.6 metric, positive, linear
RS-274X subset with circular and rectangular apertures. Its limits
are 2 MB, 16 ZIP entries and 12,000 objects per layer. Arbitrary
Gerber dialects, aperture macros, arcs and negative polarity are
unsupported. The preview never changes board geometry. Select
**Current board** to return to live checks. An opened file has no
live DFM assessment.

The local RC profile checks placement, routed connectivity, copper
geometry and the following minimums. All distances are in mm.

| Check | Minimum |
| --- | ---: |
| Track width and clearance setting | 0.20 each |
| Annular ring | 0.15 |
| Drill diameter | 0.30 |
| Gap between hole walls | 0.25 |
| Hole wall to board edge | 0.50 |
| Mask web between opening bounds | 0.10 |

The active routing settings still apply. Mask web calculations use
conservative rectangles around the openings. An enabled ground plane
must have a positive connected area. A failed check blocks ZIP export.
Fix errors in the board editor. A routing failure stops dependent checks.
This profile does not certify any manufacturer's process, electrical
performance, assembly clearances or component sourcing.

### Export Gerber, Excellon and BOM

Finish or cancel the active stroke. Choose **RC board… → Route →
Export ZIP…** and a new ZIP filename. The exporter uses the current
board and routing profile even when only one net is visible. It rejects
invalid geometry, incomplete routing and existing files. It runs offline.

From a checkout with the package installed, run either command.

```console
python -m circuforge.fabrication --output rc-default.zip
python -m circuforge.fabrication --layout examples/rc-ground-plane.json --output rc-plane.zip
```

| File | Contents |
| --- | --- |
| rc-F.Cu.gbr, rc-B.Cu.gbr | Copper, pads, via lands and the optional rear pour |
| rc-F.Mask.gbr, rc-B.Mask.gbr | Positive mask openings at pads and mounting holes |
| rc-F.Paste.gbr | Front stencil openings for R1 and C1 |
| rc-F.SilkS.gbr | Front vector references, omitted where no clear site fits |
| rc-Edge.Cuts.gbr | Closed outline along the centre of a 0.05 mm line |
| rc-PTH.drl | Plated header holes and any vias |
| rc-NPTH.drl | Unplated mounting holes, only when present |
| BOM.csv | Reference, quantity, schematic value, footprint and mounting method |
| PickPlace.csv | Pad centroid, side, CCW angle, reference, value, footprint and mount |
| DFM.csv | Local checks and results for the exported board |

PickPlace.csv uses the arithmetic mean of the pad centres for each
reference footprint. J1 is centred on pin 2. Filter Mount to SMD for
R1 and C1 only. All parts are on Top. Rotation is counterclockwise
from the library footprint's zero orientation, in degrees modulo 360.
For example, C1 at 90° clockwise in the editor exports as 270°.
Confirm the machine's origin, rotation offsets and pickup centres
with the assembler.

RS-274X uses 4.6 metric coordinates. Excellon uses explicit decimal
millimetres. All files share the board's top-left origin, X right and
Y up. Negative Y is expected. Do not mirror the bottom artwork.
This two-layer export assumes tented vias, zero mask expansion and
1:1 paste. An empty silk layer is omitted. The pour uses the editor's
cached geometry. A later refill in KiCad can produce different artwork.

The reference BOM specifies 1 kΩ and 100 nF 0805 passives and a vertical
three-pin 2.54 mm header. It supplies no vendor part numbers, voltage
ratings or tolerances. Review those choices, mask clearances, drill
capabilities and stack-up with the fabricator before ordering.

For an independent readback, install `gerbonara==1.6.3` in a test
environment and run `python -m pytest -W error::SyntaxWarning scripts/check_fabrication.py`.
This checks the layer assignments, outline, trace endpoints, widths and
drills on four examples, including a rotated connector. KiCad comparisons
run separately in CI.

### Reshape an existing track

Drag a line to insert a bend, drag its round handle to move the bend,
or right-click a two-segment bend to straighten it. Shared junctions
move together. Endpoints at pads and vias remain anchored. To move a
via, redraw that net. Each accepted change supports **Undo** and **Redo**.
Turn off **Route** to return to placement. This keeps your manual tracks.

### Check and save the work

The pending line appears green on the front or blue on the rear. Red
indicates a blocked edit. The status shows the conflicting object and,
for spacing violations, the measured and required clearances. Invalid
clicks keep the last valid point. Invalid drags restore the old track.
The check uses the entire line, both copper radii, foreign pads and
traces on the same face, through pads, the via, keep-outs, mounting
margins and the board outline. A track needs 0.5 mm to the board edge.
Pad checks use conservative rectangular bounds. These checks do not
cover every KiCad rule or certify manufacturing suitability.

**Save layout as…** stores a v8 through v11 snapshot with up to 64 straight segments,
including unfinished nets. The active rules supply width, clearance
and via dimensions. Edits to parts, shape or rules leave copper fixed.
Check the status for any new conflicts or disconnected pads. **Auto
place** stays unavailable until **Route → Auto route** releases the
manual snapshot. Use **Undo** to recover it.

Both previews show the draft. Only **Export routed RC…** includes
copper and requires all three nets to be connected and clear. Use
explicit endpoints at junctions. A visual crossing alone does not
create a connection. Keep the JSON for editing in CircuForge because
the placement importer accepts only unrouted KiCad boards.

## Inspect the reference copper

With the original RC layout and default settings, select **Show copper** in the board
editor. The dashed guides give way to solid orange traces. Open
**3D preview…** to inspect the same seven 0.25 mm segments on the front
layer (F.Cu). Select a net to show just its traces and pads in cyan.
VIN has one segment, VOUT has four and GND has two.

For edited placements, the router tries front copper first. If the
front search fails, a blue line shows the route on the rear layer
(B.Cu) when the fallback succeeds. A gold ring marks the through via.
Rotate the 3D view below the board to inspect the rear route to J1.
The layer colors distinguish crossings from electrical connections.
The net selector filters both layers together.

In automatic mode, move or rotate a part to recalculate the route. The editor automatically
uses shorter 45° connections where the pads and nearby copper leave room.
Some right angles can remain. Both views and **Export routed RC…** use
the same final route. During a drag the editor
shows dashed guides until you release the part. Both views then show
the new traces. If routing fails, the editor gives a reason and keeps
the guides. Try moving the part farther from the edge or rotating it.
Undo restores the previous layout and route.
The option changes only the view. Use **Export routed RC…** to save
the copper. **Export KiCad project…** and **Export PCB…** still save
the placement without tracks.

## Preview the same layout in 3D

Choose **3D preview…** in the board editor. Drag in the preview to
orbit and use the scroll wheel or the zoom buttons to zoom. **Reset
view** fits the current layout. Moves, rotations, undo, redo and opening a
layout update the scene while preserving the camera.

The preview follows the editor's **Net** selection. It lists the selected
pin IDs and shows a marker above each highlighted pad at the pad centre.
Select **All nets** to clear the markers. Markers sit above the component
tops at the XY positions of the corresponding pads.

The scene uses the same millimetre coordinates, pad centres and
rotated courtyard extents as the placement editor. The board is drawn
with a 1.6 mm thickness. Zoom in to see the shaded components.

| Part | Appearance in the preview |
| --- | --- |
| R1 | 0805 resistor with a ceramic base, dark film and two metal end caps |
| C1 | 0805 capacitor with a tan ceramic body and two metal end caps |
| J1 | Three square posts on 2.54 mm centres with tapered tips and individual chamfered insulators |

Orbit underneath to see the header tails, annular pads and solder.
The model draws the exposed portions of the pins. The 0805 parts span
2 × 1.25 mm, with illustrative top heights of 0.65 mm and 1 mm.
The header reaches 8.5 mm above the board and extends 1.6 mm below it.
These are local illustrations for placement. Mechanical fit requires
manufacturer dimensions. Geometry warnings still use the footprint
courtyards. KiCad export and routing are unchanged.

### Measure spacing and check collisions

In **RC board… → 3D preview…**, tick the board size (initially **Board 40 × 25 × 1.6 mm**)
to draw width and height guides at the board edges. The third number
is board thickness. Select **Top** for a plan view.

Choose a pair under **Measure**. The dashed line joins the two pad
centroids in the board plane. For J1 the centre is its middle pin.
**XY centres** reports the length of this line in millimetres.
**3D gap** reports the shortest distance between the two illustrated
front packages. On the reference layout J1 and R1 are 12.266 mm apart
at their centres and have a 9.730 mm surface gap. Angling the camera
changes the projected line length on screen only.

All three pairs are checked even with **Measure** set to **Off**.
**Touching** indicates contact without volume overlap. **3D collision**
identifies packages whose volumes overlap. Both report zero free gap.
The preview updates as you drag, cancel, rotate, undo or reopen a layout.
Measurements and dimension guides do not modify the document.

The check uses the individual convex bodies, metal ends, insulators and
posts. The numerical contact threshold is 10⁻⁸ mm. The three decimal
places shown are for comparing model geometry. Actual part dimensions,
assembly tolerances and minimum safe spacing require separate checks.
Pads, solder, copper and the board itself are excluded. Only J1 has
rear geometry in this layout. The existing courtyard and board-edge
warnings still apply even when the bodies are clear. Export checks
and KiCad design rules remain unchanged.

### Inspect a part or change the camera

**Full screen (F11)** expands only the 3D window. Use the same button
or F11 to return. Esc leaves full screen unless a drag is active. In
that case the first Esc cancels the drag and the next one exits.

Choose J1, R1 or C1 beside **Focus** and press **Focus**. The selector
is shared with the board editor. You can also enable **Edit parts** and
click a body without dragging to select it. Focus fits the rotated part,
including the header tails. Use **Reset view** to fit the whole layout.

| View | What to expect |
| --- | --- |
| **Top** | The same X and Y directions as the placement editor |
| **Bottom** | The back of the board with left and right reversed. This switches off editing. |
| **Isometric** | An orthographic view with equal scale along the three projected axes |

Changing the view keeps the current centre and zoom. Focus from below
keeps the underside visible for J1 and switches to Top for the two
front-mounted passives. Camera actions leave the saved layout and undo
history unchanged. A change of view cancels an uncommitted drag.

### Move and rotate in 3D

1. Choose the grid in the board editor. In **3D preview…**, orbit to
   a clear view from above and enable **Edit parts**. A view from below
   or within about 9° of the board plane resets to the default camera.
2. Drag the body of J1, R1 or C1 with the left mouse button. The nearest
   surface under the pointer wins, including the sides and header posts.
   Empty space within a courtyard does not select the part. For a small
   header, grab the dark insulator or enlarge the view. A tapered tip
   can be narrower than one pointer pixel. Orbit before editing if
   the header hides a smaller part. The point you
   grabbed stays under the pointer subject to grid rounding. Check the
   proposed X and Y values and any geometry warnings in the preview.
3. Release inside the plot to apply the move. Copper disappears while
   moving and updates on release if **Show copper** is active. Press
   **Esc** or release outside the plot to discard the move.
4. Right-click a body to rotate it 90° around its placement origin.
   **Undo** in the board editor reverses one drag or rotation at a time.
   Turn **Edit parts** off to orbit again. Save or export from the editor.

Pixel rounding can shift a drop by a grid cell in a small or oblique
view. Enlarge the window or use a view closer to overhead. Enter X and Y
in the board editor for exact placement. With the grid off, drags round
to 0.01 mm in both views.

## Export the layout to KiCad

For the original or edited RC layout, choose **Export routed RC…** in the
development desktop. Save the ZIP under a new name, extract it and open
`rc-lowpass.kicad_pro` in KiCad. Run KiCad DRC on your specific edit.
The editor keeps your changes when routed export is unavailable.
Use **Route** to edit copper locally before export. CircuForge placement import rejects tracks.
[Routed RC verification](KICAD_REFERENCE.md#routed-reference-rc-project).

Choose **Export KiCad project…** to save the schematic and the current
board in a single ZIP. Extract all three files and open
`rc-lowpass.kicad_pro` in KiCad. The export uses the positions and
rotations currently shown in the placement editor.
[Linked project instructions](KICAD_REFERENCE.md#linked-schematic-and-board-project).

Choose **Export PCB…** in the development desktop and save to a new
`.kicad_pcb` file. Open the file directly in KiCad PCB Editor to move
or rotate the footprints there. The export accepts layouts whose
courtyards fit within the board and do not overlap.

From an environment with CircuForge installed, run the following from
the checkout. Omit `--layout` to export the default placement.

```console
python scripts/kicad_reference_board.py --layout "path/to/rc-board-layout.json" --output "rc-lowpass.kicad_pcb"
```

The [editable example](../examples/rc-lowpass.kicad_pcb) uses the layout
from the 0.4.49 sample. It has a rectangular 40 × 25 mm outline, two
copper layers, top-side footprints and seven pads assigned to VIN,
VOUT and GND. CircuForge clockwise angles are converted to KiCad's
counterclockwise convention. The file embeds pads, courtyards and labels
using the standard library IDs. The board is unrouted. Edits made in
KiCad are saved in the PCB file.

## Bring a KiCad placement back to CircuForge

After moving or rotating the reference components in KiCad 9, save the
board. Open **RC board… → Import KiCad…** in CircuForge and choose a
`.kicad_pcb` file or the linked project ZIP. The desktop reads both
with no extra Python packages. It marks
the imported placement as unsaved. Use **Save layout as…** to keep it as
editable JSON, or continue with the preview or export. The source PCB is
read-only during import.

For a ZIP updated after editing in KiCad, keep `rc-lowpass.kicad_pcb`,
`rc-lowpass.kicad_sch` and `rc-lowpass.kicad_pro` at the archive root.
The importer reads the board inside the ZIP directly. It uses the PCB
for placement and pin checks. The schematic and project settings stay
in the ZIP.

The desktop accepts the reference formats emitted by CircuForge and
KiCad 9. It caps the archive at 4 MiB and each input PCB at 1 MiB. It
checks for one supported rectangular or polygon outline with bounds
from (0, 0) to (width, height), copper layers,
reference footprints, values, pad geometry and net assignments. Rotation
must be a quarter turn. The import checks run before the editor asks
whether to save or discard a previously edited layout.

The separate command uses KiCad's Python `pcbnew` module. It only
accepts boards without zones. Use the desktop for keep-outs.

```console
python scripts/import_kicad_placement.py --pcb "edited reference.kicad_pcb" --output "imported layout.json"
```

Use **Open layout…** in the board editor to open the new JSON. The importer
checks the outline, copper layer count, reference footprints, component
values, pad geometry and net memberships before saving the placement.
Supported rotations are 0°, 90°, 180° and 270°. Boards with tracks or
zones, incorrect geometry or changed pin assignments are rejected. The
JSON stores placement data and the fixed reference design ID. The imported
layout can be edited, previewed in 3D and exported again.

### Automated verification

KiCad 9.0.9 opened two exported layouts covering all four supported
angles, saved each as a new board, and reopened both. The checks
compared the board outline, layer count, three footprint positions and
orientations, and seven pad positions, dimensions, drills, layers and
net memberships. KiCad also moved and rotated J1 and preserved its
pin mapping after save and reopen. A changed pad position, a reversed
footprint angle and a swapped pad net each failed validation.

The GitHub workflow passed six native PCB tests and four exporter unit
tests. It matched the tracked example byte for byte with the exported
board and checked the schematic nets separately. The CLI export of
the 0.4.49 sample on Windows matched the same result. Withdrawn
Tk checks exercised the export action, geometry errors and existing-file
protection. The Windows suite with ngspice passed 767 tests, with the
KiCad integrations run separately on GitHub Actions.
[KiCad workflow run](https://github.com/Omidf28/CircuForge/actions/runs/48629430600).

## Check placement before routing

With `kicad-cli` on PATH, run the checker from the checkout. Use
`--layout` for a saved placement or omit it for the reference layout.
The checker regenerates the PCB in a temporary directory and runs
KiCad with its default board rules.

```console
python scripts/check_kicad_placement.py --layout "path/to/rc-board-layout.json" --output "placement-check.json"
```

The JSON receipt includes the board SHA-256, KiCad version, native DRC
report and the verified count of open connections per net. On the
unrouted RC design the expected counts are one for VIN, two for VOUT
and one for GND. The checker verifies the pad IDs on the two ends of
each reported connection and rejects duplicate or cross-net pairs.

The placement check returns 0 when the expected opens account for all
seven pads and the only remaining findings are footprint-library
availability warnings. It returns 1 for other findings or unexpected
opens, and 2 for invalid input or an unavailable or invalid KiCad result.
Footprint-library availability warnings remain in the native report.
The check covers the generated board before routing.
[KiCad DRC command reference](https://docs.kicad.org/9.0/en/cli/cli.html#pcb-drc).

KiCad 9.0.9 reported four expected opens and three footprint-library
availability warnings for both the reference and rotated layouts in
the isolated runner. It reported no other findings for either. Moving
R1 so its silkscreen reference crossed the board edge produced a
`silk_edge_clearance` finding despite the courtyard fitting inside the
board. All 12 checker tests passed, including three native runs.
An independent audit of both positive receipts matched all seven pad
coordinates and net names in each.
[Observed KiCad receipts](https://github.com/Omidf28/CircuForge/actions/runs/48634066523).
