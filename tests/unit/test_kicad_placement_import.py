from pathlib import Path

import pytest

from circuforge.domain.board_placement import reference_layout
from circuforge.synthesis.kicad_placement import MAX_PCB_BYTES, load_kicad_placement


REFERENCE = Path(__file__).resolve().parents[2] / "examples" / "rc-lowpass.kicad_pcb"


@pytest.mark.parametrize(("edit", "message"), [
    (lambda text: text + "(extra 1)", "Malformed"),
    (lambda text: "(" * 70 + text + ")" * 70, "nesting"),
    (lambda text: text.replace('(at 7 9 0)', '(at 7 9 0) (at 8 9 0)', 1), "single KiCad placement"),
    (lambda text: text.replace('(net 1 "VIN") (uuid', '(net 2 "VIN") (uuid', 1), "must be on VIN"),
    (lambda text: text.replace('(version 20240108)', '(version 1)', 1), "board saved in KiCad 9"),
])
def test_import_rejects_ambiguous_or_unsupported_boards(tmp_path, edit, message):
    source = tmp_path / "edited.kicad_pcb"
    source.write_text(edit(REFERENCE.read_text(encoding="utf-8")), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_kicad_placement(source)


def test_import_accepts_quoted_properties_and_limits_input(tmp_path):
    source = tmp_path / "reference.kicad_pcb"
    original = REFERENCE.read_text(encoding="utf-8")
    source.write_text(original.replace('(paper "A4")', '(paper "note \"(A4)\"")', 1), encoding="utf-8-sig")
    assert load_kicad_placement(source) == reference_layout()
    source.write_bytes(b" " * (MAX_PCB_BYTES + 1))
    with pytest.raises(ValueError, match="size limit"):
        load_kicad_placement(source)
