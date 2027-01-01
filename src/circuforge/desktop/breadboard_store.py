"""Revision-local breadboard history and optional shared meter trace."""
from dataclasses import dataclass
import zlib

from circuforge.desktop.measurement_store import decode_capture
from circuforge.domain.breadboard import Breadboard
from circuforge.domain.breadboard_file import BreadboardFile
from circuforge.portable import MAX_SIZE, MAX_TIMELINE
from circuforge.simulation.meter import MeterCapture


def _drawing(draft):
    board = Breadboard.blank()
    board._restore(draft.frames[draft.cursor].layout())
    return board.drawing()


@dataclass(frozen=True)
class Bench:
    draft: BreadboardFile
    capture: MeterCapture | None = None

    def save(self, db, number, writer):
        raw = self.draft.model_dump_json().encode()
        if len(raw) > MAX_TIMELINE:
            raise ValueError("Oversized breadboard history")
        digest = None
        if self.capture is not None:
            if self.capture.sheet != _drawing(self.draft):
                raise ValueError("Outdated breadboard measurement")
            digest = writer.store(db, "Meter", self.capture, slot="Breadboard")
        db.execute("INSERT INTO breadboards(revision,draft,digest) VALUES(?,?,?)",
                   (number, zlib.compress(raw, level=1), digest))


def load_bench(db, number):
    """Return a valid draft even when its measurement needs to be repeated."""
    row = db.execute("""SELECT CASE WHEN typeof(b.draft)='blob' AND length(b.draft) BETWEEN 1 AND ?
                                  THEN b.draft END, b.digest,
                               CASE WHEN typeof(c.payload)='blob' AND length(c.payload) BETWEEN 1 AND ?
                                  THEN c.payload END
                        FROM breadboards b LEFT JOIN captures c USING(digest)
                        WHERE b.revision=?""", (MAX_TIMELINE + 65536, MAX_SIZE, number)).fetchone()
    if row is None:
        return None, False
    packed, digest, payload = row
    if not packed:
        raise ValueError("Missing or oversized breadboard")
    stream = zlib.decompressobj()
    try:
        raw = stream.decompress(packed, MAX_TIMELINE + 1)
    except zlib.error as exc:
        raise ValueError("Damaged breadboard") from exc
    if len(raw) > MAX_TIMELINE or not stream.eof or stream.unused_data:
        raise ValueError("Incomplete or oversized breadboard")
    draft = BreadboardFile.model_validate_json(raw, strict=True)
    if digest is None:
        return Bench(draft), False
    try:
        capture = decode_capture("Meter", digest, payload)
        if capture.sheet == _drawing(draft):
            return Bench(draft, capture), False
    except (ValueError, TypeError, KeyError, ArithmeticError, RuntimeError):
        pass
    return Bench(draft), True
