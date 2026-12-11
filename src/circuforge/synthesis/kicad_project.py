"""Package the reference RC schematic and unrouted PCB as a linked KiCad project."""

from importlib.resources import files
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZipFile, ZipInfo

from circuforge.artifacts import require_new_path, write_new_bytes
from circuforge.domain.board_placement import BoardLayout
from circuforge.domain.component_registry import PassiveRegistry
from circuforge.synthesis.kicad_board import export_reference_board
from circuforge.synthesis.kicad_rc import export_reference_rc

_NAME = "rc-lowpass"


def load_reference_rc_passives() -> PassiveRegistry:
    """Load the installed revision-one registry entries for the RC project."""
    resource = files("circuforge.synthesis").joinpath("reference_rc_passives.json")
    return PassiveRegistry.model_validate_json(resource.read_bytes())


def export_reference_project(registry: PassiveRegistry, layout: BoardLayout, output: Path) -> None:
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
        schematic = root / f"{_NAME}.kicad_sch"
        board = root / f"{_NAME}.kicad_pcb"
        project = f"{_NAME}.kicad_pro"
        export_reference_rc(registry, schematic, symbol_ids=symbol_ids)
        export_reference_board(layout, board, symbol_ids=symbol_ids)
        descriptor = {"meta": {"filename": project, "version": 1}}
        members = (
            (project, (json.dumps(descriptor, indent=2) + "\n").encode("utf-8")),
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
