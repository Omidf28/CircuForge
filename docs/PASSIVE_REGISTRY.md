# Ideal passive component registry

The Phase 8 reference registry uses a versioned schema and revisions
within each component ID. The example contains seven resistors, seven
capacitors and six inductors. The records describe ideal two-terminal
primitives and give nominal values in ohms, farads or henries. Each
record maps pins 1 and 2 to distinct terminals.

`ngspice_builtin_ideal` selects CircuForge's fixed R, C or L probe.
`NOASSERTION` records that no model license is asserted for these
reference entries. The manifest contains no vendor model files.
The schema rejects external model text, file paths and unsupported
compatibility flags. The result applies to the reported ngspice
version and the tested values.

## Run the compatibility check

From the project checkout, with CircuForge installed and ngspice on the
PATH, run the checker with a new output filename.

~~~powershell
python scripts/verify_component_registry.py --registry examples/passive-registry-v1.json --output passive-ac-proof.json
~~~

The checker accepts at most 20 records and gives each fixed-template
probe five seconds. It places the component in series with a 1 kΩ load
and checks the complex output voltage at 31 AC frequencies from 100 Hz
to 100 kHz against the voltage-divider equation. The maximum absolute
complex error allowed at each point is 2 × 10⁻⁶.

The JSON report includes the catalog hash, simulator version, exact
netlist and raw simulator output for each probe. A missing simulator
produces a blocked report. A failed probe produces a failed report.
The report writer preserves existing files.

## Observed compatibility

ngspice-47 passed all 20 probes. An independent calculation checked
all 620 complex AC samples and found a maximum absolute error of
4.3133 × 10⁻⁷. The raw report retained two messages from the installed
simulator about the missing initialization file and an ignored
`out#branch` parse warning. The checker allows these two exact messages
and rejects other output on stderr.

This evidence covers ideal built-in components. KiCad export and the
decision on component placement and 3D preview are subsequent roadmap
tasks.
