# Moving a CircuForge circuit to another computer

1. Apply any pending component values. Finish routing and measurements.
2. Return to the drawing and choose **Edit → Save portable project…**
   or **Ctrl+Shift+S**. Pick a new filename ending in `.cforge`.
3. Copy that one file to a computer running CircuForge 0.5.27.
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

Local autosave and Ctrl+S keep drawing history only. Keep the original
portable file to reopen its results and copper. Use a new portable filename
for the next snapshot. Local history, raw logs, generated fabrication files,
instrument cursors, custom thermal overrides and machine-specific paths
are outside the format. This release covers the custom schematic editor,
not the separate fixed RC practice board.

## Format and verification

CFORGE/1 uses a text marker and Base64 wrapping around a SHA-256 digest,
a four-byte big-endian manifest length, a typed UTF-8 JSON manifest and
little-endian float64 sample arrays. The decoded file budget is 64 MiB
and the manifest is limited to 2 MiB. The digest checks accidental damage
and does not authenticate the author. Imported measurements remain saved
observations. No embedded commands, raw netlists or archive paths are run.

The reader revalidates drawing rules, checks waveform grids and AC data,
and compares the archived PCB with deterministic routing from the same
poses and options. Inconsistent copper is rejected. Use the same version
on both computers since changed routing algorithms may produce different
geometry. Opening a complex routed project may take longer than opening
an unrouted drawing.
