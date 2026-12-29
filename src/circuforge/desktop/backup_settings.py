"""Preferences live beside the database so recovery survives database damage."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from uuid import uuid4


@dataclass(frozen=True)
class BackupSettings:
    library: str
    destination: str = ""
    minutes: int = 15
    copies: int = 5

    def __post_init__(self):
        if not isinstance(self.library, str) or not re.fullmatch("[a-f0-9]{32}", self.library):
            raise ValueError("Invalid library identifier.")
        if type(self.minutes) is not int or not 1 <= self.minutes <= 1440:
            raise ValueError("Choose an interval from 1 to 1440 minutes.")
        if type(self.copies) is not int or not 1 <= self.copies <= 100:
            raise ValueError("Keep between 1 and 100 backups.")
        if not isinstance(self.destination, str) or "\x00" in self.destination:
            raise ValueError("Invalid backup folder.")
        if self.destination:
            path = Path(self.destination)
            if not path.is_absolute() or self.destination.startswith(("\\\\", "//")):
                raise ValueError("Select an absolute local folder.")

    def folder(self, home):
        if not self.destination:
            return home / "Backups"
        return Path(self.destination) / f"CircuForge-{self.library}"

    def check_available(self):
        if self.destination and not Path(self.destination).is_dir():
            raise OSError("Backup destination unavailable. Reconnect the drive or select a folder.")

    @classmethod
    def read(cls, file):
        try:
            with file.open(encoding="utf-8") as stream:
                raw = stream.read(16385)
        except FileNotFoundError:
            return cls(uuid4().hex)
        if len(raw) > 16384:
            raise ValueError("Oversized backup settings.")
        data = json.loads(raw)
        if not isinstance(data, dict) or data.keys() != {"library", "destination", "minutes", "copies"}:
            raise ValueError("Incomplete backup settings.")
        return cls(**data)

    def write(self, file):
        self.check_available()
        file.parent.mkdir(parents=True, exist_ok=True)
        folder = self.folder(file.parent)
        if folder.is_symlink():
            raise ValueError("Choose a folder without a backup symlink.")
        folder.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=folder) as probe:
            (Path(probe) / "test").write_bytes(b"ok")
        data = json.dumps(asdict(self), ensure_ascii=False)
        if len(data) > 16384:
            raise ValueError("Choose a shorter path.")
        with TemporaryDirectory(dir=file.parent) as staging:
            temp = Path(staging) / file.name
            temp.write_text(data, encoding="utf-8")
            temp.replace(file)
