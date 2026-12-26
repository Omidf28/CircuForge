"""Use the KiCad netlist exporter, board reader and native schematic parity check."""

from collections import Counter
import csv
import json
from math import dist
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest

from circuforge.domain.auto_placement import auto_place
from circuforge.domain.board_placement import ManualCopper, Track
from circuforge.domain.manual_routing import snapshot
from circuforge.domain.board_outline import edges, l_shape, rounded
from circuforge.domain.board_placement import (
    BoardLayout, BoardSize, Keepout, MountingHole, Placement, load_layout, reference_layout, save_layout,
)
from circuforge.domain.rc_router import route_layout
from circuforge.domain.routing_rules import DEFAULT_RULES, PROFILES
from circuforge.domain.smart_routing import suggest
from circuforge.domain.shove import optimize, shove
from circuforge.synthesis.kicad_board import export_reference_board, reference_pad_uuid
from circuforge.synthesis.fabrication import export_fabrication
from circuforge.synthesis.kicad_placement import load_kicad_placement

pytestmark = pytest.mark.integration
_ROOT = Path(__file__).resolve().parents[2]
_EXPORT = runpy.run_path(str(_ROOT / "scripts/kicad_reference_project.py"))["main"]
_VERIFY = runpy.run_path(str(_ROOT / "scripts/kicad_reference_rc.py"))["verify_schematic"]
_REGISTRY = _ROOT / "examples/passive-registry-v1.json"


@pytest.fixture(scope="module")
def cli():
    executable = shutil.which(os.environ.get("CIRCUFORGE_KICAD_CLI", "kicad-cli"))
    if executable is None:
        pytest.skip("kicad-cli unavailable")
    return executable


def _parity(cli, work):
    env = {**os.environ, "KICAD_CONFIG_HOME": str(work / "settings"), "LC_ALL": "C", "LANGUAGE": "en"}
    command = [cli, "pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json",
               "--output", "parity.json", "rc-lowpass.kicad_pcb"]
    result = subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=30, check=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    report = json.loads((work / "parity.json").read_text(encoding="utf-8"))
    # KiCad can return zero when it could not load the schematic for parity.
    # Require the emitted parity count as well as a report with a matching count.
    count = re.search(r"Found (\d+) schematic parity issues", result.stdout)
    assert count is not None, result.stdout + result.stderr
    assert int(count[1]) == len(report["schematic_parity"])
    return report


@pytest.mark.parametrize("scenario", ["reference", "rotated", "wrong-pad-net", "wrong-value"])
def test_linked_project_under_native_kicad(cli, tmp_path, scenario):
    pcbnew = pytest.importorskip("pcbnew")
    archive = tmp_path / "editable RC project.zip"
    work = tmp_path / "project with spaces"
    work.mkdir()
    layout = reference_layout()
    args = ["--registry", str(_REGISTRY), "--output", str(archive)]
    if scenario == "rotated":
        saved = tmp_path / "rotated layout.json"
        layout = layout.place(Placement(ref="J1", x_mm=9.125, y_mm=11.25, rotation_deg=90))
        save_layout(layout, saved)
        args += ["--layout", str(saved)]
    assert _EXPORT(args) == 0
    with ZipFile(archive) as bundle:
        for suffix in ("pro", "sch", "pcb"):
            name = f"rc-lowpass.kicad_{suffix}"
            (work / name).write_bytes(bundle.read(name))

    schematic, board_path = (work / f"rc-lowpass.kicad_{suffix}" for suffix in ("sch", "pcb"))
    expected = _VERIFY(schematic, cli)
    assert expected["status"] == "passed"
    xml = ElementTree.fromstring(expected["netlist_xml"])
    components = {comp.get("ref"): comp for comp in xml.findall("./components/comp")}
    board = pcbnew.LoadBoard(str(board_path))
    assert board is not None and board.GetCopperLayerCount() == 2
    assert not list(board.GetTracks()) and not list(board.Zones())
    footprints = {fp.GetReference(): fp for fp in board.GetFootprints()}
    assert footprints.keys() == components.keys()
    pads = {}
    for part in layout.placements:
        fp = footprints[part.ref]
        comp = components[part.ref]
        assert fp.GetPath().AsString() == "/" + comp.findtext("tstamps")
        lib_id = fp.GetFPID()
        assert f"{lib_id.GetLibNickname()}:{lib_id.GetLibItemName()}" == comp.findtext("footprint")
        assert fp.GetValue() == comp.findtext("value")
        assert (pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)) == (part.x_mm, part.y_mm)
        assert fp.GetOrientationDegrees() % 360 == -part.rotation_deg % 360
        for pad in fp.Pads():
            net = pad.GetNetname()
            assert net.startswith("/")
            pads.setdefault(net[1:], []).append(f"{part.ref}.{pad.GetNumber()}")
    assert {net: sorted(pins) for net, pins in pads.items()} == expected["actual_nets"]

    if scenario == "wrong-pad-net":
        original = board_path.read_text(encoding="utf-8")
        pad_net = '(net 2 "/VOUT") (uuid'
        assert pad_net in original
        board_path.write_text(original.replace(pad_net, '(net 3 "/GND") (uuid', 1), encoding="utf-8")
    if scenario == "wrong-value":
        original = schematic.read_text(encoding="utf-8")
        assert original.count('(property "Value" "1k"') == 1
        schematic.write_text(original.replace('(property "Value" "1k"', '(property "Value" "2k"'),
                             encoding="utf-8")

    report = _parity(cli, work)
    assert len(report["unconnected_items"]) == 4 or scenario == "wrong-pad-net"
    issues = report["schematic_parity"]
    saved_report = None
    if scenario in ("reference", "rotated"):
        assert not issues
        assert all(item["type"] == "lib_footprint_issues" for item in report["violations"])
        assert pcbnew.SaveBoard(str(board_path), board)
        reopened = pcbnew.LoadBoard(str(board_path))
        after = {fp.GetReference(): fp.GetPath().AsString() for fp in reopened.GetFootprints()}
        assert after == {ref: "/" + comp.findtext("tstamps") for ref, comp in components.items()}
        saved_report = _parity(cli, work)
        assert not saved_report["schematic_parity"]
        assert len(saved_report["unconnected_items"]) == 4
        assert not list(reopened.GetTracks()) and not list(reopened.Zones())
    else:
        expected_rule = "net_conflict" if scenario == "wrong-pad-net" else "footprint_symbol_mismatch"
        assert {issue["type"] for issue in issues} == {expected_rule}
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        destination = Path(evidence)
        (destination / f"project-{scenario}-parity.json").write_text(json.dumps(report, indent=2) + "\n",
                                                                    encoding="utf-8")
        if saved_report is not None:
            (destination / f"project-{scenario}-resaved-parity.json").write_bytes((work / "parity.json").read_bytes())
        if scenario == "reference":
            shutil.copyfile(archive, destination / "rc-lowpass-kicad-project.zip")


def _check_angles(board, layer):
    diagonals = 0
    for track in board.GetTracks():
        if track.GetClass() != "PCB_TRACK" or track.GetLayer() != layer:
            continue
        start, end = track.GetStart(), track.GetEnd()
        dx, dy = abs(start.x - end.x), abs(start.y - end.y)
        assert (dx or dy) and (not dx or not dy or dx == dy)
        diagonals += dx == dy
    assert diagonals > 0


@pytest.mark.parametrize("ref,x,y,angle", [
    ("J1", 12.25, 11.5, 90),
    ("R1", 18, 8, 180),
    ("C1", 4, 19, 270),
    ("J1", 9.125, 11.25, 90),
])
def test_rerouted_project_under_native_kicad(cli, tmp_path, ref, x, y, angle):
    layout = reference_layout().place(Placement(ref=ref, x_mm=x, y_mm=y, rotation_deg=angle))
    _verify_reroute(cli, tmp_path, layout, f"rerouted-{ref}-{x}")


@pytest.mark.parametrize("width,height", [(32, 20), (50, 32.5), (70, 45)])
def test_resized_board_under_native_kicad(cli, tmp_path, width, height):
    layout = reference_layout().resized(BoardSize(width_mm=width, height_mm=height), scale_centres=True)
    _verify_reroute(cli, tmp_path, layout, f"rerouted-size-{width}x{height}")


@pytest.mark.parametrize("width,height", [(40, 25), (32, 20), (70, 45)])
def test_auto_placement_under_native_kicad(cli, tmp_path, width, height):
    original = reference_layout().resized(BoardSize(width_mm=width, height_mm=height), scale_centres=True)
    result = auto_place(original)
    assert result.changed and result.after_mm < result.before_mm
    _verify_reroute(cli, tmp_path, result.layout, f"rerouted-auto-{width}x{height}", result.after_mm)


@pytest.mark.parametrize("locked", [
    ("J1",), ("R1",), ("C1",), ("J1", "R1"), ("J1", "C1"), ("R1", "C1"),
])
def test_locked_placement_under_native_kicad(cli, tmp_path, locked):
    original = reference_layout().with_locks(locked)
    result = auto_place(original)
    assert result.changed and result.after_mm < result.before_mm
    assert all(p in result.layout.placements for p in original.placements if p.ref in locked)
    _verify_reroute(cli, tmp_path, result.layout, "rerouted-lock-" + "-".join(locked), result.after_mm)


@pytest.mark.parametrize("name,points", [
    ("rounded", rounded(40, 25, 4)),
    ("l", l_shape(40, 25, 10, 8)),
    ("notch", ((0, 0), (11, 0), (11, 11), (14, 11), (14, 0), (40, 0), (40, 25), (0, 25))),
])
def test_outline_under_native_kicad(cli, tmp_path, name, points):
    pcbnew = pytest.importorskip("pcbnew")
    layout = reference_layout().resized(BoardSize(width_mm=40, height_mm=25, vertices=points))
    path = tmp_path / "shape.kicad_pcb"
    export_reference_board(layout, path)
    board = pcbnew.LoadBoard(str(path))
    assert pcbnew.SaveBoard(str(path), board)
    assert load_kicad_placement(path) == layout
    _verify_reroute(cli, tmp_path, layout, f"rerouted-outline-{name}")


def test_manual_copper_under_native_kicad(cli, tmp_path):
    board = reference_layout()
    previous = snapshot(route_layout(board)).without("VIN")
    points = ((7, 9), (9, 7), (16.09, 7), (18.0875, 9))
    tracks = tuple(Track(net="VIN", start=a, end=b) for a, b in zip(points, points[1:]))
    edited = board.with_copper(ManualCopper(tracks=previous.tracks + tracks))
    _verify_reroute(cli, tmp_path, edited, "rerouted-manual")


@pytest.mark.parametrize("example", ["detour", "vias"])
def test_smart_copper_under_native_kicad(cli, tmp_path, example):
    board = reference_layout()
    if example == "detour":
        net, points = "VIN", [(7, 9), (18.0875, 9)]
        board = board.with_keepouts((Keepout(left=12, top=7, right=14, bottom=10),))
    else:
        net, points = "GND", [(26, 15.95), (23, 18), (11, 18), (7, 14.08)]
    draft = snapshot(route_layout(reference_layout())).without(net)
    for i, (a, b) in enumerate(zip(points, points[1:])):
        layer = "B.Cu" if i % 2 else "F.Cu"
        path = suggest(board, draft, DEFAULT_RULES, net, layer, a, b)
        assert path and (example != "detour" or len(path) > 2)
        tracks = tuple(Track(net=net, layer=layer, start=p, end=q) for p, q in zip(path, path[1:]))
        vias = draft.vias + (((net, b),) if b != points[-1] else ())
        draft = ManualCopper(tracks=draft.tracks + tracks, vias=vias)
    _verify_reroute(cli, tmp_path, board.with_copper(draft), "rerouted-smart-" + example)


@pytest.mark.parametrize("name", ["chain", "optimized"])
def test_chain_under_native_kicad(cli, tmp_path, name):
    board = load_layout(_ROOT / "examples/rc-chain.json")
    if name == "optimized":
        board = board.with_copper(optimize(board, board.copper, DEFAULT_RULES))
    _verify_reroute(cli, tmp_path, board, "rerouted-" + name)


def test_shove_under_native_kicad(cli, tmp_path):
    board = reference_layout()
    draft = snapshot(route_layout(board)).without("VIN")
    points = [(7, 9), (12, 11.4), (18.0875, 9)]
    for a, b in zip(points, points[1:]):
        draft = shove(board, draft, (Track(net="VIN", start=a, end=b),), DEFAULT_RULES)
        assert draft is not None
    _verify_reroute(cli, tmp_path, board.with_copper(draft), "rerouted-shove")


def test_manual_via_under_native_kicad(cli, tmp_path):
    board = reference_layout()
    previous = snapshot(route_layout(board)).without("GND")
    centre = (23, 18)
    front = Track(net="GND", start=(26, 15.95), end=centre)
    rear = Track(net="GND", start=centre, end=(7, 14.08), layer="B.Cu")
    edited = board.with_copper(ManualCopper(tracks=previous.tracks + (front, rear), via=("GND", centre)))
    _verify_reroute(cli, tmp_path, edited, "rerouted-manual-via")


def _drills(text):
    tools = {}
    for line in text.splitlines():
        if line.startswith("T"):
            if "C" in line:
                tool, diameter = line.split("C")
                tools[tool] = float(diameter)
            else:
                selected = tools[line]
        if line.startswith("X"):
            x, y = line[1:].split("Y")
            yield float(x), -float(y), selected


@pytest.mark.parametrize("name", ["compact", "rotated"])
def test_custom_fabrication_matches_native_board(tmp_path, name):
    from circuforge.domain.gerber import open_artwork
    from circuforge.domain.schematic import Schematic, Pose, two_stage
    from circuforge.domain.schematic_router import RoutingOptions
    from circuforge.synthesis.kicad_board import export_schematic_board
    from circuforge.synthesis.fabrication import export_schematic_fabrication

    pcbnew = pytest.importorskip("pcbnew")
    sheet = Schematic.load(_ROOT / "examples/passive-placement.json")
    if name == "rotated":
        sheet = two_stage().place("R2", Pose(x_mm=42.125, y_mm=21.25, rotation_deg=90))
        sheet = sheet.edit("R2", value="4.7k").edit("C2", value="47n")
    options = RoutingOptions(ground_plane=True, stitch=True, current_ma=500)
    pcb = tmp_path / "sheet.kicad_pcb"
    export_schematic_board(sheet, pcb, routed=True, options=options)
    board = pcbnew.LoadBoard(str(pcb))
    archive = tmp_path / f"sheet-fabrication-{name}.zip"
    export_schematic_fabrication(sheet, archive, options=options)
    films = open_artwork(archive)
    assert len(films) == 7
    holes = []
    with ZipFile(archive) as z:
        bom = {r["Reference"]: r["Value"] for r in csv.DictReader(z.read("BOM.csv").decode().splitlines())}
        positions = {r["Reference"]: r for r in csv.DictReader(z.read("PickPlace.csv").decode().splitlines())}
        assert bom == {p.GetReference(): p.GetValue() for p in board.GetFootprints()}
        assert positions.keys() == bom.keys()
        for fp in board.GetFootprints():
            row = positions[fp.GetReference()]
            pads = list(fp.Pads())
            assert float(row["X_mm"]) == pytest.approx(sum(p.GetPosition().x for p in pads)/len(pads)/1e6)
            assert float(row["Y_mm"]) == pytest.approx(-sum(p.GetPosition().y for p in pads)/len(pads)/1e6)
            assert int(row["Rotation_CCW_deg"]) == fp.GetOrientationDegrees() % 360
            for p in pads:
                if p.GetDrillSize().x:
                    holes.append((p.GetPosition().x, p.GetPosition().y, p.GetDrillSize().x))
        expected = Counter()
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                holes.append((t.GetPosition().x, t.GetPosition().y, t.GetDrillValue()))
            else:
                a, b = t.GetStart(), t.GetEnd()
                expected[board.GetLayerName(t.GetLayer()), (a.x, a.y, b.x, b.y), t.GetWidth()] += 1
        actual = Counter((layer, tuple(round(v*1e6) for v in m.bounds), round(m.width*1e6))
                         for layer in ("F.Cu", "B.Cu") for m in films[f"rc-{layer}.gbr"] if m.shape == "line")
        assert actual == expected
        assert Counter(tuple(round(v*1e6) for v in hit) for hit in _drills(
            z.read("rc-PTH.drl").decode())) == Counter(holes)
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        shutil.copyfile(archive, Path(evidence) / archive.name)


@pytest.mark.parametrize("name", ["default", "plane", "mechanical", "rotated"])
def test_fabrication_matches_native_board(cli, tmp_path, name):
    pcbnew = pytest.importorskip("pcbnew")
    layout = reference_layout()
    if name == "plane":
        layout = load_layout(_ROOT / "examples/rc-ground-plane.json")
    elif name == "mechanical":
        layout = layout.with_holes((MountingHole(x_mm=36, y_mm=21, diameter_mm=2.2),))
    elif name == "rotated":
        layout = layout.place(Placement(ref="J1", x_mm=12.25, y_mm=11.5, rotation_deg=90))
    pcb = tmp_path / "board.kicad_pcb"
    export_reference_board(layout, pcb, routed=True)
    board = pcbnew.LoadBoard(str(pcb))
    archive = tmp_path / f"rerouted-fabrication-{name}.zip"
    export_fabrication(layout, archive)
    holes = {"PTH": [], "NPTH": []}
    parts = {}
    for fp in board.GetFootprints():
        if fp.GetReference() in ("R1", "J1", "C1"):
            parts[fp.GetReference()] = fp.GetValue()
        for pad in fp.Pads():
            if pad.GetDrillSize().x:
                kind = "NPTH" if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else "PTH"
                p = pad.GetPosition()
                holes[kind].append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), pcbnew.ToMM(pad.GetDrillSize().x)))
    with ZipFile(archive) as z:
        rows = csv.DictReader(z.read("BOM.csv").decode().splitlines())
        assert {row["Reference"]: row["Value"] for row in rows} == parts
        placements = {r["Reference"]: r for r in csv.DictReader(z.read("PickPlace.csv").decode().splitlines())}
        assert placements.keys() == parts.keys()
        for fp in board.GetFootprints():
            if fp.GetReference() not in placements:
                continue
            row = placements[fp.GetReference()]
            points = [p.GetPosition() for p in fp.Pads()]
            assert float(row["X_mm"]) == pytest.approx(sum(pcbnew.ToMM(p.x) for p in points)/len(points))
            assert float(row["Y_mm"]) == pytest.approx(-sum(pcbnew.ToMM(p.y) for p in points)/len(points))
            assert float(row["Rotation_CCW_deg"]) == fp.GetOrientationDegrees() % 360
        checks = list(csv.DictReader(z.read("DFM.csv").decode().splitlines()))
        assert len(checks) >= 9 and all(row["Status"] == "PASS" for row in checks)
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                p = t.GetPosition()
                holes["PTH"].append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), pcbnew.ToMM(t.GetDrillValue())))
            else:
                layer = board.GetLayerName(t.GetLayer())
                a, b = t.GetStart(), t.GetEnd()
                assert f"X{a.x}Y{-a.y}D02*\nX{b.x}Y{-b.y}D01*" in z.read(f"rc-{layer}.gbr").decode()
        for kind, expected in holes.items():
            path = f"rc-{kind}.drl"
            if expected:
                assert Counter(_drills(z.read(path).decode())) == Counter(expected)
            else:
                assert path not in z.namelist()
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        shutil.copyfile(archive, Path(evidence) / archive.name)


def test_mounting_holes_under_native_kicad(cli, tmp_path):
    pcbnew = pytest.importorskip("pcbnew")
    layout = reference_layout().with_holes((
        MountingHole(x_mm=13, y_mm=10, diameter_mm=3.2),
        MountingHole(x_mm=36, y_mm=21, diameter_mm=2.2),
    ))
    path = tmp_path / "mechanical.kicad_pcb"
    export_reference_board(layout, path)
    board = pcbnew.LoadBoard(str(path))
    assert pcbnew.SaveBoard(str(path), board)
    assert load_kicad_placement(path) == layout
    _verify_reroute(cli, tmp_path, layout, "rerouted-holes")


def test_keepout_under_native_kicad(cli, tmp_path):
    area = Keepout(left=12, top=7, right=14, bottom=13)
    _verify_reroute(cli, tmp_path, reference_layout().with_keepouts((area,)), "rerouted-keepout")


def test_unrouted_keepout_import_after_native_save(tmp_path):
    pcbnew = pytest.importorskip("pcbnew")
    layout = reference_layout().with_keepouts((Keepout(left=12, top=7, right=14, bottom=13),))
    path = tmp_path / "unrouted.kicad_pcb"
    export_reference_board(layout, path)
    board = pcbnew.LoadBoard(str(path))
    assert pcbnew.SaveBoard(str(path), board)
    assert load_kicad_placement(path) == layout


@pytest.mark.parametrize("sample", ["default", "vias"])
def test_ground_plane_under_native_kicad(cli, tmp_path, sample):
    board = reference_layout() if sample == "default" else load_layout(_ROOT / "examples/rc-smart-vias.json")
    _verify_reroute(cli, tmp_path, board.with_ground_plane(True), f"rerouted-plane-{sample}")


def _verify_reroute(cli, tmp_path, layout, stem, expected_length=None):
    pcbnew = pytest.importorskip("pcbnew")
    saved = tmp_path / "edited.json"
    save_layout(layout, saved)
    archive = tmp_path / f"{stem}.zip"
    args = ["--registry", str(_REGISTRY), "--layout", str(saved), "--output", str(archive)]
    reference = tmp_path / "reference.zip"
    if layout == reference_layout().with_ground_plane(True):
        assert _EXPORT([*args[:-1], str(reference), "--routed-reference"]) == 0
    else:
        assert _EXPORT([*args, "--routed-reference"]) == 2 and not archive.exists()
    assert _EXPORT([*args, "--autoroute"]) == 0
    if reference.exists():
        assert reference.read_bytes() == archive.read_bytes()
    with ZipFile(archive) as bundle:
        for suffix in ("pro", "sch", "pcb"):
            name = f"rc-lowpass.kicad_{suffix}"
            (tmp_path / name).write_bytes(bundle.read(name))
    board_path = tmp_path / "rc-lowpass.kicad_pcb"
    for stage in ("generated", "resaved"):
        board = pcbnew.LoadBoard(str(board_path))
        if layout.ground_plane:
            zone, = [z for z in board.Zones() if not z.GetIsRuleArea()]
            assert zone.GetNetname() == "/GND" and zone.GetLayer() == pcbnew.B_Cu
            assert zone.GetFilledPolysList(pcbnew.B_Cu).OutlineCount() == 1
        if layout.keepouts:
            zone, = [z for z in board.Zones() if z.GetIsRuleArea()]
            assert zone.GetIsRuleArea() and zone.GetDoNotAllowTracks() and zone.GetDoNotAllowVias()
            assert zone.GetDoNotAllowFootprints() and zone.GetDoNotAllowPads()
            assert zone.IsOnLayer(pcbnew.F_Cu) and zone.IsOnLayer(pcbnew.B_Cu)
        if layout.size.vertices:
            expected = {frozenset(pair) for pair in edges(layout.size.vertices)}
            actual = []
            for line in board.GetDrawings():
                assert line.GetLayer() == pcbnew.Edge_Cuts
                actual.append(frozenset((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))
                                        for p in (line.GetStart(), line.GetEnd())))
            assert len(actual) == len(expected) and set(actual) == expected
        else:
            outline, = board.GetDrawings()
            assert outline.GetLayer() == pcbnew.Edge_Cuts
            end = outline.GetEnd()
            assert (pcbnew.ToMM(end.x), pcbnew.ToMM(end.y)) == (layout.size.width_mm, layout.size.height_mm)
        footprints = {fp.GetReference(): fp for fp in board.GetFootprints()}
        for i, hole in enumerate(layout.holes, 1):
            pad, = footprints[f"H{i}"].Pads()
            assert pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH and not pad.GetNetname()
            assert pad.GetDrillSize().x == pad.GetDrillSize().y == pcbnew.FromMM(hole.diameter_mm)
            assert (pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)) == (hole.x_mm, hole.y_mm)
        for part in layout.placements:
            footprint = footprints[part.ref]
            pos = footprint.GetPosition()
            assert (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)) == (part.x_mm, part.y_mm)
            assert footprint.GetOrientationDegrees() % 360 == -part.rotation_deg % 360
        assert {t.GetNetname() for t in board.GetTracks()} == {"/VIN", "/VOUT", "/GND"}
        if layout.copper is not None:
            expected = Counter((t.net, t.layer, frozenset((t.start, t.end))) for t in layout.copper.tracks)
            actual = Counter((t.GetNetname().removeprefix("/"), board.GetLayerName(t.GetLayer()),
                              frozenset((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))
                                        for p in (t.GetStart(), t.GetEnd())))
                             for t in board.GetTracks() if t.GetClass() == "PCB_TRACK")
            assert actual == expected
            vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
            actual_vias = Counter()
            for via in vias:
                pos = via.GetPosition()
                actual_vias[via.GetNetname()[1:], (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y))] += 1
                assert via.GetWidth() == pcbnew.FromMM(.8) and via.GetDrillValue() == pcbnew.FromMM(.4)
            assert actual_vias == Counter(layout.copper.vias)
        for track in board.GetTracks():
            if layout.copper is not None and track.GetClass() == "PCB_VIA":
                continue
            assert track.GetClass() == "PCB_TRACK"
            if layout.copper is None:
                assert track.GetLayer() == pcbnew.F_Cu
            assert track.GetWidth() == pcbnew.FromMM(0.25)
        if layout.copper is None:
            _check_angles(board, pcbnew.F_Cu)
        if expected_length is not None:
            total = sum(dist((t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y))
                        for t in board.GetTracks())
            assert total / pcbnew.FromMM(1) == pytest.approx(expected_length)
        report = _parity(cli, tmp_path)
        if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
            destination = Path(evidence)
            shutil.copyfile(tmp_path / "parity.json", destination / f"{stem}-{stage}.json")
            if stage == "generated":
                shutil.copyfile(archive, destination / archive.name)
        assert not report["unconnected_items"] and not report["schematic_parity"]
        assert all(item["type"] == "lib_footprint_issues" and item["severity"] == "warning"
                   for item in report["violations"]), [(v["type"], v["description"]) for v in report["violations"]]
        if stage == "generated":
            if layout.ground_plane:
                board.BuildConnectivity()
                pcbnew.ZONE_FILLER(board).Fill(board.Zones())
            assert pcbnew.SaveBoard(str(board_path), board)


@pytest.mark.parametrize("rx,ry,rotation,cx", [(4, 10, 0, 7), (3, 12, 270, 8)])
def test_rc_via_fallback_under_native_kicad(cli, tmp_path, rx, ry, rotation, cx):
    pcbnew = pytest.importorskip("pcbnew")
    layout = BoardLayout(placements=(
        Placement(ref="J1", x_mm=2, y_mm=2),
        Placement(ref="R1", x_mm=rx, y_mm=ry, rotation_deg=rotation),
        Placement(ref="C1", x_mm=cx, y_mm=1.5, rotation_deg=180),
    ))
    assert route_layout(layout, allow_via=False).error
    via, = route_layout(layout).vias
    stem = f"rerouted-via-{rx}"
    archive = tmp_path / f"{stem}.zip"
    saved = tmp_path / f"{stem}.json"
    save_layout(layout, saved)
    assert _EXPORT(["--registry", str(_REGISTRY), "--layout", str(saved),
                    "--autoroute", "--output", str(archive)]) == 0
    with ZipFile(archive) as bundle:
        for suffix in ("pro", "sch", "pcb"):
            name = f"rc-lowpass.kicad_{suffix}"
            (tmp_path / name).write_bytes(bundle.read(name))
    path = tmp_path / "rc-lowpass.kicad_pcb"
    original = path.read_text(encoding="utf-8")

    def check(stage, opens):
        report = _parity(cli, tmp_path)
        if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
            destination = Path(evidence)
            shutil.copyfile(tmp_path / "parity.json", destination / f"{stem}-{stage}.json")
            if stage == "generated":
                for source in (archive, saved):
                    shutil.copyfile(source, destination / source.name)
        assert not report["schematic_parity"]
        assert len(report["unconnected_items"]) == opens, report["unconnected_items"]
        if not opens:
            assert all(item["type"] == "lib_footprint_issues" and item["severity"] == "warning"
                       for item in report["violations"]), report["violations"]

    for stage in ("generated", "resaved"):
        board = pcbnew.LoadBoard(str(path))
        tracks = list(board.GetTracks())
        hole, = (t for t in tracks if t.GetClass() == "PCB_VIA")
        assert hole.GetNetname() == "/GND"
        assert hole.GetWidth() == pcbnew.FromMM(.8) and hole.GetDrillValue() == pcbnew.FromMM(.4)
        pos = hole.GetPosition()
        assert (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)) == via.centre
        assert {t.GetLayer() for t in tracks if t.GetClass() == "PCB_TRACK"
                and t.GetNetname() == "/GND"} == {pcbnew.F_Cu, pcbnew.B_Cu}
        _check_angles(board, pcbnew.F_Cu)
        _check_angles(board, pcbnew.B_Cu)
        check(stage, 0)
        if stage == "generated":
            assert pcbnew.SaveBoard(str(path), board)
    line, = (line for line in original.splitlines(keepends=True) if "(via " in line)
    path.write_text(original.replace(line, "", 1), encoding="utf-8")
    check("without-via", 1)


@pytest.mark.parametrize("mode,width,clearance,diameter", [
    ("front", .5, .4, .8), ("via", .2, .25, 1.2),
])
def test_custom_routing_settings_under_native_kicad(cli, tmp_path, mode, width, clearance, diameter):
    pcbnew = pytest.importorskip("pcbnew")
    stem = f"rerouted-settings-{mode}"
    archive = tmp_path / f"{stem}.zip"
    args = ["--registry", str(_REGISTRY), "--autoroute", "--width-mm", str(width),
            "--clearance-mm", str(clearance), "--via-mm", str(diameter), "--output", str(archive)]
    if mode == "via":
        saved = tmp_path / "placement.json"
        save_layout(BoardLayout(placements=(
            Placement(ref="J1", x_mm=2, y_mm=2),
            Placement(ref="R1", x_mm=4, y_mm=10),
            Placement(ref="C1", x_mm=7, y_mm=1.5, rotation_deg=180),
        )), saved)
        args += ["--layout", str(saved)]
        assert _EXPORT([*args, "--front-only"]) == 2 and not archive.exists()
    else:
        args.append("--front-only")
    assert _EXPORT(args) == 0
    profile = "Narrow with via" if mode == "via" else "Wide front only"
    layout = load_layout(saved) if mode == "via" else reference_layout()
    document = tmp_path / f"{stem}-layout.json"
    save_layout(layout, document, rules=PROFILES[profile])
    replay = tmp_path / "reopened.zip"
    assert _EXPORT(["--registry", str(_REGISTRY), "--layout", str(document),
                    "--autoroute", "--output", str(replay)]) == 0
    assert replay.read_bytes() == archive.read_bytes()
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        shutil.copyfile(document, Path(evidence) / document.name)
    with ZipFile(archive) as bundle:
        for suffix in ("pro", "sch", "pcb"):
            name = f"rc-lowpass.kicad_{suffix}"
            (tmp_path / name).write_bytes(bundle.read(name))
    path = tmp_path / "rc-lowpass.kicad_pcb"
    descriptor = tmp_path / "rc-lowpass.kicad_pro"
    project = json.loads(descriptor.read_bytes())
    settings, = project["net_settings"]["classes"]
    assert settings["clearance"] == clearance
    for stage in ("generated", "resaved"):
        board = pcbnew.LoadBoard(str(path))
        tracks = list(board.GetTracks())
        lines = [t for t in tracks if t.GetClass() == "PCB_TRACK"]
        holes = [t for t in tracks if t.GetClass() == "PCB_VIA"]
        assert lines and all(t.GetWidth() == pcbnew.FromMM(width) for t in lines)
        if mode == "via":
            hole, = holes
            assert hole.GetWidth() == pcbnew.FromMM(diameter)
            assert hole.GetDrillValue() == pcbnew.FromMM(.4)
            assert {t.GetLayer() for t in lines} == {pcbnew.F_Cu, pcbnew.B_Cu}
        else:
            assert not holes and all(t.GetLayer() == pcbnew.F_Cu for t in lines)
        report = _parity(cli, tmp_path)
        if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
            destination = Path(evidence)
            shutil.copyfile(tmp_path / "parity.json", destination / f"{stem}-{stage}.json")
            if stage == "generated":
                shutil.copyfile(archive, destination / archive.name)
        assert not report["unconnected_items"] and not report["schematic_parity"]
        assert all(item["type"] == "lib_footprint_issues" and item["severity"] == "warning"
                   for item in report["violations"]), report["violations"]
        if stage == "generated":
            assert pcbnew.SaveBoard(str(path), board)
    # Prove the native checker reads the project clearance by tightening a test copy.
    settings["clearance"] = 1.0
    descriptor.write_text(json.dumps(project), encoding="utf-8")
    strict = _parity(cli, tmp_path)
    assert any(item["type"] == "clearance" for item in strict["violations"])
    if evidence:
        shutil.copyfile(tmp_path / "parity.json", Path(evidence) / f"{stem}-strict.json")


def test_routed_reference_closes_all_connections_and_detects_a_removed_track(cli, tmp_path):
    pcbnew = pytest.importorskip("pcbnew")
    archive = tmp_path / "Routed reference.zip"
    assert _EXPORT(["--registry", str(_REGISTRY), "--routed-reference", "--output", str(archive)]) == 0
    with ZipFile(archive) as bundle:
        for suffix in ("pro", "sch", "pcb"):
            name = f"rc-lowpass.kicad_{suffix}"
            (tmp_path / name).write_bytes(bundle.read(name))
    board_path = tmp_path / "rc-lowpass.kicad_pcb"
    generated = board_path.read_text(encoding="utf-8")
    reports = {}

    def check_routed_report(label, expected_opens):
        report = _parity(cli, tmp_path)
        assert not report["schematic_parity"]
        assert len(report["unconnected_items"]) == expected_opens
        assert all(item["type"] == "lib_footprint_issues" and item["severity"] == "warning"
                   for item in report["violations"])
        reports[label] = (tmp_path / "parity.json").read_bytes()
        return report

    def check_tracks(board):
        tracks = list(board.GetTracks())
        assert board.GetCopperLayerCount() == 2 and not list(board.Zones())
        assert Counter(track.GetNetname() for track in tracks) == {"/VIN": 1, "/VOUT": 4, "/GND": 2}
        assert all(track.GetClass() == "PCB_TRACK" and track.GetLayer() == pcbnew.F_Cu
                   and track.GetWidth() == pcbnew.FromMM(0.25) for track in tracks)
        for track in tracks:
            start, end = track.GetStart(), track.GetEnd()
            dx, dy = abs(end.x - start.x), abs(end.y - start.y)
            assert (dx or dy) and (not dx or not dy or dx == dy)
    check_routed_report("routed", expected_opens=0)
    board = pcbnew.LoadBoard(str(board_path))
    check_tracks(board)
    assert pcbnew.SaveBoard(str(board_path), board)
    reopened = pcbnew.LoadBoard(str(board_path))
    check_tracks(reopened)
    check_routed_report("routed-resaved", expected_opens=0)

    vin, = (line for line in generated.splitlines(keepends=True) if "(segment " in line and "(net 1)" in line)
    board_path.write_text(generated.replace(vin, "", 1), encoding="utf-8")
    broken = check_routed_report("routed-without-vin", expected_opens=1)
    missing, = broken["unconnected_items"]
    assert {item["uuid"] for item in missing["items"]} == {reference_pad_uuid("J1", 1), reference_pad_uuid("R1", 1)}
    if evidence := os.environ.get("CIRCUFORGE_KICAD_EVIDENCE"):
        destination = Path(evidence)
        shutil.copyfile(archive, destination / "rc-lowpass-routed-project.zip")
        for label, report in reports.items():
            (destination / f"project-{label}-parity.json").write_bytes(report)
