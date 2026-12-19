# Paste this into Codex after opening the extracted CircuForge folder

## Current continuation (2026-12-19)

**Route → Gerber / DFM** reads the generated artwork and runs local
checks for the current board. Test with `tests/unit/test_cam_review.py`.
**Route → Export ZIP…** and `python -m circuforge.fabrication`
share the RC export path. Test with `tests/unit/test_fabrication.py`,
the optional Gerbonara reader in `scripts/check_fabrication.py` and
the native PCB comparisons in `tests/integration/test_kicad_project.py`.

**Route → GND plane** adds a connected rear pour to routed layouts.
V11 stores the option and the underlying layout version. Recompute
the fill from geometry and rules. Run
`python -m pytest -q tests/unit/test_ground_plane.py` and check
the native KiCad tests before accepting changes to cached polygons.

**Shove** can propagate through six spans per click. Keep endpoints,
layers, net assignments and locked copper fixed. **Optimize** only
shortens complete routes. V10 persists net locks with a vias array.
Exercise the reference gesture and its rollback with
`python -m pytest -q tests/unit/test_shove.py tests/unit/test_chain_routing.py`
and the withdrawn board checks in `tests/gui/board_placement_checks.py`.

**RC board… → Route** edits a manual snapshot with up to 64 segments
and eight through vias when permitted. V8 keeps zero or one via, v9
stores two or more. Both can contain unfinished drafts. Smart 45°
guides new strokes on the active layer. Via changes layers explicitly.
Use display_route only for previews. Routed exports require route_layout
to validate clearances and connectivity. Run
`python -m pytest -q tests/unit/test_manual_routing.py tests/unit/test_smart_routing.py`.

Use **Size & shape…** for a closed polygon with 3–64 vertices. Rounded
corners use 12 chords per quarter. Preserve the same boundary in the
router, 2D and 3D views, comparisons and KiCad Edge.Cuts. V7 layouts
store the polygon in size.vertices. Run
`python -m pytest -q tests/unit/test_board_outline.py`.

**RC board… → Holes…** adds up to eight circular NPTH mounting holes
to v6 layouts. Each square reservation extends 0.75 mm beyond the bore.
Keep these separate from user rectangles. KiCad exports use board-only
footprints. Run `python -m pytest -q tests/unit/test_mounting_holes.py`.

**Keep-outs…** reserves up to eight board-relative rectangles on both
layers. Preserve them in v5 layouts, reports and KiCad rule areas.
Run `python -m pytest -q tests/unit/test_board_keepouts.py` for geometry,
placement, routing and persistence regressions.

**Lock for Auto place** preserves the pose of each checked component
during automatic placement and **Scale centres**. Manual edits remain
available. Without keep-outs, locked layouts use v4 JSON and unlocked
designs keep v1–v3 compatibility.

**RC board… → Auto place** evaluates up to 24 compact layouts with
the active routing rules. A successful placement enables copper preview
and adds a single undo step. See docs/BOARD_PLACEMENT.md for the search
limits and J1 anchoring policy.

Use **RC board… → Size & shape…** to set each side to 10–100 mm. **Scale centres**
is optional. Resized layouts use v3 JSON. Use `--layout` and `--autoroute`
for a routed project with a custom outline. See docs/BOARD_PLACEMENT.md.

The RC preview draws illustrative 0805 bodies, terminations and a
three-pin header with front posts and soldered rear tails. Picking
uses the visible front surfaces. Courtyards still govern warnings.
In **3D preview…**, use **Measure** for centre spacing and package gap.
Tick the board size to show dimension lines. Body contact and overlap
are separate from courtyard warnings and remain visible with the ruler off.
Use **F11** in the preview for full screen. Choose a part and click
**Focus** to frame it. **Top**, **Bottom** and **Isometric** retain
the current framing. **Reset view** returns to the whole board.
In **RC board… → 3D preview…**, enable **Edit parts** to move J1, R1
or C1 by dragging, or right-click a body to rotate it by 90°. The
editor's grid applies to moves. Esc cancels a drag. See
docs/BOARD_PLACEMENT.md for precision limits and the shared undo history.

Phase 8 can export a linked KiCad project ZIP for the reference RC
schematic and current placement from **RC board… → Export KiCad project…**
or from the command line. KiCad 9.0.9 verified schematic
parity before and after saving the board. The layout is unrouted.
See docs/KICAD_REFERENCE.md for the project exporter and native check.

The checkout exports a routed project for the default and edited RC boards.
Use **Show copper** to inspect routes in both board views. Moving or rotating
a part runs a bounded front-layer search followed by a single-via
fallback if needed. The router then checks for shorter 45° connections
on each layer while preserving branches, pads and vias. Use `--autoroute` with an edited
layout. The original layout retains its verified fixed route at the
default width and clearance. **RC board… → Routing…** offers three
profiles. **Save layout as…** preserves applied routing values.
Older v1 layouts reopen with default rules. See docs/BOARD_PLACEMENT.md.
Choose **RC board… → Export routed RC…** in the development desktop
or use `--routed-reference` with `scripts/kicad_reference_project.py`.
KiCad verified all copper connections in this layout and detected a
missing VIN trace in the control. See docs/KICAD_REFERENCE.md.

After moving or rotating the reference components in KiCad 9, use
**RC board… → Import KiCad…** to open a saved board or linked project ZIP. The
desktop marks it as an unsaved layout. The checkout command
`scripts/import_kicad_placement.py` also accepts a PCB through `pcbnew`.

The Windows 0.4.52 handoff includes the 2D comparison map, placement
geometry comparison and CSV export. A fresh install and an upgrade from
0.4.51 verified these behaviors and produced byte-identical KiCad ZIPs
for the same placement. See docs/LOCAL_RELEASE.md and docs/BOARD_PLACEMENT.md.

Use `scripts/build_windows_handoff.py` to assemble the Windows handoff
from accepted inputs. The command and the byte-identical 0.4.51 replay
are documented in docs/LOCAL_RELEASE.md.

GitHub Actions builds and checks the Windows ZIP after native KiCad
verification. The successful run exposes the `windows-handoff` artifact
with its SHA-256, assembly receipt and fresh-install and upgrade receipts.

The development board editor has **Undo** and **Redo** for manual
placement. The 3D preview and KiCad exports follow the restored layout.
Opening a saved layout starts a new editing history.
The board editor marks unsaved edits and offers to save them before
opening a different layout or closing the board or desktop.
Use the **Net** selector to see the pin memberships and dashed
guides for VIN, VOUT or GND on the current reference placement.
The 3D preview follows the same selection and marks the pad centres.
Use **Grid (mm)** for snap-to-grid dragging or the coordinate fields
for exact placement.
Out-of-board and overlapping footprints are marked in both views.
The 2D editor outlines the overlap area.
With the board focused, arrow keys move the selected footprint by
the grid interval or 0.1 mm with the grid off.
Use **Placement report…** to record the current draft, pad assignments
and geometry findings in JSON.
Use **Open report…** to verify those fields and restore the embedded
layout as a draft.
Use **Compare…** to view footprint positions, angles and differences
against a saved layout, verified report, or supported KiCad PCB or project ZIP.
Use **Save CSV…** in that window to export the comparison snapshot.

Phase 8 includes the verified passive registry, KiCad reference
schematic, manual board placement, linked 3D preview and editable
unrouted KiCad PCB export for the reference design.
Run `scripts/check_kicad_placement.py` to check the layout with native
KiCad rules and verify the four expected open connections before routing.
See docs/BOARD_PLACEMENT.md for commands and results.

The development desktop exports the visible comparison band as a
re-verifiable JSON report. The CLI accepts the same explicit bounds.
See docs/DESKTOP.md and docs/OPERATIONS.md.

The local 0.4.48 Windows handoff includes **Inspect visible band**.
The quickstart reproduces both signed peaks, the phase limit verdict
and the 33-row CSV for 1200–1700 Hz. See docs/LOCAL_RELEASE.md.

The development comparison plot can inspect the visible band. It
reports both signed peaks, their frequencies and the verdict for any
recorded limits over the same interval as the CSV. See docs/DESKTOP.md.

The local 0.4.47 Windows handoff includes exact plot zoom. The quickstart
reproduces the 1200–1700 Hz CSV with numeric plot bounds or the CLI.
See docs/LOCAL_RELEASE.md.

The development desktop accepts exact frequency bounds in interactive
comparison plots. Set the range in the active tab and use its navigation
history or export the resulting interval as CSV. See docs/DESKTOP.md.

The local 0.4.46 Windows handoff includes visible-band CSV export and a
checked 1200–1700 Hz example. See docs/LOCAL_RELEASE.md.

The development desktop saves the visible comparison interval as CSV.
The CLI supports explicit CSV sub-bands of a verified comparison.
See docs/DESKTOP.md and docs/OPERATIONS.md.

The local 0.4.45 Windows handoff includes synchronized sample selection
and readouts across both comparison tabs. See docs/LOCAL_RELEASE.md.

The development comparison plot has a synchronized frequency readout for
design A, design B and B minus A. See docs/DESKTOP.md.

The local 0.4.44 Windows handoff includes interactive archive comparison
plots, with a checked portable sample for both tabs. See docs/LOCAL_RELEASE.md.

The development desktop opens interactive response and difference plots
from **Compare response → Plot comparison bundle…**. See docs/DESKTOP.md.

The local 0.4.43 Windows handoff includes HTML comparison export and a
standalone HTML example. The quickstart reproduces the packaged report.
See docs/LOCAL_RELEASE.md.

The development desktop and CLI export a standalone HTML report from a
verified comparison ZIP. See docs/DESKTOP.md and docs/OPERATIONS.md.

The local 0.4.42 Windows handoff includes comparison inspection in the
desktop and CLI. The quickstart validates the details in the sample ZIP.
See docs/LOCAL_RELEASE.md.

The development desktop shows both designs and the audited comparison
in **Compare response → Inspect comparison bundle…**. The CLI exposes
the same results through `response-verify-bundle --details`.

The local 0.4.41 Windows handoff includes original comparison report
saving in the desktop and CLI. The quickstart matches the original
report in the sample ZIP byte for byte. See docs/LOCAL_RELEASE.md.

The development CLI and desktop can save the original JSON report from a
verified comparison ZIP. See docs/OPERATIONS.md and docs/DESKTOP.md.

The local 0.4.40 Windows handoff includes direct comparison exports
from a portable ZIP in the desktop and CLI. The quickstart reproduces
the packaged difference table and chart. See docs/LOCAL_RELEASE.md.

The development desktop exports a response overlay, difference chart or
CSV directly from **Compare response → Export comparison from bundle**.
See docs/DESKTOP.md.

The development CLI exports aligned comparison CSV and PNG plots directly
from a verified ZIP via `response-bundle-export`. See docs/OPERATIONS.md.

The development desktop saves design A or B as its original measured ZIP
from **Compare response → Save design from comparison bundle**.
See docs/DESKTOP.md.

The local 0.4.39 Windows handoff includes opening and saving either
archived measurement from a comparison ZIP. The quickstart reproduces
both original design archives. See docs/LOCAL_RELEASE.md.

## Current continuation (2026-12-08)

The development CLI saves design A or B from a verified comparison ZIP
with `response-bundle-extract`. See docs/OPERATIONS.md.

## Current continuation (2026-12-07)

The development desktop opens design A or B from a verified comparison ZIP.
See docs/DESKTOP.md.

The local 0.4.38 Windows handoff includes desktop and CLI ZIP creation
and verification, with a portable comparison sample and a tested
quickstart. See docs/LOCAL_RELEASE.md.

The development desktop creates a portable ZIP from a comparison JSON
and its two measured design archives. See docs/DESKTOP.md.

The development desktop checks a received comparison ZIP from
**Compare response → Verify comparison bundle…**. See docs/DESKTOP.md.

## Current continuation (2026-12-06)

The development CLI packages a saved comparison with both measured ZIPs
using `response-bundle`. The recipient can recheck one archive with
`response-verify-bundle`. See docs/OPERATIONS.md.

The local 0.4.37 Windows handoff includes desktop and CLI report export.
Its quickstart corrects an edited comparison report and verifies the new
copy with recorded measurements. See docs/LOCAL_RELEASE.md.

The development desktop can save a fresh comparison JSON from
**Compare response → Recompute report results → Save copy**.
See docs/DESKTOP.md.

The development CLI can write a fresh comparison JSON with
`response-verify --recompute --write-recomputed-report PATH`.
See docs/OPERATIONS.md.

The development CLI lists nested fields and values for report differences.
The desktop shows the first two specifics below the chart. See
docs/OPERATIONS.md and docs/DESKTOP.md.

The local 0.4.36 Windows handoff includes desktop and CLI report
recomputation with two measured designs and their saved reports.
See docs/LOCAL_RELEASE.md.

## Current continuation (2026-12-05)

The development desktop uses **Compare response → Recompute report results**
to verify the saved comparison against two measurements. See docs/DESKTOP.md.

The development CLI uses `response-verify --recompute` to check saved
comparison results against two audited measurements. See docs/OPERATIONS.md.

The local 0.4.35 Windows handoff includes desktop response verification
and a quickstart that uses the bundled comparison report and measured ZIPs.
See docs/LOCAL_RELEASE.md.

## Current continuation (2026-12-03)

The development desktop verifies the two recorded responses in a saved
comparison report from **Compare response**. See docs/DESKTOP.md.

The local 0.4.34 Windows handoff includes response fingerprints in JSON
and `response-verify` examples. See docs/LOCAL_RELEASE.md.

The development CLI can verify the recorded responses cited in a saved
comparison using `response-verify`. See docs/OPERATIONS.md.

The development desktop and CLI JSON reports include an independently
reproducible SHA-256 digest for each full recorded response.
See docs/OPERATIONS.md and planning/HANDOFF.md.

The local 0.4.33 Windows handoff includes `--require-within-limits` and
quickstart examples for both a passing and an exceeded phase limit.
See docs/LOCAL_RELEASE.md and docs/OPERATIONS.md.

The development CLI supports `--require-within-limits` for automated
comparison checks. Completed exports retain the receipt even when a limit
is exceeded or the sweeps have no shared range. See docs/OPERATIONS.md.

The local 0.4.32 Windows handoff includes desktop and CLI JSON comparison
reports and verified examples. See docs/LOCAL_RELEASE.md.

The development desktop exports a JSON report from **Compare response**
with the selected band and limit verdict. See docs/DESKTOP.md.

The development CLI saves a comparison receipt with `response-compare
--format json`. It includes both signed peaks and any selected band and
limit verdict. See docs/OPERATIONS.md and planning/HANDOFF.md.

## Current continuation (2026-12-02)

The local 0.4.31 Windows handoff includes desktop and CLI frequency-band
selection with a verified 1–2 kHz comparison. See docs/LOCAL_RELEASE.md.

The development branch selects a comparison band from the desktop
**Compare response** menu. Band selection and difference limits can be
used together. See docs/DESKTOP.md and planning/HANDOFF.md.

The development branch restricts saved-response comparisons to an optional
frequency band in the CLI. Both sweeps must cover the selected band. See
docs/OPERATIONS.md and planning/HANDOFF.md.

The local 0.4.30 Windows handoff includes gain and phase difference limits
in the desktop and CLI, plus two verified sample receipts. See
docs/LOCAL_RELEASE.md, docs/DESKTOP.md and docs/OPERATIONS.md.

The development branch applies optional gain and phase difference limits
from **Compare response** in the desktop app. The verdict appears below
the current chart. See docs/DESKTOP.md and planning/HANDOFF.md.

The development branch checks optional gain and phase difference limits
with `response-compare`. The JSON receipt gives each peak and verdict in
the shared frequency range. See docs/OPERATIONS.md and planning/HANDOFF.md.

The local 0.4.29 Windows handoff exports signed difference plots from
**Compare response** and `response-compare --format difference-png`.
See docs/DESKTOP.md, docs/OPERATIONS.md and docs/LOCAL_RELEASE.md.

## Current continuation (2026-12-01)

The development branch adds **Plot differences** to the desktop
**Compare response** menu for a saved design folder or ZIP. See
docs/DESKTOP.md and planning/HANDOFF.md.

The development branch plots signed gain and phase differences with
`response-compare --format difference-png`. The chart marks both peak
differences within the shared frequency range. See docs/OPERATIONS.md
and planning/HANDOFF.md.

## Current continuation (2026-11-30)

The local 0.4.28 Windows handoff exports signed gain and phase differences
through **Compare response** or `response-compare --format csv`.
See docs/DESKTOP.md, docs/OPERATIONS.md, docs/LOCAL_RELEASE.md and
planning/HANDOFF.md.

The local 0.4.27 Windows handoff compares two saved measurements with
`response-compare` or **Compare response** and exports the shared PNG.
See docs/DESKTOP.md, docs/OPERATIONS.md, docs/LOCAL_RELEASE.md and
planning/HANDOFF.md.

The local 0.4.26 Windows handoff exports the full gain and phase chart with
`response-export --format png` or **Save response…**. See docs/OPERATIONS.md,
docs/DESKTOP.md, docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

The local 0.4.25 Windows handoff exports recorded frequency-response samples
through `response-export` and **Save response CSV…**. See docs/OPERATIONS.md,
docs/DESKTOP.md, docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

## Current continuation (2026-11-29)

The local 0.4.24 Windows handoff exports the tolerance boundary from the CLI
with `tolerance-budget --tradeoff-csv`. See docs/LOADED_RC.md, docs/LOCAL_RELEASE.md
and planning/HANDOFF.md.

The local 0.4.23 Windows handoff exports the desktop tradeoff boundary as
CSV. See docs/DESKTOP.md, docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

The local 0.4.22 Windows handoff lets users select both component tolerances
from the tradeoff chart. See docs/DESKTOP.md, docs/LOCAL_RELEASE.md and
planning/HANDOFF.md.

## Current continuation (2026-11-27)

The local 0.4.21 Windows handoff plots the tolerance tradeoff in the
desktop. See docs/DESKTOP.md, docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

The local 0.4.20 Windows handoff adds `tolerance-budget --tradeoff-samples`
for comparing feasible tolerance combinations. See docs/LOADED_RC.md,
docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

The local 0.4.19 Windows handoff adds a common R/C tolerance limit to the
desktop panel and `tolerance-budget --equal-limit`. See docs/LOADED_RC.md,
docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

The local 0.4.18 Windows handoff adds the offline CLI command `tolerance-budget`
for both component tolerance limits. See docs/LOADED_RC.md,
docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

The local 0.4.17 Windows handoff derives the maximum resistor tolerance
for the chosen capacitor tolerance. See docs/DESKTOP.md, docs/LOCAL_RELEASE.md
and planning/HANDOFF.md.

The local 0.4.16 Windows handoff derives the maximum capacitor tolerance
for the chosen resistor tolerance and saved target interval. See
docs/DESKTOP.md, docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

The local 0.4.15 Windows handoff marks the saved target and predicted
cutoff intervals on the measured desktop chart. See docs/DESKTOP.md,
docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

The local 0.4.14 Windows handoff adds **Save tolerance JSON…** to the desktop
tolerance panel. See docs/DESKTOP.md, docs/LOCAL_RELEASE.md and planning/HANDOFF.md.

The local 0.4.13 Windows handoff adds **Show component tolerances** to the
desktop. The panel evaluates the displayed measured design without extra
simulator calls. See docs/DESKTOP.md, docs/LOCAL_RELEASE.md and
planning/HANDOFF.md.

The local 0.4.12 Windows handoff includes `tolerance-report` for saved
designs. See docs/LOADED_RC.md for the command and planning/HANDOFF.md for
the verification evidence.

The local 0.4.11 Windows handoff adds source and load resistance to
**Analytic design**. See docs/LOADED_RC.md, docs/LOCAL_RELEASE.md and
planning/HANDOFF.md for the measured example and verification. Keep the
laptop screen free during development.

## Current continuation (2026-11-26)

The local 0.4.10 Windows handoff adds resistive source and load to
**Simulate R/C** and includes a measured loaded-RC ZIP. Follow
docs/LOADED_RC.md, docs/LOCAL_RELEASE.md and planning/HANDOFF.md for
the example and verification. Keep the laptop screen free during development.

## Current continuation (2026-11-24)

P5-C3 has a tested local HTML prototype for archived baseline comparisons.
Use `comparison-report` after `compare` and see docs/COMPARISON_REPORT.md and
planning/HANDOFF.md. Keep the laptop screen free. Existing research gates and
the published desktop bundle retain their own source and evidence.

## Current continuation (2026-11-23)

Owner needs the laptop screen free. Do not use native mouse/keyboard automation,
screen capture or visible test windows without a new explicit request. P5-C7/
v0.3.1 compact layout passed screen-independent acceptance: 525 core tests,
four earlier layout checks and raw-audited withdrawn source/installed widget
runs with the matching fresh runtime. New pixel QA is not claimed. Read current
HANDOFF and docs/DESKTOP.md; older source-bound milestones below remain history.

## Current continuation (2026-11-22)

Owner explicitly chose a simple local graphical interface. P5-C6/v0.3.0 passed
phase5-simple-desktop-v1 on codex/local-desktop-ui: 516 tests, fresh matching
installation and 31 actual GUI/CLI/HTTP calls. Read HANDOFF and docs/DESKTOP.md;
only external final-acceptance-v3 is accepted, with earlier failed drafts retained.
This overrides earlier frontend exclusion only for that bounded desktop. Full
optimizer dashboard, model cycles, PCB and publication remain deferred/separate.

Latest maintenance P7-C7 extends caller-path repair across remaining acceptance
and installed-walkthrough scripts. Actual outside-checkout verification passed
480 tests, fresh installation and 54 CLI/HTTP calls with raw/JSON/cleanup checks.
Read the current HANDOFF and docs/OPERATIONS.md first. Earlier P7-C6 numerical
replay (475 tests/384 calls) and packaged source counts remain dated evidence.

P7-C5 also supplies a checked local v0.2 Python 3.12 handoff from accepted commit
60b1ff9. See docs/LOCAL_RELEASE.md for the exact ZIP identity and quickstart;
packaging added no numerical/model cycle and did not publish the branch.

Read AGENTS.md and planning/HANDOFF.md first. The local MVP and bounded numerical
follow-up P7-C4 are accepted; current v0.2.0 has 472 tests and its own audited
one-call/replay and fresh installed-interface evidence. v0.1 was published via
PR #1; the new feature branch remains local. All model/Freebuff cycles below are
consumed and closed. Earlier continuation text is historical, not a new cycle.
Report this local result before complex expansion. See docs/ANALYTIC_RC.md.

## Current continuation (2026-11-21)

The original first-slice instructions below are historical. Read AGENTS.md,
planning/HANDOFF.md, planning/phase-tasks.json and docs/AGENT_COLLABORATION.md.
Continue the bounded Codex/Freebuff queue in planning/agent-workflow.json without
owner copy/paste or manual technical signoff. Use one stable explicit --state-dir,
reserve before dispatch, keep the original cycle caps and record actual advisory
replies. Codex alone edits source and accepts evidence. No background daemon or
paid SDK is configured. Keep Phase 6 experiment permissions separate; the full
P7 release gate still depends on accepted P6 evidence.

## Historical first local slice

Read `AGENTS.md`, `README.md`, `docs/PROJECT_SPEC.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `planning/HANDOFF.md`, and relevant `planning/phase-tasks.json` tasks.

I authorize you to **implement the first local CircuForge MVP vertical slice now**, not merely plan it. Respect task dependencies and `AGENTS.md`.

1. Inspect current files and confirm this is a planning-only repository; don't claim software already exists.
2. Set up a clean, minimal Python package with pytest, typed specs and ngspice preflight detection.
3. Implement an allowlisted RC low-pass SPICE netlist and execute it using locally installed ngspice with subprocess timeout and safe temp files; capture the real AC simulation data.
4. Parse complex frequency response and measure the -3 dB cutoff. Validate against analytical `fc = 1/(2*pi*R*C)` with documented frequency sweep resolution and tolerance.
5. Provide one runnable CLI example, one analytic unit test and one real ngspice integration test (skip/block clearly when ngspice isn't installed, never fabricate output).
6. After tests pass, implement bounded R/C parameter search for a specified target cutoff with measured results and a call counter.
7. Write installation/run instructions for Windows and Linux and update `planning/HANDOFF.md` with completed tasks, exact test commands, outcomes and next steps.

**Do not** build the frontend, large component library, PCB layout, LLM agents, OCR, fine-tuning or cloud deployment during this task. Do not spend money, request credentials, or install unnecessary infrastructure. If ngspice cannot run, provide precise preflight/installation instructions and implement testable offline components without claiming end-to-end success.

At the end, summarize modified files, assumptions, commands/tests actually executed, observed results, blockers and suggested next task IDs.
