"""Local schematic history. Every edit is a single SQLite transaction."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from uuid import uuid4
import zlib

from circuforge.desktop.breadboard_store import Bench, load_bench
from circuforge.desktop.measurement_store import (
    CaptureWriter, Instruments, create_tables, load_instruments, prune_captures,
)
from circuforge.domain.schematic import Schematic
from circuforge.domain.pcb_revisions import BoardState, BoardVersion
from circuforge.portable import EditTimeline, MAX_TIMELINE

# Allow for zlib framing and incompressible data at the decoded size limit.
_MAX_PACKED = MAX_TIMELINE + 65536


def _pack_history(timeline: EditTimeline | None, sheet: Schematic, board: BoardState | None):
    if timeline is None:
        return None
    raw = timeline.encode_for(BoardVersion(sheet, board or BoardState()))
    return zlib.compress(raw, level=1)


def _encode(board):
    return board.model_dump_json() if board and board != BoardState() else None


def _decode(raw):
    return BoardState.model_validate_json(raw, strict=True) if raw is not None else None


@dataclass(frozen=True)
class Revision:
    number: int
    project: str
    name: str
    kind: str
    timestamp: str


class ProjectStore:
    def __init__(self, folder: Path):
        self.path = folder / "schematics.sqlite3"

    @contextmanager
    def connection(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=.25)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("""CREATE TABLE IF NOT EXISTS versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT NOT NULL,
                name TEXT NOT NULL, kind TEXT NOT NULL,
                created TEXT DEFAULT CURRENT_TIMESTAMP, drawing TEXT NOT NULL,
                board TEXT, timeline BLOB)""")
            db.execute("CREATE INDEX IF NOT EXISTS history ON versions(project,id)")
            columns = {row[1] for row in db.execute("PRAGMA table_info(versions)")}
            if "board" not in columns:
                db.execute("ALTER TABLE versions ADD COLUMN board TEXT")
            if "timeline" not in columns:
                db.execute("ALTER TABLE versions ADD COLUMN timeline BLOB")
            create_tables(db)
            yield db

    def list_versions(self, project=None):
        columns = "id, project, name, kind, datetime(created,'localtime')"
        with self.connection() as db:
            if project is None:
                rows = db.execute(f"""SELECT {columns} FROM versions WHERE id IN
                                    (SELECT max(id) FROM versions GROUP BY project)
                                    ORDER BY id DESC""")
            else:
                rows = db.execute(f"SELECT {columns} FROM versions WHERE project=? ORDER BY id DESC",
                                  (project,))
            return [Revision(*row) for row in rows]

    def load(self, number: int) -> Schematic:
        return self.load_board(number).sheet

    def load_bench(self, number: int):
        with self.connection() as db:
            return load_bench(db, number)

    def has_bench(self, number: int) -> bool:
        with self.connection() as db:
            return db.execute("SELECT 1 FROM breadboards WHERE revision=?", (number,)).fetchone() is not None

    def load_instruments(self, number: int, sheet: Schematic):
        with self.connection() as db:
            db.execute("BEGIN")
            return load_instruments(db, number, sheet)

    def load_board(self, number: int) -> BoardVersion:
        with self.connection() as db:
            row = db.execute("SELECT substr(drawing,1,65537),substr(board,1,262145) FROM versions WHERE id=?",
                             (number,)).fetchone()
        if not row or len(row[0]) > 65536 or len(row[1] or "") > 262144:
            raise ValueError("Missing or oversized revision")
        sheet = Schematic.model_validate_json(row[0])
        return BoardVersion(sheet, (_decode(row[1]) or BoardState()).checked(sheet))

    def load_timeline(self, number: int, current: BoardVersion) -> EditTimeline | None:
        """Read edits separately so a damaged history cannot hide the board."""
        with self.connection() as db:
            row = db.execute("""SELECT timeline IS NULL,
                               CASE WHEN typeof(timeline)='blob' AND length(timeline) BETWEEN 1 AND ?
                                    THEN timeline END
                               FROM versions WHERE id=?""", (_MAX_PACKED, number)).fetchone()
        if not row:
            raise ValueError("Missing revision")
        absent, packed = row
        if absent:
            return None
        if packed is None:
            raise ValueError("Invalid or oversized edit history")
        stream = zlib.decompressobj()
        try:
            data = stream.decompress(packed, MAX_TIMELINE + 1)
        except zlib.error as exc:
            raise ValueError("Damaged edit history") from exc
        if len(data) > MAX_TIMELINE or not stream.eof or stream.unused_data:
            raise ValueError("Incomplete or oversized edit history")
        timeline = EditTimeline.model_validate_json(data, strict=True)
        if timeline.current != current:
            raise ValueError("Edit history does not match this revision")
        return timeline


class ProjectSession:
    def __init__(self, store: ProjectStore, initial: Schematic, name="", revision=None, board=None):
        self.store = store
        self.project = revision.project if revision else uuid4().hex
        self.name = revision.name if revision else name or "Circuit " + self.project[:6]
        self.last = revision.number if revision else None
        self.initial = initial
        self.initial_board = board
        self._captures = CaptureWriter()

    def versions(self):
        from circuforge.portable import MAX_HEADER, Version

        if self.last is None:
            return ()
        history = []
        size = 0
        with self.store.connection() as db:
            rows = db.execute("""SELECT name,kind,created,drawing,board FROM versions
                                 WHERE project=? AND id<=? ORDER BY id""", (self.project, self.last))
            for name, kind, created, raw, board in rows:
                size += len(raw) + len(board or "")
                if size > MAX_HEADER:
                    raise ValueError("History exceeds portable size limits")
                history.append(Version(name=name, kind=kind, created=created, board=_decode(board),
                                       drawing=Schematic.model_validate_json(raw)))
        return tuple(history)

    def import_versions(self, history, active=None, *, timeline: EditTimeline | None = None,
                        instruments: Instruments | None = None, bench: Bench | None = None):
        """Populate a fresh project atomically, preserving UTC order and labels."""
        if self.last is not None or not history:
            raise ValueError("Expected a new project and nonempty history")
        current = active
        if current is None and history[-1].drawing == self.initial:
            current = history[-1].board
        packed = _pack_history(timeline, self.initial, current)
        project = uuid4().hex
        with self.store.connection() as db:
            for index, entry in enumerate(history):
                state = entry.board
                if index == len(history)-1 and active is not None and entry.drawing == self.initial:
                    state = active
                number = db.execute("""INSERT INTO versions(project,name,kind,created,drawing,board)
                                       VALUES(?,?,?,?,?,?)""", (project, entry.name, entry.kind,
                                       entry.created, entry.drawing.model_dump_json(exclude_none=True),
                                       _encode(state))).lastrowid
            if history[-1].drawing != self.initial:
                number = db.execute("""INSERT INTO versions(project,name,kind,drawing,board)
                                       VALUES(?,?,?,?,?)""", (project, history[-1].name, "Opened",
                                       self.initial.model_dump_json(exclude_none=True), _encode(active))).lastrowid
            # Only the active revision carries the imported editor's cursor.
            if packed is not None:
                db.execute("UPDATE versions SET timeline=? WHERE id=?", (packed, number))
            self._captures.save(db, number, self.initial, instruments)
            if bench is not None:
                bench.save(db, number, self._captures)
        self.initial_board = current
        self.project, self.last, self.name = project, number, history[-1].name

    def record(self, sheet: Schematic, kind="Autosave", name=None, board=None,
               timeline: EditTimeline | None = None, instruments: Instruments | None = None,
               bench: Bench | None = None) -> Revision:
        title = (self.name if name is None else name).strip()
        if not 1 <= len(title) <= 80 or not title.isprintable():
            raise ValueError("Enter a project name of 1 to 80 printable characters")
        project = self.project
        packed = _pack_history(timeline, sheet, board)
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            latest, = db.execute("SELECT max(id) FROM versions WHERE project=?", (project,)).fetchone()
            # A historical revision or another open window must not displace newer work.
            if latest != self.last:
                project = uuid4().hex
                title = title[:70] + " (copy)"

            def insert(drawing, label, state, edits=None):
                return db.execute("INSERT INTO versions(project,name,kind,drawing,board,timeline) VALUES(?,?,?,?,?,?)",
                                  (project, title, label,
                                   drawing.model_dump_json(exclude_none=True), _encode(state), edits)).lastrowid

            if latest != self.last or (self.last is None and (
                    sheet != self.initial or _encode(board) != _encode(self.initial_board))):
                insert(self.initial, "Original", self.initial_board)
            number = insert(sheet, kind, board, packed)
            self._captures.save(db, number, sheet, instruments)
            if bench is not None:
                bench.save(db, number, self._captures)
            created, = db.execute("SELECT datetime(created,'localtime') FROM versions WHERE id=?",
                                  (number,)).fetchone()
            deleted = db.execute("""DELETE FROM versions WHERE id IN (
                SELECT id FROM versions WHERE project=? AND kind='Autosave'
                ORDER BY id DESC LIMIT -1 OFFSET 50)""", (project,))
            if deleted.rowcount:
                prune_captures(db)
        self.project, self.last, self.name, self.initial = project, number, title, sheet
        self.initial_board = board
        return Revision(number, project, title, kind, created)
