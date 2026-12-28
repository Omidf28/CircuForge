"""Local schematic history. Every edit is a single SQLite transaction."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from uuid import uuid4

from circuforge.domain.schematic import Schematic
from circuforge.domain.pcb_revisions import BoardState, BoardVersion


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
            db.execute("""CREATE TABLE IF NOT EXISTS versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT NOT NULL,
                name TEXT NOT NULL, kind TEXT NOT NULL,
                created TEXT DEFAULT CURRENT_TIMESTAMP, drawing TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS history ON versions(project,id)")
            if "board" not in {row[1] for row in db.execute("PRAGMA table_info(versions)")}:
                db.execute("ALTER TABLE versions ADD COLUMN board TEXT")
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

    def load_board(self, number: int) -> BoardVersion:
        with self.connection() as db:
            row = db.execute("SELECT substr(drawing,1,65537),substr(board,1,262145) FROM versions WHERE id=?",
                             (number,)).fetchone()
        if not row or len(row[0]) > 65536 or len(row[1] or "") > 262144:
            raise ValueError("Missing or oversized revision")
        sheet = Schematic.model_validate_json(row[0])
        return BoardVersion(sheet, (_decode(row[1]) or BoardState()).checked(sheet))


class ProjectSession:
    def __init__(self, store: ProjectStore, initial: Schematic, name="", revision=None, board=None):
        self.store = store
        self.project = revision.project if revision else uuid4().hex
        self.name = revision.name if revision else name or "Circuit " + self.project[:6]
        self.last = revision.number if revision else None
        self.initial = initial
        self.initial_board = board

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

    def import_versions(self, history, active=None):
        """Populate a fresh project atomically, preserving UTC order and labels."""
        if self.last is not None or not history:
            raise ValueError("Expected a new project and nonempty history")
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
        self.initial_board = active if history[-1].drawing != self.initial else active or history[-1].board
        self.project, self.last, self.name = project, number, history[-1].name

    def record(self, sheet: Schematic, kind="Autosave", name=None, board=None) -> Revision:
        title = (self.name if name is None else name).strip()
        if not 1 <= len(title) <= 80 or not title.isprintable():
            raise ValueError("Enter a project name of 1 to 80 printable characters")
        project = self.project
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            latest, = db.execute("SELECT max(id) FROM versions WHERE project=?", (project,)).fetchone()
            # A historical revision or another open window must not displace newer work.
            if latest != self.last:
                project = uuid4().hex
                title = title[:70] + " (copy)"

            def insert(drawing, label, state):
                return db.execute("INSERT INTO versions(project,name,kind,drawing,board) VALUES(?,?,?,?,?)",
                                  (project, title, label,
                                   drawing.model_dump_json(exclude_none=True), _encode(state))).lastrowid

            if latest != self.last or (self.last is None and (
                    sheet != self.initial or _encode(board) != _encode(self.initial_board))):
                insert(self.initial, "Original", self.initial_board)
            number = insert(sheet, kind, board)
            created, = db.execute("SELECT datetime(created,'localtime') FROM versions WHERE id=?",
                                  (number,)).fetchone()
            db.execute("""DELETE FROM versions WHERE id IN (
                SELECT id FROM versions WHERE project=? AND kind='Autosave'
                ORDER BY id DESC LIMIT -1 OFFSET 50)""", (project,))
        self.project, self.last, self.name, self.initial = project, number, title, sheet
        self.initial_board = board
        return Revision(number, project, title, kind, created)
