"""Package the reference RC schematic and PCB as a linked KiCad project."""

from importlib.resources import files
from io import BytesIO
import json
from pathlib import Path
from stat import S_IFMT, S_IFREG
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo
from zlib import error as ZlibError

from circuforge.artifacts import require_new_path, write_new_bytes
from circuforge.domain.board_placement import BoardLayout
from circuforge.domain.board_routing import DEFAULT_RULES, RoutingRules, Via
from circuforge.domain.component_registry import PassiveRegistry
from circuforge.synthesis.kicad_board import export_reference_board
from circuforge.synthesis.kicad_placement import MAX_PCB_BYTES, load_kicad_placement, read_kicad_placement
from circuforge.synthesis.kicad_rc import export_reference_rc

_NAME = "rc-lowpass"
_BOARD = f"{_NAME}.kicad_pcb"
_SCHEMATIC = f"{_NAME}.kicad_sch"
_PROJECT = f"{_NAME}.kicad_pro"
_PROJECT_MEMBERS = {_BOARD, _SCHEMATIC, _PROJECT}
_MAX_PROJECT_ZIP_BYTES = 4 * MAX_PCB_BYTES


def load_kicad_project_placement(source: Path) -> BoardLayout:
    """Load placement from a standalone PCB or the CircuForge project ZIP."""
    if source.suffix.lower() != ".zip":
        return load_kicad_placement(source)
    if not source.is_file():
        raise ValueError("Choose an existing KiCad project ZIP")
    with source.open("rb") as stream:
        content = stream.read(_MAX_PROJECT_ZIP_BYTES + 1)
    if len(content) > _MAX_PROJECT_ZIP_BYTES:
        raise ValueError("The KiCad project ZIP exceeds the size limit")

    try:
        with ZipFile(BytesIO(content)) as archive:
            members = archive.infolist()
            if len(members) != len(_PROJECT_MEMBERS) or {member.orig_filename for member in members} != _PROJECT_MEMBERS:
                raise ValueError("Expected the three reference KiCad project files at the ZIP root")
            if any(
                member.flag_bits & 1
                or member.external_attr & 0x10
                or member.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                or S_IFMT(member.external_attr >> 16) not in (0, S_IFREG)
                or member.file_size > MAX_PCB_BYTES
                for member in members
            ):
                raise ValueError("The KiCad project ZIP has an unsupported or oversized member")
            with archive.open(_BOARD) as board:
                data = board.read(MAX_PCB_BYTES + 1)
    except (BadZipFile, EOFError, RuntimeError, NotImplementedError, ZlibError) as exc:
        raise ValueError("Could not read the KiCad project ZIP") from exc
    return read_kicad_placement(data)


def load_reference_rc_passives() -> PassiveRegistry:
    """Load the installed revision-one registry entries for the RC project."""
    resource = files("circuforge.synthesis").joinpath("reference_rc_passives.json")
    return PassiveRegistry.model_validate_json(resource.read_bytes())


def export_reference_project(
    registry: PassiveRegistry, layout: BoardLayout, output: Path, *, routed: bool = False,
    rules: RoutingRules = DEFAULT_RULES,
) -> None:
    """Write a reproducible ZIP with the descriptor and both editable documents."""
    if output.suffix.lower() != ".zip":
        raise ValueError("Choose a .zip project filename")
    destination = output.parent.resolve() / output.name
    require_new_path(destination)
    symbol_ids = {part.ref: uuid5(NAMESPACE_URL, f"circuforge:reference-rc-lowpass:symbol:{part.ref}")
                  for part in layout.placements}
    archive = BytesIO()
    with TemporaryDirectory(prefix="circuforge-kicad-project-") as workdir:
        root = Path(workdir)
        schematic = root / _SCHEMATIC
        board = root / _BOARD
        export_reference_rc(registry, schematic, symbol_ids=symbol_ids)
        export_reference_board(layout, board, symbol_ids=symbol_ids, routed=routed, rules=rules)
        descriptor = {"meta": {"filename": _PROJECT, "version": 1}}
        if routed and rules != DEFAULT_RULES:
            descriptor["net_settings"] = {
                "meta": {"version": 3},
                "classes": [{
                    "name": "Default", "clearance": rules.clearance_mm, "track_width": rules.width_mm,
                    "via_diameter": rules.via_mm, "via_drill": Via.drill_mm,
                }],
            }
        members = (
            (_PROJECT, (json.dumps(descriptor, indent=2) + "\n").encode("utf-8")),
            (schematic.name, schematic.read_bytes()),
            (board.name, board.read_bytes()),
        )
        with ZipFile(archive, "w") as bundle:
            for name, content in members:
                # Fixed ZIP metadata and stored entries avoid host and zlib differences.
                entry = ZipInfo(name)
                entry.create_system = 3
                bundle.writestr(entry, content)
    write_new_bytes(destination, archive.getvalue(), temporary_prefix=".circuforge-kicad-project-")
