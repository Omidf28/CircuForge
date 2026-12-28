# CircuForge 0.5.33 Windows build

Extract the ZIP and open PowerShell in the extracted folder. Use Python 3.12
with Tk support for the desktop.

```powershell
py -3.12 -m venv .venv
$cfPython = '.\.venv\Scripts\python.exe'
$wheel = Get-Item -Path './circuforge-*-py3-none-any.whl'
& $cfPython -m pip install "$($wheel.FullName)[gui]"
& $cfPython -m pip check
& $cfPython -m circuforge.desktop
```

To upgrade from an earlier build, close CircuForge and use the Python executable
from the existing environment. Run these commands from the extracted
0.5.33 folder with `$cfPython` pointing to that executable.

```powershell
$wheel = Get-Item -Path './circuforge-0.5.33-py3-none-any.whl'
& $cfPython -m pip install --upgrade "$($wheel.FullName)[gui]"
& $cfPython -m pip check
& $cfPython -m circuforge.desktop
```

Use **Open layout…** to reopen a previously saved board JSON.

## Try the routed board

Open **Reference PCB… → Route**. Enable **GND plane** and choose **Gerber / DFM**
to inspect the rear copper and local checks. Choose **Export ZIP…** to
save Gerber layers, drills, BOM, placement data and a DFM report.
**Export routed RC…** saves a separate editable KiCad project.
Use a new filename for each export. To try the two-via example, extract
`CircuForge-source.zip` and open `examples/rc-ground-plane.json`.
Confirm the process limits and placement conventions with your fabricator.

Install ngspice separately and set its console executable in the desktop
before running a circuit simulation. The bundled `examples/fixed-target.json`
is a sample circuit request.

Choose **Reference PCB…** for the default placement, then use
**Export KiCad project…** to save a new project ZIP. To inspect the bundled
sample, extract `examples/rc-lowpass-kicad-project.zip` and open
`rc-lowpass.kicad_pro` in KiCad. The sample PCB is unrouted.

After saving placement edits in KiCad 9, choose **Import KiCad…**
in **Reference PCB…** and select the saved reference board or linked project
ZIP. Use
**Save layout as…** to keep the imported placement as JSON.

Choose a net in the board editor to highlight its pads and see their pin
IDs. **All nets** restores the full set of dashed connection guides.
The 3D preview follows that selection and marks the same pad centres.

Choose **Grid (mm)** to snap dragged components at 0.25, 0.5 or 1 mm.
Use the coordinate fields and **Move** to place at an exact position.
With the board focused, the arrow keys move the selected part by the
grid interval or 0.1 mm when the grid is off.
Choose **Placement report…** to record coordinates, pins, and geometry
findings from the current draft in JSON.
Use **Open report…** to verify the report and restore its placement
as an unsaved draft.
Use **Compare…** to inspect the current footprint positions and angles
against a saved layout, verified placement report, or supported KiCad
PCB or project ZIP.
The comparison map shows both placements, with arrows for moved footprints.
**Placement geometry** lists new, resolved and remaining findings.
Choose **Save CSV…** in the comparison window to export the displayed snapshot.

Compare the ZIP's SHA-256 with the adjacent `.zip.sha256` file from the
workflow. The ZIP also contains SHA-256 values for each payload file in
`CHECKSUMS.sha256`.
