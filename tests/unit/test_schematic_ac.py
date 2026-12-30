import numpy as np
import pytest

from circuforge.domain.schematic import Schematic, two_stage
from circuforge.domain.schematic_examples import (
    diode_clamp, emitter_follower, noninverting_amp, rl_lowpass,
)
from circuforge.synthesis.kicad_board import export_schematic_board
from circuforge.simulation.metrics import Response
from circuforge.simulation.ngspice import SimulationError
from circuforge.simulation.schematic import check_response, crossings
from circuforge.synthesis.schematic_ac import branches, schematic_netlist


@pytest.mark.parametrize("ref,value", [
    ("T1", "555"), ("S1", "ON"), ("B1", "Down"), ("W1", "-1%"),
    ("W1", "101%"), ("W1", "5%\n.end"),
])
def test_flasher_rejects_unsupported_values(ref, value):
    from circuforge.domain.schematic_examples import led_flasher

    with pytest.raises(ValueError):
        led_flasher().edit(ref, value=value)


def test_only_numeric_values_and_derived_nodes_in_template():
    sheet = two_stage().edit("R1", value="2.2M").edit("C2", value="4.7u")
    text = schematic_netlist(sheet)
    assert text.splitlines()[1] == "V1 in 0 DC 0 AC 1"
    assert "R1 in N1 2200000\n" in text
    elements = {line.split()[0]: line.split()[1:] for line in text.splitlines()[2:6]}
    assert elements["C2"][:2] == ["out", "0"]
    assert float(elements["C2"][2]) == pytest.approx(4.7e-6, rel=1e-12)
    assert [line.split()[0] for line in text.splitlines() if line.startswith(".")] == [
        ".options", ".ac", ".print", ".end"]


def test_mixed_diodes_are_deduplicated_and_stay_on_their_own_pins():
    sheet = diode_clamp()
    for i, value in enumerate(("Schottky", "Red LED", "Red LED"), 2):
        ref = f"D{i}"
        sheet = sheet.add("D", (i, 3)).edit(ref, value=value)
        sheet = sheet.connect(f"{ref}.1", "J1.2").connect(f"{ref}.2", "J1.3")
    lines = schematic_netlist(sheet).splitlines()
    assert [line for line in lines if line.startswith(".model")] == [
        ".model CFSI D(IS=1e-14 N=1)", ".model CFSCH D(IS=1e-07 N=1.1)",
        ".model CFRED D(IS=1e-18 N=2)"]
    assert [line for line in lines if line.startswith("D")] == [
        "D1 out 0 CFSI", "D2 out 0 CFSCH", "D3 out 0 CFRED", "D4 out 0 CFRED"]
    assert Schematic.model_validate_json(sheet.model_dump_json()) == sheet
    assert sheet.supports_pcb


def test_semiconductor_models_and_body_connection():
    from circuforge.domain.schematic_examples import mos_switch, pnp_switch, zener_clamp
    from circuforge.simulation.transient import transient_netlist

    assert "BV=3.3 IBV=1m" in transient_netlist(zener_clamp(), "Sine")
    assert "CFPNP PNP(" in transient_netlist(pnp_switch(), "Pulse")
    for p_type, name in ((False, "NMOS"), (True, "PMOS")):
        sheet = mos_switch(p_type)
        line, = [s for s in transient_netlist(sheet, "Pulse").splitlines() if s.startswith("M1 ")]
        _, drain, gate, source, body, model, *_ = line.split()
        assert (drain, gate, source, model) == ("out", "in", body, "CF" + name)
        assert sheet.supports_pcb
        with pytest.raises(ValueError, match="Transient"):
            schematic_netlist(sheet)


@pytest.mark.parametrize("field,value", [
    ("ref", "R1\n.include x"), ("value", "1k\n.control"), ("value", "0.00001"),
    ("value", "9999999999M"), ("value", "2meg"), ("value", "3e6")])
def test_bypassed_values_rechecked(field, value):
    sheet = two_stage()
    bypass = sheet.parts[1].model_copy(update={field: value})
    with pytest.raises(ValueError):
        schematic_netlist(sheet.model_copy(update={"parts": (sheet.parts[0], bypass, *sheet.parts[2:])}))


def test_no_signal_through_ground():
    sheet = Schematic().add("J", (0, 0)).add("R", (1, 0)).add("R", (2, 0))
    sheet = sheet.connect("J1.1", "R1.1").connect("R1.2", "J1.3")
    sheet = sheet.connect("J1.2", "R2.1").connect("R2.2", "J1.3")
    with pytest.raises(ValueError, match="signal path"):
        branches(sheet)


def test_all_crossings_and_none():
    f = np.geomspace(1, 10000, 5)
    assert crossings(Response(f, np.array([.1, 2**-.5, 1., 2**-.5, .1]))) == (10., 1000.)
    assert crossings(Response(f, np.full(5, .5))) == ()
    assert len(crossings(Response(f, np.array([.1, .9, .95, .6, .4])))) == 2


def test_reject_buffered_stage_approximation():
    f = np.geomspace(1, 1e6, 20)
    with pytest.raises(SimulationError, match="nodal"):
        check_response(two_stage(), Response(f, 1 / (1 + 2j*np.pi*f*1e-4)**2))


@pytest.mark.parametrize("kind, bad", [
    ("D", "Silicon\n.end"), ("D", "Red LED\n.end"), ("D", "CFSCH"), ("D", "Schottky IS=1"),
    ("Q", "NPN BF=2"), ("U", ".include file"), ("Q", "PNP\n.end"),
    ("M", "PMOS\n.end"), ("M", "NMOS KP=1"), ("D", "Zener 5.1V BV=0"),
    ("L", "0"), ("L", "1mH"), ("L", "1e-3")])
def test_models_never_accept_spice_text(kind, bad):
    sheet = Schematic().add(kind, (0, 0))
    with pytest.raises(ValueError):
        sheet.edit(kind + "1", value=bad)
    forged = sheet.parts[0].model_copy(update={"value": bad})
    with pytest.raises(ValueError):
        schematic_netlist(sheet.model_copy(update={"parts": (forged,)}))


@pytest.mark.parametrize("value", ["1p", "101"])
def test_inductor_outside_model_range(value):
    with pytest.raises(ValueError, match="1 nH"):
        branches(rl_lowpass().edit("L1", value=value))


@pytest.mark.parametrize("factory", [diode_clamp, emitter_follower, rl_lowpass, noninverting_amp])
def test_model_sheets_roundtrip_without_guessing_packages(tmp_path, factory):
    sheet = factory()
    assert sheet.schema_version == "circuforge-models-v2"
    sheet.save(tmp_path / "drawing.json")
    assert Schematic.load(tmp_path / "drawing.json") == sheet
    if factory in (diode_clamp, emitter_follower, rl_lowpass):
        assert sheet.supports_pcb
        return
    assert not sheet.supports_pcb
    dest = tmp_path / "board.kicad_pcb"
    with pytest.raises(ValueError, match="Simulation only"):
        export_schematic_board(sheet, dest)
    assert not dest.exists()
    assert two_stage().schema_version == "circuforge-passive-v1"


@pytest.mark.parametrize("name,ref,terminals,pitch", [
    ("RL low-pass", "L1", "12", 5.08),
    ("Zener clamp", "D1", "AK", 7.62),
    ("Alternating LEDs", "D2", "AK", 2.54),
    ("NPN switch", "Q1", "CBE", 2.54),
    ("PNP switch", "Q1", "CBE", 2.54),
    ("NMOS switch", "M1", "DGS", 2.54),
    ("PMOS switch", "M1", "DGS", 2.54),
])
def test_device_board(tmp_path, name, ref, terminals, pitch):
    from circuforge.domain.board_placement import PACKAGES, courtyard
    from circuforge.domain.schematic import Pose, TERMINALS
    from circuforge.domain.schematic_examples import EXAMPLES
    from circuforge.domain.schematic_router import route_schematic, schematic_pads
    from circuforge.desktop.package_mesh import package_surfaces
    from circuforge.synthesis.fabrication import schematic_files

    sheet = EXAMPLES[name]()
    original = next(p for p in sheet.parts if p.ref == ref)
    x, y = original.position_mm
    assert "".join(TERMINALS.get(ref[0], ("1", "2"))) == terminals
    with pytest.raises(ValueError, match="outside"):
        sheet.place(ref, Pose(x_mm=1., y_mm=1.))
    for turn, (dx, dy) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
        sheet = sheet.place(ref, Pose(x_mm=x, y_mm=y, rotation_deg=turn*90))
        pads = schematic_pads(sheet)
        part = next(p for p in sheet.parts if p.ref == ref)
        model = PACKAGES[part.footprint.ref]
        assert "".join(p.net for p in model.pads) == terminals
        for i, pin in enumerate(part.pins):
            offset = (i-(len(terminals)-1)/2)*pitch
            pad = pads[pin]
            assert (pad.x_mm, pad.y_mm) == pytest.approx((x+dx*offset, y+dy*offset))
            assert pad.net == sheet.nets()[pin] and pad.drill_mm == 1
        for item in sheet.parts:
            left, top, right, bottom = courtyard(item.footprint)
            for rear in (False, True):
                for surface in package_surfaces(item.footprint, rear=rear):
                    for face in surface.faces:
                        assert all(left <= u <= right and top <= v <= bottom for u, v, z in face)
    route = route_schematic(sheet)
    dest = tmp_path / "routed.kicad_pcb"
    export_schematic_board(sheet, dest, routed=True, route=route)
    pcb = dest.read_text()
    assert model.library_id in pcb and "(segment " in pcb
    assert pcb.count("thru_hole") == sum(bool(p.drill_mm) for p in pads.values())
    files = schematic_files(sheet, route=route)
    assert model.library_id.encode() in files["BOM.csv"]
    assert b"PASS" in files["DFM.csv"]


def test_powered_amp_rail_guards_and_legacy_compatibility():
    from circuforge.domain.schematic_examples import powered_amp

    sheet = powered_amp()
    legacy = noninverting_amp()
    assert not legacy.supports_pcb
    assert next(p.pins for p in legacy.parts if p.ref == "U1") == ("U1.1", "U1.2", "U1.3")
    with pytest.raises(ValueError, match="Disconnect"):
        sheet.edit("U1", value="Op amp")
    with pytest.raises(ValueError, match="built-in"):
        sheet.edit("U1", value="Custom pinout")
    unplugged = sheet.remove(("U1.4", "J1.3")).remove(("U1.5", "P1.1"))
    assert unplugged.validate_draft() == unplugged
    with pytest.raises(ValueError, match="V−"):
        unplugged.check_connection("U1.4", "P1.1")
    with pytest.raises(ValueError, match="V−"):
        unplugged.check_connection("U1.5", "J1.3")
    with pytest.raises(ValueError, match="V−"):
        sheet.remove("P1").nets()
    with pytest.raises(ValueError, match="pins"):
        sheet.connect("U1.8", "J1.3")
    assert unplugged.remove("P1").edit("U1", value="Op amp").nets()["U1.3"] == "VOUT"


@pytest.mark.parametrize("package,span,pitch,drill", [
    ("Op amp DIP-8", 7.62, 2.54, 1.),
    ("Op amp SOIC-8", 5.4, 1.27, 0.),
])
def test_powered_amp_routing_and_fabrication(tmp_path, package, span, pitch, drill):
    from dataclasses import replace
    from circuforge.domain.pcb_revisions import validate_copper
    from circuforge.domain.schematic import Pose
    from circuforge.domain.schematic_examples import powered_amp
    from circuforge.domain.schematic_router import RoutingOptions, route_schematic, schematic_pads
    from circuforge.synthesis.fabrication import schematic_files

    sheet = powered_amp(package)
    expected = ("", "VOUT", "VIN", "GND", "", "VOUT", "N1", "")
    for angle in (0, 90, 180, 270):
        moved = sheet.place("U1", Pose(x_mm=35., y_mm=21., rotation_deg=angle))
        pads = schematic_pads(moved)
        for i, net in enumerate(expected):
            pad = pads[f"U1.{i+1}"]
            assert pad.net == net and pad.drill_mm == drill
            x = (-1 if i < 4 else 1)*span/2
            y = (-1.5, -.5, .5, 1.5, 1.5, .5, -.5, -1.5)[i]*pitch
            for _ in range(angle//90):
                x, y = -y, x
            assert (pad.x_mm, pad.y_mm) == pytest.approx((35+x, 21+y))
        if angle not in (0, 90):
            continue
        route = route_schematic(moved)
        assert {t.net for t in route.traces} == {"VIN", "VOUT", "GND", "N1"}
        assert all(v.net for v in route.vias)
        first, *others = route.traces
        invalid = replace(route, traces=(replace(first, net=""), *others))
        with pytest.raises(ValueError, match="Unknown net"):
            validate_copper(moved, RoutingOptions(), invalid)
        files = schematic_files(moved, route=route)
        assert f"U1,1,{package},CircuForge:OpAmp_".encode() in files["BOM.csv"]
        assert b"14 pads on 4 parts" in files["DFM.csv"]
        assert b"C,0.320000" in files["rc-F.SilkS.gbr"]
        assert (b"SOIC8" if not drill else b"DIP8") in files["PickPlace.csv"]
        board = tmp_path / f"amp-{angle}.kicad_pcb"
        export_schematic_board(moved, board, routed=True, route=route)
        body = board.read_text()
        assert body.count("thru_hole") == (12 if drill else 4)
        assert body.count("smd roundrect") == (2 if drill else 10)
        assert body.count("(fp_circle") == 1


def test_model_pin_order_and_feedback_guards():
    assert "D1 out 0 CFSI" in schematic_netlist(diode_clamp())
    assert "Q1 in N1 out CFNPN" in schematic_netlist(emitter_follower())
    assert "EU1gain gU1 0 in N1 100000" in schematic_netlist(noninverting_amp())
    amp = noninverting_amp().remove("R2").connect("U1.2", "U1.3")
    assert amp.nets()["U1.2"] == "VOUT"
    with pytest.raises(ValueError, match="shorted"):
        noninverting_amp().connect("U1.1", "U1.2").nets()
    with pytest.raises(ValueError, match="driver"):
        amp.add("U", (3, 0)).connect("U2.1", "J1.1").connect(
            "U2.2", "J1.3").connect("U2.3", "J1.2").nets()


def test_nonlinear_check_rejects_wrong_gain():
    with pytest.raises(SimulationError, match="nodal"):
        check_response(diode_clamp(), Response(np.array([1., 1e6]), np.ones(2)))


@pytest.mark.parametrize("invalid", [-100, 50, 1100, True, "500", "0\n.include foo"])
def test_bias_is_bounded_and_revalidated(invalid):
    with pytest.raises(ValueError):
        diode_clamp().with_bias(invalid)
    if type(invalid) is not int:
        return
    with pytest.raises(ValueError):
        schematic_netlist(diode_clamp().model_copy(update={"bias_mv": invalid}))


def test_bias_survives_edits_and_is_cleared_with_last_junction(tmp_path):
    sheet = diode_clamp().with_bias(600).edit("R1", value="2k").add("Q", (4, 0))
    changed = sheet.remove("D1").connect("J1.1", "Q1.1")
    changed.save(tmp_path / "bias.json")
    assert Schematic.load(tmp_path / "bias.json").bias_mv == 600
    assert changed.remove("Q1").bias_mv is None
    assert "V1 in 0 DC 0.6 AC 1" in schematic_netlist(diode_clamp().with_bias(600))
    with pytest.raises(ValueError, match="requires"):
        two_stage().with_bias(500)


def test_transient_safety_and_supply_conflicts():
    from circuforge.domain.schematic_examples import npn_switch
    from circuforge.simulation.transient import transient_netlist

    sheet = npn_switch()
    with pytest.raises(ValueError):
        transient_netlist(sheet, "Pulse\n.control")
    with pytest.raises(ValueError, match="Transient"):
        schematic_netlist(sheet)
    with pytest.raises(ValueError, match="supply"):
        transient_netlist(sheet.connect("P1.1", "J1.1"), "Pulse")
    with pytest.raises(ValueError):
        sheet.add("P", (4, 3))
    assert "Vrail" in transient_netlist(sheet, "Pulse")
