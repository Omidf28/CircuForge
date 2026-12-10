import pytest

from circuforge.domain.board_placement import Placement, reference_layout
from circuforge.synthesis.kicad_board import export_reference_board


def test_export_is_deterministic_and_does_not_replace_a_board(tmp_path):
    layout = reference_layout()
    first, second = [tmp_path / f"{name}.kicad_pcb" for name in ("first", "second")]
    export_reference_board(layout, first)
    export_reference_board(layout, second)
    assert first.read_bytes() == second.read_bytes()
    first.write_bytes(b"existing board")
    with pytest.raises(FileExistsError):
        export_reference_board(layout, first)
    assert first.read_bytes() == b"existing board"


@pytest.mark.parametrize(("name", "placement", "message"), [
    ("invalid.json", None, "Choose a .kicad_pcb filename"),
    ("outside.kicad_pcb", Placement(ref="C1", x_mm=0, y_mm=1), "extends outside"),
    ("overlap.kicad_pcb", Placement(ref="C1", x_mm=19, y_mm=9), "overlaps"),
])
def test_invalid_export_creates_no_board(tmp_path, name, placement, message):
    layout = reference_layout()
    if placement is not None:
        layout = layout.place(placement)
    with pytest.raises(ValueError, match=message):
        export_reference_board(layout, tmp_path / name)
    assert not list(tmp_path.iterdir())
