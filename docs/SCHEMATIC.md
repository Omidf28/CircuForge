# Draw and simulate a circuit

On Home choose **Open schematic**, or use **Schematic…** in the filter designer. The initial example
has two 1 kΩ resistors in series between VIN and VOUT. A 100 nF capacitor
connects each stage output to GND. Start with the included
[drawing](../examples/passive-ladder.json) or inspect the corresponding
[editable KiCad board](../examples/passive-ladder.kicad_pcb).

## Wire layout in 0.5.25

Open the [named 32-part circuit](../examples/named-parallel-32.json).
Press **F** on the drawing to see the whole circuit. The three labels
identify the input, filtered output and return. The return to C15
uses a manually positioned row channel.

* New wires automatically follow orthogonal paths in the cell gutters.
  Branches of a network can share a trunk. A filled dot marks a branch.
  Crossing lines alone never join networks. Colours repeat for larger designs.
* Select a wire or select its pin pair in **Connections** to bring it
  forward. Drag the line up or down to move its horizontal section to
  a row boundary. Release to commit. Undo restores the previous path.
* Press **N** or choose **Edit → Name network** to set a display name.
  Use up to 16 letters, digits, underscores or hyphens, starting with a
  letter or underscore. Leave it empty to clear. Names must be unique.
  A name follows its anchor wire and is removed if that wire is deleted.
* **W** or **Edit → Arrange wires** restores automatic paths for all
  wires while keeping labels. Save as a new JSON file for 0.5.25 or later.

These controls change the schematic drawing only. Simulator node names,
meter pin pairs and PCB copper retain their electrical identities.
The automatic layout is a row-based heuristic. Dense or rotated designs
can still have crossings and overlapping paths.

## Expanded sheet in 0.5.24

Click the drawing and press **F**, or choose **Edit → Full sheet**, to
see all 80 positions. Press **0** to return to 100%. Files using the
extended area open in full-sheet view. The meter also scrolls to these
positions. Use 0.5.24 or later for files extending beyond the old grid.

Orange rings mark unwired pins. Start a wire on a pin, then approach
the destination. The nearest pin within the snap radius is highlighted.
The status line previews the pair or explains why it is blocked.
Both click and drag reject duplicate wires, shorted terminals or ports,
conflicting drivers and direct supply-to-port connections. A rejected
wire leaves the first pin active for another attempt. Esc cancels.
Unfinished nets are allowed during editing. Simulation and board export
still check that the whole circuit is connected. Wire crossings are
not junctions. These checks do not verify real-world electrical safety.

| Open in the editor | What to try |
| --- | --- |
| [Extended RC ladder](../examples/expanded-ladder.json) | Inspect C2 in the bottom right. Run AC for about 595.62 Hz. The five PCB positions match the original ladder. |
| [32-part parallel RC](../examples/parallel-32.json) | Run AC for about 1697.65 Hz with sixteen parallel 1 kΩ resistors and fifteen parallel 100 nF capacitors. This is a simulation-only example. |

Both examples use an ideal 1 V AC source and infinite load. A sheet
accepts up to 32 symbols, 19 per ordinary type, one J1, one P1 and
64 explicit wires. The board remains limited to 20 supported footprints.

## Drawing tools in 0.5.23

Open the [vertical capacitor example](../examples/rotated-ladder.json)
and run **Simulate AC**. With the ideal source and unloaded output,
the two-stage circuit measures about 595.62 Hz, just like the original.

Click the drawing to use its shortcuts. The **Edit** menu also works
without a mouse wheel. Text fields retain their normal clipboard keys.

| Task | Gesture |
| --- | --- |
| Zoom around the pointer | Mouse wheel, or use + and − for centred zoom |
| Pan or reset | Drag with the middle button. Press 0 to return to 100% |
| Wire | Drag from pin to pin or click two pins. Esc cancels |
| Select several symbols | Shift+click to toggle each one, Ctrl+A selects all |
| Move or delete the selection | Drag one selected symbol or press Delete |
| Turn each selected symbol clockwise | Press R for a quarter turn |
| Duplicate a section | Ctrl+C, Ctrl+V, then click the top-left cell of the copy |

Try selecting R1 and R2 in the example. Copy them and paste at the
first cell of the bottom row. R3 and R4 share one wire. Their external
connections still need wiring. Undo removes the pair and wire together.

The editor keeps its own clipboard. Copies retain values, orientation
and internal wires. Each receives a fresh reference and default board
position. Occupied cells, out-of-bounds copies and duplicate J1 or P1
are rejected as a group.
Zoom ranges from 50% to 300%. Wire crossings never create junctions.

Rotation changes the drawing only. Pin numbers, existing PCB poses and
completed routes survive a turn. Unrotated symbols still save in the
original format. Open files containing the optional `turns` field
in 0.5.23 or newer.

## Parts library in 0.5.22

Press **Ctrl+F** in the editor. Choose a group and search within it.
The × button clears both filters. Try `خازن`, `100n`, `op-amp` or `connector`.
The cards pair each symbol with a letter and name in both themes.

| Group | Symbols | Available in PCB layout |
| --- | --- | --- |
| Passives | R resistor, C capacitor, L inductor | R and C |
| Semiconductors & ICs | D diode, Q NPN, U op amp | None |
| Ports & power | J signal header, P +5 V rail | J |

Drag a card to preview the default value. Release over a free cell.
An occupied cell or duplicate header or supply shows a warning. Escape
or a drop outside the grid cancels the gesture. A click followed by
a grid click also works. Undo removes the placement in one step.

The selected part shows pin order, how many pins have a wire, and
whether that part has a footprint. A wire count alone cannot verify
a circuit. For R, C and L, choose a preset or type a positive value.
**Apply** becomes available when the typed model accepts the value.
Use **Apply** or Enter before adding another part. Other models are fixed.

## One editor in 0.5.20

Choose **Board** to switch from the drawing to the last board tab. Use
**← Schematic** to go back or **Test circuit** for the instruments.
The drawing, placement, 3D assembly and Gerber / DFM share one window.
The reference PCB and measurement results still have their own windows.

| Shortcut | Action |
| --- | --- |
| Ctrl+1 | Show the drawing and parts |
| Ctrl+2 | Show the generator and measurement tools |
| Ctrl+3 | Place parts and route copper |
| Ctrl+4 | Inspect the assembly in 3D |
| Ctrl+F | Return to the drawing and search for a part |
| F8 | Hide or restore tools in the current workspace |

The drawing and board remember their tool visibility separately. Gerber
uses the full editor width automatically. Going back to the drawing
selects the part you inspected on the board. Switching views reuses
the copper and camera angle. Changing the circuit or placement invalidates
copper. Finish editing a value with **Apply** before opening the board.
Wait for **Routed** before using Meter to capture copper for thermal analysis.

## Editor tools in 0.5.19

- **Draw** lets you add parts, edit the selected value and remove connections.
  Press **Ctrl+F** and type a symbol, English name or Persian name such as
  `C`, `capacitor` or `خازن`. Press Enter for a single match and click an
  empty cell. Click two pins to wire them. Escape cancels placement or wiring.
- **Test** groups **Simulate AC**, the waveform generator, **Transient**
  and **Meter**. Switching tabs keeps the drawing and generator settings.
- **PCB / 3D** explains which parts have physical footprints. Use the
  **Place & route** button to place and route, or export an editable KiCad board.
  Return to **Test** after routing to capture the copper with **Meter**.

The instructions below use these tool names. **Home → Overload / PCB heat map**
opens the same schematic as `examples/meter-overload.json`.

## Thermal placement in 0.5.18

1. Follow [Routed copper](#routed-copper-in-0517) below through **All copper**.
   Keep the drawing and route unchanged. For the overload comparison use
   50 °C ambient, the default material and 60 s each of heating and cooling.
2. Click **Optimize placement…**. Select any passives to hold fixed for
   this search. J1 is always fixed. All rotations stay unchanged.
3. Choose **Try up to 12 layouts**. The search runs in the background.
   Cancellation takes effect between candidates. **Show proposal** switches
   between the two routed boards. Check the temperature warning as well as
   the sampled peaks, trace length in mm and via count.
4. With the proposal visible, choose **Apply proposal + copper**. This
   updates the drawing in one undo step. Run **Meter** again to view the
   new heat map. Existing recordings retain the original geometry.
   **Undo** restores the old positions and the exact previous route.
   **Redo** brings the proposal and its copper back together. Use a
   portable project to keep copper when you reopen the file.

The search tries strips near the connector and then moves individual
parts around the best candidate, prioritizing higher losses. It checks
footprint clearances and reroutes with the original settings. Each trial
uses the same measured power, timing and two-sided copper model. Parts
without a loss estimate contribute no heating. The estimator samples both
faces and packages during heating and cooldown, including 120 extra early
cooldown samples. Short peaks between samples can be missed.

The score averages fractional reductions in hottest part rise, hottest
board rise, total trace length and via count. Each denominator has a
floor of one in its own units. A layout must improve the score without
worsening any of these four metrics, losing a ground stitch or adding
a new part to the temperature alert list. If no layout qualifies, the
original stays in place. An individual cooler part can still get hotter.
This bounded search offers no guarantee of a global optimum.

In the overload example R1 and R2 moved to (14, 14) and (14, 28) mm.
The hottest sampled board cell fell from 61.86 to 57.55 °C and the
hottest resistor from 116.32 to 113.50 °C. Trace length fell from
114.40 to 39.67 mm with one ground stitch in both layouts.
**Both resistors still exceed the example power and temperature limits.**
Routing and placement do not change the electrical loss in this model.

## Routed copper in 0.5.17

1. Open [meter-overload.json](../examples/meter-overload.json) in **Schematic…**.
   In **Board**, enable **B.Cu GND plane** and **Stitch GND**,
   choose 500 mA for trace sizing and run **Autoroute**. Wait for **Routed**.
2. Run **Meter** with the default sine. Set ambient to 50 °C under
   **Temperature and power limits…**. Open **Heating / 3D…** and enable
   **PCB heat spreading**. If you only see the uniform model, finish routing
   and start a new measurement. Each recording keeps its original geometry.
3. Choose **All copper** and switch between **Front** and **Back** at
   the same time. Both fields use top-view coordinates. Part temperatures
   are separate from the underlying cell temperatures.
4. Use **Save ZIP** for the schematic, model parameters, route, coverage
   fractions and time series. After the time, power flag and package columns,
   the CSV contains 180 front cells followed by 180 back cells in row order.

Use **Bare stack** as the two-layer control. **Traces + pads** adds foil,
via rings and plated component holes. **Add plane** also includes the
generated rear ground fill. **All copper** adds via barrels. Missing
features have no effect. **Uniform** keeps the original single plate.

For this example, at switch-off after 60 s, adding the via barrel reduced
R2 by about 0.50 °C while the maximum rear cell rose by 0.31 °C.
Both resistors still crossed 100 °C. The routing preset sets width only.
Power comes from the ngspice recording.

Each 0.8 mm slab uses a 15 × 12 grid with 0.3 W/(m·K) through the dielectric.
Copper coverage uses the union of shapes sampled on an 80 × 80 grid per cell.
The estimate assumes 35 µm foil, 20 µm plating, copper conductivity of
390 W/(m·K) and volumetric heat capacity of 3.45 MJ/(m³·K).
It averages metal within cells, retains dielectric at holes and omits
radiation and temperature feedback into SPICE. It cannot resolve narrow
thermal breaks or establish safe operating limits for hardware.

## PCB heat spreading in 0.5.16

Open the [overload example](../examples/meter-overload.json) and run
**Meter** with the default sine. Set ambient to 50 °C in **Temperature
and power limits…**, choose **Heating / 3D…**, then turn on **PCB heat
spreading**. This option is available for valid passive PCB placements.
Changing the layout requires a new meter capture. Toggle the option off
to return to independent temperatures without another electrical run.

**Power off** jumps to the instant the applied loss stops. Use **Play**
or the slider to follow the hottest cell and its centre coordinates.
The dashed curve tracks the maximum across the whole board, which can
move between cells. The two legends have different ranges. Use their
numbers to compare board and component temperatures. A neighbouring
device can continue heating after power-off. The display reports the
first detected crossing of each part's temperature limit. It checks
the export grid and extra logarithmically spaced cooldown samples, then
refines each bracket. A very short excursion between samples can be missed.

### Comparing the same 10 Ω pair

The following estimates use the sample properties below, θ = 200 °C/W,
τ = 20 s and 312.492 mW per part. The two resistors start 28 mm apart.
For the last row R2 moves to (35, 7) mm while R1 stays at (21, 7) mm.

| Model | First 100 °C | R1 at 60 s | Hottest PCB cell at 60 s | Hottest PCB cell at 120 s |
| --- | ---: | ---: | ---: | ---: |
| Independent | 32.19 s | 109.39 °C | — | — |
| PCB, 28 mm spacing | 28.23 s | 116.54 °C | 62.60 °C | 53.84 °C |
| PCB, 14 mm spacing | 28.10 s | 117.20 °C | 64.00 °C | 54.70 °C |

The hottest board cell continues warming briefly after both resistors
start cooling. In the 28 mm run the highest exported value is 62.63 °C
at 60.6 s. In the 14 mm run it is 64.05 °C at 60.8 s. The component
limit and PCB temperature use different measurements.

### Inputs and assumptions

Edit the properties and choose **Recalculate**. These are illustrative
values for one uniform plate. They do not come from the KiCad copper
layout, a measured stackup or a manufacturer's datasheet.

| Control | Default | Meaning |
| --- | ---: | --- |
| In-plane W/(m·K) | 5 | Effective conductivity along both board axes |
| MJ/(m³·K) | 1.5 | Volumetric heat capacity |
| Air W/(m²·K) | 10 | Heat transfer coefficient on each exposed face |
| PCB path % | 75 | Fraction of the component's thermal conductance connected to the board |

The 70 × 56 × 1.6 mm plate has 15 columns and 12 rows. Each cell exchanges
heat with its edge neighbours. Both faces exchange heat with the ambient
air. The thin edges are insulated. Every modeled component retains its
heat capacity τ/θ. The solver splits its conductance 1/θ between the air
and nearby cell centres using the component position. A 75% setting
does not prescribe a fixed fraction of power. Actual flow depends on the
instantaneous temperature difference and can reverse. A zero setting
recovers the independent model. Components with unknown losses are omitted.

Use this model for comparing assumptions. In particular, a datasheet's
junction-to-ambient resistance depends on its test board and conditions,
as [TI explains in its thermal metrics note](https://www.ti.com/lit/an/spra953d/spra953d.pdf).
The example settings are uncalibrated. The model omits individual
traces, vias, heatsinks, radiation and electrical temperature feedback.
It cannot certify a design's operating limits.

**Save ZIP** creates a new archive with the captured drawing, the applied
model and `temperatures.csv`. The 601 time rows include the switching
instant. Component columns precede 180 cell columns. The index of
`cell_0_C` is zero at the top left and increases across each row.
Use `centres_mm` in `board-model.json` for the exact coordinates.
An invalid recalculation leaves the last successful plot and export active.
The meter table remains the independent steady-state estimate.

## Heating and cooling in 0.5.15

Open the [overload example](../examples/meter-overload.json), keep the
default sine and click **Meter → Temperature and power limits…**.
Enter 50 °C ambient and choose **Heating / 3D…**. This applies the current
part settings and opens the cycle at peak temperature. Press **Play**,
move the time slider, or choose **Peak** to return to power-off. Drag
the board to orbit. Edit powered and cooling durations (0.01–86,400 s
each) and click **Recalculate**. **Save CSV** writes a new file to the
meter output folder, with seconds, power state and °C per modeled part.
The 601 points include the exact switching instant and both endpoints.

The 3D view uses the captured schematic's PCB placements. A common
color scale spans ambient to peak temperature, with a minimum span of
1 °C. Use the numerical labels and **HOT** indicator to check limits.
With PCB heat spreading off, the board substrate and unmodeled parts have no simulated temperatures.
Simulation-only schematics show curves without a PCB. Equal traces
overlap, as they do for the two identical resistors here.

### Model and reference run

Each component starts at ambient. Its initial time constant is an
illustrative 20 s. Adjust **Time constant s** for each part and press
**Apply** before switching parts. Applying changes closes the old plot.
If thermal capacitance C in J/K is available, use τ = θ × C.
The first-order model uses constant mean loss P from the complete
electrical recording during power-on and zero loss during cooling.
For elapsed time t after each change, the temperature is
`T_final + (T_start − T_final) exp(−t/τ)`, where T_final is ambient
plus P × θ. Limit times come from the inverse exponential, independently
of the plotting grid. Thermal coupling, temperature feedback to ngspice,
spatial heat flow in the board and pulse-rating checks are outside this model.

With 312.492 mW per resistor, θ = 200 °C/W, τ = 20 s and ambient 50 °C,
both parts reach 100 °C after 32.19 s. At 60 s they reach 109.39 °C.
After 60 s of cooling they return to 52.96 °C. A ten-second powered
interval stays below 100 °C even though the steady-state projection
is 112.50 °C. The power-rating warning still applies during that interval.

## Resistance and power limits in 0.5.14

### Try the overload example

1. In **Schematic… → Open…**, select the [two-resistor example](../examples/meter-overload.json).
   Keep the default 1 kHz sine, 5 V peak, zero offset and four cycles.
   Choose **Meter**. The two 10 Ω resistors each absorb about 312.49 mW.
2. Select **V+** on J1.1 and **V−** on J1.3. The DC equivalent is 20 Ω.
   Move the second probe to J1.2 for 10 Ω. The resistance field uses
   both voltage contacts independently of the current selector.
3. Choose **Temperature and power limits…**. At the example ambient
   temperature of 25 °C, both parts show **Power limit** and about
   87.50 °C. Enter 50 in **Ambient °C (all)** and press **Apply**.
   Both estimates reach 112.50 °C and also show **Hot**.
4. Select R1. Try 500 mW and 100 °C/W. Press **Apply** to see about
   81.25 °C on R1. R2 still has both warnings. **Reset selected**
   restores only that part. **Save applied report** writes a new
   `thermal-*.json` alongside the original `measurement.json`. Settings
   belong to the current capture. A new meter run starts from the examples.

### DC resistance

The ohmmeter uses a separate copy of the circuit with the generator
and 5 V rail unplugged. It opens ideal capacitors, shorts ideal inductors
and reduces the passive conductance network to the selected terminals.
The result is the voltage per ampere of DC test current, including all
parallel paths. No test signal enters the powered ngspice trace.

**0 Ω** indicates the same electrical node. **OL** means no conductive
DC path. For the default two-stage RC example, VIN to VOUT reads 2 kΩ
while VOUT to GND reads OL. The meter conservatively withholds a
resistance when both contacts reach active or bias-dependent devices.
It retains voltage, current and power readings. The JSON report includes
all net pairs and distinguishes open circuits from unsupported readings.

### What the temperature means

For each modeled part the meter calculates
`T_est = T_ambient + P_loss × θ_effective` if the mean loss during the
recording continues indefinitely. It starts with illustrative values of
25 °C ambient, 250 mW continuous rating, 200 °C/W and a 100 °C limit.
Replace them with values appropriate for the component, mounting and
airflow. Enter the continuous power allowed at the chosen ambient.
The program does not apply a manufacturer's derating curve. For background
on board-dependent thermal resistance see [TI's package thermal metrics](https://www.ti.com/lit/an/spra953d/spra953d.pdf)
and [Vishay's resistor thermal management note](https://www.vishay.com/docs/28844/tmismra.pdf).

| Part | Loss estimate |
| --- | --- |
| Resistor | Time-weighted RMS current squared times resistance |
| Diode or NPN | Mean absorbed terminal power for the supplied static models |
| Capacitor | RMS current squared times the entered equivalent series resistance (ESR) |
| Inductor | RMS current squared times the entered winding resistance (DCR) |
| Op amp or external source | Internal supply losses are unavailable |

A blank ESR or DCR leaves the loss and temperature unknown. An explicit
zero models an ideal lossless part. These inputs affect the estimate only.
They do not change the circuit or feed temperatures back into ngspice.
The steady-state table omits warm-up and cooling times. Use the separate
heating view to inspect the cycle. Compare assumptions without
treating them as measured temperatures or proof of hardware safety.

**Near limit** starts at 80% of the entered rating, **Power limit** at
100%. **Hot** is independent and starts at the entered temperature limit.
The table separates signed terminal power from heat. A capacitor can be
charging while its loss is unknown.

## Virtual multimeter in 0.5.13

1. Choose **Schematic… → Examples → Two-stage RC**. Leave **Sine**
   at 1 kHz, 5 V peak, zero offset and four cycles. Click **Meter**.
2. In the captured drawing, choose **V+** and click the left pin of R1.
   Choose **V−** and click its right pin. You can also select connected
   wires or use the lists to reach overlapping points. **Swap V ±**
   reverses the polarity. Both contacts on the same net give zero volts.
3. Choose **I** and click R1.1. The meter displays the signed time
   average (DC), total RMS, AC RMS after subtracting the mean, minimum
   and maximum. At R1 expect 2.2912 V RMS and 2.2912 mA RMS. Its mean
   power is about 5.2496 mW. Selecting a power row highlights the symbol.
4. Move any probe without another simulation. The drawing in the meter
   is read-only. To measure edits or another waveform, return to the
   editor and run **Meter** again. A schematic change during a run
   suppresses the obsolete result window.

### How to read the signs

Pin current is positive into the component. **I** on a wire points from
the first endpoint to the second. The application sums terminal currents
on the far side using Kirchhoff's current law, including forks. If another
ideal wire path joins those endpoints, the current split is indeterminate.
The meter clears only the current column and lets you select a terminal.

The table reports mean electrical power at the model terminals. Positive
means net absorption and negative means delivery. J1 represents the input
generator and shared return. J1.2 is unloaded, and J1.3 also carries
the implicit ground returns of the supply and ideal amplifier. P1 is
the 5 V source. A transistor includes collector, base and emitter power.
The op amp omits internal rail losses. An ideal capacitor or inductor
can end a recording with more or less stored energy, so its reading
can be nonzero. These readings cannot predict case temperature.

### Data and numerical method

The generator settings determine the complete transient recording, including
startup. AC bias has no effect. Ideal zero-volt sources in series with the
terminals measure currents without adding resistance. The engine checks
the native ngspice binary plot, channel names, finite samples, time grid
and input waveform. The temporary plot and simulator logs share an 8 MiB
limit per run. The batch process has a 10 second time limit.

For every sample interval, voltage and current vary linearly between the
measured endpoints. Their product is quadratic. The meter integrates that
product exactly for the interpolated signals, sums over all pins of each
part and divides by the full recording time. RMS uses the same time
weighting. Accuracy still depends on the model and sampling resolution.

**Open results folder** shows `schematic.json`, the generated
`circuit.cir`, two logs, `probes.csv` and `measurement.json`. The CSV
contains seconds, volts by net, amperes by pin and instantaneous watts
by part. The JSON includes the pin map, generator settings, readings
relative to ground, mean watts and their signed sum. To reproduce a
differential reading, subtract the two voltage columns before computing
the time-weighted RMS. The DC resistance calculation leaves these
voltage and current samples unchanged.

## Scope controls and phase in 0.5.12

Open **Schematic… → Examples → Two-stage RC**. Select **Sine** at
1,000 Hz, 2 V peak, +1 V offset. Set **Cycles** to 8 and click
**Transient**. The duration is cycles divided by frequency, here 8 ms.
Each waveform accepts 4 to 16 whole cycles. **Defaults** restores
four cycles. The scope shows the captured duration and the generator
settings for this run.

### Align a trace

Set **Trigger** to VIN, **Edge** to Rising, **Level V** to 1, **ms/div**
to 0.2 and **V/div** to 1. Choose **Apply**. The pink marker should
appear at 6 ms. Switch to VOUT and apply again to see the crossing
at about 6.201 ms. No new simulation is needed.

- Trigger works on the recorded samples. It interpolates the last
  crossing that fits with two divisions of pretrigger history and
  eight divisions after the crossing. If none fit, the last crossing
  is used and the view stays inside the recording. A missing crossing
  leaves the existing view unchanged. Off aligns the end of the trace.
- Ten horizontal divisions use the time unit in the label. Auto shows
  the whole capture. You can type a value from duration/5000 through
  duration/10. Eight vertical divisions share one scale on both channels.
  Auto fits the data. A numeric V/div centers the display on zero and
  can clip the visible peaks. Reset restores both scales and clears
  the trigger and cursors.
- Trigger, zoom and display scales leave the captured data, meters
  and spectral window unchanged. Recorded time is always absolute.

### Interpret the phase

The scope reports H1 phase as VOUT minus VIN in the range [−180°, 180°).
A negative reading means the output lags within that interval. It uses
the two complex FFT coefficients at the generator frequency over the
final three periods. The sine example measured −72.200°, consistent
with its 200.56 µs delay and the loaded ladder transfer function.
For nonsinusoidal signals this phase describes only the fundamental.

The automatic check compares consecutive periods over the full record.
It finds the earliest cycle of the final run of at least three matching
cycles on both channels. Cycle numbers start at 1. A matching pair
differs by at most 1% of that channel's H1 RMS in RMS voltage. If a
fundamental is unresolved or cycles are still drifting, phase is
unavailable. Increase Cycles and rerun if needed. The app never extends
a run silently. At very slow settling rates even 16 cycles may be
insufficient. This is a repeatability check, not a proof of stability.

The measurement JSON records generator.cycles and stop_s, plus
spectrum.phase_vout_minus_vin_deg and stable_from_cycle on each
channel. The spectrum.cycles field remains 3 for the FFT window.

## FFT and THD in 0.5.11

1. Open **Schematic… → Examples → Two-stage RC**. Choose **Triangle**,
   set **Hz** to `500`, **Amp (Vp)** to `2` and **Offset V** to `1`.
   Click **Transient**. The scope legend shows total harmonic distortion
   (THD) next to each channel's RMS voltage and peak-to-peak range.
2. Choose **FFT…**. The upper plot shows VIN and the lower plot shows
   VOUT. Colored lines mark DC and integer harmonics of the selected
   frequency. Gray lines show the intervening FFT bins. Heights are
   in dBV, relative to 1 V RMS. Hover over a bin for both RMS voltages.
3. Repeat with **Sawtooth**, entering the same settings. Each waveform
   retains independent controls. Triangle rises and falls over equal
   half periods. Sawtooth rises over 99.5% of the period and returns
   in the remaining 0.5%. Both start at offset minus amplitude. Only
   Pulse has an editable duty cycle.

| Two-stage RC at 500 Hz | VIN THD | VOUT THD |
| --- | ---: | ---: |
| Triangle | 12.114% | 5.244% |
| Sawtooth | 78.559% | 38.035% |

The triangle has predominantly odd harmonics. The sawtooth has even
and odd harmonics. The RC network attenuates higher frequencies more
than the fundamental. A nonzero reading here includes harmonics already
present in the source and does not establish nonlinear distortion.

### Frequency window and accuracy

The scope meters for RMS and Vpp still cover the entire recording.
Spectral analysis excludes earlier periods to reduce startup effects.
It linearly resamples the final three periods at 10,000 positions per
period, excluding the duplicate right endpoint. The FFT uses a rectangular
window aligned to the source, giving a bin spacing of one third of the
generator frequency. Interpolation adds no independent samples. The
original adaptive ngspice time steps and printed precision still limit
the measurement, especially for small signals with large offsets.

THD is 100 times the root sum of squared RMS voltages from H2 to H40,
divided by H1 RMS. H1 is the generator frequency. DC, intervening bins
and harmonics above H40 are excluded. A finite sawtooth return and
the limited harmonic count both affect the result. The display groups
values below 0.001% together. Small readings can reflect numerical
error, leakage or residual startup effects.

THD is unavailable if H1 RMS is at most 1 pV or at most 0.001% of
the largest absolute resampled voltage. It is also withheld if two
successive retained cycles differ by more than 1% of H1 RMS in the
RMS sense. This check cannot guarantee steady state. The FFT window
gives the reason and the spectrum remains available.

For example, changing the two-stage triangle test above from 500 Hz
to 1 kHz halves the capture time. In the 1 kHz run the output still
showed startup drift, so the scope withheld VOUT THD. The input
reading remained available. Use 500 Hz to reproduce the table.
Set Cycles to 8 to recover the 1 kHz reading in 0.5.12.

**Open results** includes `spectrum.csv` with 121 one-sided bins from
DC through H40 in Hz and volts RMS. The DC row contains magnitude.
The `spectrum` section of `measurement.json` stores signed DC, H1 RMS,
THD in percent or null with a reason, and the window settings.
Zoom and cursor position do not affect these measurements.

## Function generator and meters in 0.5.10

Use **Schematic… → Examples** to load a circuit. Set the **Generator**
row below the drawing, then choose **Transient**. The controls apply
to the next capture. You can edit the settings while a job runs.
The scope title and saved report refer to the settings used by that job.

| Control | Range and interpretation |
| --- | --- |
| Sine / Pulse / Triangle / Sawtooth | Switch waveform. Each has its own settings until the next drawing loads. |
| Hz | 1 to 1,000,000 Hz. Use decimal numbers, for example `2500`. |
| Amp (Vp) | 0.001 to 10 V from the midpoint to either extreme. Vpp is twice this value at the ideal input. |
| Offset V | Midpoint in volts. Both offset minus amplitude and offset plus amplitude must stay within ±10 V. |
| Duty % | Pulse only, 1 to 99%. Measured between the two half-height crossings. |
| Defaults | Restore the active waveform's 1 kHz preset. Sine and both ramps swing from −5 to +5 V. Pulse swings from 0 to 5 V with 50% duty. |

For a 0–5 V pulse with 25% duty use **Pulse**, **400 Hz**, **2.5 Vp**,
**2.5 V offset**, **25%**. The average voltage is 1.25 V. Offset sets
the midpoint even when the average differs. Each rising and falling
edge takes 0.5% of a period. The pulse starts at 10% of a period or
half of the low fraction, whichever is smaller. The simulator records
four periods by default and limits the step to 1/500 of a period.

### Read the meters

The scope legend shows **RMS** and **Vpp** for VIN and VOUT over the
full capture, including startup and DC. Zooming leaves those values
unchanged. Vpp is the largest recorded sample minus the smallest.
Peaks between samples can be missed. Total RMS integrates the squared
piecewise-linear waveform over time. For successive voltages a and b
separated by Δt the contribution is Δt × (a² + ab + b²) / 3.
Divide the sum by elapsed time and take its square root. This avoids
overweighting the dense samples near switching edges.

For a check, connect two 1 kΩ resistors in series between VIN and GND
and wire their junction to VOUT. At 2,500 Hz with a 2 V peak sine and
+1 V offset, VIN should read about 1.732 V RMS and 4 Vpp. VOUT reads
about 0.866 V RMS and 2 Vpp. The 400 Hz pulse above gives 2.492 V RMS
at VIN with finite edges. **Open results → measurement.json** contains
the generator configuration and both channels' `rms_v` and `vpp_v`.
Drawing JSON stores the circuit. Reopening it starts with presets.

## Transient oscilloscope in 0.5.9

Open **Schematic… → Examples** and choose a circuit. The **Transient**
button defaults to four cycles at the selected frequency, initially 1 kHz.
The AC bias selector applies only to **Simulate AC**. Transient analysis
starts at the DC operating point of its own waveform. VIN has zero
source resistance and VOUT has no external load.

| Example | Drive | What to look for |
| --- | --- | --- |
| Half-wave rectifier | Sine, ±5 V | D1 feeds a 1 kΩ load. The positive crest reaches 4.307 V. Negative half cycles stay within 10 nV of zero. |
| NPN switch | Pulse, 0 to 5 V | A 10 kΩ base resistor drives Q1. A 1 kΩ pull-up connects its collector to P1. With the input high, VOUT falls to 70.4 mV. With the input low, VOUT returns to 5 V. |

The default pulse starts at 100 µs and has 5 µs rise and fall times, a 495 µs
high plateau and a 1 ms period. Select **Sine** or **Pulse** manually
after reopening a drawing. The drive belongs to the run. The **+5 V rail**
models a fixed, ground-referenced supply in transient analysis.
Connect it through the pull-up resistor. A direct wire to a J1 port
or an op amp output is rejected. On the board, P1 is a single supply pin.

### Use the scope

- Read VIN in amber and VOUT in turquoise. Hover for the nearest sample.
- Click two times on the trace to measure elapsed time and the signed
  change in VOUT. **Zoom A–B** focuses on that interval. **Reset**
  clears both cursors and shows the whole capture.
- **Open results** contains the schematic, generated circuit, logs,
  measurement.json and waveform.csv with time in seconds and both
  voltages in volts. The sample spacing is adaptive, up to 2 µs at 1 kHz.
- To see smoothing, add a 1 µF capacitor across the load of the
  half-wave example. Enter `1u`, apply the value and rerun. Our final
  cycle ranged from 1.907 to 4.305 V.

The parser checks finite samples, sequential indices, the time grid,
both endpoints and the commanded input waveform. Automated tests also
check all rectifier samples against the diode equation and the switch
levels and edge count over four periods. Arbitrary edited outputs do
not have the same independent verification. Generic models omit storage
time and device-specific parasitics. The switch example tests inversion
and voltage levels, without predicting a physical transistor's speed.

## Component library in 0.5.8

Choose **Schematic… → Examples**, select a circuit and click **Simulate AC**.
To build your own, click a library button and then an empty cell. Click
two terminal dots to connect them. The labels below are in pin-number order.

| Example | Part and pins | Model | Measured gain at 1 kHz (V/V) |
| --- | --- | --- | ---: |
| Diode clamp | D, anode A / cathode K | Silicon diode, IS = 10⁻¹⁴ A, N = 1 | 0.06524555 |
| RL low-pass | L, left / right | Ideal 10 mH series inductor, 1 kΩ load | 0.99803192 |
| NPN follower | Q, collector C / base B / emitter E | NPN BJT, IS = 10⁻¹⁴ A, BF = 100, BR = 1 | 0.85091790 |
| Op amp ×10 | U, + / − / OUT | 100,000 V/V open-loop gain, 10 Hz pole, ideal output buffer | 9.99849979 |

For inductors enter a positive value in henries from 1 nH to 100 H.
Use `10m` for 10 mH or `4.7u` for 4.7 µH. The diode, transistor and op amp
use fixed generic models. The NPN collector and base resistor share VIN.
The op amp uses implicit power, has no rail clipping or slew limit and
accepts direct feedback from OUT to −. Only one driver can own an output.
These models omit device-specific parasitics, ratings and package data.

**VIN DC (V)** sets the diode or NPN operating point at 27 °C. The
default is 1 V. Try 0.6 V and run again. The clamp gain increases to
0.438919 and the follower gain drops to 0.520637. The 1 V AC phasor
normalizes the response linearized around that bias. This sweep cannot
show large-signal clipping, switching or rectification. Sheets without
junctions use 0 V DC. Undo, redo and saved drawings preserve the selected
bias, which resets when the last junction device is removed.

The desktop compares all 1,201 complex values against modified nodal
analysis. For junctions the checker first solves for the DC operating
point with up to 100 limited Newton steps, then uses the incremental
conductances. The acceptance limits are 2 × 10⁻⁵ relative and 10⁻¹⁰
absolute. Singular, unconverged or inconsistent results cannot receive
a verified report. The RL example crosses −3.0103 dB at 15,915.26 Hz.
For the amplifier, half power relative to the passband occurs near
100 kHz. The plot's threshold relative to VIN has a different meaning.

Drawings with D, L, M, P, Q or U use `circuforge-models-v2`.
PCB, 3D, routing and fabrication support up to 20 parts drawn from
J1/R/C/L/D/Q/M/P1 and [powered U packages](DESKTOP.md#powered-op-amps-in-0545).
See [radial inductors](DESKTOP.md#radial-inductors-in-0544)
and [semiconductor pin order](DESKTOP.md#semiconductor-boards-in-0543).
J1/R/C drawings within board capacity retain `circuforge-passive-v1`.

## Measure gain and phase

Choose **Schematic… → Examples → Two-stage RC → Simulate AC**. The desktop runs one
ngspice job at a time. It reads the ngspice executable and results folder
from the main window. In the standalone build, leave the executable field
empty to use the bundled console unless an environment override is set.
Apply any edited value first. If you change the circuit while the job
runs, the saved data belongs to the earlier snapshot. Simulate again
to plot the updated circuit.

The source is an ideal 1 V AC input with zero source resistance at J1.1.
J1.2 is unloaded and J1.3 is ground. The sweep covers 1 Hz through 1 MHz
at 200 points per decade. The plot shows VOUT/VIN in dB and phase in
degrees. Move over either curve to read a measured sample. Dashed lines
mark crossings of −3.0103 dB relative to VIN. A general passive circuit
can have multiple crossings or none. This level is a half-power cutoff
for the example with unity DC gain. It is not a passband-relative cutoff
for an attenuating divider.

**Open results folder** shows the drawing snapshot, generated circuit.cir,
response.csv, measurement.json and the simulator logs. The measurement
file is written only after the complex AC samples pass the nodal check.
The output is generated from validated connections and numeric component
values. The editor does not accept SPICE commands. Supported values span
1 mΩ to 1 TΩ and 1 fF to 1 F using the notation below. A circuit connected
from VIN to VOUT only through ground has no signal path and is rejected.

For the included ladder let x = j·2πf·RC. The second stage loads the
first, giving H = 1 / (1 + 3x + x²). At half power, (2πfRC)² equals
(√53 − 7) / 2. With both resistors at 1 kΩ and both capacitors at
100 nF, the predicted crossing is 595.620113 Hz. ngspice 47 measured
595.619866 Hz using log-frequency interpolation. The 1 kHz sample
was −5.932126 dB at −72.199393°.

## Edit the example

1. Select R2, enter `4.7k`, then press Enter or **Apply**. Drag R2
   to another grid position. The wires stay attached to its pins.
2. Select a wire in the side list and choose **Delete selected**. The
   status line identifies an open pin if the circuit is incomplete.
3. Click one green terminal and then the other to reconnect. Click a
   connected terminal again as the start of a new wire to make a branch.
   A crossing alone never joins two wires. Esc cancels a pending wire.
4. Choose **Board** to position the parts on a board. Dashed
   lines follow the connected pins and serve as placement guides.
5. Use **Save as…** for a drawing you can reopen, even if unfinished.
   **Export KiCad PCB…** creates a separate board. Pick a new filename
   for each save. Board export does not save the drawing.

## Place parts on the board in 0.5.3

Open [passive-placement.json](../examples/passive-placement.json) from
the schematic window. The five components form the same low-pass ladder
as the original example. The board uses a more compact arrangement with
both capacitors rotated by 90°. Compare the
[KiCad file](../examples/passive-placement.kicad_pcb).

1. Choose **Board**. Drag a part in **PCB placement** for 0.1 mm
   steps. Esc cancels a drag. For a precise move, select the reference,
   enter X and Y in millimetres and choose **Apply position**. The origin
   is the top left. The header anchor is pin 1. R and C use their centres.
2. Use **Rotate 90°** for clockwise turns. A move or rotation that puts
   the footprint courtyard outside the board or across another courtyard
   is rejected. Use the component list to select a hidden part if later
   schematic edits create an overlap. Resolve conflicts before export.
3. Switch to **3D assembly**. Drag to orbit, use the right mouse button
   to zoom, or choose Top, Bottom or Isometric. The models illustrate
   0805 packages and a three-pin header. They are approximate mechanical
   models. Adjust coordinates in the side panel to update the assembly.
4. **Save drawing…** saves symbols and board placement in JSON. To keep
   copper as well, use **Save portable project…**. Both views share the
   [same undo history](DESKTOP.md#unified-undo-and-redo-in-0533).
   An explicitly positioned part keeps its
   position when its symbol moves. **Follow schematic** restores grid
   placement and zero rotation for the selected part.

Older drawings without board positions use the grid automatically.
Open drawings with explicit positions in 0.5.3 or newer. The KiCad PCB
export uses the same anchors and transforms. The physical layout does
not change the ideal AC model.

## Route the board in 0.5.5

1. Open [passive-placement.json](../examples/passive-placement.json).
   Select **Board → Autoroute · 45°**. The status line shows the
   selected length, via count and number of diagonal segments. When the
   orthogonal search succeeds, its length and via count appear alongside.
2. In **3D assembly → Top**, follow the orange VOUT connection from J1.2
   between the pads of C1 to R2 and C2. All 14 segments fit on the front.
   **Bottom** shows the plated header pads. To see a back trace, start
   from **Examples → Two-stage RC**, set R2 to X = 42.125 and Y = 21.25 mm, apply the
   position, rotate R2 clockwise 90° and rerun routing. The blue VOUT
   trace connects the header to a via at (40.75, 21.25) mm.
3. Choose **Export KiCad PCB…** for the [routed result](../examples/passive-routed.kicad_pcb).
   **Clear copper** restores airwires and placement-only export.
   Changes to the drawing clear routing. JSON stores parts, placement
   and wires. Run **Autoroute** again after reopening a drawing.

### Same circuit, three placements

| Placement | Orthogonal length | Selected length | Vias before → after | 45° segments |
| --- | ---: | ---: | ---: | ---: |
| Compact drawing | 86.00 mm | 82.18 mm | 1 → 0 | 8 of 14 |
| Default grid | 243.25 mm | 219.62 mm | 5 → 0 | 10 of 22 |
| Default with R2 moved and rotated | 211.25 mm | 183.20 mm | 4 → 1 | 11 of 22 |

Lengths sum the copper centrelines on both faces and exclude vertical
via barrels. Positions, pin connections and design rules stay fixed.
The router first tries the 0.5.4 orthogonal search. It then tries
eight-direction A* on the same 0.25 mm grid with different net and pad
orders, including passes without layer changes. Diagonals must clear
both neighbouring cells. Shortcuts and bevels preserve pads, branches
and vias. Each complete candidate is checked for spacing and connectivity.

With a valid orthogonal route, a replacement must fit within **both**
its copper length and via count. The score adds 6 mm per via to the
actual length to discourage extra holes. This is a search preference.
The displayed length excludes the penalty. Plated header pins connect both
layers directly. Tracks use 0.25 mm width and clearance, with a 0.5 mm
edge margin and 0.8 mm vias drilled to 0.4 mm. Each via must clear all
pads. Separate geometric and connectivity checks reject collisions,
open ends and disconnected branches before displaying or exporting copper.
All attempts share 350,000 node expansions. If the budget runs out, the
best complete checked route is retained. If none exists, try a different
placement. The search cannot guarantee a global minimum.

## Add rear ground copper in 0.5.6

Open [passive-placement.json](../examples/passive-placement.json), choose
**Board**, and enable **B.Cu GND plane**. This also enables the
**Stitch GND** control. Check it, enter **500** in **Port current preset
(mA)** and choose **Autoroute · 45°**. Inspect **3D assembly → Bottom**.
The dark blue fill connects to J1.3. A gap separates the lighter VOUT
trace and its via from the plane. There are two GND stitches close to
the capacitor pads. Use **Export KiCad PCB…** for an editable zone,
as in the [stitched sample](../examples/passive-stitched.kicad_pcb).

| Port preset (mA) | VIN, VOUT and GND width | Internal net width |
| --- | ---: | ---: |
| 0 (default) | 0.25 mm | 0.25 mm |
| 1–250 | 0.30 mm | 0.25 mm |
| 251–500 | 0.40 mm | 0.25 mm |
| 501–1000 | 0.50 mm | 0.25 mm |

These bands are illustrative layout choices. The entered number selects
geometry only. It does not set the simulated current or establish a safe
current rating. Copper thickness, temperature rise and via current capacity
are outside this model. The router checks actual widths against the same
0.25 mm gap. Increasing width can change the path and require a layer change.

The router first completes every net with tracks. The optional rear pour
grows from the plated ground pin, excluding disconnected islands and leaving
0.5 mm at the board edge. Stitching looks for a site on existing front GND
copper within 5 mm of each grounded surface-mount pad. Each new 0.8 mm via
has a 0.4 mm drill, clears pads and foreign copper and lands completely on
the pour. New stitches stay at least 2.5 mm apart. The router adds at most
eight and skips pads without a legal site. Stitches are counted separately
from layer changes and add no track length. KiCad can recalculate the
cached grid fill when the zone is refilled.

The compact sample at 500 mA has 78.81 mm of tracks, one VOUT via and
two GND stitches. Its initial fill covers 3,769.25 mm². Routing options
are session settings. They survive closing and reopening the PCB window.
Changing one clears the current copper. Save an editable PCB to preserve
the result. Drawing JSON retains the schematic and placement only.

## Export fabrication files in 0.5.7

1. Open [the compact example](../examples/passive-placement.json) and
   choose **Board**. To reproduce the stitched sample, enable both
   ground options and enter 500 in the port preset.
2. Run **Autoroute · 45°**, then open **Gerber / DFM**. Toggle individual
   copper, mask, paste, silkscreen and outline layers. The viewer reads
   the generated Gerber commands. Both faces use the same top view.
3. Review the local checks. A failed check blocks ZIP export. If you
   open an existing ZIP or GBR, select **Current board** to return to
   live results. Drawing and routing edits require a new route.
4. Select **Export fabrication ZIP…** and choose a new filename.
   Keep the drawing and editable KiCad PCB separately. Changes made
   externally in KiCad are outside this export.

| Files in the compact ZIP | Contents |
| --- | --- |
| `rc-F.Cu.gbr`, `rc-B.Cu.gbr` | Tracks at their actual widths, pads, via lands and the optional connected ground pour |
| `rc-F.Mask.gbr`, `rc-B.Mask.gbr` | Pad openings at nominal size with vias tented on both faces |
| `rc-F.Paste.gbr` | Paste for the eight surface-mount pads only |
| `rc-F.SilkS.gbr`, `rc-Edge.Cuts.gbr` | Part references where space permits and the 70 × 56 mm perimeter |
| `rc-PTH.drl` | Metric Excellon with three 1 mm header holes and three 0.4 mm via drills |
| `BOM.csv`, `PickPlace.csv` | One row per actual component, including the through-hole header |
| `DFM.csv` | Eleven local checks with the ground plane enabled, ten without it |

Gerber coordinates use millimetres at 4.6 precision. Artwork, drills and
placement use the board's top-left origin with negative Y below it.
Placement uses the pad centroid, counterclockwise degrees from library
orientation and the top side. J1 uses its middle pin for the centroid.
Check the assembly service's origin, rotation and through-hole conventions.
The exporter omits the silk file if no reference fits.

Checks cover connectivity, route geometry, pad spacing, width, clearance
setting, rings, drills, hole wall gaps, edge distance, mask webs and
optional plane area. A pass applies to the local profile. Confirm the
fabricator's stackup, mask, paste and drill requirements independently.
The BOM has no supplier part numbers or component ratings.

## Build a high-pass network from scratch

Click **New**. Select **Header**, then click an empty cell on the left.
Add a capacitor and a resistor the same way. For each passive the left
pin is 1 and the right pin is 2. J1 has VIN, VOUT and GND from top to bottom.

| First pin | Second pin |
| --- | --- |
| J1.1 | C1.1 |
| C1.2 | R1.1 |
| R1.1 | J1.2 |
| R1.2 | J1.3 |

The resulting board has C1 in series and R1 between output and ground.
Try **Undo** or **Redo** to step through changes. Deleting a part also
removes its wires. Undo restores them together.

## Limits of this preview

For supported boards the original 5 × 4 area maps to a 70 × 56 mm board at 14 mm pitch.
Moving a symbol beyond that area retains its PCB position. A new extended
symbol starts in an unused board cell. Check clearance in the placement
view before exporting, especially around manually moved parts. R and C
use 0805 footprints. L uses a radial through-hole package. J1 is a vertical
three-pin 2.54 mm header. Values are positive decimals in ohms, farads or
henries. Use k or M for resistors and p, n, u or m for capacitors and
inductors. Values are transferred as KiCad labels.

The editor checks for disconnected pins, shorted passives or ports,
and isolated groups. The ideal simulation does not check part ratings,
parasitics or tolerances. Only explicit pin pairs determine nets. Internal nets are
named N1, N2 and so on. Use KiCad for further editing and check your
fabricator's design rules before manufacture.

The JSON is a CircuForge drawing. The export does not include a linked
KiCad schematic. Custom networks cannot be opened in the separate fixed
RC board editor. Earlier 0.5.0 and 0.5.1 builds lack the custom AC command.
