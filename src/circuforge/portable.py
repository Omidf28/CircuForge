"""CFORGE/1: bounded manifest, optional edit timeline and little-endian float64 samples."""
from base64 import b64decode, encodebytes
from dataclasses import asdict, dataclass, field
from datetime import datetime
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import Field, field_validator, model_validator
from circuforge.simulation.thermal import Environment, Limits, thermal_report
from circuforge.simulation.heat_cycle import Timing
from circuforge.simulation.board_heat import BoardMaterial
from circuforge.simulation.copper_heat import STACKS

from circuforge.artifacts import write_new_bytes
from circuforge.domain.breadboard_file import BreadboardFile
from circuforge.domain.generator import Generator, WAVEFORMS, Waveform
from circuforge.domain.schematic import Schematic, BOARD
from circuforge.domain.pcb_revisions import BoardState, BoardVersion
from circuforge.domain.schematic_router import RoutingOptions, OptimizedRoute, route_schematic
from circuforge.domain.specs import Model
from circuforge.simulation.meter import MeterCapture
from circuforge.simulation.metrics import Response
from circuforge.simulation.schematic import SheetMeasurement, check_response, crossings
from circuforge.simulation.spectrum import analyze
from circuforge.simulation.transient import Capture, _check_input
from circuforge.domain.diodes import led_refs

MAGIC = b"CFORGE/1\n"
MAX_HEADER = 2 * 1024**2
MAX_TIMELINE = 8 * 1024**2
EDIT_LIMIT = 100
MAX_SIZE = 64 * 1024**2
Measurement = SheetMeasurement | Capture | MeterCapture


class Samples(Model):
    count: int = Field(strict=True, ge=2, le=50000)
    generator: Generator | None = None
    leds: tuple[str, ...] = Field(default=(), max_length=19)


class Version(Model):
    name: str = Field(min_length=1, max_length=80)
    kind: Literal["Original", "Opened", "Autosave", "Checkpoint", "Exported"]
    created: str = Field(min_length=19, max_length=19)
    drawing: Schematic
    board: BoardState | None = None

    @field_validator("created")
    @classmethod
    def utc_timestamp(cls, value):
        datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        return value

    @field_validator("name")
    @classmethod
    def printable(cls, value):
        if not value.isprintable() or not value.strip():
            raise ValueError("Invalid revision name")
        return value


class ThermalSettings(Environment):
    overrides: dict[str, Limits] = Field(default_factory=dict)
    timing: Timing = Field(default_factory=Timing)
    material: BoardMaterial = Field(default_factory=BoardMaterial)
    coupled: bool = Field(default=False, strict=True)
    stack: str = "Uniform"

    @field_validator("stack")
    @classmethod
    def known_stack(cls, value):
        if value not in ("Uniform", *STACKS):
            raise ValueError("Unknown thermal stack")
        return value

    def for_sheet(self, sheet):
        refs = {part.ref for part in sheet.parts}
        return self.model_copy(update={"overrides": {k: v for k, v in self.overrides.items() if k in refs}})

    def validate_for(self, sheet: Schematic) -> None:
        refs = {part.ref for part in sheet.parts}
        for ref, limits in self.overrides.items():
            if ref not in refs or ref[0] not in "RDQMCL":
                raise ValueError("Invalid thermal component")
            if limits.series_ohm is not None and ref[0] not in "CL":
                raise ValueError("Invalid series loss")


@lru_cache(maxsize=EDIT_LIMIT + 1)
def _check_routed_state(state: BoardVersion) -> None:
    # Immutable snapshots repeat across consecutive autosaves. Validate only
    # new geometry instead of rechecking up to 100 older boards per keystroke.
    state.board.checked(state.sheet)


class EditTimeline(Model):
    """All retained edits, oldest first, including the state at the cursor."""

    cursor: int = Field(strict=True, ge=0, le=EDIT_LIMIT)
    states: tuple[BoardVersion, ...] = Field(min_length=2, max_length=EDIT_LIMIT + 1)

    @model_validator(mode="after")
    def check_states(self):
        if self.cursor >= len(self.states):
            raise ValueError("Invalid edit history cursor")
        # A redo row is just as reachable as the active board. Validate each
        # distinct routed snapshot before it can enter a live editor.
        for state in self.states:
            if state.board.route is not None:
                _check_routed_state(state)
        return self

    @property
    def current(self) -> BoardVersion:
        return self.states[self.cursor]

    def encode_for(self, current: BoardVersion) -> bytes:
        if self.current != current:
            raise ValueError("Edit history does not match the current project")
        data = self.model_dump_json().encode()
        if len(data) > MAX_TIMELINE:
            raise ValueError("Edit history exceeds portable size limits")
        return data


class Header(Model):
    sheet: Schematic
    breadboard: BreadboardFile | None = None
    breadboard_samples: Samples | None = None
    options: RoutingOptions
    board: str
    active: Waveform
    settings: tuple[Generator, ...] = Field(min_length=4, max_length=4)
    results: dict[Literal["AC", "Transient", "Meter"], Samples]
    history: tuple[Version, ...] = ()
    thermal: ThermalSettings = Field(default_factory=ThermalSettings)
    timeline_bytes: int = Field(default=0, strict=True, ge=0, le=MAX_TIMELINE)

    @model_validator(mode="after")
    def check_parts(self):
        self.thermal.validate_for(self.sheet)
        return self


@dataclass
class Project:
    sheet: Schematic
    options: RoutingOptions
    copper: OptimizedRoute | None
    active: str
    settings: tuple[Generator, ...]
    results: dict[str, Measurement]
    history: tuple[Version, ...] = ()
    thermal: ThermalSettings = field(default_factory=ThermalSettings)
    timeline: EditTimeline | None = None
    breadboard: BreadboardFile | None = None
    breadboard_capture: MeterCapture | None = None


def _board(sheet, route):
    if not sheet.supports_pcb:
        if route is not None:
            raise ValueError("Simulation-only drawing cannot contain copper")
        return ""
    poses = {p.ref: [*p.position_mm, p.pcb.rotation_deg if p.pcb else 0] for p in sheet.parts}
    return json.dumps(dict(size=[BOARD.width_mm, BOARD.height_mm], layers=["F.Cu", "B.Cu"],
                           poses=poses, copper=asdict(route) if route else None),
                      sort_keys=True, separators=(",", ":"), allow_nan=False)


def _channels(sheet):
    nets = sheet.nets()
    return sorted(set(nets.values())), sorted(nets)


def encode_samples(mode: str, item: Measurement) -> tuple[Samples, bytes]:
    """Share the numeric layout between portable exports and local recovery."""
    leds = ()
    if mode == "AC" and isinstance(item, SheetMeasurement):
        r = item.response
        arrays = [r.frequency_hz, r.transfer.real, r.transfer.imag]
        drive = None
    elif mode == "Transient" and isinstance(item, Capture):
        arrays = [item.time_s, item.vin, item.vout]
        if item.led_amps:
            leds = led_refs(item.sheet)
            if tuple(sorted(item.led_amps)) != leds:
                raise ValueError("LED currents do not match the drawing")
            arrays.extend(item.led_amps[ref] for ref in leds)
        drive = item.generator
    elif mode == "Meter" and isinstance(item, MeterCapture):
        nets, pins = _channels(item.sheet)
        arrays = [item.time_s, *(item.volts[n] for n in nets), *(item.amps[p] for p in pins)]
        drive = item.generator
    else:
        raise ValueError("Invalid measurement type")
    spec = Samples(count=len(arrays[0]), generator=drive, leds=leds)
    return spec, np.stack(arrays).astype("<f8", copy=False).tobytes()


def save_project(project: Project, path: Path):
    timeline = b""
    if project.timeline is not None:
        board = BoardState(options=project.options, route=project.copper)
        timeline = project.timeline.encode_for(BoardVersion(project.sheet, board))
    blocks, results = [], {}
    for mode, item in sorted(project.results.items()):
        if item.sheet != project.sheet:
            raise ValueError("Outdated measurement")
        results[mode], block = encode_samples(mode, item)
        blocks.append(block)
    samples = None
    if project.breadboard_capture is not None:
        if (project.breadboard is None or
                project.breadboard_capture.sheet != project.breadboard.restore().drawing()):
            raise ValueError("Outdated breadboard measurement")
        samples, block = encode_samples("Meter", project.breadboard_capture)
        blocks.append(block)
    header = Header(sheet=project.sheet, breadboard=project.breadboard, breadboard_samples=samples,
                    options=project.options, active=project.active,
                    settings=project.settings, results=results, board=_board(project.sheet, project.copper),
                    history=project.history, thermal=project.thermal, timeline_bytes=len(timeline))
    omit = set()
    if header.breadboard is None:
        omit.add("breadboard")
    if samples is None:
        omit.add("breadboard_samples")
    if not timeline:
        omit.add("timeline_bytes")
    if not header.history:
        omit.add("history")
    if header.thermal == ThermalSettings():
        omit.add("thermal")
    exclude = dict.fromkeys(omit, True)
    # Preserve the original CFORGE/1 bytes when there are no extra channels.
    exclude["results"] = {key: {"leds"} for key, spec in results.items() if not spec.leds}
    if header.history:
        exclude["history"] = {i: {"board"} for i, v in enumerate(header.history) if v.board is None}
    encoded = header.model_dump_json(exclude=exclude).encode()
    payload = len(encoded).to_bytes(4, "big") + encoded + timeline + b"".join(blocks)
    if len(encoded) > MAX_HEADER or len(payload) + len(MAGIC) + 32 > MAX_SIZE:
        raise ValueError("Project exceeds portable size limits")
    write_new_bytes(path, MAGIC + encodebytes(sha256(payload).digest() + payload),
                    temporary_prefix=".cf-project-")


def _restore(sheet, mode, spec, data):
    drive = spec.generator
    if mode == "AC":
        if drive or spec.count != 1201:
            raise ValueError("Invalid AC settings")
        response = Response(data[0], data[1]+1j*data[2])
        check_response(sheet, response)
        return SheetMeasurement(sheet, response, crossings(response))
    if not drive or spec.count < drive.cycles*500+1:
        raise ValueError("Missing waveform data")
    if mode == "Transient":
        t, vin, vout, *amps = data
        _check_input(t, vin, drive)
        spectrum = analyze(t, vin, vout, drive.frequency_hz, cycles=drive.cycles)
        return Capture(sheet, drive.waveform, t, vin, vout, drive, spectrum, dict(zip(spec.leds, amps)))
    nets, pins = _channels(sheet)
    volts = dict(zip(nets, data[1:]))
    amps = dict(zip(pins, data[1+len(nets):]))
    _check_input(data[0], volts["VIN"], drive)
    if np.any(volts["GND"]):
        raise ValueError("Invalid ground reference")
    mapping = dict(sorted(sheet.nets().items()))
    watts = {part.ref: sum(volts[mapping[p]] * amps[p] for p in part.pins) for part in sheet.parts}
    return MeterCapture(sheet, drive, data[0], mapping, volts, amps, watts)


def decode_samples(sheet: Schematic, mode: str, spec: Samples, payload: bytes,
                   offset: int) -> tuple[Measurement, int]:
    if mode not in ("AC", "Meter", "Transient"):
        raise ValueError("Unknown measurement mode")
    if spec.leds and (mode != "Transient" or spec.leds != led_refs(sheet)):
        raise ValueError("Invalid LED measurement channels")
    cols = 1 + sum(map(len, _channels(sheet))) if mode == "Meter" else 3 + len(spec.leds)
    length = cols * spec.count
    data = np.frombuffer(payload, dtype="<f8", count=length, offset=offset).reshape(cols, spec.count)
    if not np.isfinite(data).all() or np.max(np.abs(data)) > 1e30:
        raise ValueError("Invalid measurement values")
    return _restore(sheet, mode, spec, data), offset + length*8


def load_project(path: Path) -> Project:
    with path.open("rb") as f:
        if f.readline(16).replace(b"\r\n", b"\n") != MAGIC:
            raise ValueError("Unsupported .cforge version")
        encoded = f.read(MAX_SIZE*2)
    if len(encoded) >= MAX_SIZE*2:
        raise ValueError("Oversized project")
    raw = b64decode(encoded.replace(b"\r", b"").replace(b"\n", b""), validate=True)
    digest, payload = raw[:32], raw[32:]
    if len(payload) > MAX_SIZE-len(MAGIC)-32 or sha256(payload).digest() != digest:
        raise ValueError("Damaged or oversized project")
    size = int.from_bytes(payload[:4], "big")
    if not 0 < size <= MAX_HEADER:
        raise ValueError("Invalid manifest size")
    header = Header.model_validate_json(payload[4:4+size], strict=True)
    if tuple(g.waveform for g in header.settings) != WAVEFORMS:
        raise ValueError("Incomplete generator presets")
    sheet = header.sheet
    offset = 4 + size
    timeline = None
    route = None
    # Older simulation-only sheets could retain passive poses. Check the file
    # before automatic slot assignment adds poses for off-grid devices.
    legacy = False
    if (not header.board and sheet.supports_pcb and sheet.schema_version == "circuforge-models-v2"
            and not any(p.powered_amp for p in sheet.parts)):
        original = json.loads(payload[4:4+size])["sheet"]["parts"]
        legacy = all(p.get("pcb") is None for p in original if p["ref"][0] in "LDQMPTWSB")
    if header.timeline_bytes:
        end = offset + header.timeline_bytes
        if end > len(payload):
            raise ValueError("Truncated edit history")
        timeline = EditTimeline.model_validate_json(payload[offset:end], strict=True)
        offset = end
        active = timeline.current
        route = active.board.route
        if (active.sheet != sheet or active.board.options != header.options
                or (_board(sheet, route) != header.board and not (legacy and route is None))):
            raise ValueError("Edit history does not match the current project")
    elif not legacy and header.board != _board(sheet, None):
        if not sheet.supports_pcb or not sheet.parts:
            raise ValueError("Invalid PCB")
        last = header.history[-1] if header.history else None
        if last and last.drawing == sheet and last.board and last.board.options == header.options and last.board.route:
            route = last.board.checked(sheet).route
        else:
            route = route_schematic(sheet, header.options)
        route.require_traces()
        if header.board != _board(sheet, route):
            raise ValueError("Copper does not match drawing and routing settings")
    results = {}
    for mode, spec in sorted(header.results.items()):
        results[mode], offset = decode_samples(sheet, mode, spec, payload, offset)
    capture = None
    if header.breadboard_samples:
        if not header.breadboard:
            raise ValueError("Missing breadboard for measurement")
        drawing = header.breadboard.restore().drawing()
        capture, offset = decode_samples(drawing, "Meter", header.breadboard_samples, payload, offset)
    if offset != len(payload):
        raise ValueError("Unexpected bytes after project data")
    if "Meter" in results:
        thermal_report(results["Meter"], ambient_c=header.thermal.ambient_c, overrides=header.thermal.overrides)
    return Project(sheet, header.options, route, header.active, header.settings, results,
                   header.history, header.thermal, timeline, header.breadboard, capture)
