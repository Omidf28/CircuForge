# RC simulation with a resistive source and load

In 0.4.10, choose **Simulate R/C** in the desktop app.
**Source R · Ω** is the series resistance of the source. **Load R · Ω**
is a resistor from the output to ground. Use zero for an ideal source
and leave the load field blank for an open circuit. The form keeps both
values when a request is saved or restored from a measured ZIP.

To try the packaged measurement, choose **Open design ZIP…** and select
`examples/measured-loaded-rc.zip`. Select **Use measured request** to
restore the fields. The standalone matching request is packaged as
`example-loaded-rc-request.json`. [Windows handoff](LOCAL_RELEASE.md).

In the CLI and loopback API, set `spec.source_impedance_ohm` and
`spec.load` in a request with `"method": "simulate"`. Finite resistances
are JSON numbers in ohms from 0.001 to 10¹². The source also accepts zero.
The load also accepts the literal `"infinite"`. An explicit R/C candidate
can use continuous or nominal E24 values. Version 0.4.10 supports source
and load resistance in manual simulation.

```powershell
python -m circuforge design --request examples/design-loaded-rc.json --output runs/loaded-rc
```

## Model and cutoff

Let `Rs` be the source resistance and `RL` the load. The voltage gain is
measured from the ideal source voltage before `Rs` to the output. Let
`RT` denote the resistance seen by the capacitor with the source set to zero.
The symbol ∥ denotes a parallel combination.

| Circuit | Pole resistance `RT` | Passband magnitude |
| --- | --- | --- |
| Low-pass | `(Rs + R) ∥ RL` | `RL / (Rs + R + RL)` at DC |
| High-pass | `Rs + (R ∥ RL)` | `(R ∥ RL) / (Rs + (R ∥ RL))` at high frequency |

For the open-circuit load, take the limit as `RL` tends to infinity.
The reference cutoff is `1/(2π RT C)`. ngspice produces the complex
voltage response. The cutoff is extracted at half power relative to the
modeled passband, 3.0103 dB below that level. CircuForge compares the
measured cutoff and complex response with the reference and keeps gain
in absolute dB in the plot and CSV.

The example uses a low-pass filter with a 1 kΩ filter resistor,
1 kΩ source and load resistances, and a 100 nF capacitor. Its modeled
passband is about −9.54 dB. The installed measurement yielded 2387.2213 Hz
against a target of 2387.3241 Hz and passed the 0.1% tolerance. A separate
high-pass example with the same components measured 1061.1017 Hz against
a target of 1100 Hz and retained the target miss. The components and
terminations use ideal linear models.

## Design with a specified source and load

In 0.4.11, choose **Analytic design** and enter a target
cutoff, component bounds and the source and load resistances. For typed
CLI and loopback API requests, set `"method": "analytic_rc"` with those
values in `spec`. The measured report includes the selected pair. Manual
simulation uses an explicit pair from the request or form.

For continuous component values, CircuForge chooses the feasible pole
resistance–capacitance product closest to the target. It uses the geometric
midpoint of the feasible pole-resistance interval and recovers the physical
resistance within its bounds. For E24, it checks the two capacitances
bracketing the ideal product for each allowed resistance. It selects the
pair with the lowest analytic relative cutoff error, using R and then C
to break ties. Either policy uses one ngspice measurement to determine the
result. Random, grid, SciPy and bisection search use the unloaded model.

```powershell
python -m circuforge design --request examples/design-loaded-analytic.json --output runs/loaded-design
```

This low-pass example requests 3500 Hz using a 1 kΩ source, load and filter
resistor. The allowed E24 capacitors range from 62 to 75 nF. CircuForge
chooses 68 nF and reports the measured error against its 0.1% tolerance.
The Windows bundle includes the measured example at
`examples/measured-loaded-analytic.zip` and its input at
`example-loaded-analytic-request.json`. [Windows handoff](LOCAL_RELEASE.md).
The installed example measured 3510.5382 Hz, a 0.301% target miss. A
separate continuous high-pass design measured 1500.0941 Hz for a 1500 Hz
target and passed. Both used one simulator call per interface.

## Check component tolerances on a saved design

The 0.4.12 CLI accepts a saved design directory or ZIP from either
manual simulation or analytic design. Provide both component tolerances
as symmetric percentages from 0 to 20.
The Windows bundle includes a sample at `examples/component-tolerance-report.json`.

```powershell
python -m circuforge tolerance-report --design examples/measured-loaded-analytic.zip --resistance-percent 1 --capacitance-percent 5
```

The command audits the saved measurement, then computes the cutoff range
from the minimum and maximum R/C corners of the first-order model. Source
and load stay fixed at their saved values. Nominal design bounds govern
selection of the original pair. Its tolerance corners describe possible
deviations from that pair.

The JSON includes the measured nominal cutoff, the original target interval,
the predicted cutoff interval, and the worst-case relative error. Coverage is
`fully_within_target`, `partially_within_target`, or `outside_target`.
Any valid report exits with code 0. Invalid tolerances and unreadable or
inconsistent saved evidence exit with code 2.

With R at ±1% and C at ±5%, the saved 3500 Hz loaded E24 example predicts
3338.05–3701.74 Hz. Its measured nominal result remains a target miss.
The interval describes component bounds and assigns no probability to
individual outcomes. The command runs without ngspice.

The 0.4.13 desktop exposes the same calculation in
[Show component tolerances](DESKTOP.md#check-component-tolerances).

## Get component tolerance limits from the CLI

In 0.4.18, `tolerance-budget` accepts the same saved designs and percentages as
`tolerance-report`. It reports the cutoff range for the entered pair and
computes the maximum R tolerance at that C tolerance and the maximum C
tolerance at that R tolerance.

```powershell
python -m circuforge tolerance-budget --design examples/saved-design --resistance-percent 0 --capacitance-percent 0
```

The output fields are `maximum_resistance_fraction_at_selected_capacitance`
and `maximum_capacitance_fraction_at_selected_resistance`. Each value is a
fraction. Multiply by 100 for a percentage. A value of `null` means the saved
target cannot be met at the selected tolerance of the other component, even
with a fixed value for the component being solved for. A value equal to
`maximum_supported_component_fraction` means the full supported range fits.
The saved example reports about 0.000999 for both limits at 0% R and C inputs.
The Windows bundle includes the output at
`examples/component-tolerance-budget.json`.

Each limit assumes the other component's entered tolerance. Use the
reported cutoff range to check a pair of tolerances together. The command
audits the saved result and runs without ngspice. A valid calculation
returns exit code 0 even if a limit is `null`. Invalid input or evidence
returns 2. The `tolerance-report` JSON remains compatible with saved examples.

In 0.4.19, add `--equal-limit` to evaluate parts with the same tolerance rating.
The additional `maximum_equal_component_fraction` field applies that
fraction independently to both R and C when checking the cutoff corners.
It depends only on the saved circuit and target. The two input percentages
still control the rest of the report. A `null` common limit means the
nominal analytic cutoff already falls outside the target.

```powershell
python -m circuforge tolerance-budget --design examples/saved-design --resistance-percent 0 --capacitance-percent 0 --equal-limit
```

For the unloaded saved example, the common limit is approximately
0.0004996, or ±0.04996% for each component. The Windows bundle includes the
output at `examples/equal-component-tolerance-budget.json`.

### Compare combinations of resistor and capacitor tolerances

In 0.4.20, add `--tradeoff-samples N` to include a table of feasible combinations in
`component_tolerance_tradeoff`. Each row pairs a resistor tolerance with
the largest capacitor tolerance that keeps the full predicted cutoff
range within the saved target. The command samples R evenly from zero to
the maximum feasible R at 0% C, using 2–101 requested samples.

```powershell
python -m circuforge tolerance-budget --design examples/saved-design --resistance-percent 0 --capacitance-percent 0 --tradeoff-samples 5
```

Both fields are fractions. An empty table means the nominal analytic cutoff
misses the target. A single row is returned when 0% R is the only feasible
resistor tolerance. The entered percentages still control the individual
limits and predicted cutoff interval. Combine this option with
`--equal-limit` to include the common limit in the same JSON.
The Windows bundle includes a five-row example at
`examples/component-tolerance-tradeoff.json`.

The local development branch also accepts `--tradeoff-csv PATH` to write
the same rows to a new file. It uses 51 samples by default. Pass
`--tradeoff-samples N` to select a different count. The command writes
the budget JSON to standard output and includes the sampled rows.

```powershell
python -m circuforge tolerance-budget --design examples/saved-design --resistance-percent 0 --capacitance-percent 0 --tradeoff-csv tradeoff.csv
```

CSV columns are percentages. When the nominal design has no feasible
boundary, the file contains only those column headers. An existing output
file is preserved. Use a new path in an existing directory.
