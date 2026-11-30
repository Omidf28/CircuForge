"""Write new artifacts without replacing existing output."""
import errno
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def require_new_path(output: Path) -> None:
    if os.path.lexists(output):
        raise FileExistsError(f"output already exists: {output}")


def _write_exclusive(output: Path, data: bytes) -> None:
    """Fallback for filesystems without hard links outside Windows."""
    identity = None
    try:
        with output.open("xb") as stream:
            identity = os.fstat(stream.fileno())
            stream.write(data)
    except BaseException as exc:
        if identity is not None and identity.st_ino:
            try:
                if os.path.samestat(identity, output.lstat()):
                    output.unlink()
            except FileNotFoundError:
                pass
            except OSError as cleanup:
                message = f"could not remove incomplete file {output}: {cleanup}"
                if isinstance(exc, Exception):
                    raise OSError(f"{exc}. {message}") from cleanup
                exc.add_note(message)
        raise


def _publish(staged: Path, output: Path, data: bytes) -> None:
    if os.name == "nt":
        # Windows rename fails if the destination exists, including on FAT.
        staged.rename(output)
        return
    try:
        os.link(staged, output)
    except OSError as exc:
        if exc.errno not in {errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP, errno.EPERM}:
            raise
        _write_exclusive(output, data)


def write_new_bytes(output: Path, data: bytes, *, temporary_prefix: str) -> None:
    require_new_path(output)
    staged = None
    try:
        with NamedTemporaryFile(mode="wb", dir=output.parent,
                                prefix=temporary_prefix, suffix=".tmp", delete=False) as stream:
            staged = Path(stream.name)
            stream.write(data)
        try:
            _publish(staged, output, data)
        except FileExistsError as exc:
            raise FileExistsError(f"output already exists: {output}") from exc
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def write_new_text(output: Path, text: str, *, temporary_prefix: str) -> None:
    write_new_bytes(output, text.encode("utf-8"), temporary_prefix=temporary_prefix)
