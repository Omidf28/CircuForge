# Moving a CircuForge circuit to another computer

1. Apply any pending component values. Finish routing and measurements.
2. Return to the drawing and choose **Edit → Save portable project…**
   or **Ctrl+Shift+S**. Pick a new filename ending in `.cforge`.
3. Copy that one file to a computer running the same build. Use 0.5.34
   on both machines for files with saved project versions or heat settings.
   The live F9 History list stays in the editor session.
   Choose **Projects & recovery → Open .cforge…** on Home or use
   **Open…** in a schematic editor. The project opens in a new editor.
4. Choose **Board** to inspect the layout and copper. Use **Edit → Saved
   results** to display stored AC, Transient or Meter measurements. Opening
   a result creates a new local output folder for its data. It does not
   start ngspice. Recalculate when you need an independent verification.

Try [portable-ladder.cforge](../examples/portable-ladder.cforge). R2 is at
42.125 × 21.25 mm and rotated 90°. The two-layer layout has 24 segments,
three vias, a rear ground plane and the 500 mA trace preset. The pulse
generator uses 1250 Hz and 35% duty. The measured AC crossing is about
595.62 Hz with ideal source and infinite load.

## What travels

A file represents one custom schematic. It includes symbols, values,
pin pairs, drawing angles, wire labels and channels, bias, all four
waveform presets and the selected waveform. Supported boards include
poses, trace widths and layers, vias, fill geometry and routing settings.
An unrouted drawing or simulation-only circuit can also be saved.

Each analysis stores the most recent completed compatible capture in the
editor. This includes frequency and complex transfer, time and both voltage
channels, or time, net voltages and pin currents with the generator used
for that capture. Spectra, metrics and power are derived again on import.
Electrical edits exclude stale measurements. Run the analyses again to
include new results. Changing display labels or moving parts does not
discard a matching measurement.

## Drawing history and heat settings

Ctrl+Shift+S includes the current project's retained drawing revisions up to
the open revision, including names, original UTC timestamps, checkpoints and
up to 50 retained autosaves. Review earlier drawings and names before sharing.
Opening the file creates a separate local project. Reopen Projects & recovery
to inspect its versions or [restore selected changes](DESKTOP.md#compare-versions-in-0529).
Each import gets fresh local IDs. Version 0.5.30 adds the available PCB
geometry, routing presets, tracks, plane and vias to each checkpoint.
Try the [PCB comparison example](../examples/compare-pcb.cforge) included in the Windows transfer ZIP.
[Inspect by net](DESKTOP.md#inspect-a-pcb-net-in-0532) is a temporary
view. The file retains the complete selected board and its checkpoints.
In 0.5.31, [Find related](DESKTOP.md#find-related-pcb-changes-in-0531)
works on the imported checkpoints. Suggestions stay in the comparison
window until you save a copy. Export that copy separately to transfer
the chosen geometry and its starting checkpoint.
Older drawings retain their original placement. A legacy file's current
copper is associated only with the matching current revision on import.
Keep the portable file for the current captures and thermal settings.

In Meter, apply the ambient temperature and component limits before saving.
Use Recalculate to commit the heating and cooling intervals, board material,
heat spreading and copper model. Open the saved Meter and heating view to
recompute estimates from stored samples. The estimates depend on your inputs.
The [history sample](../examples/portable-history.cforge) includes three
versions, 41.5 °C ambient, R2 and C1 overrides and a 75 s / 35 s copper cycle.

Old 0.5.27 files open with default heat settings and no embedded revisions.
Older readers reject files with extended fields. If the manifest exceeds
2 MiB, export fails without silently dropping history. Raw logs, generated
fabrication files, cursors and machine paths stay local. This feature applies
to custom schematics.

## Format and verification

CFORGE/1 uses a text marker and Base64 wrapping around a SHA-256 digest,
a four-byte big-endian manifest length, a typed UTF-8 JSON manifest and
little-endian float64 sample arrays. The decoded file budget is 64 MiB
and the manifest is limited to 2 MiB. The digest checks accidental damage
and does not authenticate the author. Imported measurements remain saved
observations. No embedded commands, raw netlists or archive paths are run.

The reader revalidates drawing rules, waveform grids and AC data.
Where an exact route is archived, opening the board checks widths,
spacing, pin connectivity, via geometry and ground fill against its
own placement. The current board must match its file manifest. Older
files without a routed history use deterministic routing replay.
Use the same version
on both computers since changed routing algorithms may produce different
geometry. Opening a complex routed project may take longer than opening
an unrouted drawing.
