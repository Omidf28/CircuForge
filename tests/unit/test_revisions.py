from pathlib import Path

import pytest

from circuforge.domain.revisions import compare, restore
from circuforge.domain.schematic import Pose, Schematic, WireStyle, two_stage


def test_restore_independent_part_fields():
    base = two_stage()
    source = base.edit("R1", value="470", cell=(2, 0)).place("R1", Pose(x_mm=35, y_mm=7, rotation_deg=90))
    parts = tuple(p.model_copy(update={"turns": 2}) if p.ref == "R1" else p for p in source.parts)
    source = Schematic(parts=parts, wires=source.wires)
    diff = {c.field: c for c in compare(base, source)}
    assert set(diff) == {"Value", "Cell", "Rotation", "PCB"}
    assert restore(base, source, [diff["Value"]]) == base.edit("R1", value="470")
    assert restore(base, source, [diff["Cell"]]) == base.edit("R1", cell=(2, 0))
    assert restore(base, source, [diff["Rotation"]]).parts[1].turns == 2
    assert restore(base, source, [diff["PCB"]]).parts[1].pcb == source.parts[1].pcb
    assert restore(base, source, diff.values()) == source
    with pytest.raises(ValueError, match="out of date"):
        restore(base.edit("R1", value="200"), source, [diff["Value"]])


def test_wire_identity_survives_reordering_and_reversed_pins():
    sheet = two_stage()
    wire = sheet.wires[0]
    base = sheet.layout(wire=wire, label="Absent").layout(wire=wire, lane=0)
    reverse = tuple((b, a) for a, b in reversed(sheet.wires))
    style = WireStyle(wire=wire[::-1], label="Absent", lane=0)
    source = Schematic(parts=sheet.parts[::-1], wires=reverse, styles=(style,))
    assert not compare(base, source)
    assert restore(base, source, ()) is base
    source = source.layout(wire=wire[::-1], label="Input").layout(wire=wire[::-1], lane=3)
    label, lane = compare(base, source)
    assert label.action == "Change" and lane.current == "0"
    assert restore(base, source, [label]).styles == (WireStyle(wire=wire, label="Input", lane=0),)
    assert restore(base, source, [lane]).styles == (WireStyle(wire=wire, label="Absent", lane=3),)


def test_pin_dependencies_and_removal_are_explicit():
    base = two_stage()
    full = base.layout(wire=base.wires[0], label="Input")
    small = full.remove("R1")
    for left, right in ((full, small), (small, full)):
        changes = compare(left, right)
        assert len(changes) == 4
        with pytest.raises(ValueError, match="Select both"):
            restore(left, right, changes[:1] if left == full else changes[1:2])
        assert restore(left, right, changes) == right
    assert full.styles[0].label == "Input"


def test_refuse_a_short_introduced_only_by_the_combination():
    a = Schematic().add("J", (0, 0)).add("R", (1, 0))
    left = a.connect("J1.1", "R1.1")
    right = a.connect("J1.2", "R1.1")
    selected = [c for c in compare(left, right) if c.action == "Add"]
    with pytest.raises(ValueError, match="Short"):
        restore(left, right, selected)
    assert restore(left, right, compare(left, right)) == right


def test_reject_colliding_cells_and_unrelated_bias():
    base = two_stage()
    other = base.edit("R1", cell=(2, 0)).edit("R2", cell=(1, 0))
    with pytest.raises(ValueError, match="occupied"):
        restore(base, other, [compare(base, other)[1]])
    diode = base.add("D", (0, 0)).with_bias(600)
    changes = compare(base, diode)
    with pytest.raises(ValueError, match="bias"):
        restore(base, diode, changes[:1])
    assert restore(base, diode, changes).bias_mv == 600


def test_32_part_selection_and_label_conflict():
    base = Schematic.load(Path(__file__).parents[2] / "examples/named-parallel-32.json")
    source = base.edit("R1", value="470").edit("C15", value="220n")
    source = source.layout(wire=source.wires[0], lane=5)
    chosen = [c for c in compare(base, source) if c.key != "R1"]
    result = restore(base, source, chosen)
    assert result.wires == base.wires and len(result.parts) == 32
    assert [c.key for c in compare(result, source)] == ["R1"]
    ladder = two_stage()
    old = ladder.layout(wire=ladder.wires[0], label="Input")
    new = ladder.layout(wire=ladder.wires[1], label="Input")
    with pytest.raises(ValueError, match="unique label"):
        restore(old, new, [c for c in compare(old, new) if c.source == "Input"])
