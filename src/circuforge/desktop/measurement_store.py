"""Local instrument settings and shared, checked measurement arrays."""
from dataclasses import dataclass
from hashlib import sha256
import sqlite3
from typing import Literal

from pydantic import Field, field_validator

from circuforge.domain.generator import Generator, WAVEFORMS, Waveform
from circuforge.domain.schematic import Schematic
from circuforge.domain.specs import Model
from circuforge.portable import (
    MAX_SIZE, Measurement, Samples, ThermalSettings, decode_samples, encode_samples,
)

_MAX_SETTINGS = 65536
_MAX_DESCRIPTION = 131072
_MODES = ("AC", "Transient", "Meter")


class InstrumentSettings(Model):
    active: Waveform
    presets: tuple[Generator, ...] = Field(min_length=4, max_length=4)
    thermal: ThermalSettings

    @field_validator("presets")
    @classmethod
    def check_presets(cls, values):
        if tuple(g.waveform for g in values) != WAVEFORMS:
            raise ValueError("Incomplete generator presets")
        return values


@dataclass(frozen=True)
class Instruments:
    settings: InstrumentSettings
    results: dict[str, Measurement]


class _Description(Model):
    mode: Literal["AC", "Transient", "Meter"]
    sheet: Schematic
    samples: Samples


def create_tables(db: sqlite3.Connection) -> None:
    # Individual statements avoid executescript's implicit commit.
    db.execute("""CREATE TABLE IF NOT EXISTS instruments (
                  revision INTEGER PRIMARY KEY REFERENCES versions(id) ON DELETE CASCADE,
                  settings BLOB NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS captures (
                  digest BLOB PRIMARY KEY, payload BLOB NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS revision_captures (
                  revision INTEGER NOT NULL REFERENCES versions(id) ON DELETE CASCADE,
                  mode TEXT NOT NULL CHECK(mode IN ('AC','Transient','Meter')),
                  digest BLOB NOT NULL REFERENCES captures(digest),
                  PRIMARY KEY (revision,mode))""")
    db.execute("CREATE INDEX IF NOT EXISTS shared_captures ON revision_captures(digest)")
    db.execute("""CREATE TABLE IF NOT EXISTS breadboards (
                  revision INTEGER PRIMARY KEY REFERENCES versions(id) ON DELETE CASCADE,
                  draft BLOB NOT NULL, digest BLOB REFERENCES captures(digest))""")
    db.execute("CREATE INDEX IF NOT EXISTS breadboard_captures ON breadboards(digest)")


def prune_captures(db: sqlite3.Connection) -> None:
    db.execute("""DELETE FROM captures WHERE NOT EXISTS (
                  SELECT 1 FROM revision_captures WHERE digest=captures.digest)
                  AND NOT EXISTS (SELECT 1 FROM breadboards WHERE digest=captures.digest)""")


def _encode(mode, item):
    samples, data = encode_samples(mode, item)
    description = _Description(mode=mode, sheet=item.sheet, samples=samples).model_dump_json().encode()
    if len(description) > _MAX_DESCRIPTION or len(data) + len(description) + 4 > MAX_SIZE:
        raise ValueError("Oversized capture")
    return len(description).to_bytes(4, "big") + description + data


def decode_capture(mode, digest, payload):
    if not isinstance(payload, bytes) or sha256(payload).digest() != digest:
        raise ValueError("Missing or damaged capture")
    size = int.from_bytes(payload[:4], "big")
    if not 0 < size <= _MAX_DESCRIPTION:
        raise ValueError("Invalid capture description")
    description = _Description.model_validate_json(payload[4:4+size], strict=True)
    if description.mode != mode:
        raise ValueError("Incorrect capture type")
    item, end = decode_samples(description.sheet, mode, description.samples, payload, 4 + size)
    if end != len(payload):
        raise ValueError("Unexpected capture bytes")
    return item


class CaptureWriter:
    """One editor retains at most one saved object identity per instrument."""

    def __init__(self):
        self._known: dict[str, tuple[Measurement, bytes]] = {}

    def save(self, db, number: int, sheet: Schematic, instruments: Instruments | None):
        if instruments is None:
            return
        instruments.settings.thermal.validate_for(sheet)
        settings = instruments.settings.model_dump_json().encode()
        if len(settings) > _MAX_SETTINGS:
            raise ValueError("Oversized instrument settings")
        db.execute("INSERT INTO instruments VALUES(?,?)", (number, settings))
        for mode, item in instruments.results.items():
            digest = self.store(db, mode, item)
            db.execute("INSERT INTO revision_captures VALUES(?,?,?)", (number, mode, digest))

    def store(self, db, mode, item, *, slot=None):
        """Share immutable payloads while caching the two meter streams separately."""
        key = slot or mode
        known = self._known.get(key)
        # A rollback, pruning or a write from another window can remove a
        # cached row. Always check its presence inside the same transaction.
        if known and known[0] is item and db.execute(
                "SELECT 1 FROM captures WHERE digest=?", (known[1],)).fetchone():
            digest = known[1]
        else:
            payload = _encode(mode, item)
            digest = sha256(payload).digest()
            # A fresh measurement can repair a damaged copy with the same
            # key. Do not rewrite a healthy recording shared by revisions.
            db.execute("""INSERT INTO captures VALUES(?,?) ON CONFLICT(digest)
                          DO UPDATE SET payload=excluded.payload
                          WHERE captures.payload!=excluded.payload""", (digest, payload))
            self._known[key] = (item, digest)
        return digest


def load_instruments(db, number: int, sheet: Schematic):
    """Decode each capture independently. Keep valid siblings if one is unreadable."""
    row = db.execute("""SELECT CASE WHEN length(settings) BETWEEN 1 AND ? THEN settings END
                        FROM instruments WHERE revision=?""", (_MAX_SETTINGS, number)).fetchone()
    if row is None:
        return None, ()
    results, damaged = {}, []
    try:
        settings = InstrumentSettings.model_validate_json(row[0], strict=True)
        settings.thermal.validate_for(sheet)
    except (ValueError, TypeError):
        active = "Pulse" if any(part.ref.startswith(("Q", "M")) for part in sheet.parts) else "Sine"
        settings = InstrumentSettings(active=active, presets=tuple(map(Generator.preset, WAVEFORMS)),
                                      thermal=ThermalSettings())
        damaged.append("settings")
    for mode in _MODES:
        record = db.execute("""SELECT link.digest,
                               CASE WHEN length(c.payload) BETWEEN 1 AND ? THEN c.payload END
                               FROM revision_captures link LEFT JOIN captures c USING(digest)
                               WHERE link.revision=? AND link.mode=?""", (MAX_SIZE, number, mode)).fetchone()
        if record is not None:
            try:
                results[mode] = decode_capture(mode, *record)
            except (ValueError, TypeError, KeyError, ArithmeticError, RuntimeError):
                damaged.append(mode)
    return Instruments(settings, results), tuple(damaged)
