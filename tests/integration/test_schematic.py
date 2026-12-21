"""Load the editable PCB through KiCad's native PCB API in the KiCad job."""
import pytest

from circuforge.domain.schematic import two_stage
from circuforge.synthesis.kicad_board import export_schematic_board


def test_editable_schematic_board(tmp_path):
    pcbnew = pytest.importorskip("pcbnew")
    sheet = two_stage().edit("R2", value="4.7k", cell=(4, 3))
    sheet = sheet.remove(("R1.2", "C1.1")).connect("J1.1", "C1.1")
    path = tmp_path / "two-stage.kicad_pcb"
    export_schematic_board(sheet, path)
    for attempt in range(2):
        board = pcbnew.LoadBoard(str(path))
        assert board.GetCopperLayerCount() == 2 and not list(board.GetTracks())
        parts = {part.GetReference(): part for part in board.GetFootprints()}
        assert len(parts) == 5
        assert parts["R2"].GetValue() == "4.7k"
        point = parts["R2"].GetPosition()
        assert (pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)) == (63, 49)
        assert {f"{ref}.{pad.GetNumber()}": pad.GetNetname()
                for ref, part in parts.items() for pad in part.Pads()} == {
            "J1.1": "VIN", "R1.1": "VIN", "C1.1": "VIN", "J1.2": "VOUT", "R2.2": "VOUT",
            "C2.1": "VOUT", "J1.3": "GND", "C1.2": "GND", "C2.2": "GND",
            "R1.2": "N1", "R2.1": "N1"}
        if not attempt:
            path = tmp_path / "reopened.kicad_pcb"
            pcbnew.SaveBoard(str(path), board)
