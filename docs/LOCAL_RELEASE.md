# Local handoff bundles

## CircuForge 0.4.52 Windows handoff

Download `circuforge-0.4.52-windows-829b72d.zip` and follow its
`QUICKSTART.md` to install with Python 3.12 or upgrade an existing
environment from 0.4.51. The ZIP includes the wheel, source and an
editable, unrouted KiCad project. In the desktop, use **RC board… →
Compare…** to inspect two placements on the map, check courtyard and
board-edge findings and export the comparison CSV.

GitHub Actions built the package twice and verified both hashes. A
local replay from the downloaded inputs reproduced the 995,168-byte
ZIP, and all seven payload hashes matched. SHA-256 is
`0f1c64ee389dc9ce413200449f205d5de4a8dd33ce853b2bd8f51ed8528090d2`.
Fresh installation and upgrade from the accepted 0.4.51 source
(`aa13166`) also passed locally using the downloaded wheel. The upgraded
environment reopened its saved 0.4.51 layout, whose SHA-256 matched
before and after installation. Both local runs of the RC low-pass
example passed with ngspice 47, measuring 1,591.4877 Hz against a
1,591.5494 Hz target. KiCad reported zero schematic parity findings and
four expected open connections.
[Windows artifact](https://github.com/Omidf28/CircuForge/actions/runs/48951118075/artifacts/16606712763) ·
[Workflow run](https://github.com/Omidf28/CircuForge/actions/runs/48951118075).

## Windows build on GitHub Actions

The **KiCad reference and Windows handoff** workflow runs on pushes that
change the packaging inputs. After native KiCad verification succeeds, a
Windows runner builds two wheels from separate copies of the same commit
and compares them. It assembles the ZIP twice, compares the SHA-256 values,
extracts the first ZIP and rehashes every payload file against
`CHECKSUMS.sha256`.

The Windows job uses the wheel from that ZIP in two isolated Python 3.12
environments. The fresh installation moves and rotates J1 in the board editor.
The upgrade first saves a layout using a wheel rebuilt from the accepted
predecessor source, then upgrades the same environment and reopens the saved
layout. Both paths reproduce the default and edited KiCad archives verified
earlier in the run. The checker also exercises existing-file protection and
3D preview cleanup with withdrawn Tk windows.

Download **windows-handoff** from a successful run. The artifact contains a
Windows ZIP, its `.zip.sha256` file and `assembly.json`. Runs with the
installation checks also include `fresh-install.json` and
`upgrade-install.json` beside the ZIP. To check the downloaded ZIP in
PowerShell, compare the command's result with the value in the adjacent
checksum file.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ./circuforge-0.4.51-windows-64eabc0.zip
```

The CI ZIP includes the committed circuit request, quickstart, linked
unrouted KiCad project, native parity report, wheel and source. Its contents
come from the workflow's own commit and KiCad run. Use the rebuild command
below with a predecessor to carry forward its measured examples and reproduce
the historical local handoff.

The first verified run built `circuforge-0.4.51-windows-64eabc0.zip`.
Both runner builds and a local rebuild from the downloaded inputs verified SHA-256
`d5277ae5d339cbd8fd4982643f04f4bb895520fa81ae4ba828c416388f003462`.
All seven payload checksums matched. [Workflow run](https://github.com/Omidf28/CircuForge/actions/runs/48775027605).

Run `48777149981` passed the fresh install and the 0.4.50 → 0.4.51 upgrade.
An independent download verified both install receipts, the seven payload
checksums and ZIP SHA-256
`e36bb1d27befa373f402d035a52c6b3e474b2eb90c5aab6c46ff6f632d1295c9`.
Both install receipts matched the default and edited native KiCad exports.
KiCad recorded zero schematic parity findings and four expected unrouted
connections for each layout.
[Workflow run](https://github.com/Omidf28/CircuForge/actions/runs/48777149981) ·
[Windows artifact](https://github.com/Omidf28/CircuForge/actions/runs/48777149981/artifacts/16518477773).

## Rebuild a Windows handoff

`scripts/build_windows_handoff.py` assembles a local Windows ZIP without
running an install or making network requests. Supply the accepted previous
Windows ZIP and its recorded SHA-256, a committed source ZIP from
`git archive --format=zip <commit>`, a wheel built from that source, and the
extracted `rc-lowpass-kicad` artifact for the same release candidate. Keep
each input in its original ZIP format. The source and wheel can also be
reused directly from an extracted handoff.

For example, this reconstructs 0.4.51 with Python 3.12 and verifies the
recorded package hash before writing a new archive. Run it in a CircuForge
development environment from the checkout root.

```powershell
python scripts/build_windows_handoff.py `
  --source ./inputs/CircuForge-source.zip `
  --wheel ./inputs/circuforge-0.4.51-py3-none-any.whl `
  --previous-release ./inputs/CircuForge-0.4.50-local-954bb5c-py312.zip `
  --previous-sha256 91f61fa241f6f97ba085247d0784bb24b110b231f97362e6f11f8c8b19892756 `
  --kicad-evidence ./inputs/rc-lowpass-kicad --kicad-run 48771125536 `
  --output ./CircuForge-rebuilt.zip `
  --expected-sha256 ccccfaa7f0abd294efa72e0117f1bbd04bf9ebef9f1247bad2c692337fd6e70d
```

The builder carries forward the previous measured examples and constraints,
verifies source and wheel runtime bytes, and reads the native KiCad report.
It prints a receipt with the output hash and the number of verified archive
members. Rebuilding the earlier package byte for byte requires the same
input bytes and compatible ZIP compression. For a new release, omit the
expected output hash and keep the generated receipt with the install and
upgrade evidence. [0.4.51 KiCad inputs](https://github.com/Omidf28/CircuForge/actions/runs/48771125536).

The replay produced the same 2,616,896 bytes as the original 0.4.51 ZIP
from inside and outside the checkout. Six dedicated tests exercised
repeat exports, existing file protection, and invalid inputs.

## CircuForge 0.4.51 Windows handoff — 2026-12-11

`Releases/CircuForge-0.4.51-local-aa13166-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and measured examples. The 2,616,896-byte
ZIP has SHA-256
`ccccfaa7f0abd294efa72e0117f1bbd04bf9ebef9f1247bad2c692337fd6e70d`.
The checked launcher for this machine is
`Releases/v0451/Open CircuForge 0.4.51.cmd`.

Open **RC board…**, load `examples/rc-board-layout.json` and choose
**Export KiCad project…**. Repeating an export for the same layout gives
identical ZIP bytes. Extract the bundled
`examples/rc-lowpass-kicad-project.zip` and open `rc-lowpass.kicad_pro` in
KiCad to view the editable schematic and unrouted two-layer PCB.

Both a fresh install from the ZIP and an upgrade from 0.4.50 regenerated
the default and edited projects byte for byte against the native KiCad
outputs. The upgrade preserved a layout saved in 0.4.50. Both installations
verified the 3D preview and seven pads, cleaned up pending Tk callbacks when
windows closed, and reproduced the bundled measured CSV.
All 26 grouped interface checks passed against the installed Windows
package. The acceptance run passed 780 Windows core tests and 27 installed
CLI/HTTP ngspice calls, with 18 raw calls audited and nine JSON traces
matched. All 72 archive checksums and 55 runtime files matched. The two
wheel builds differed in their `WHEEL` metadata and the corresponding
`RECORD` entry. See `Releases/v0451/final-proof.json`.
[Native KiCad verification](https://github.com/Omidf28/CircuForge/actions/runs/48771125536).

## CircuForge 0.4.50 Windows handoff — 2026-12-11

`Releases/CircuForge-0.4.50-local-954bb5c-py312.zip` contains the Python 3.12
wheel, tracked source, installation and upgrade instructions, and measured
examples. The 2,609,509-byte ZIP has SHA-256
`91f61fa241f6f97ba085247d0784bb24b110b231f97362e6f11f8c8b19892756`.
The checked launcher for this machine is
`Releases/v0450/Open CircuForge 0.4.50.cmd`.

Open **RC board…** and load `examples/rc-board-layout.json`. Use
**Export KiCad project…** to save the current placement, including unsaved
moves and rotations. To inspect the bundled example, extract
`examples/rc-lowpass-kicad-project.zip` and open `rc-lowpass.kicad_pro` in KiCad.
The project includes the editable schematic and two-layer unrouted PCB.

Source `954bb5c8abbe9cd626ce2c9397ce3aff9381fee3` passed 779 Windows tests
and 27 installed CLI/HTTP ngspice calls. The audit checked 18 raw simulator
calls and matched nine JSON traces. All 72 archive checksums and 54 runtime
files matched across the two builds and installed copies. The wheel builds
differed in the `WHEEL` metadata and corresponding `RECORD` entry.

Both a fresh install from the ZIP and an upgrade from 0.4.49 exported the
bundled reference and the moved, rotated J1 layout. Upgrading preserved the
saved 0.4.49 layout byte for byte. Both installations verified the 3D preview
and all seven pads using withdrawn windows. KiCad 9.0.9 confirmed zero
schematic parity findings and four expected opens for the unrouted example
and the edited project. See `Releases/v0450/final-proof.json`.
[Native verification](https://github.com/Omidf28/CircuForge/actions/runs/48765861527).

## CircuForge 0.4.49 Windows handoff — 2026-12-10

`Releases/CircuForge-0.4.49-local-2c9b0b1-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and measured examples. The
2,570,516-byte ZIP has SHA-256 `f37cfda6183709fc01a9e70ba3069473db4a9e7eee7ffa10546852ee9d9386d0`.
Start the checked local installation with
`Releases/v0449/Open CircuForge 0.4.49.cmd`.

Choose **RC board…** and open `examples/rc-board-layout.json`.
Move or rotate the three components and open **3D preview…** to
follow the same layout. The board is 40 × 25 mm and has two layers.
Component bodies appear as labelled placeholders.

Source `2c9b0b1add281462d662fdb9a51ae147fc42048f` passed 763 Windows tests and 27 installed CLI/HTTP
simulator calls. The separate KiCad integration is documented under
[P8-C2](KICAD_REFERENCE.md). Both wheels, all 51 runtime files and 70
archive checksums matched. Fresh installation and upgrade from 0.4.48
each opened the sample, matched seven pads, detected overlap and off-board
placement, preserved the 3D camera and restored the saved scene. Both
launcher checks passed. See `Releases/v0449/final-proof.json`.

## CircuForge 0.4.48 Windows handoff — 2026-12-10

`Releases/CircuForge-0.4.48-local-a2f6a6b-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and measured examples. The
2,526,483-byte ZIP has SHA-256 `88312036759fe9415534726078b08bd7b9534263da1ae25a2d3fd1e4be706e54`.
Start the checked local installation with
`Releases/v0448/Open CircuForge 0.4.48.cmd`.

Open `examples/portable-comparison.zip` in **Plot comparison bundle…**
and set 1200–1700 Hz in the **Differences (B − A)** tab. Choose
**Inspect visible band** to see 33 aligned samples and the signed
peaks. The phase peak is +10.154934° at 1700 Hz, within the recorded
11° limit. **Save visible band CSV…** reproduces the included table.

Source `a2f6a6bfb9cbe06c04cd83ea03b39fb3c4b013d3` passed 733 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched along
with all 46 runtime files and all 69 archive checksums. Fresh installation
and upgrade from 0.4.47 each passed eight installed scenarios. Each
reproduced six visible-band summaries and twelve independently checked
peaks. Eleven withdrawn Tk tests and two launcher checks passed. See
`Releases/v0448/final-proof.json`.

## CircuForge 0.4.47 Windows handoff — 2026-12-10

`Releases/CircuForge-0.4.47-local-b04a022-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and measured examples. The quickstart
uses PyPI to install the pinned dependencies. The 2,522,538-byte ZIP has
SHA-256 `31c337bfa3230a03019df49da70e8e8fcdc4fb7bb234c565dcc2a673de148d8f`.
Start the checked local installation with
`Releases/v0447/Open CircuForge 0.4.47.cmd`.

Open `examples/portable-comparison.zip` in **Plot comparison bundle…**
and select **Differences (B − A)**. Enter 1200 in **Minimum (Hz)** and
1700 in **Maximum (Hz)**, then use **Set range** and **Save visible
band CSV…**. The resulting 33-row table matches the included
`examples/portable-comparison-sub-band.csv`.

Source `b04a022ccfa576b2314586a6790969286fa2afee` passed 733 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched along
with all 46 runtime files and all 69 archive checksums. Fresh installation
and upgrade from 0.4.46 each passed seven plotting scenarios, five exact
zoom views and four byte-identical interval exports. Eleven withdrawn
Tk tests and two launcher checks passed. See `Releases/v0447/final-proof.json`.

## CircuForge 0.4.46 Windows handoff — 2026-12-09

`Releases/CircuForge-0.4.46-local-12e278f-py312.zip` contains the Python
3.12 wheel, tracked source, quickstart and measured examples. The
2,517,992-byte ZIP has SHA-256
`53a828181828d7d750f3d67bcf84b587778ca1946173a27be0aa29be26472ffb`.
Start the checked local installation with
`Releases/v0446/Open CircuForge 0.4.46.cmd`.

Open `examples/portable-comparison.zip` in **Plot comparison bundle…**.
Set the displayed frequency interval and click **Save visible band
CSV…**. The desktop clips the view to the archived comparison range.
The quickstart reproduces `examples/portable-comparison-sub-band.csv`
from 1200 to 1700 Hz with both endpoint rows and the recorded limits.

Source `12e278f341d24acbbd02521c6b53a88dc8449c0e` passed 733 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched along
with all 46 runtime files and all 69 archive checksums. Fresh installation
and upgrade from 0.4.45 each passed seven plotting scenarios and four
byte-identical interval exports, with eight independently checked
endpoints. Eleven withdrawn Tk tests and two launcher checks passed.
See `Releases/v0446/final-proof.json`.

## CircuForge 0.4.45 Windows handoff — 2026-12-09

`Releases/CircuForge-0.4.45-local-036dc3c-py312.zip` contains the Python
3.12 wheel, tracked source, quickstart and measured examples. The
2,510,145-byte ZIP has SHA-256
`2af7703706dedf76e868f651ccd246e175bc0c3d7916c0b4229862452d716fe8`.
Start the checked local installation with
`Releases/v0445/Open CircuForge 0.4.45.cmd`.

Choose **Compare response → Plot comparison bundle…** and select
`examples/portable-comparison.zip`. Enter a frequency in the 1–2 kHz
band or click a plot to select the nearest aligned sample. Both tabs
show the same marker, and the panel reads the gain and phase for
A, B and B minus A.

Source `036dc3c1221d1278ed44e1a42148a95957b0a3d7` passed 732 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched along with
all 46 runtime files and all 68 archive checksums. Fresh installation
and upgrade from 0.4.44 each passed seven plotting scenarios and six
independently checked frequency readouts. Eleven withdrawn Tk tests
and two launcher checks passed. See `Releases/v0445/final-proof.json`.

## CircuForge 0.4.44 Windows handoff — 2026-12-09

`Releases/CircuForge-0.4.44-local-e55b24d-py312.zip` contains the Python
3.12 wheel, tracked source, quickstart and measured examples. The
2,504,167-byte ZIP has SHA-256
`014ba2c5828985cb61f45900fa86a340775a00127bc308854e90cbfae98affdb`.
Start the checked local installation with
`Releases/v0444/Open CircuForge 0.4.44.cmd`.

Choose **Compare response → Plot comparison bundle…** and select
`examples/portable-comparison.zip`. The two tabs show the measured
responses and signed B-minus-A differences in the saved 1–2 kHz band.
Use the toolbar to pan, zoom or restore the displayed range.

Source `e55b24db3ae14b80f6b5925ef0d5c19f3d943123` passed 732 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched along with
all 46 runtime files and all 68 archive checksums. Fresh installation
and upgrade from 0.4.43 each passed seven paired plotting scenarios,
with five exact chart views. Eleven withdrawn Tk tests and two launcher
checks passed. See `Releases/v0444/final-proof.json`.

## CircuForge 0.4.43 Windows handoff — 2026-12-09

`Releases/CircuForge-0.4.43-local-0dcb074-py312.zip` contains the Python
3.12 wheel, tracked source, quickstart and measured examples. The
2,496,993-byte ZIP has SHA-256
`93b52452f434df84b3da8f8f39dbfa11856e5e8a9eca0942567b0c6ab07eb56a`.
Start the checked local installation with
`Releases/v0443/Open CircuForge 0.4.43.cmd`.

Open `examples/portable-comparison-report.html` for the standalone
sample. To reproduce it in the app, choose **Compare response →
Export comparison from bundle → Shareable report (HTML)…** and open
`examples/portable-comparison.zip`. The report embeds both charts and
includes both design summaries, the archived band and the limit verdict.

Source `0dcb074f0032a5a856cf2214a740f06cb42581cd` passed 732 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched along with
all 45 runtime files and all 68 archive checksums. Fresh installation
and upgrade from 0.4.42 each passed eight desktop/CLI HTML scenarios,
with three exact reports and five matching embedded PNGs. The quickstart
reproduced the packaged HTML byte for byte. Ten withdrawn Tk tests and
two launcher checks passed. See `Releases/v0443/final-proof.json`.

## CircuForge 0.4.42 Windows handoff — 2026-12-09

`Releases/CircuForge-0.4.42-local-588194a-py312.zip` contains the Python
3.12 wheel, tracked source, quickstart and measured examples. The
2,338,689-byte ZIP has SHA-256
`51955de0bc4487d1ed14a9ad777dc0d721d9ba7703051f0609914cffba3edc02`.
Start the checked local installation with
`Releases/v0442/Open CircuForge 0.4.42.cmd`.

Choose **Compare response → Inspect comparison bundle…** and open
`examples/portable-comparison.zip`. The summary shows the two cutoffs,
the 1–2 kHz comparison band, 62 aligned samples and a peak phase
difference of about +10.845° at 2 kHz. The result is within the recorded
11° limit. The quickstart verifies the same inspection values via CLI.

Source `588194aa34c4de8d5aa50d7d7758799f9e9fcf72` passed 732 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched, as did
all 44 runtime files and all 67 archive checksums. Fresh installation
and upgrade from 0.4.41 each passed seven paired inspection scenarios.
Three read-only summaries matched the archived results. Ten withdrawn
Tk tests and two launcher checks passed. See `Releases/v0442/final-proof.json`.

## CircuForge 0.4.41 Windows handoff — 2026-12-09

`Releases/CircuForge-0.4.41-local-44d7528-py312.zip` contains the Python
3.12 wheel, tracked source, quickstart and measured examples. The
2,333,406-byte ZIP has SHA-256
`1e55bfd7c96581dad3626690a331f58c10770b857dd86b8630f255b67bcb8e7d`.
Start the checked local installation with
`Releases/v0441/Open CircuForge 0.4.41.cmd`.

Choose **Compare response → Export comparison from bundle → Original
report (JSON)…**, then select `examples/portable-comparison.zip` and a
new JSON path. The app saves the original archived report after auditing
the whole comparison. The quickstart reproduces the packaged report and
its SHA-256 from the CLI.

Source `44d75284a2284f8d5fe6762286454abf46d55d91` passed 732 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched, as did
all 44 runtime files and all 67 archive checksums. Fresh installation
and upgrade from 0.4.40 each passed eight paired desktop/CLI report
scenarios, three byte-identical repacks and a concurrent-write check.
Ten withdrawn Tk tests and two launcher checks passed. See
`Releases/v0441/final-proof.json`.

## CircuForge 0.4.40 Windows handoff — 2026-12-09

`Releases/CircuForge-0.4.40-local-86577ff-py312.zip` contains the Python
3.12 wheel, tracked source, quickstart and measured examples. The
2,329,737-byte ZIP has SHA-256
`56627e86da532b3515638d696c06a76ed128085c1b12854d7cc24cf3e73a86f9`.
Start the checked local installation with
`Releases/v0440/Open CircuForge 0.4.40.cmd`.

Choose **Compare response → Export comparison from bundle**, select a
format, then choose `examples/portable-comparison.zip` and a new path.
The app shows the archived 1–2 kHz band and 11° phase-limit result.
The quickstart also exports the sample's 62-row table and difference
chart from the CLI.

Source `86577ff1448633721d43e1293b905905e06a697b` passed 731 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched, as did
all 44 runtime files and all 67 archive checksums. Fresh installation and
upgrade from 0.4.39 each passed nine desktop/CLI export scenarios. Four
outputs in each installation matched the accepted reference bytes. The
quickstart reproduced the packaged table and chart. Ten withdrawn Tk tests
and two launcher checks passed. See `Releases/v0440/final-proof.json`.

## CircuForge 0.4.39 Windows handoff — 2026-12-09

`Releases/CircuForge-0.4.39-local-3ddf615-py312.zip` contains the Python
3.12 wheel, tracked source, quickstart and measured examples. The
2,322,494-byte ZIP has SHA-256
`85937f18b31bbe5f5ed45b7bc4e9e594c35d4235cfda284f70c6cc2b5ed850dd`.
Start the checked local installation with
`Releases/v0439/Open CircuForge 0.4.39.cmd`.

Select `examples/portable-comparison.zip` from **Compare response → Open
design from comparison bundle** to view design A or B. Use **Save design
from comparison bundle** to copy either original measurement to a
separate ZIP. The quickstart includes both CLI extractions and reproduces
the exact bytes of both designs. These actions use the archived measurements
offline.

Source `3ddf6158fa18e39488f7130f1b4e783a65dca70c` passed 730 tests and 27
installed CLI/HTTP simulator calls. Two wheel builds matched byte for byte,
all 44 runtime files matched the source and installation, and all 67
archive checksums passed. Fresh installation and upgrade from 0.4.38
each passed eight desktop/CLI design extraction scenarios, including
three byte-identical saves and two reopened measurements. Nine withdrawn
Tk tests and two launcher checks passed. See `Releases/v0439/final-proof.json`.

## CircuForge 0.4.38 Windows handoff — 2026-12-07

`Releases/CircuForge-0.4.38-local-f817711-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and measured examples. The 2,313,702-byte
archive has SHA-256 `1cd3c87c3c8ad3ac1c38a7eb24fa9195cc6dd64935993c9538fcd152e3f9f66a`.
Start the checked local installation with `Releases/v0438/Open CircuForge 0.4.38.cmd`.

To try receiving a bundle, choose **Compare response → Verify comparison
bundle…** and select `examples/portable-comparison.zip`. To create the same
ZIP, choose **Create comparison bundle…** and select the band report and
the E24 and loaded analytic design ZIPs in A/B order. The quickstart's CLI
commands produce the same archive and verify it directly.

Source `f817711ad5d954787fd80c7d251fa2a092a769a8` passed 730 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched and all 67
archive checksums passed. Fresh installation and upgrade from 0.4.37 each
passed seven ZIP creation scenarios and six receiver checks. Each
installation produced three archives that matched the CLI and verified
again. The quickstart reproduced the sample archive byte for byte. Seven
withdrawn Tk checks and two launcher checks passed. See
`Releases/v0438/final-proof.json`.

## CircuForge 0.4.37 Windows handoff — 2026-12-06

`Releases/CircuForge-0.4.37-local-906e03c-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and measured examples. The 2,011,600-byte
archive has SHA-256 `cd927bc71566f4259be6f6fc8527c62f58b66298009e46e03b9b11d119cfcc22`.
Start the checked local installation with `Releases/v0437/Open CircuForge 0.4.37.cmd`.

The teaching example `examples/comparison-edited-report.json` deliberately
lists 63 samples. Open the E24 design ZIP as design A, then select
**Compare response → Recompute report results → Save copy with design ZIP…**.
Choose the edited report and the loaded analytic ZIP as design B. The saved
copy has 62 samples. The quickstart reproduces this result in the CLI and
verifies the saved copy offline.

Source `906e03c3985729816f91d05c8d7d341d2fa31a88` passed 721 tests and 27
installed CLI/HTTP simulator calls. Both wheel builds matched, and all 66
archive checksums passed. Fresh installation and upgrade from 0.4.36 each
passed seven desktop/CLI save scenarios and verified three saved copies.
The quickstart passed nine export commands and seven verification commands.
Five withdrawn Tk checks and two launcher checks passed. See
`Releases/v0437/final-proof.json`.

## CircuForge 0.4.36 Windows handoff — 2026-12-06

`Releases/CircuForge-0.4.36-local-b1022df-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and measured examples. The 2,001,512-byte
archive has SHA-256 `73ba94563a1ea055569532a3e66d8dd76f5afb057be592c6148c04d43c90ac9c`.
Start the checked local installation with `Releases/v0436/Open CircuForge 0.4.36.cmd`.

Open `examples/measured-e24.zip` as design A. Choose **Compare response →
Recompute report results → With design ZIP…**, select
`examples/comparison-band-report.json`, then choose
`examples/measured-loaded-analytic.zip` as design B. Repeat with the
full-sweep report to confirm its recorded result above the 11° phase limit.
The quickstart includes both checks and the swapped-input case for
`response-verify --recompute`. All three checks work offline.

Source `b1022df501fce930bcee94f27f6f81c78df2cd1d` passed 713 tests and 27
installed CLI/HTTP simulator calls. Two wheel builds matched byte for byte,
and all 65 archive checksums passed. Fresh installation and upgrade from
0.4.35 each reproduced two JSON exports and nine desktop/CLI verification
cases. Nine quickstart exports, five verification commands, four withdrawn
Tk checks and two window-free launcher checks passed. See
`Releases/v0436/final-proof.json`.

## CircuForge 0.4.35 Windows handoff — 2026-12-05

`Releases/CircuForge-0.4.35-local-21486df-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and measured examples. The 1,994,056-byte
archive has SHA-256 `6a6423ff21f454a246c9df1f60d273220537ffd7b72ef038ccf31a05a9ad757a`.
Start the checked local installation with `Releases/v0435/Open CircuForge 0.4.35.cmd`.

Open `examples/measured-e24.zip` as design A. Choose **Compare response →
Verify report with design ZIP…**, select `examples/comparison-band-report.json`,
then select `examples/measured-loaded-analytic.zip` as design B. Both inputs
match. Selecting the E24 ZIP as B makes only B differ. The displayed chart,
zoom and last comparison export stay available.

Source `21486df150a5088ad88a40a86d5a2c462c96692f` passed 706 tests and 27
installed CLI/HTTP simulator calls. Two wheel builds matched byte for byte,
and 65 ZIP checksums were verified. Fresh installation and upgrade from
0.4.34 each reproduced three desktop verification outcomes and eight CLI
verification cases offline. Nine quickstart exports, two quickstart
verification commands, three withdrawn desktop tests and two launcher
checks passed. Evidence is in `Releases/v0435/final-proof.json`.

## CircuForge 0.4.34 Windows handoff — 2026-12-03

`Releases/CircuForge-0.4.34-local-2a21e43-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,990,723-byte
archive has SHA-256 `401034d510a55d262775bccfed42bfdbda666e71bc1b5efdb7cb9d9f5f379bd7`.
Start the checked local installation with `Releases/v0434/Open CircuForge 0.4.34.cmd`.

The band and full-sweep JSON examples identify their two recorded input
sweeps with SHA-256 fingerprints. From the extracted folder, check the
inputs of the band report with the following command.

```powershell
python -m circuforge response-verify --report .\examples\comparison-band-report.json --design-a .\examples\measured-e24.zip --design-b .\examples\measured-loaded-analytic.zip
```

The command returns 0 for the original order and 1 when the two inputs
are swapped. It checks the recorded responses without running ngspice.

Source `2a21e43aa5cb6bc016d42d061f747af4c2a007e7` passed 706 tests without
skips and 27 installed CLI/HTTP simulator calls. Two wheel builds matched
byte for byte. All 43 runtime files and 65 archive checksums were verified.
Fresh installation and upgrade from 0.4.33 each reproduced both desktop
reports and eight CLI verification scenarios. Nine quickstart exports, two
quickstart verification commands, three withdrawn desktop tests and two
window-free launcher checks passed. See `Releases/v0434/final-proof.json`.

## CircuForge 0.4.33 Windows handoff — 2026-12-03

`Releases/CircuForge-0.4.33-local-6252170-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,983,151-byte
archive has SHA-256 `dacb71d26075fe57ffa48edb47ddbc356286da906c021ac4ef7431f2cd3ad1ff`.
Start the checked local installation with `Releases/v0433/Open CircuForge 0.4.33.cmd`.

The quickstart runs `response-compare --require-within-limits` against
the same two saved designs with an 11° phase limit. The 1–2 kHz band
returns exit 0 and the full shared sweep returns exit 1. Both write
their comparison reports. The two example JSON files remain byte
identical to their 0.4.32 counterparts. `VERIFICATION.json` records
the observed exit codes.

Source `6252170c96b6734cb1b42d8ca591922b9aa6fe5a` passed 696 tests without
skips and 27 installed CLI/HTTP simulator calls. Two wheel builds matched
byte for byte. All 43 runtime files and 65 archive checksums were verified.
Fresh installation and upgrade from 0.4.32 each reproduced both desktop
reports and ten CLI scenarios covering exit 0, 1 and 2. The quickstart
reproduced nine artifacts. Three withdrawn desktop tests and two
window-free launcher checks passed. See `Releases/v0433/final-proof.json`.

## CircuForge 0.4.32 Windows handoff — 2026-12-03

`Releases/CircuForge-0.4.32-local-c7898de-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,979,844-byte
archive has SHA-256 `a7c520c00cd4c890afc556495642338370e4ba3810e40f58ca0fe3e185833327`.
Start the checked local installation with `Releases/v0432/Open CircuForge 0.4.32.cmd`.

Open `examples/measured-e24.zip` in the desktop app. In **Compare
response**, select `examples/measured-loaded-analytic.zip` as design B and
save with the **JSON report** format. To reproduce the band report, set
the band to 1000–2000 Hz and apply an 11° phase limit.

```powershell
python -m circuforge response-compare --design-a .\examples\measured-e24.zip --design-b .\examples\measured-loaded-analytic.zip --format json --output .\comparison-band-report.json --frequency-band-hz 1000 2000 --max-phase-difference-deg 11
```

The packaged `examples/comparison-band-report.json` records a peak phase
difference of +10.84496° within the limit. `examples/comparison-full-report.json`
records +11.53660° and exceeds the same limit over the full shared sweep.
Both reports use the archived measurements without new simulator calls.

Source `c7898de0b8216032a9837e78e25b53d556fe8a65` passed 695 tests without
skips and 27 installed CLI/HTTP simulator calls. Two wheel builds matched
byte for byte. All 43 runtime files and 65 archive checksums were verified.
A fresh install and upgrade from 0.4.31 each reproduced both JSON reports
through the desktop. Eight quickstart exports, three withdrawn desktop
tests and two window-free launcher checks passed. Evidence is in
`Releases/v0432/final-proof.json`.

## CircuForge 0.4.31 Windows handoff — 2026-12-02

`Releases/CircuForge-0.4.31-local-283ec37-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,974,130-byte
archive has SHA-256 `421f288fd333ffc58bc99e3913102faa80c5aca2fcafd3fbf17346cc93528475`.
Start the checked local installation with `Releases/v0431/Open CircuForge 0.4.31.cmd`.

Open `examples/measured-e24.zip` in the desktop app. Choose **Compare
response → Limit to frequency band**, enter 1000 and 2000 Hz, and enable
**Apply difference limits** with a phase limit of 11°. Select
`examples/measured-loaded-analytic.zip` as design B. The phase difference
peaks at +10.84496° at 2000 Hz. Turning off the band exposes the full-sweep
peak of +11.53660° at 2884.032 Hz, which exceeds the limit.

```powershell
python -m circuforge response-compare --design-a .\examples\measured-e24.zip --design-b .\examples\measured-loaded-analytic.zip --format csv --output .\band-differences.csv --frequency-band-hz 1000 2000 --max-phase-difference-deg 11
```

The bundle includes the 62-row `examples/measured-band-differences.csv`,
the signed plot `examples/measured-band-differences.png` and the receipt
`examples/response-band-assessment.json`. Saved-response comparison uses
zero new simulator calls.

Source `283ec376be3ef4377085583e02e9f59979a25d9f` passed 695 tests without
skips and 27 installed CLI/HTTP simulator calls. The two wheel builds
matched byte for byte. All 43 runtime files and 63 archive checksums
were verified. A fresh install and upgrade from 0.4.30 each reproduced
five desktop and CLI comparison artifacts. Seven quickstart exports, three
withdrawn desktop tests and two window-free launcher checks passed.
Evidence is in `Releases/v0431/final-proof.json`.

## CircuForge 0.4.30 Windows handoff — 2026-12-02

`Releases/CircuForge-0.4.30-local-58f6386-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,906,639-byte
archive has SHA-256 `93a9e0ae45dcf263dab608324caefe815a813ce0116d641f8b726e556f78a1af`.
Start the checked local installation with `Releases/v0430/Open CircuForge 0.4.30.cmd`.

Open `examples/measured-e24.zip` in the desktop app. Choose **Compare
response → Apply difference limits**, enter 10 dB and 12°, and select
`examples/measured-loaded-analytic.zip` as design B. The differences are
within both limits. With 9 dB and 11°, both limits are exceeded. The two
receipts are `examples/response-limits-within.json` and
`examples/response-limits-outside.json`.

```powershell
python -m circuforge response-compare --design-a .\examples\measured-e24.zip --design-b .\examples\measured-loaded-analytic.zip --format csv --output .\checked-differences.csv --max-gain-difference-db 10 --max-phase-difference-deg 12
```

The sample uses 801 shared frequencies and no new simulator calls. The
signed peak gain difference is −9.54219 dB at 23 Hz. The signed peak phase
difference is +11.5366° at 2884.032 Hz. The verdict applies to the shared
frequency range.

Source `58f63867158be258312a81776fdafe51bd1ea88c` passed 688 tests without
skips and 27 installed CLI/HTTP simulator calls. Two wheel builds matched
byte for byte. All 43 runtime files and 60 archive checksums were verified.
Fresh installation and upgrade from 0.4.29 each matched the desktop and
CLI outcomes and artifacts for four offline comparisons. Six quickstart
exports, three withdrawn desktop tests and two window-free launcher
checks passed. Evidence is in `Releases/v0430/final-proof.json`.

## CircuForge 0.4.29 Windows handoff — 2026-12-02

`Releases/CircuForge-0.4.29-local-5f5a991-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,896,708-byte
archive has SHA-256 `7ee7eadebc56d2b1ce2caf500bee057fd024c093a4a183ffeda247fda99a575c`.
Start the checked local installation with `Releases/v0429/Open CircuForge 0.4.29.cmd`.

Open `examples/measured-e24.zip` and choose **Compare response**,
then **Plot differences with design ZIP…**. Select
`examples/measured-loaded-analytic.zip` as design B and save a new PNG.
From the extracted folder, the CLI reproduces the bundled chart.

```powershell
python -m circuforge response-compare --design-a .\examples\measured-e24.zip --design-b .\examples\measured-loaded-analytic.zip --format difference-png --output .\plot-differences.png
```

`examples/measured-response-difference.png` plots B minus A at the same
801 frequencies as the CSV. The figure marks the signed gain and phase
differences with the largest magnitudes. The receipt includes both
peak frequencies. A pair with disjoint sweeps produces a PNG with an
overlap message and null peaks.

Source `5f5a991c6d4cd9aafd37968651124a8fdbe4a50a` passed 685 tests without
skips and 27 installed CLI/HTTP calls. The two independent wheel builds
matched byte for byte. All 43 runtime files and 58 archive checksums
were verified.

Fresh installation and upgrade from 0.4.28 both produced byte-identical
desktop and CLI difference PNGs for the mixed-grid, identical and disjoint
cases. The quickstart reproduced the packaged 801-point plot with both
peak values. Three withdrawn desktop checks and two launcher checks passed.
Evidence is in `Releases/v0429/final-proof.json`.

## CircuForge 0.4.28 Windows handoff — 2026-11-30

`Releases/CircuForge-0.4.28-local-a74a744-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,808,722-byte
archive has SHA-256 `f54714e60fd42e4e5509a3dd3b42840232fbacc4853739f68482973ec110276b`.
Start the checked local installation with `Releases/v0428/Open CircuForge 0.4.28.cmd`.

Open `examples/measured-e24.zip` in the desktop. Choose **Compare response**,
select `examples/measured-loaded-analytic.zip` as design B and use a new
`.csv` filename. From the extracted folder, the installed CLI reproduces
the same table.

```powershell
python -m circuforge response-compare --design-a .\examples\measured-e24.zip --design-b .\examples\measured-loaded-analytic.zip --format csv --output .\compare-differences.csv
```

The bundled `examples/measured-response-difference.csv` has 801 rows.
It records both gains and phases and the signed differences from A to B
within their common frequency range. The CSV uses log-frequency
interpolation. A disjoint pair produces a header-only CSV. PNG is the
default comparison format.

Source `a74a744c5043aac9fe5b05249b9556c7e95b1de1` passed 684 tests without
skips and 27 installed CLI/HTTP calls. The independent wheel builds matched
byte for byte. All 43 runtime files and 57 archive checksums were verified.

Fresh installation and upgrade from 0.4.27 both matched the desktop and CLI
CSV bytes for the 601-row, 801-row and header-only cases. The previous PNG
and the four quickstart commands reproduced their packaged examples without
new simulator calls. Two launcher checks and three withdrawn desktop tests
passed. The comparison tests used separate processes after Tk failed to
initialize the second root in a combined run. Evidence is in
`Releases/v0428/final-proof.json`.

## CircuForge 0.4.27 Windows handoff — 2026-11-30

`Releases/CircuForge-0.4.27-local-9f69a56-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,754,200-byte
archive has SHA-256 `d458038e1ac546d4709e55cddd6bd295edcb22484a215eddfd7d87a4826fbb63`.
Start the checked local installation with `Releases/v0427/Open CircuForge 0.4.27.cmd`.

Open `examples/measured-design.zip` in the desktop. Choose **Compare response**
and select `examples/measured-loaded-analytic.zip` for design B. Enter a new
PNG filename. The same menu opens the last successful comparison.
From the extracted folder, the installed CLI reproduces the chart.

```powershell
python -m circuforge response-compare --design-a .\examples\measured-design.zip --design-b .\examples\measured-loaded-analytic.zip --output .\compare-responses.png
```

The bundle includes the 1400 × 980 chart at
`examples/measured-response-comparison.png`. The chart preserves both
original sweeps and reports the measured and target cutoffs. The example
compares a measured pass with a measured target miss.

Source `9f69a56843a08cb61ef469c09b8b8b4aa52be6ce` passed 681 tests without
skips and 27 installed CLI/HTTP calls. The independent wheel builds matched
byte for byte. All 43 runtime files and 56 archive checksums were verified.

Fresh installation and upgrade from 0.4.26 each reproduced byte-identical
desktop and CLI PNGs for three archived comparisons. Both retained the
current design and the last successful chart after damaged input. The
quickstart command reproduced the packaged comparison, and the two
single-response quickstart exports passed. All three desktop tests ran
with withdrawn roots, and both launcher checks passed. Evidence is in
`Releases/v0427/final-proof.json`.

## CircuForge 0.4.26 Windows handoff — 2026-11-30

`Releases/CircuForge-0.4.26-local-03a11b4-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,622,872-byte
archive has SHA-256 `a08fc0476e7e0da602f2b5f75fb8c93f4c98ac0e35d20932831fc16516276a17`.
Start the checked local installation with `Releases/v0426/Open CircuForge 0.4.26.cmd`.

Open the bundled measured design and use **Save response…** with a
`.png` filename. From the extracted folder, run the installed CLI.

```powershell
python -m circuforge response-export --design .\examples\measured-design.zip --format png --output .\measured-response.png
```

The bundle includes the 1260 × 840 chart at
`examples/measured-frequency-response.png`. It shows the gain and phase
curves and markers for the measured and target cutoffs. CSV remains the
default format. Exports use saved measurements and preserve the recorded
target status.

Source `03a11b4bc908d9840c2892de2b57bec8c4094c63` passed 679 tests without
skips and 27 installed CLI/HTTP calls. The independent wheel builds matched
byte for byte. All 42 runtime files and 55 archive checksums were verified.

Fresh installation and upgrade from 0.4.25 both generated byte-identical
desktop and CLI PNGs for five archived inputs, including two measured
target misses. The PNGs matched the recorded chart pixels. CSV exports
also matched the recorded data. Both quickstart exports ran without
ngspice. The live desktop test used a withdrawn root, and both launcher
checks passed. Evidence is in `Releases/v0426/final-proof.json`.

## CircuForge 0.4.25 Windows handoff — 2026-11-30

`Releases/CircuForge-0.4.25-local-81eaeb5-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,546,726-byte
archive has SHA-256 `7a17d19d58b11b3b6fa58ee464622f062ade937ea4ececede0ae7abe564822c8`.
Start the checked local installation with `Releases/v0425/Open CircuForge 0.4.25.cmd`.

Open the bundled measured design, then choose **Save response CSV…**.
From the extracted folder, the installed CLI reproduces the same file.

```powershell
python -m circuforge response-export --design .\examples\measured-design.zip --output .\measured-response.csv
```

The bundle includes the 601-sample result at
`examples/measured-frequency-response.csv`. The columns record frequency in
Hz, the real and imaginary transfer, gain in dB and phase in degrees.
Exports use saved measurements and preserve the recorded target status.

Source `81eaeb5c3d78dc5a88c4252336304d93fd831036` passed 678 tests without
skips and 27 installed CLI/HTTP calls. The independent wheel builds matched
byte for byte. All 42 runtime files and 54 archive checksums were verified.

Fresh installation and upgrade from 0.4.24 both reproduced the original
CSV byte for byte through the CLI and desktop for five archived inputs,
including two measured target misses. The export checks used zero simulator
calls. The quickstart command reproduced the bundled example. The separate
live desktop test used a withdrawn root, and both launcher checks passed.
Evidence is in `Releases/v0425/final-proof.json`.

## CircuForge 0.4.24 Windows handoff — 2026-11-29

`Releases/CircuForge-0.4.24-local-9ae73b2-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,522,018-byte
archive has SHA-256 `c3976dadc699487682a3db7a5e0105f7d61d7296d3ca90a8499013ed855de931`.
Start the checked installation on this workstation with
`Releases/v0424/Open CircuForge 0.4.24.cmd`.

From the extracted folder, run the following with the installed Python.

```powershell
python -m circuforge tolerance-budget --design .\examples\saved-design --resistance-percent 0 --capacitance-percent 0 --tradeoff-csv .\tradeoff.csv
```

The command reproduces the packaged 51-row CSV and prints the budget JSON.
It takes a saved design ZIP or folder and works offline. The desktop
exports the same table from **Show tolerance tradeoff**.

Source `9ae73b2ba972dcba8286cd75d3c4d90d3b3fbbfa` passed 677 core tests
without skips and 27 installed CLI/HTTP calls. Two independent wheel builds
matched byte for byte. All 42 runtime files and 53 archive checksums passed
verification.

Fresh installation and upgrade from 0.4.23 both reproduced the packaged
CSV byte for byte from a saved folder, saved ZIP and the desktop. The
CLI also passed the five-row override and header-only export for an
infeasible design. Existing files retained their original bytes. These
export checks made zero simulator calls. The separate live desktop test
used a withdrawn window. Both launcher checks passed without opening
the app. Evidence is in `Releases/v0424/final-proof.json`.

## CircuForge 0.4.23 Windows handoff — 2026-11-29

`Releases/CircuForge-0.4.23-local-c662ebe-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,519,200-byte
archive has SHA-256 `cbaddd65ebbfb04587c0a10bb15ecbf1b2f45d0a58b61b35c1a99b3aa02f08c2`.
Start the checked installation on this workstation with
`Releases/v0423/Open CircuForge 0.4.23.cmd`.

Open a saved design, then choose **Show component tolerances**,
**Show tolerance tradeoff**, and **Save tradeoff CSV…**. The archive
includes the 51-row example `examples/component-tolerance-tradeoff.csv`.
Both columns are percentages.

Source `c662ebea9e168f41f4723ce3c51cc4885516284b` passed 677 core tests and
27 installed CLI/HTTP calls. Two independent wheel builds matched. All
42 runtime files and 53 archive checksums passed verification.

Fresh installation and upgrade from 0.4.22 reproduced the packaged CSV
byte for byte. Both matched all 51 rows to the CLI and produced a
header-only file for the archived infeasible design. Existing files
retained their original bytes. The offline export checks ran without
ngspice or a visible window. The separate withdrawn live test and both
launcher checks passed. Evidence is in `Releases/v0423/final-proof.json`.

## CircuForge 0.4.22 Windows handoff — 2026-11-29

`Releases/CircuForge-0.4.22-local-824d53f-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,515,267-byte
archive has SHA-256
`2d99aaffdfa8499b317875292259f5782d29cb7de53a6f85ae90b7e075ea5271`.
On this workstation, start it with
`Releases/v0422/Open CircuForge 0.4.22.cmd`.

Open `examples/saved-design`, then select **Show component tolerances**
and **Show tolerance tradeoff**. Click within the chart to enter both
percentages. The marker and prediction update while the view stays fixed.
Use **Save tolerance JSON…** to export the selected pair.

Source `824d53f42247623f40d54b0d779c41bbd6733cb6` passed 677 core tests without
skips and 27 installed CLI/HTTP calls. Two independent wheel builds
matched byte for byte. All 42 runtime files matched the source and
installation, and all 52 archive checksums passed.

Fresh installation and upgrade from 0.4.21 both verified chart selection
on a saved design. Both kept the chart limits, recovered from invalid input,
and reproduced the selected pair's JSON through the CLI with zero simulator
calls. The archived nominal miss stayed outside the target. A separate
withdrawn live test and two launcher checks passed. Evidence is in
`Releases/v0422/final-proof.json`.

## CircuForge 0.4.21 Windows handoff — 2026-11-27

`Releases/CircuForge-0.4.21-local-6f5b63c-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,512,379-byte
archive has SHA-256
`072897bcec0f4052aa7e06024a38745a748ff69c2581e3336cf246781b45ca5a`.
On this workstation, start it with
`Releases/v0421/Open CircuForge 0.4.21.cmd`.

Open `examples/saved-design`, select **Show component tolerances**, then
**Show tolerance tradeoff**. The chart shows the sampled boundary and
whether the selected pair fits. **Show frequency response** restores the
measured curves and zoom.

Source `6f5b63c8d10feda607b177f1200b61cb04d11ab3` passed 677 core tests
without skips and 27 installed CLI/HTTP calls. Two independent wheel
builds matched byte for byte. All 42 runtime files matched source and
installation, and all 52 archive checksums passed.

Fresh installation and upgrade from 0.4.20 each matched all 51 plotted
points to the CLI, checked the selected pair, and verified the empty
boundary for a nominal miss. A damaged ZIP left the previous boundary
available. Switching to the response chart kept its zoom and waveform.
The offline checks made zero simulator calls. The withdrawn live test
and two launcher checks passed. Evidence is in `Releases/v0421/final-proof.json`.

## CircuForge 0.4.20 Windows handoff — 2026-11-27

`Releases/CircuForge-0.4.20-local-74c9741-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,508,489-byte
archive has SHA-256
`1e597cac1c432755eb0efad32e05200a44008ba8f0cf5c50a02d1234ff4e15a0`.
On this workstation, use `Releases/v0420/Open CircuForge 0.4.20.cmd`
to start the desktop.

`tolerance-budget --tradeoff-samples 5` pairs five resistor tolerances with
their maximum fitting capacitor tolerances for the bundled saved design.
The ZIP includes `examples/component-tolerance-tradeoff.json`.
See [CLI usage](LOADED_RC.md#compare-combinations-of-resistor-and-capacitor-tolerances).

Source `74c97411f3e10b33ae18026d6a22c003583ec052` passed 677 core tests
without skips and 27 installed CLI/HTTP calls. Two independent wheel
builds matched byte for byte. All 42 runtime files matched source and
installation, and all 52 archive checksums passed.

Fresh installation and upgrade from 0.4.19 each reproduced the packaged
five-row example and matched 101 rows across the saved folder and ZIP.
Both returned an empty table for the archived nominal miss and rejected
102 requested samples. Offline runs used zero simulator calls.
Eight separately audited ngspice sweeps checked a sampled boundary for
loaded low-pass and high-pass designs. The withdrawn desktop and launcher
checks passed. Evidence is in `Releases/v0420/final-proof.json`.

## CircuForge 0.4.19 Windows handoff — 2026-11-27

`Releases/CircuForge-0.4.19-local-017998a-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,503,692-byte
archive has SHA-256
`ef5879781010515f8ba204f6a26b7cd511d5ee370f0f268db25b4cb8d1e3fc8c`.
On this workstation, use `Releases/v0419/Open CircuForge 0.4.19.cmd`.

Open `examples/saved-design` and select **Show component tolerances**.
**Equal R and C tolerance limit** shows about ±0.04996% for each component.
The CLI option `tolerance-budget --equal-limit` includes the same bound.
The bundled result is `examples/equal-component-tolerance-budget.json`.

Source `017998a0013ecdcde240068430bb29cf45200092` passed 669 core tests
without skips and 27 installed CLI/HTTP calls. Two independent wheel
builds matched byte for byte. All 42 runtime files matched source and
installation, and all 51 archive checksums passed.

Fresh installation and upgrade from 0.4.18 each verified the equal limit
on the saved pass and nominal miss. CLI and desktop results matched
offline. Default budget and earlier report samples matched after Windows
line-ending normalization. Eight raw-audited ngspice measurements
checked the extreme corners above and below the limits for loaded
low-pass and high-pass. The live-widget test and two launcher checks
passed without opening a window. Evidence is in
`Releases/v0419/final-proof.json`.

## CircuForge 0.4.18 Windows handoff — 2026-11-27

`Releases/CircuForge-0.4.18-local-8d64782-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,499,591-byte
archive has SHA-256
`919489c023967318c55955e14e8406643d1dacce6e2e05338e5546849a24424f`.
On this workstation, start the checked desktop installation with
`Releases/v0418/Open CircuForge 0.4.18.cmd`.

Run `tolerance-budget` on the bundled `examples/saved-design` at 0% input
tolerances to reproduce `examples/component-tolerance-budget.json`.
Each limit is a fraction calculated with the other component's input
tolerance fixed. Both limits are approximately 0.000999 for that example.
See [CLI usage](LOADED_RC.md#get-component-tolerance-limits-from-the-cli).

Source `8d6478283eb44417c6672facb90ba9b5fa602fcb` passed 651 core tests
without skips and 27 installed CLI/HTTP calls. Two independent wheel builds
matched byte for byte, all 42 runtime files matched the source and
installation, and all 50 archive checksums passed.

Fresh installation and upgrade from 0.4.17 each reproduced the bundled
JSON and five further offline budget reports. Both rejected a corrupt ZIP
and an invalid percentage. The historical `tolerance-report` JSON matched
after Windows line-ending normalization. The withdrawn desktop test and
two launcher checks passed without opening a window. Evidence is in
`Releases/v0418/final-proof.json`.

## CircuForge 0.4.17 Windows handoff — 2026-11-27

`Releases/CircuForge-0.4.17-local-c61f991-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,495,413-byte
archive has SHA-256
`28ce206fcd9c92c8896ba30e1c59b905ee111f640bbb3f11e582fd17615a8d1e`.
On this workstation, start the checked installation with
`Releases/v0417/Open CircuForge 0.4.17.cmd`.

Open `examples/saved-design` and select **Show component tolerances**.
At 0% C tolerance, **R tolerance limit at this C** shows a calculated
resistor limit of about ±0.0999%. The panel reports a no-fit outcome when
the target fails even at 0% R tolerance. It identifies ±20% as the input
limit when the whole supported resistor range fits.

Source `c61f9914f839ccf22bd278e41039697accb05e29` passed 650 core tests
without skips and 27 installed CLI/HTTP calls. Two independent wheel
builds matched byte for byte, all 42 runtime files matched the source and
installation, and all 49 archive checksums passed.

Fresh installation and upgrade from 0.4.16 verified both tolerance
readouts without running ngspice and reproduced the historical JSON
sample byte for byte. Eight raw-audited ngspice sweeps checked the extreme
corners on both sides of the calculated resistor limits for loaded low-pass
and high-pass designs. Both corners passed below each limit. Above each
limit the slow corner missed. A withdrawn live widget test and two launcher
checks also passed. Evidence is in `Releases/v0417/final-proof.json`.

## CircuForge 0.4.16 Windows handoff — 2026-11-27

`Releases/CircuForge-0.4.16-local-d48e76d-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,492,387-byte
archive has SHA-256
`5f927060b38806a11d6f4818b062a64d57787a447d5ea69ef4de4cbe9ba8b3ca`.
On this workstation, start the checked installation with
`Releases/v0416/Open CircuForge 0.4.16.cmd`.

Open `examples/saved-design` with **Open saved design…** and select
**Show component tolerances**. At 0% R tolerance, the calculated
capacitor limit is about ±0.0999%. The saved loaded E24 example retains
its measured miss and has no feasible capacitor tolerance at 0% R.

Source `d48e76da535bb6017fd1532a6e5add5a4783b850` passed 627 core tests
without skips and 27 installed CLI/HTTP calls. Two independent wheel
builds matched byte for byte, all 42 runtime files matched the source and
installation, and all 49 archive checksums passed.

Fresh installation and upgrade from 0.4.15 both verified the capacitor
limit with saved designs while keeping the previous JSON sample
byte-for-byte identical. Offline checks made no simulator calls.
Eight separately audited ngspice sweeps checked both extreme corners
above and below the calculated limits for loaded low-pass and high-pass.
Both corners passed below the limit, and the slow corner missed above it
for each circuit. One additional withdrawn live-widget test and two
launcher checks passed. Evidence is in `Releases/v0416/final-proof.json`.

## CircuForge 0.4.15 Windows handoff — 2026-11-27

`Releases/CircuForge-0.4.15-local-8c9dd1c-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,488,911-byte
archive has SHA-256
`67a6e6ac16404eea0c6c0aca4a68fe6176ddf151ada8e9764b57407d5f25efad`.
On this workstation, start the checked installation with
`Releases/v0415/Open CircuForge 0.4.15.cmd`.

Open `examples/measured-loaded-analytic.zip` and select **Show component
tolerances** to see the saved target interval in gray and the predicted
cutoff range in blue on the gain and phase plots. The saved example keeps
its measured target miss.

Source `8c9dd1c8e287fc692086a41e012356fe4fa55d26` passed 604 core tests
without skips and 27 installed CLI/HTTP calls. Two independent wheel
builds matched byte for byte, all 42 runtime files matched the source
and installation, and all 49 archive checksums passed.

Fresh installation and upgrade from 0.4.14 each matched the chart bounds
and three JSON exports to the CLI results. The checks verified clipping
and kept the measured curves and zoom during tolerance edits. Reopening
and editing the bundled designs made zero new simulator calls. A separate
withdrawn widget test verified one real ngspice measurement, and two
launcher checks passed without opening a window. Evidence is in
`Releases/v0415/final-proof.json`.

## CircuForge 0.4.14 Windows handoff — 2026-11-27

`Releases/CircuForge-0.4.14-local-df5a496-py312.zip` contains the Python 3.12
wheel, tracked source, quickstart and verified examples. The 1,485,467-byte
archive has SHA-256
`6cf0bb06df97b92468a1ad72ca86993c87e17f1d0cd9a0c147db108243d03a1c`.
On this workstation, use `Releases/v0414/Open CircuForge 0.4.14.cmd` to start
the local installation.

Open `examples/measured-loaded-analytic.zip`, select **Show component
tolerances**, and click **Save tolerance JSON…**. Save to a new name.
The report matches the CLI for the displayed measurement and percentages.
The bundled 0.4.12 example retains its recorded target miss.

Source `df5a496b64170afc4a65de43ac4f63eb138ecf85` passed 604 core tests
without skips and 27 installed CLI/HTTP calls. Two independent wheel builds
matched byte for byte. All 42 runtime files matched the source, wheel and
installation, and all 49 archive checksums passed.

Fresh installation and upgrade from 0.4.13 each reproduced three saved
reports through the desktop and CLI with zero new simulator calls.
The tests verified that a failed ZIP import kept the previous report, and
an existing output file kept its original bytes. A withdrawn widget test
also ran one real ngspice measurement on the fresh installation. Both
launcher checks completed without opening a window. Evidence is in
`Releases/v0414/final-proof.json`.

## CircuForge 0.4.13 Windows handoff — 2026-11-27

`Releases/CircuForge-0.4.13-local-4d4bf7a-py312.zip` contains the Python 3.12
wheel, source, quickstart and verified examples. The 1,481,880-byte archive
has SHA-256 `44a674cec3e36c05f6c15f0ba58da3babe6fec521af8765f93ff17386d62366d`.
On this workstation, launch the checked installation with
`Releases/v0413/Open CircuForge 0.4.13.cmd`.

Open `examples/measured-loaded-analytic.zip` and select **Show component
tolerances**. At ±1% resistance and ±5% capacitance, the panel predicts
3338.05–3701.74 Hz against the saved target range of 3496.5–3503.5 Hz.
The reused 0.4.12 example retains its recorded target miss. The panel and CLI
both reproduce its tolerance report without simulator calls.

Source `4d4bf7a0622970a1758c3016a49ed612f1edc3d0` passed 604 tests without
skips. The audit of 27 real CLI/HTTP calls passed after rerunning the auditor
with 0.4.13 on its import path. The initial auditor had imported 0.4.12.
Two independent release wheel builds matched, all 42 runtime files matched
the frozen source and installation, and all 49 archive checksums passed.

Fresh installation and upgrade from 0.4.12 both reopened the saved ZIP and
folder, reproduced the tolerance report, and kept the prior display after a
damaged ZIP. A separate withdrawn widget test ran one real ngspice
measurement in the final installation. Two launcher checks passed without
creating a window. Evidence is in `Releases/v0413/final-proof.json`.

## CircuForge 0.4.12 Windows handoff — 2026-11-27

The local artifact workspace contains `Releases/CircuForge-0.4.12-local-5e8f91a-py312.zip`
(1,476,634 bytes). SHA-256 is `e1557166e11c46404c8133f1235e3cbdf4d64ff13289cefe5bfbe5e77351d454`.
The bundle includes an offline report at `examples/component-tolerance-report.json`
and its measured input at `examples/measured-loaded-analytic.zip`. The example
uses ±1% resistance and ±5% capacitance. It predicts a cutoff from 3338.05 to
3701.74 Hz and retains the 3510.5382 Hz measured nominal result.

Source `5e8f91a980db33f1d67a145c1c5803a4ee869fbb` passed 604 core tests
without skips and the standard 27-call installed CLI/HTTP gate. Both wheel
builds matched and all 42 runtime files matched the frozen source.

Extraction verified all 49 listed checksums. Clean installation reproduced
the bundled JSON report. Upgrade from 0.4.11 reported tolerances for its
saved manual design. Both installations reproduced the stored waveforms
with separate desktop and CLI runs. The folder and ZIP versions of a saved
design produced equal tolerance reports. The launcher check and withdrawn
widget tests ran without displaying a window. Evidence is in
`Releases/v0412/final-proof.json`.

## CircuForge 0.4.11 Windows handoff — 2026-11-27

The local artifact workspace contains `Releases/CircuForge-0.4.11-local-4db22e2-py312.zip`
(1,469,932 bytes). SHA-256 is `121d2c6bf7c1d233b1d0e29edf9340c5e874442a382bcf38c189fd11c67e2163`.
Choose **Open design ZIP…**, open `examples/measured-loaded-analytic.zip`,
and select **Use measured request** to restore the E24 bounds and the 1 kΩ
source and load. The matching request is `example-loaded-analytic-request.json`.
The candidate used a 1 kΩ resistor and a 68 nF capacitor. Its measured cutoff
was 3510.5382 Hz and retained the measured miss against 3500 Hz at the original
0.1% tolerance. A continuous loaded high-pass design measured 1500.0941 Hz
against 1500 Hz and passed.

Source `4db22e20a875271f644f55c75e7ad0768a8bcdac` passed 601 core tests
without skips, the standard 27-call installed CLI/HTTP gate and six
loaded-design interface calls. Independent wheels matched and the extracted
ZIP passed all 48 listed checksums. All 41 runtime files matched the frozen
source and installed wheel.

The clean installation restored the analytic E24 sample and reproduced all
601 waveform points in separate desktop and CLI runs. An upgrade from 0.4.10
reproduced all 601 points from that version's manual loaded-RC sample.
The widget tests kept the windows withdrawn. The local launcher
`Releases/v0411/Open CircuForge 0.4.11.cmd` passed its check from two
directories. The installed build also regenerated eight historical
comparison reports from 849 saved calls. Evidence is in
`Releases/v0411/final-proof.json`.

## CircuForge 0.4.10 Windows handoff — 2026-11-26

The local artifact workspace contains `Releases/CircuForge-0.4.10-local-c7211eb-py312.zip`
(1,312,022 bytes). SHA-256 is `cb7b557f556446079e7aa860742cfc9945c7c5b070dc6d945012ff3707e1cf66`.
The ZIP includes the Python 3.12 wheel, tracked source, tested constraints,
quickstart, and measured loaded, continuous and E24 examples. Choose
**Open design ZIP…**, select `examples/measured-loaded-rc.zip`, and use
**Use measured request** to restore the exact source and load settings.
The matching JSON is `example-loaded-rc-request.json`.

The loaded low-pass example uses a 1 kΩ source, 1 kΩ load, 1 kΩ filter
resistor and 100 nF capacitor. ngspice measured 2387.221340938365 Hz, which
met the 0.1% tolerance. The reference passband is about −9.54 dB. A separate
installed high-pass example retained its measured miss against 1100 Hz.
The resistive source and load are available in explicit simulation.

Source `c7211eb4b8ac7cf14e5b14254441208a2b4720bb` passed 595 core tests
without skips, the standard 27-call installed CLI/HTTP gate and six
additional loaded interface calls. The focused desktop check used withdrawn
widgets. Two independent builds matched byte-for-byte, all 41 runtime files
matched the source and installation, and the extracted ZIP passed all 46
listed checksums.

A clean `[gui]` installation and an upgrade from 0.4.9 passed dependency
checks. Opening, applying and saving the loaded measurement made zero
simulator calls. Separate desktop and CLI runs reproduced all 601 waveform
samples exactly. The upgraded install reproduced all 401 samples from the
0.4.9 E24 ZIP and retained its target miss. A manual E24 check with finite
source and load rejected a non-nominal resistor before simulation and measured
the corrected pair in one call. The widget checks stayed withdrawn.

On this workstation, `Releases/v0410/Open CircuForge 0.4.10.cmd` opens the
checked local install. Its `--check` mode passed from two working directories
without creating a window. Final evidence is in
`Releases/v0410/final-proof.json`.

The installed build reopened exports from 0.4.6 through 0.4.8, regenerated
eight earlier comparison reports from 849 saved calls, and re-audited
4,596 stored Phase 3 and 4 calls. These checks used saved data and made
zero new simulator calls.

## CircuForge 0.4.9 Windows handoff — 2026-11-26

The local artifact workspace contains `Releases/CircuForge-0.4.9-local-be7ffb5-py312.zip`
(1,145,807 bytes). SHA-256 is `d6c62fe289e1f646602cd86a37420317495e382532a445242d599199fbf4205b`.
The ZIP contains the Python 3.12 wheel, tracked source, constraints, quickstart,
and measured examples. Choose **Open design ZIP…** and select
`examples/measured-e24.zip`. **Use measured request** restores the E24 policy
and its exact settings. The matching request is `example-e24-request.json`.
The previous continuous example remains available in ZIP and folder form.

The E24 example targets 2300 Hz with 1 kΩ and a 62–75 nF range. One real
ngspice call measured 2340.3989033301727 Hz with 68 nF, retaining a target miss
under the original 0.1% tolerance. An installed high-pass E24 example passed.

Source `be7ffb508d515493e521320aa163b885942ecbe8` passed 573 core tests
without skips, the standard 27-call installed CLI/HTTP gate and six
additional E24 interface calls. The focused desktop check used withdrawn
widgets. Two independent wheels matched, all 40 runtime files matched the
source archive and installation, and the unpacked ZIP passed all 44 listed
checksums.

A clean `[gui]` install and an upgrade from 0.4.8 passed dependency checks.
Opening, applying and saving a measured request made zero simulator calls.
An explicit desktop run and CLI run each reproduced all 401 E24 waveform
samples in the clean install. The upgraded install reopened and replayed
all 601 samples from the 0.4.8 continuous example. A manual E24 check
rejected a non-nominal resistor before starting ngspice, then measured
the corrected pair in one call. All widget tests kept the windows withdrawn.

On this workstation, `Releases/v049/Open CircuForge 0.4.9.cmd` runs the
checked local install. Its `--check` mode passed from the release directory
and the project directory without creating a window. Final evidence is
in `Releases/v049/final-proof.json`.

The installed release also regenerated eight earlier HTML reports byte-for-byte
from 849 saved calls. It re-audited all 4,596 stored Phase 3 and 4 calls,
preserving the earlier pass/miss and holdout results. These checks made zero
new simulator calls.

## CircuForge 0.4.8 Windows handoff — 2026-11-26

The local artifact workspace contains `Releases/CircuForge-0.4.8-local-871db55-py312.zip`
(998,202 bytes). SHA-256 is `168b52b76222fc892a1b695dbb5d260830f0e08d4232f57a685d54a412f4285c`.
The ZIP contains the Python 3.12 wheel, tracked source, tested constraints,
quickstart and examples. Open `examples/measured-design.zip` or the matching
`examples/saved-design` folder. Click **Use measured request** to fill the form
and **Save request…** to export those settings as JSON.

The frozen source `871db557c50af8d6ccb5847f9bf44a8da6e25b90` passed 560 core
tests without skips, 27 actual installed CLI/HTTP calls and the focused
withdrawn desktop test. Both independent wheels had identical bytes. All 39
runtime files matched across source, wheel and installed environments, and
independent extraction passed all 42 listed checksums.

A clean `[gui]` installation and an upgrade from 0.4.7 passed dependency
checks. Opening, applying and exporting either request made zero simulator
calls. Explicit desktop and CLI replays exactly reproduced 601 low-pass
samples in the clean installation and 210 earlier high-pass samples in the
upgraded one. The earlier result retained its target miss. An older API grid
result stayed viewable and the app refused to apply its unsupported request.
The GUI checks used withdrawn widgets.

On this workstation, `Releases/v048/Open CircuForge 0.4.8.cmd` starts the
checked local environment. Its `--check` mode passed from two working
directories without creating a window. Evidence is in
`Releases/v048/final-proof.json`. Earlier harness attempts are retained.
Using resolved Windows artifact paths fixed the staging errors. Loading Tcl/Tk
before importing the desktop fixed the smoke-test bootstrap.

The installed wheel also regenerated eight earlier HTML comparison reports
byte-for-byte from 849 saved calls. A damaged comparison was rejected and
the valid retry passed without running ngspice. The record is in
`Releases/v048/archive-replays/proof.json`.

## CircuForge 0.4.7 Windows handoff — 2026-11-26

The local artifact workspace contains `Releases/CircuForge-0.4.7-local-bb4d8e2-py312.zip`
(989,764 bytes). SHA-256 is `44665241a7de1bb769e439c91d35ead52fe371f16117b292f5da1832889402b5`.
The ZIP includes the wheel, tracked source, tested constraints, quickstart,
an example request and a saved comparison. It includes the same measured
low-pass design as `examples/measured-design.zip` and `examples/saved-design`.
Choose **Open design ZIP…** to view the inner ZIP offline. Use Python 3.12 with
Tcl/Tk and a separate ngspice console executable for new measurements.

Source `bb4d8e2245e7f47f58e860836198dbfd82e24eb3` passed 560 core tests without skips,
27 real installed CLI/HTTP calls and a withdrawn ZIP-opening test. Two
independent builds produced identical wheels and all 39 runtime files matched.
One real ngspice call generated the measured sample. Independent extraction
verified all 42 listed checksums, including the inner ZIP.

A clean `[gui]` install and an upgrade from 0.4.6 passed `pip check`. The
clean install opened the newer sample and verified that the saved folder and
inner ZIP represent the same measured response. A separate one-call CLI replay
reproduced that response exactly. The upgraded install opened a 0.4.6 API ZIP
and retained its measured target miss. ZIP-opening checks used withdrawn
widgets and zero simulator calls. Contradictory status and waveform cases
were rejected.

On this workstation, `Releases/v047/Open CircuForge 0.4.7.cmd` starts the
separate checked installation with local Tcl/Tk and ngspice. Its `--check`
mode passed without opening a window from the release directory and project
directory. Final evidence is in `Releases/v047/final-proof.json`.

## CircuForge 0.4.6 Windows handoff — 2026-11-26

The local artifact workspace contains `Releases/CircuForge-0.4.6-local-408966a-py312.zip`
(832,795 bytes). SHA-256 is `d9c6413c7e2a73b2b2885dc2953f3ab7d31b186ebb7652ce449ccf6d18ac0d92`.
The ZIP includes the wheel, tracked source, tested constraints, quickstart,
an example request, a saved comparison and a measured low-pass result. Choose
**Open saved design…** and select `examples/saved-design` to view the measured
chart and status offline. Use Python 3.12 with Tcl/Tk and a separate ngspice
console executable to make new measurements.

Source `408966a14137f442e967cf6eb2f5ab4699b821a0` passed 556 core tests without skips,
27 real installed CLI/HTTP calls and a withdrawn desktop reopen test. The
two independently built wheels and their 39 runtime files matched. One real
ngspice call generated the bundled design. Independent extraction checked
all 41 listed ZIP digests.

A clean `[gui]` install from the ZIP and an upgrade from 0.4.5 passed
dependency checks. The clean install reopened the bundled example. The upgraded
install reopened a desktop result recorded by 0.4.5 and retained its target miss.
Both plotted the recorded gain and phase values exactly without new simulator
calls and preserved the original files. Five archived desktop, CLI and API
designs also reopened with 11 audited recorded calls. Contradictory saved
waveform and status data were rejected. Tests used withdrawn widgets.

On this workstation, `Releases/v046/Open CircuForge 0.4.6.cmd` starts the
separate checked installation with local Tcl/Tk and ngspice. Its `--check`
mode passed without opening a window. The launcher is a workstation companion
to the ZIP. Final evidence is in `Releases/v046/final-proof.json`.

## CircuForge 0.4.5 Windows handoff — 2026-11-25

The local artifact workspace contains `Releases/CircuForge-0.4.5-local-80a49ca-py312.zip`
(671,119 bytes). SHA-256 is `c7216abb499a802dcd74deb91af2fccf242344c6fe2277653a39957a2ce201de`.
The ZIP includes the wheel, source snapshot, tested constraints, quickstart,
`example-request.json` and a complete saved comparison. **Load request…** and
**Save request…** use the same JSON as the CLI. A loaded request keeps its full
settings until you edit a circuit field. Use Python 3.12 with Tcl/Tk and a
separately installed ngspice console executable for measurements.

Source `80a49ca57bc4198b6b6e1f127926b9e801534334` passed 553 core tests without skips,
27 real installed CLI/HTTP calls and a withdrawn desktop request test. Two
independent builds produced identical wheels, all 39 runtime files matched,
and all 27 listed ZIP checksums matched after independent extraction.

A clean `[gui]` install and an upgrade from 0.4.4 each passed `pip check`.
The clean install loaded the bundled sample, saved it to a Unicode filename
and measured the same waveform in the desktop and CLI. The upgraded install
replayed a request saved by 0.4.4 in both interfaces and retained the measured
target miss. All four calls were audited. File loading and saving themselves
made zero calls. Tests used withdrawn widgets with simulated file selections.

On this workstation, `Releases/v045/Open CircuForge 0.4.5.cmd` starts the
separate checked install with the local Tcl/Tk and ngspice. Its `--check` mode
passed without opening a window. The launcher is a workstation companion to
the ZIP. Final evidence is in `Releases/v045/final-proof.json`.

## CircuForge 0.4.4 Windows handoff — 2026-11-25

The local artifact workspace contains `Releases/CircuForge-0.4.4-local-6bb2b8e-py312.zip`
(664,905 bytes). SHA-256 is `0279be598eae5fa88c82e01e92b4f07b8394c08f28fbd3ef7c3a2c0ac3f51fd8`.
It includes the wheel, source snapshot, tested constraints, quickstart and a
complete saved comparison. After exporting that sample in the desktop, choose
**Open last report**. A failed later export leaves the last successful report
available during the session. The saved sample works offline. New comparisons
and circuit designs use a separately installed ngspice console executable.

Source `6bb2b8e1ff5eed442a678970b6104bcb0bb0ad78` passed 549 core tests without skips,
27 real installed CLI/HTTP calls and a withdrawn desktop export test. Two
independent builds produced identical wheels, all 38 runtime files matched
and all 26 listed ZIP checksums matched after independent extraction.

Both a clean `[gui]` install from the ZIP and an upgrade from 0.4.3 passed
dependency checks. Each installation sent the intended Unicode HTML path to
the Windows handler in a withdrawn widget test. Each then completed an audited
design and retained separate actions for the last report and the design folder.
The handler was intercepted during verification so the test stayed off screen.
Eight archived comparisons produced byte-identical HTML without new simulator
calls. Withdrawn widgets also verified normal close during export and the
low-pass and high-pass design workflow, including a retained target miss.

On this workstation, `Releases/v044/Open CircuForge 0.4.4.cmd` opens the
separate checked installation using the local Tcl/Tk and ngspice. Its
`--check` mode passed both from the release directory and from the project
directory without opening a window. The launcher depends on these workstation
files and accompanies the ZIP. Use the ZIP's quickstart for another machine.
The final evidence is in `Releases/v044/final-proof.json`.

## CircuForge 0.4.3 Windows handoff — 2026-11-25

The local artifact workspace contains `Releases/CircuForge-0.4.3-local-4c1031f-py312.zip`
(662,502 bytes). SHA-256 is `59204242686ecd4e4bccaa2d6b0e54eb62975a0e62676328ffb1d40ca938787e`.
It includes the wheel, source snapshot, tested constraints, a quickstart and a
complete saved comparison. Follow `QUICKSTART.md` with Python 3.12 and Tcl/Tk.
The sample exports offline. New designs and comparisons use a separately
installed ngspice console executable.

Version 0.4.3 completes the HTML in a temporary file before it publishes the
filename on Windows. The exporter preserves existing output files, and the name
can be reused after an interruption before publication. An abrupt stop may leave
a temporary sibling. A normal desktop close waits for export to finish.

Source `4c1031f6bba210b742ad38cc2d741bc5663c7c91` passed 549 core tests without skips,
an installed withdrawn desktop export test and 27 real installed CLI/HTTP calls.
Two independent builds produced identical wheels. All 38 runtime files matched
source, wheel and installation, and all 26 listed ZIP digests matched after
independent extraction.

Both a clean `[gui]` install from the ZIP and an upgrade from 0.4.2 passed
the dependency check. The upgraded install retried the same Unicode HTML name
after two controlled process exits. The clean install preserved a competing
report, recovered the three raw calls for offline export and reproduced eight
archived comparisons byte for byte. Its withdrawn desktop checks verified
normal close after export and low-pass/high-pass design, with the manual
target miss retained. The per-run auditor also checked 4,596 archived calls
from Phases 3 and 4 without rerunning simulations.

On this workstation, `Releases/v043/Open CircuForge 0.4.3.cmd` starts the
separate checked installation with its staged Tcl/Tk and ngspice. The launcher
is a companion to the ZIP and depends on these workstation files. Its
`--check` mode confirmed 0.4.3, Tcl/Tk and ngspice without opening a window.
See `Releases/v043/final-proof.json` for the evidence. Screen-independent
verification used withdrawn widgets and simulated file selections.

## CircuForge 0.4.2 Windows handoff — 2026-11-25

The local artifact workspace contains `Releases/CircuForge-0.4.2-local-ae93fea-py312.zip`
(659,567 bytes). SHA-256 is `f101791ad04e4398335692827fd62952aac89629f6fe07349685112c9e073ffd`.
It includes the wheel, source snapshot, tested constraints, a quickstart and a
complete saved comparison. Install with Python 3.12 and Tcl/Tk. Use a separate
ngspice console executable for new simulations.

Version 0.4.2 identifies unreadable comparison input files and clears an
incomplete HTML after a reported write or close error when the destination
still identifies the file created by the attempt. Successful cleanup makes
the name available for retry. Existing files are protected by exclusive
creation. A forced shutdown can leave an incomplete file.

Source `ae93feac0ddd3f82571b27ce5d96d21edf5e578b` passed 547 core tests without skips,
the installed walkthrough with 27 real CLI/HTTP calls, and withdrawn desktop
checks from source and installed code. Two independent builds produced identical
wheels and all 38 runtime files matched the installation. After unpacking, all 26
listed checksums matched. Fresh `[gui]` installation and an upgrade from 0.4.1
passed `pip check` and a controlled storage-failure retry with the same filename.
The fresh install made three real calls to reproduce the bundled comparison,
and three more to verify desktop design, retaining the manual target miss.
Eight archived comparisons reproduced byte-identical HTML without simulator
calls. Widget checks kept their windows withdrawn and simulated the file
selections. See `Releases/v042/final-proof.json` in the local artifact workspace.

## CircuForge 0.4.1 Windows handoff — 2026-11-25

The local artifact workspace contains `Releases/CircuForge-0.4.1-local-f07c416-py312.zip`
(655,702 bytes). SHA-256 is `f0b49d5b495f324d79ca6fe4856ebc1b6093cef88e8e3b3acac65a52bc7b612b`.
Extract it and follow `QUICKSTART.md` for Python 3.12 with Tcl/Tk and a separately
installed ngspice console executable. The ZIP includes the wheel, source snapshot,
tested constraints and a complete three-call example in `examples/saved-comparison`.
Select that folder with **Export saved comparison…** to try the desktop action.

Source `f07c4164592defbd6464b26d1d4bf68161abffbd` passed 539 tests without skips,
the installed walkthrough with 27 real CLI/HTTP calls, and an installed withdrawn
Tk export test. An independent rebuild produced the same wheel bytes. All 38
runtime Python files matched source, wheel and installation.

After independent extraction, all 26 listed checksums matched. A clean `[gui]`
install and an upgrade from 0.4.0 each passed `pip check`. The clean install
reproduced the included sample with three real calls and verified three further
desktop design calls, preserving the observed manual target miss. Withdrawn
desktop widgets reproduced the sample and the 0.4.0 fixed, diagnostic and free
comparison reports byte for byte. The free comparison retained three method target
misses and 29 unverified attempts. An altered raw log prevented export, and a
valid retry succeeded. The clean install also reproduced all five historical
Phase 2 HTML reports, auditing 771 saved calls and retaining 768 verified
target misses. These exports made zero simulator calls.

Evidence is in `Releases/v041`: `release-proof.json`, `accept/acceptance.json`,
`fresh-zip-proof/proof.json`, `upgrade-zip-proof/proof.json`,
`legacy-and-retry-proof/proof.json`, `phase2-desktop-replay/proof.json` and
`final-design-proof/background.json`.
Widget tests used withdrawn windows and simulated file selections. Native dialogs
and pixel layout were outside the verification. The package and feature branch are local.

## CircuForge 0.4.0 Windows handoff — 2026-11-25

The artifact workspace contains
`Releases/CircuForge-0.4.0-local-a1f170b-py312.zip` (555,886 bytes).
Its SHA-256 digest is `f15405559ca3ecb8e749a9c061c2b564bf8a654620478c855fafc145a26af114`.
The ZIP contains the wheel, source from `a1f170beffcc1781d07006f9cfdb075f19b7c8e5`,
tested constraints, example reports, checksums and `QUICKSTART.md`.
Use Python 3.12 and a separately installed ngspice executable. The desktop
also requires Tcl/Tk. Pip installs the Python dependencies.

This release adds `compare --html` and checks that failure diagnostics
match the per-call evidence before rendering. The original offline
`comparison-report` command still accepts saved comparisons.

The source suite passed 539 tests with no skips. A fresh installed
CLI/loopback API walkthrough completed 27 real calls. On the same wheel,
three installed comparisons used 78 real calls. The fixed case passed,
the free case retained all target misses and 29 unverified attempts, and
the unmeasurable case retained exit code 1. Offline rendering reproduced
the same three pages without running the simulator. All 38 runtime files
matched, and an independent build from the same source and timestamp
produced the identical wheel.

The verification artifacts are under `Releases/v040` in the local workspace.
The first independent build hit a Windows junction error and succeeded
when rebuilt from the resolved path. The final release binary uses the
verified wheel digest `a4fec9d66f48dd221aced0adc4ee679cbfad19ce15640ad3551a1f4074e91546`.

The final ZIP was unpacked and installed into a separate Windows environment.
All eight listed checksums matched. The quickstart comparison performed
three real calls and reproduced the example HTML. A withdrawn desktop
check performed one additional raw-audited call and passed.

## CircuForge 0.4.0rc1 local preview

The local artifact workspace contains
`Releases/CircuForge-0.4.0rc1-local-9bcc9d9-py312.zip` (550,529 bytes).
Its SHA-256 digest is `6b6a6333122a795477fb9f0225f13d66e8c71d1777c3828ef4982a2a0cabf6a6`.
Extract it and follow `QUICKSTART.md` for Windows with Python 3.12 and a
separately installed ngspice console executable. The desktop also needs
Tcl/Tk. Pip installs the Python dependencies using the included constraints.

The preview combines the audited HTML baseline comparison with the fix
that identifies diagnostic files after an unsuccessful desktop simulation.
The ZIP contains the wheel, the 180-file tracked source archive from
`9bcc9d90299ac9017b33df3657889f4dc77d20be`, example HTML reports,
checksums and a machine-readable verification summary. All 38 runtime
Python files matched across source, wheel and the candidate installation.

The source suite passed 531 tests with no skips. The installed walkthrough
made 27 real CLI/HTTP calls (18 raw audited and nine JSON traces matched).
The withdrawn desktop check made three real calls, and the separate
failure-and-retry test passed with one real retry. Two installed baseline
comparisons made six real calls split between measured passes and
unmeasurable candidates. One archived comparison re-audited 192 historical
calls and reproduced the same HTML bytes. Rendering made zero new calls.

Evidence is under `Releases/rc040` in the local artifact workspace.
The first installation attempt timed out downloading a dependency. Its
record remains in `accept/acceptance.json`. Installation from a local
wheelhouse and the independently rerun CLI/HTTP audit passed, with the
original test and wheel evidence retained in `recovered-cli-http.json`.

The final ZIP was extracted into a separate folder with a space in its path.
All eight member checksums matched, a fresh `[gui]` install passed
`pip check`, and the quickstart comparison with three additional real
calls reproduced the bundled example HTML byte for byte. A withdrawn desktop
test from that same installation made one additional raw-audited call.
The final archive digest and all 38 installed runtime files matched again.
Evidence is in `final-zip-smoke.json`.

## Historical v0.2.0 handoff

P7-C5 packages the accepted `60b1ff9c31cfc3e99d294260b6dbfbbc44b2317a`
snapshot as `Releases/CircuForge-0.2.0-local-60b1ff9-20261122-py312.zip`
under the existing external artifact workspace. Size: **704988 bytes**.
SHA-256: `d2454298cec0709724d480610c02545979557b9c41ae2a551e37b0e6020350c6`.
This is a new local handoff; the historical v0.1 bundle below is unchanged.

The 18-member ZIP contains the 162-file tracked source archive, verified
63,230-byte v0.2 wheel, tested constraints, the analytic-RC request, a PowerShell
quickstart, the actual one-call installed CLI export and acceptance/summary
evidence. All **100 accepted source/script/test hashes** match the archived
commit; all **33 package Python files** match source, wheel and installed bytes.
The source fingerprint and wheel hash are recorded in [ANALYTIC_RC.md](ANALYTIC_RC.md).
Nested archives were CRC-tested and checked for unsafe paths, symlinks,
duplicates, private/generated files and common credential signatures. Every
outer member was compared to the prepared bytes; a separate native PowerShell
SHA-256 check also passed for all 17 members listed in `CHECKSUMS.sha256`.
The checksum file excludes itself. All three PowerShell quickstart blocks parse.

Use Python **3.12**, a separately installed ngspice console executable and a new
writable result directory. Extract the outer ZIP and follow `QUICKSTART.md`:
verify checksums, create a virtualenv, install the local wheel with tested
constraints, set the simulator path and execute `design-analytic-rc.json`.
The acceptance reproduction command uses an absolute output path because its
subprocesses run from the archived project directory. Dependencies still need
installation access; Python/ngspice/model weights are not bundled. This is not
an offline executable. Windows/Python 3.12.7 are the verified platform.

The included acceptance is unchanged historical evidence from that exact source:
472 tests without skips, 384 raw-audited benchmark calls including exact replay,
and three separate installed-interface calls. Packaging performed **zero new
tests, simulations or model requests**. Benchmark summaries and one complete CLI
example are included; the complete raw benchmark datasets remain separate.
Original records retain their workstation paths. The original JUnit XML also
stays separate: its credential-scanner test names intentionally contain dummy
credential signatures. `evidence/test-results-summary.json` retains the original
XML hash and suite counts without those parameter strings; it is explicitly a
summary. Original XML and negative research results were not altered.

Earlier preparation directories are retained separately; the final filename and
hash above identify the checked handoff. Its `-checks.json` companion records
archive counts/hash/provenance. Source/Git remain on C; the existing ancillary
artifact junction is unchanged. No upload, remote release, push or deployment
was performed. Later documentation commits do not change the explicit source
identity of this bundle.

## Historical v0.1.0 handoff

The accepted source snapshot `1ea9bd2` is packaged locally as
`Releases/CircuForge-local-mvp-1ea9bd2-20261122-py312.zip` under the existing external
artifact workspace. That archived application version is 0.1.0. No source or runtime
feature was changed by packaging; no new model, simulator, download, deployment
or remote push was performed.

## Contents and verification

- `CircuForge-source.zip`: 151 Git-tracked source/document/example/test files,
  taken from the exact accepted commit. Git history, environments, downloaded
  tools and generated raw simulator data are excluded.
- `circuforge-0.1.0-py3-none-any.whl`: the wheel already validated by the fresh
  installed CLI/API check; all 31 package Python files match the archived source.
- `demo.gif`: the accepted 75-second annotated replay of real installed CLI
  output; its digest matches the independent demo acceptance.
- `constraints-tested.txt`, `QUICKSTART.md`, original acceptance/JUnit records,
  `release-manifest.json` and `CHECKSUMS.sha256`.

All **93 accepted source/test hashes** were checked against the archived bytes.
The source's package fingerprint matches
`0e320d6e4188c9b3a52b23a3da4f278d9103043b3c07e58f1159f305724a7796`.
The common-credential scanner found zero signatures across all 151 archived
files; forbidden local/private paths, symlinks and duplicate/unsafe ZIP entries
were rejected. The outer ZIP was CRC-tested and every enclosed file compared
byte-for-byte to the prepared release folder.

The final bundle is **791661 bytes**. SHA-256:
`538f18e0a93b8918fc7a0edbc071b026d54f2933e4dec97e9edb0b35fbf0807a`.
Its manifest retains the full source commit and individual member/source hashes.
The original 438-test acceptance remains historical evidence, not a newly run
test suite during packaging. No numeric outcomes or prior evidence were changed.

## Installation

Extract the outer ZIP and follow `QUICKSTART.md`. It creates a virtualenv,
installs the wheel with the tested constraints, extracts the source/examples and
runs preflight followed by a measured design. Use **Python 3.12** with the supplied
constraints and a separately installed ngspice console executable. Installed
NumPy/SciPy metadata confirms these exact numerical pins require Python >=3.12;
the source project's >=3.11 declaration permits different compatible dependency
resolution, not use of these pins on Python 3.11. Dependencies are installed by
pip; this is a Python handoff bundle, not a self-contained offline executable.
Windows 11/Python 3.12.7 were verified; Linux remains documented but unverified.

The first packaging draft was retained separately. Its generic Python minimum
was corrected in the final quickstart/manifest after inspecting installed
dependency metadata; accepted source/wheel bytes remain unchanged. Final checksums
and all outer ZIP members were verified again.

Raw research datasets and model weights are not included. Some unchanged original
acceptance records refer to local evidence paths; repeating every research audit
requires those separate inputs. Core CLI/API use needs no account, key or model.
The source README and docs/OPERATIONS.md describe simulator installation, statuses
and resource limits. Closed model/development-agent packets remain closed.

This handoff is local only. Publication, a new scientific-model allowance or
optional feature expansion is not implied. Repository documentation added after
packaging does not change the bundle's explicit `1ea9bd2` source identity.
