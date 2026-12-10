# Local installation and operation

Use Python 3.11+ and an installed ngspice executable. Windows 11 / Python 3.12.7
were actually exercised; Linux commands are documented but unverified. Install
into a virtual environment and use that environment's interpreter for every
command. Source may be on C while generated evidence uses a separate writable
drive. The core never needs Freebuff, an account, a model download or an API key.

## Minimal Windows workflow

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e '.[test]'
$env:CIRCUFORGE_NGSPICE='C:\path\to\Spice64\bin\ngspice_con.exe'
.\.venv\Scripts\python -m circuforge preflight
.\.venv\Scripts\python -m circuforge design --request examples/design-lowpass.json --output D:\CircuForge-Runs\first-design
```

Choose a new writable output directory. `preflight` reports the actual executable
and version; success does not itself simulate a circuit. The `design` output
contains measured JSON/CSV/PNG, raw call evidence and a checksummed ZIP. Inspect
the result status and target error as well as the process exit code. The example
`design-target-miss.json` deliberately completes with `target_missed` and exit 1;
that negative result is preserved rather than converted to a passing design.

| Situation | Meaning and action |
|---|---|
| ngspice missing | Set `CIRCUFORGE_NGSPICE` to the console executable or add it to PATH; rerun preflight. Skipped integration tests are not acceptance. |
| Configured executable fails | Read the preflight/simulator error and version. An installed-but-failing binary is a failure, not a missing-dependency skip. |
| Output directory exists | Choose a new directory; the program protects prior evidence. |
| Output cannot be created | Use a trusted writable local directory. In this managed workstation, Documents writes may be restricted; external artifact storage is used. Do not disable security settings. |
| Package import fails | Select the installed virtualenv interpreter. An uninstalled source checkout additionally needs `PYTHONPATH=src`; normal installed use does not. |
| Plot/API dependency missing | Install `.[report]` for plots or `.[api]` for HTTP. `.[test]` includes both for verification. |
| Target missed | A completed measurement did not meet the requested tolerance. Inspect the measured error/budget; do not weaken tolerance merely to manufacture success. |
| Cutoff not bracketed | Choose a validated sweep covering the permitted cutoff range. Simulator exit 0 alone does not guarantee a measurable cutoff. |
| pip mirror lacks a package | Retry the install against the official PyPI index with `--index-url https://pypi.org/simple`. |

## Export a saved frequency response

In 0.4.25, use `response-export` with a folder or ZIP
created by the measured `design` workflow.

```powershell
python -m circuforge response-export --design ".\design-run\bundle.zip" --output ".\measured-response.csv"
```

The command audits the saved evidence and writes the selected AC sweep to a
new CSV. The five columns match the original `response.csv`. A short JSON
receipt contains the sample count, original measured status and zero new
simulator calls. Both passing measurements and measured target misses can
be exported. Invalid evidence or an existing destination gives exit code 2.

In 0.4.26, add `--format png` for a chart of the
same gain and phase samples. The default format remains CSV. Both formats
use the same audited measurement and report its recorded target status.

```powershell
python -m circuforge response-export --design ".\design-run\bundle.zip" --format png --output ".\measured-response.png"
```

## Compare two saved frequency responses

In 0.4.27, use `response-compare` to put two measured designs on the same
gain and phase chart. Each input can be a saved design folder or ZIP.
Run this command from the extracted bundle to compare the included
unloaded and loaded examples.

```powershell
python -m circuforge response-compare --design-a ".\examples\saved-design" --design-b ".\examples\measured-loaded-analytic.zip" --output ".\compare-responses.png"
```

Each trace uses its original frequency samples. Dotted markers show the
measured cutoffs, and the legend identifies the cutoff, target and recorded
status for each design. The JSON receipt reports both sweep ranges, the
common frequency range and the signed cutoff change from A to B. Disjoint
sweeps produce a null common range and the chart identifies the separation.
The command audits both inputs, preserves an existing destination and
uses zero new ngspice calls.

### Export gain and phase differences

In 0.4.28, add `--format csv` to get a numerical
comparison. The default output is the PNG chart.

```powershell
python -m circuforge response-compare --design-a ".\examples\saved-design" --design-b ".\examples\measured-loaded-analytic.zip" --format csv --output ".\response-difference.csv"
```

The CSV includes both gains in dB, both phases in degrees and the signed
difference from A to B for each quantity. Its frequency grid is the sorted
union of the recorded frequencies within the common range. Values between
recorded samples use linear interpolation in log frequency. At recorded
frequencies, the original values are used. A disjoint pair produces a
header-only CSV and a zero row count in the JSON receipt.

### Plot gain and phase differences

In 0.4.29, `--format difference-png` plots the signed
gain and phase differences from the same frequency grid as the CSV.

```powershell
python -m circuforge response-compare --design-a ".\examples\measured-e24.zip" --design-b ".\examples\measured-loaded-analytic.zip" --format difference-png --output ".\response-differences.png"
```

The chart marks the largest absolute difference for each quantity and
shows its signed value and frequency. The receipt includes those values
under `difference_peaks`. Exact ties use the lowest frequency. A disjoint
pair produces a chart with an overlap message and two null peak values.

### Check gain and phase difference limits

In 0.4.30, supply either or both limits when exporting any comparison format.

```powershell
python -m circuforge response-compare --design-a ".\examples\measured-e24.zip" --design-b ".\examples\measured-loaded-analytic.zip" --format csv --output ".\checked-differences.csv" --max-gain-difference-db 10 --max-phase-difference-deg 12
```

The limits are finite, nonnegative and inclusive. Zero requires identical
values for the selected metric on the shared frequency grid. The JSON
receipt includes a `difference_assessment` with the limit, signed peak,
peak frequency and verdict for each requested metric. The overall status
is `within_limits` when every requested check passes, `outside_limits`
when any fails, or `no_overlap` when there is no shared frequency range.
With no overlap, each requested peak and verdict is null. The assessment
covers the recorded and log-interpolated values in the shared range.
By default, the command exits 0 after writing the export. Read
`difference_assessment.status` for the verdict.

### Enforce comparison limits in scripts

In 0.4.33, use `--require-within-limits` with at least one gain or phase limit. A
completed comparison writes its export and prints its receipt before
returning the exit code.

- `0` means all requested limits were met.
- `1` means at least one limit was exceeded or the sweeps had no shared
  frequency range. The receipt distinguishes `outside_limits` and `no_overlap`.
- `2` means the input or export failed. A missing limit or uncovered
  explicitly requested band returns this code.

```powershell
python -m circuforge response-compare --design-a ".\examples\measured-e24.zip" --design-b ".\examples\measured-loaded-analytic.zip" --frequency-band-hz 1000 2000 --max-phase-difference-deg 11 --require-within-limits --format json --output ".\band-check.json"
exit $LASTEXITCODE
```

### Compare a frequency band

In 0.4.31, use `--frequency-band-hz MIN MAX` to restrict the CSV, overlay,
difference plot and optional limit checks to an operating band.
The bounds are in Hz and both recorded sweeps must cover the entire
band. The command rejects an uncovered band before writing an export.

```powershell
python -m circuforge response-compare --design-a ".\examples\measured-e24.zip" --design-b ".\examples\measured-loaded-analytic.zip" --frequency-band-hz 1000 2000 --max-phase-difference-deg 11 --format csv --output ".\band-differences.csv"
```

The receipt keeps the full sweep intersection in `overlap_hz` and
reports the requested interval in `comparison_band_hz`. The comparison
includes both band endpoints once, interpolated in log frequency where
needed. This also supports a band between two recorded samples.
Between successive grid points the interpolated difference is linear
in log frequency, so its absolute maximum occurs at a grid point.
Saved cutoff values still describe the full recorded measurements.

### Save a comparison report as JSON

In 0.4.32, use `response-compare --format json` with a new output filename to save
the comparison receipt directly. The file and standard output contain
the same JSON, including the measured design summaries, overlap and
signed gain and phase peaks with their frequencies. With no shared
frequencies the peaks are null. Pass the same optional band and limit
flags to record their scope and verdict in the report.

```powershell
python -m circuforge response-compare --design-a ".\examples\measured-e24.zip" --design-b ".\examples\measured-loaded-analytic.zip" --format json --output ".\band-assessment.json" --frequency-band-hz 1000 2000 --max-phase-difference-deg 11
```

Since 0.4.34, JSON reports include `response_fingerprints` with one SHA-256
digest per input and the encoding `frequency-gain-phase-f64le-v1`. To reproduce a
digest, pack each recorded row as three little-endian 64-bit floats in
frequency (Hz), gain (dB), phase (degrees) order. Hash the concatenated
rows in sweep order. The digest covers the full recorded response before
band selection or interpolation. It has the same value whether the input
was loaded from a folder, a ZIP or the displayed desktop measurement.

### Check the input responses of a saved report

Use `response-verify` with a comparison report that includes response
fingerprints and the two saved designs. Supply them in the report's
original A/B order. Each design can be a folder or ZIP. The commands below
use the measured examples from the extracted Windows handoff.

```powershell
python -m circuforge response-verify --report ".\examples\comparison-band-report.json" --design-a ".\examples\measured-e24.zip" --design-b ".\examples\measured-loaded-analytic.zip"
```

The receipt gives each expected and computed hash. Exit `0` means both
responses match, `1` means at least one differs, and `2` means the report
or design could not be read or validated.

#### Recompute a saved comparison

Add `--recompute` to check the saved design summaries, cutoff difference,
overlap, comparison grid, signed peaks and any limit assessment from the
audited measurements.

```powershell
python -m circuforge response-verify --recompute --report ".\examples\comparison-band-report.json" --design-a ".\examples\measured-e24.zip" --design-b ".\examples\measured-loaded-analytic.zip"
```

The check uses the frequency band and limits recorded in the report. It
compares the recalculated values at full precision and leaves the inputs
and report untouched. The saved output path is historical metadata. The
verification uses the three paths supplied explicitly on the command line
and makes zero simulator calls.

| Exit | Result |
| --- | --- |
| `0` | `comparison_matches`. The recorded results agree, including a correctly reported exceeded limit or disjoint sweep. |
| `1` | `response_mismatch` if either input fingerprint differs. `comparison_mismatch` if both match but the recalculated results differ. The receipt lists the affected top-level fields in `mismatched_fields`. |
| `2` | The report, recorded settings or a saved design could not be read or validated. |

A `comparison_mismatch` receipt also includes `differences`. Each entry
identifies a field with an ordered list of JSON keys in `path`.
`changed` entries carry the `recorded` and `recomputed` values. For
example, a changed phase peak has path
`["difference_peaks", "phase_deg", "delta"]`. Objects, arrays, non-finite
numbers and strings over 160 characters in damaged fields appear by
`recorded_type`. A `missing` entry gives the recomputed value for the
absent field. An `unexpected_fields` entry identifies the object that
contains extra fields.

#### Save the recomputed report

Use `--recompute --write-recomputed-report` to save the recalculated
comparison as a fresh JSON file. Both saved responses must match the
fingerprints in the input report.

```powershell
python -m circuforge response-verify --recompute --report ".\examples\comparison-band-report.json" --design-a ".\examples\measured-e24.zip" --design-b ".\examples\measured-loaded-analytic.zip" --write-recomputed-report ".\recomputed-band.json"
```

The new report uses the recorded band and limits and can be checked with
`response-verify --recompute`. The command preserves the input report.
Its exit code still describes that input. A `comparison_mismatch` returns
`1` and names the newly saved file in `recomputed_report`. If a response
fingerprint differs, the command returns `1` and skips the write. An
existing destination or invalid settings returns `2`.

#### Share a comparison with its measurements

Use `response-bundle` with a saved report and both measured design ZIPs in
the original A/B order. The new bundle includes the original JSON and both
complete design archives. A recipient can verify it directly from the ZIP.

```powershell
python -m circuforge response-bundle --report ".\examples\comparison-band-report.json" --design-a ".\examples\measured-e24.zip" --design-b ".\examples\measured-loaded-analytic.zip" --output ".\portable-comparison.zip"
python -m circuforge response-verify-bundle --bundle ".\portable-comparison.zip"
```

Both commands audit the saved measurements and recompute the comparison
offline. Exit `0` means the results agree and the receipt includes the ZIP
SHA-256. A correctly reported exceeded limit still agrees. Exit `1`
identifies an input fingerprint or result mismatch. The packaging command
creates a ZIP only on exit `0`. Invalid inputs, an invalid archive or an
occupied destination return `2`. The two design ZIPs can each be up to
8 MiB and the comparison JSON up to 64 KiB.

#### Read verified comparison details

Add `--details` to include the recalculated comparison in the receipt.
The `comparison` object contains both design summaries, the shared
range and selected band, the signed cutoff difference, the aligned
sample count, both peak differences and any limit assessment.

```powershell
python -m circuforge response-verify-bundle --bundle ".\examples\portable-comparison.zip" --details
```

The object is returned only when the entire bundle verifies. A mismatch
still returns exit `1` with its diagnostics. If the sweeps are disjoint,
the comparison reports zero aligned samples and null peaks.

#### Extract a measured design from the comparison ZIP

Use `response-bundle-extract` to save the archived design A or B to a
new path. The command verifies the whole comparison first, then copies
the selected design ZIP byte for byte. The resulting ZIP works with
`response-export`, `tolerance-report` and the desktop's **Open design ZIP**.

```powershell
python -m circuforge response-bundle-extract --bundle ".\examples\portable-comparison.zip" --design B --output ".\design-b.zip"
python -m circuforge response-export --design ".\design-b.zip" --output ".\design-b-response.csv"
```

On exit `0`, the receipt includes the A/B role, output path and
`design_sha256`. Exit `1` identifies a comparison or fingerprint
mismatch. Exit `2` covers invalid evidence and occupied destinations.
The source bundle stays in place and the check runs offline.

#### Export comparison tables and plots directly from the ZIP

Use `response-bundle-export` to verify and render a received comparison
without extracting its designs. It reuses the frequency band and
difference limits from the archived report. Choose `csv` for the aligned
response samples, `png` for the two overlaid responses, or
`difference-png` for the plotted B-minus-A differences.

```powershell
python -m circuforge response-bundle-export --bundle ".\examples\portable-comparison.zip" --format csv --output ".\band-differences.csv"
python -m circuforge response-bundle-export --bundle ".\examples\portable-comparison.zip" --format difference-png --output ".\band-differences.png"
```

On exit `0`, the receipt's `export` object gives the new path and
comparison results, including any recorded difference-limit verdict.
An exceeded limit can be exported when the report reproduces that verdict.
Exit `1` identifies a comparison or fingerprint mismatch. Exit `2`
indicates invalid evidence or an occupied destination. Only exit `0`
produces a new file. The export requires zero simulator calls.

#### Export a CSV sub-band

Add `--frequency-band-hz MIN MAX` with `--format csv` to export a
specific interval from the verified comparison. Both bounds must lie
inside the archived band, or inside the shared sweep range when the
report has no selected band.

~~~powershell
python -m circuforge response-bundle-export --bundle ".\examples\portable-comparison.zip" --format csv --frequency-band-hz 1200 1600 --output ".\comparison-sub-band.csv"
~~~

Use the same bounds with `--format json` and a new `.json` output
path to get a re-verifiable report with peaks, recorded limits and
response fingerprints. JSON export with no explicit bounds saves the
original report byte for byte.

The grid includes both bounds, with interpolation in log frequency
from the original AC sweeps. The receipt describes the new interval
and applies the archived difference limits to its recalculated peaks.
The input ZIP stays available for the original comparison.

#### Save the original comparison report

Use `--format json` to copy the report from a verified comparison ZIP.
The complete bundle is audited before saving. The new file has exactly
the archived JSON bytes, including the report's recorded output name,
comparison band and limit verdict.

```powershell
python -m circuforge response-bundle-export --bundle ".\examples\portable-comparison.zip" --format json --output ".\original-report.json"
```

The receipt's `export.output` gives the new path and
`export.report_sha256` gives the written report's SHA-256.
Use a new path. The same verification and exit codes apply.

#### Export a shareable HTML report

Use `response-bundle-export --format html` to save a standalone report
from one verified comparison ZIP. It includes the measured and target
cutoffs, selected frequency band, aligned sample count, peak differences,
limit verdict, inline charts and input ZIP SHA-256. For disjoint sweeps it
shows both response curves and explains that the ranges do not overlap.

```powershell
python -m circuforge response-bundle-export --bundle ".\examples\portable-comparison.zip" --format html --output ".\response-report.html"
```

Open the file in any modern browser. The HTML contains its own charts and
works offline. The same verification and new-destination rules apply.

## HTTP interface

```powershell
.\.venv\Scripts\python -m circuforge.api --port 8765
```

The server binds to `127.0.0.1`. GET `/openapi.json` for its generated
machine-readable request/response schema. Interactive docs routes are disabled.
POST `/v1/designs` accepts the same typed request as the CLI; POST
`/v1/designs/export` returns the complete ZIP. Example from a separate shell:

```powershell
$request=Get-Content -Raw examples/design-lowpass.json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8765/v1/designs' -ContentType 'application/json' -Body $request
```

This is a loopback research service. Requests cannot select an executable,
filesystem path or arbitrary netlist. Body, sweep, evaluation, timeout and
concurrency guards apply; API temporary artifacts are removed after the response.
Browser-origin requests and remote callers are rejected. A completed target miss
has HTTP 200 and an explicit `target_missed` result: transport success is separate
from numerical success. See [PHASE5.md](PHASE5.md) for limits and error codes.
Stop the foreground service with Ctrl+C when finished.

## Checks and evidence

```powershell
.\.venv\Scripts\python -m pytest -q -ra
.\.venv\Scripts\python scripts/accept_phase5.py --output D:\CircuForge-Runs\fresh-install-check
```

The acceptance checker runs the full suite, builds a source-preserving wheel,
installs pinned tested dependencies in a fresh environment and exercises actual
CLI plus loopback HTTP under `python -I`. It checks raw evidence, ZIP integrity,
JSON agreement and cleanup. It uses real simulator calls and needs ordinary
dependency installation access; it makes no LLM request. Use a new output path.
An `acceptance.json` with `status=blocked` is a blocker, not a successful install.

This check covers supported local interfaces; the separately accepted scientific
replay and final local MVP gate are documented in [PHASE7.md](PHASE7.md).
Historical counts remain dated evidence. Freebuff development
collaboration has separate persisted allowances in
[AGENT_COLLABORATION.md](AGENT_COLLABORATION.md); ordinary CLI/API use never starts it.

## Caller-relative acceptance paths

Phase 2/3/4/5/7 acceptance commands resolve their typed output, manifest and
evidence paths against the directory from which you launch them. The installed
walkthrough likewise resolves `--source` and `--output` before its isolated CLI
changes working directory. Paths containing spaces are supported as single
quoted arguments. The analytic-RC acceptance repair is documented separately in
[ANALYTIC_RC.md](ANALYTIC_RC.md). Existing output directories remain protected;
missing evidence and failed/skipped tests still block acceptance.

For example, from a separate writable directory:

```powershell
& 'C:\path\to\venv\Scripts\python.exe' 'C:\path\to\CircuForge\scripts\accept_phase5.py' --output '.\fresh install' --ngspice 'C:\path\to\Spice64\bin\ngspice_con.exe'
```

Replace the interpreter, script and simulator paths with your installed paths.
The child tests/build/install/walkthrough run from the project, while results
stay in the caller's `fresh install` directory. This command builds a package,
installs dependencies and performs 27 actual interface simulation calls in
addition to test fixtures. It makes no model request. A path repair does not
reaccept historical scientific gates with different source/environment bindings.

## Observed v0.2 caller-path verification — 2026-11-22

P7-C7 passed `local-gate-caller-paths-v1`. Five controlled filesystem/process
regressions reproduced missing JUnit before the repairs; all five and the
existing failure/skip gate protections passed afterward (31 targeted tests in
1.57 seconds). Fixture audits intentionally raise a blocked result. They prove
path handling, not scientific acceptance.

Actual verification ran from the separate external
`Automatic_Acceptance/gate-caller-paths-2026-11-22` directory:

- Full suite: **480 passed in 136.87 seconds** (pytest total), zero skips/errors/
  failures. JUnit suite time was 133.576 seconds.
- `accept_phase5.py --output "fresh install"` built a wheel and installed it in
  a fresh Python 3.12 virtualenv, then passed the real 27-call installed
  CLI/JSON/ZIP walkthrough and independent raw audit.
- The installed interpreter then ran `walkthrough_phase5.py --source examples
  --output "relative walkthrough"` from the same caller directory. Both paths
  were relative; this second actual 27-call walkthrough also passed its raw audit.
- Combined: **54 actual interface calls**, **36 raw CLI/ZIP calls audited** and
  **18 JSON traces matched**. In each walkthrough two examples passed and the
  intentional target miss retained CLI exit 1/HTTP 200/`target_missed`. Both
  servers stopped and request temporary storage was empty.
- All **102 Python source/script/test hashes** remained unchanged during the
  check. All **33 package Python files** match source, wheel and fresh installed
  bytes. No model request was made. Test-fixture simulator calls are separate
  from the 54 installed-interface calls.

Evidence root: `acceptance.json`, `source-before.json`, the archived verification
driver, `fresh install/` (JUnit, build/install logs, source snapshot, wheel and
first walkthrough) and `relative walkthrough/` (second raw exports and logs).
The top-level acceptance records the exact commands/caller and hash map.
The package fingerprint remains
`68e902d97160e487ca29e1fa49806810d073aef1e749cd13c4b3de6c4c221cf3`.
The newly built wheel SHA-256 is
`59fb63fdcb5d2ed36e78281b820c26c00713fa50e890a1da098d445f44be874f`.
Its package bytes match the previous installed source; a rebuilt archive need
not have the same wheel digest. The 60b1ff9 release ZIP was not replaced.

This is script/interface maintenance. Historical Phase 2/3/4/6/7 scientific
acceptance is not rerun or relabeled; the model/Freebuff cycles remain closed.
Runtime behavior, circuit families, numerical policies and historical target
misses remain unchanged. No remote publication or deployment was performed.

## Historical v0.1 checkout verification — 2026-11-22

Executed the existing `scripts/accept_phase5.py` checker with the isolated
Phase1_Verification interpreter, ngspice-47 and a new external output directory:
`Automatic_Acceptance/p7-clean-install-2026-11-22`. It returned exit 0:

- Full suite: **408 passed in 120.41 seconds**, no skips.
- A newly built wheel was installed into a fresh virtualenv with tested pinned
  top-level dependencies. The installed module was imported from that environment's
  `site-packages` under `python -I`, outside source import paths.
- Actual installed CLI/JSON HTTP/ZIP walkthrough: **27 simulator calls**, with
  **18 raw CLI/ZIP calls audited** and **nine JSON traces matched**. Both reference
  examples passed; the intentional target miss stayed `target_missed`/CLI exit 1.
- The walkthrough server stopped and API temporary storage was empty.

`acceptance.json`, `tests.xml`, `tests.log`, `build.log`, `install.log`, constraints,
the source snapshot/wheel and walkthrough artifacts remain in that evidence root.
The package-source fingerprint was
`0e320d6e4188c9b3a52b23a3da4f278d9103043b3c07e58f1159f305724a7796`;
wheel SHA-256 was
`98efc43bb72b7fb80eddea843fbfcf7365e6e382004509c8a7de3b85b7e1a454`.
These are fresh interface/install results, not a repeated Phase 3/4 experiment or
a renewed model trial. Unit/integration fixture calls are separate from the
27-call installed walkthrough. Source and Git remain in the existing C checkout.
