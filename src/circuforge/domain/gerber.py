"""Strict reader for the metric RS-274X subset emitted by CircuForge."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile, ZIP_STORED, ZIP_DEFLATED
from zlib import error as ZlibError

LIMIT = 2_000_000


@dataclass(frozen=True)
class Mark:
    shape: str
    bounds: tuple[float, float, float, float]
    width: float


def parse_film(data: bytes) -> tuple[Mark, ...]:
    if len(data) > LIMIT:
        raise ValueError("Gerber file is too large")
    lines = data.decode("ascii").splitlines()
    if lines and lines[0].startswith("G04 ") and lines[0].endswith("*"):
        lines.pop(0)
    if lines[:3] != ["%FSLAX46Y46*%", "%MOMM*%", "%LPD*%"] or lines[-1] != "M02*":
        raise ValueError("Expected a CircuForge 4.6 metric Gerber layer")
    apertures = {}
    selected = cursor = None
    drawing = False
    marks = []
    for line in lines[3:-1]:
        if len(marks) >= 12000:
            raise ValueError("Layer contains too many objects")
        if not drawing and line == "G01*":
            drawing = True
            continue
        if not drawing and (m := re.fullmatch(r"%ADD([1-9]\d{1,4})([CR]),(\d{1,3}\.\d{6})(?:X(\d{1,3}\.\d{6}))?\*%", line)):
            key, shape, w, h = m.groups()
            if key in apertures or (shape == "R") != bool(h) or not 0 < float(w) <= 100 or not 0 < float(h or w) <= 100:
                raise ValueError("Invalid Gerber aperture")
            apertures[key] = (shape, float(w), float(h or w))
            continue
        if drawing and (m := re.fullmatch(r"D(\d{2,5})\*", line)) and m[1] in apertures:
            selected = apertures[m[1]]
            continue
        m = re.fullmatch(r"X(-?\d{1,10})Y(-?\d{1,10})D0([123])\*", line)
        if not selected or not m:
            raise ValueError("Unsupported Gerber instruction")
        x, y = int(m[1])/1e6, -int(m[2])/1e6
        shape, w, h = selected
        if m[3] == "3":
            marks.append(Mark(shape, (x-w/2, y-h/2, x+w/2, y+h/2), w))
        elif m[3] == "1":
            if cursor is None or shape != "C":
                raise ValueError("Expected a round stroke with a start point")
            marks.append(Mark("line", (*cursor, x, y), w))
        cursor = x, y
    if not marks:
        raise ValueError("Empty artwork")
    return tuple(marks)


def open_artwork(path: Path) -> dict[str, tuple[Mark, ...]]:
    if not path.is_file():
        raise ValueError("Choose a Gerber file or fabrication ZIP")
    with path.open("rb") as stream:
        content = stream.read(LIMIT+1)
    if len(content) > LIMIT:
        raise ValueError("Artwork exceeds the 2 MB limit")
    if path.suffix.lower() == ".gbr":
        return {path.name: parse_film(content)}
    films = {}
    try:
        with ZipFile(BytesIO(content)) as archive:
            entries = archive.infolist()
            if len(entries) > 16 or sum(i.file_size for i in entries) > LIMIT:
                raise ValueError("Oversized fabrication archive")
            for item in entries:
                name = item.orig_filename
                if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", name) or name in films:
                    raise ValueError("Expected unique layers at the ZIP root")
                if name.lower().endswith(".gbr"):
                    if item.flag_bits & 1 or item.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                        raise ValueError("Unsupported layer compression")
                    films[name] = parse_film(archive.read(item))
    except (BadZipFile, EOFError, ZlibError) as exc:
        raise ValueError("Invalid fabrication ZIP") from exc
    if not films:
        raise ValueError("No Gerber layers found")
    return films
