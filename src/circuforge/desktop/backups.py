"""Rotating, verified SQLite snapshots of the local project library."""
from contextlib import closing
from datetime import datetime
from dataclasses import dataclass, replace
from hashlib import file_digest
from pathlib import Path
import re
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from threading import Lock, Thread
import time
from uuid import uuid4


from circuforge.desktop.backup_settings import BackupSettings

_NAME = re.compile(r"library-(\d{19})-([a-f0-9]{64})\.sqlite3")


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _reader(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=.25))


def _verify(path):
    with _reader(path) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("Library integrity check failed.")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Incomplete project library.")
        if not db.execute("SELECT id,project,name,kind,created,drawing FROM versions LIMIT 1").fetchone():
            raise ValueError("Empty project library.")


def _stamp(path):
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return stat.st_mtime_ns, stat.st_size, stat.st_ino


@dataclass(frozen=True)
class BackupOverview:
    entries: tuple[tuple[Path, int], ...]
    free_bytes: int
    state: str
    eligible_at: float | None

    @property
    def total_bytes(self):
        return sum(size for _, size in self.entries)


class LibraryBackups:
    def __init__(self, path: Path):
        self.path = path
        self.preferences = path.parent / "backup-settings.json"
        self.lock = Lock()
        self.notice = ""
        self.invalid_settings = False
        try:
            self.settings = BackupSettings.read(self.preferences)
        except (OSError, TypeError, ValueError, RecursionError):
            self.settings = BackupSettings(uuid4().hex)
            self.invalid_settings = True
            self.notice = "Unreadable backup settings. Automatic backups paused. Review and apply settings."
        self.worker = None
        self.saved = None
        self.saved_path = None

    @property
    def folder(self):
        return self.settings.folder(self.path.parent)

    def configure(self, destination, minutes, copies):
        updated = replace(self.settings, destination=destination, minutes=minutes, copies=copies)
        if not self.lock.acquire(blocking=False):
            raise ValueError("Backup in progress. Retry shortly.")
        try:
            updated.write(self.preferences)
            self.settings = updated
            self.invalid_settings = False
            self.saved = None
            self.saved_path = None
            self.notice = "Settings saved. Use Back up now for an immediate copy."
        finally:
            self.lock.release()

    def snapshots(self):
        self.settings.check_available()
        return sorted((p for p in self.folder.glob("library-*.sqlite3")
                       if _NAME.fullmatch(p.name) and not p.is_symlink() and p.is_file()),
                      reverse=True)

    @staticmethod
    def label(path):
        stamp = int(_NAME.fullmatch(path.name)[1])
        return datetime.fromtimestamp(stamp / 1e9).strftime("%Y-%m-%d  %H:%M:%S")

    def _stamp(self):
        return _stamp(self.path), _stamp(Path(str(self.path) + "-wal"))

    def _unchanged(self, stamp):
        return self.saved == stamp and self.saved_path is not None and self.saved_path.is_file()

    def _waiting_until(self, latest, now):
        start = int(_NAME.fullmatch(latest.name)[1])
        end = start + self.settings.minutes * 60 * 10**9
        return end if start <= now < end else None

    def overview(self):
        """Inspect file metadata only. Opening the panel must never create a backup."""
        entries = tuple((p, p.stat().st_size) for p in self.snapshots())
        disk = self.folder.absolute()
        if not self.settings.destination:
            while disk != disk.parent and not disk.exists():
                disk = disk.parent
        elif not disk.is_dir():
            disk = disk.parent
        free = shutil.disk_usage(disk).free
        stamp = self._stamp()
        due = None
        if self.invalid_settings:
            state = "Paused · review settings"
        elif self.worker and self.worker.is_alive():
            state = "Checking library…"
        elif not stamp[0]:
            state = "Waiting for a project"
        elif self._unchanged(stamp):
            state = "No new changes"
        else:
            state = "Ready to check for changes"
            if entries:
                eligible = self._waiting_until(entries[0][0], time.time_ns())
                if eligible is not None:
                    due = eligible / 1e9
        return BackupOverview(entries, free, state, due)

    def schedule(self, *, force=False):
        """Called by Tk. No widget or SQLite connection crosses threads."""
        if self.worker and self.worker.is_alive():
            return
        if self.invalid_settings:
            return
        if not force:
            stamp = self._stamp()
            if not stamp[0] or self._unchanged(stamp):
                return
        self.worker = Thread(target=self._run, args=(force,), name="library-backup", daemon=True)
        self.worker.start()

    def _run(self, force):
        try:
            if not self.backup(force=force):
                if force:
                    self.notice = "Save a project before creating a backup."
                elif self.notice.startswith("Backup failed."):
                    self.notice = ""
        except (sqlite3.Error, OSError, ValueError) as exc:
            self.notice = f"Backup failed. {exc}"

    def backup(self, *, force=False):
        with self.lock:
            if self.invalid_settings:
                raise ValueError("Review and apply backup settings.")
            stamp = self._stamp()
            if stamp[0] is None:
                return
            existing = self.snapshots()
            now = time.time_ns()
            if existing and not force:
                if self._waiting_until(existing[0], now) is not None:
                    return
            deadline = time.monotonic() + 60

            def progress(status, remaining, total):
                if time.monotonic() > deadline:
                    raise TimeoutError("Project library busy. Retry later.")

            with _reader(self.path) as source:
                source.execute("PRAGMA trusted_schema=OFF")
                if not source.execute("SELECT 1 FROM versions LIMIT 1").fetchone():
                    return
                self.folder.mkdir(exist_ok=True)
                with TemporaryDirectory(dir=self.folder) as temp:
                    copy = Path(temp) / "snapshot.sqlite3"
                    with closing(sqlite3.connect(copy)) as target:
                        source.backup(target, pages=128, progress=progress)
                        target.execute("PRAGMA journal_mode=DELETE")
                    _verify(copy)
                    digest = _digest(copy)
                    latest = existing[0] if existing else None
                    if not latest or _NAME.fullmatch(latest.name)[2] != digest or _digest(latest) != digest:
                        latest = self.folder / f"library-{now:019d}-{digest}.sqlite3"
                        copy.replace(latest)
            for old in self.snapshots()[self.settings.copies:]:
                old.unlink(missing_ok=True)
            self.saved = stamp
            self.saved_path = latest
            self.notice = "Last verified backup   " + self.label(latest)
            return latest

    def _check_idle(self, original):
        if original != self._stamp() or any(
            Path(str(self.path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")
        ):
            raise ValueError("Library in use or pending recovery. Close all instances and retry.")

    def restore(self, snapshot):
        """Validate a private copy before replacing anything. Keep the original."""
        if not self.lock.acquire(blocking=False):
            raise ValueError("Backup in progress. Retry shortly.")
        try:
            if snapshot not in self.snapshots():
                raise ValueError("Backup unavailable. Refresh and try again.")
            original = self._stamp()
            self._check_idle(original)
            with TemporaryDirectory(dir=self.path.parent) as temp:
                ready = Path(temp) / "ready.sqlite3"
                shutil.copyfile(snapshot, ready)
                if _digest(ready) != _NAME.fullmatch(snapshot.name)[2]:
                    raise ValueError("Backup checksum failed. Choose another backup.")
                _verify(ready)
                previous = None
                if original[0] is not None:
                    previous = self.folder / f"before-restore-{uuid4().hex}.sqlite3"
                    shutil.copyfile(self.path, previous)
                self._check_idle(original)
                ready.replace(self.path)
            self.saved = self._stamp()
            self.saved_path = snapshot
            self.notice = "Restored backup   " + self.label(snapshot)
            return previous
        finally:
            self.lock.release()
