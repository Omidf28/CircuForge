"""CFORGE/1: bounded manifest plus little-endian float64 samples. No executable inputs."""
from base64 import b64decode, encodebytes
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import Field

from circuforge.artifacts import write_new_bytes
from circuforge.domain.generator import Generator, WAVEFORMS, Waveform
from circuforge.domain.schematic import Schematic, BOARD
from circuforge.domain.schematic_router import RoutingOptions, OptimizedRoute, route_schematic
from circuforge.domain.specs import Model
from circuforge.simulation.meter import MeterCapture
from circuforge.simulation.metrics import Response
from circuforge.simulation.schematic import SheetMeasurement, check_response, crossings
from circuforge.simulation.spectrum import analyze
from circuforge.simulation.transient import Capture, _check_input

MAGIC = b"CFORGE/1\n"
MAX_HEADER = 2 * 1024**2
MAX_SIZE = 64 * 1024**2
Measurement = SheetMeasurement | Capture | MeterCapture


class Samples(Model):
    count: int = Field(strict=True, ge=2, le=50000)
    generator: Generator | None = None


class Header(Model):
    sheet: Schematic
    options: RoutingOptions
    board: str
    active: Waveform
    settings: tuple[Generator, ...] = Field(min_length=4, max_length=4)
    results: dict[Literal["AC", "Transient", "Meter"], Samples]


@dataclass
class Project:
    sheet: Schematic
    options: RoutingOptions
    copper: OptimizedRoute | None
    active: str
    settings: tuple[Generator, ...]
    results: dict[str, Measurement]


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


def save_project(project: Project, path: Path):
    blocks, results = [], {}
    for mode, item in sorted(project.results.items()):
        if item.sheet != project.sheet:
            raise ValueError("Outdated measurement")
        if mode == "AC" and isinstance(item, SheetMeasurement):
            r = item.response
            arrays = [r.frequency_hz, r.transfer.real, r.transfer.imag]
            drive = None
        elif mode == "Transient" and isinstance(item, Capture):
            arrays = [item.time_s, item.vin, item.vout]
            drive = item.generator
        elif mode == "Meter" and isinstance(item, MeterCapture):
            nets, pins = _channels(project.sheet)
            arrays = [item.time_s, *(item.volts[n] for n in nets), *(item.amps[p] for p in pins)]
            drive = item.generator
        else:
            raise ValueError("Invalid measurement type")
        results[mode] = Samples(count=len(arrays[0]), generator=drive)
        blocks.append(np.stack(arrays).astype("<f8", copy=False).tobytes())
    header = Header(sheet=project.sheet, options=project.options, active=project.active,
                    settings=project.settings, results=results, board=_board(project.sheet, project.copper))
    encoded = header.model_dump_json().encode()
    payload = len(encoded).to_bytes(4, "big") + encoded + b"".join(blocks)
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
        t, vin, vout = data
        _check_input(t, vin, drive)
        spectrum = analyze(t, vin, vout, drive.frequency_hz, cycles=drive.cycles)
        return Capture(sheet, drive.waveform, t, vin, vout, drive, spectrum)
    nets, pins = _channels(sheet)
    volts = dict(zip(nets, data[1:]))
    amps = dict(zip(pins, data[1+len(nets):]))
    _check_input(data[0], volts["VIN"], drive)
    if np.any(volts["GND"]):
        raise ValueError("Invalid ground reference")
    mapping = dict(sorted(sheet.nets().items()))
    watts = {part.ref: sum(volts[mapping[p]] * amps[p] for p in part.pins) for part in sheet.parts}
    return MeterCapture(sheet, drive, data[0], mapping, volts, amps, watts)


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
    route = None
    if header.board != _board(sheet, None):
        if not sheet.supports_pcb or not sheet.parts:
            raise ValueError("Invalid PCB")
        route = route_schematic(sheet, header.options)
        route.require_traces()
        if header.board != _board(sheet, route):
            raise ValueError("Copper does not match drawing and routing settings")
    offset = 4 + size
    results = {}
    for mode, spec in sorted(header.results.items()):
        cols = 1 + sum(map(len, _channels(sheet))) if mode == "Meter" else 3
        length = cols * spec.count
        data = np.frombuffer(payload, dtype="<f8", count=length, offset=offset).reshape(cols, spec.count)
        offset += length*8
        if not np.isfinite(data).all() or np.max(np.abs(data)) > 1e30:
            raise ValueError("Invalid measurement values")
        results[mode] = _restore(sheet, mode, spec, data)
    if offset != len(payload):
        raise ValueError("Unexpected bytes after project data")
    return Project(sheet, header.options, route, header.active, header.settings, results)
