"""Single real transient plot from ngspice's native binary batch output."""
import numpy as np

from circuforge.domain.generator import Generator
from circuforge.simulation.ngspice import MAX_OUTPUT_BYTES
from circuforge.simulation.transient import _check_input


def read_trace(data: bytes, vectors: set[str], drive: Generator) -> dict[str, np.ndarray]:
    """Require an exact typed column set. The producer runs on this same host."""
    result = read_plot(data, vectors, "Transient Analysis", drive.cycles * 500 + 1)
    _check_input(result["time"], result["v(in)"], drive)
    return result


def read_plot(data: bytes, vectors: set[str], plot: str, minimum: int) -> dict[str, np.ndarray]:
    """Check a real binary plot, including the scale, labels and units."""
    if len(data) > MAX_OUTPUT_BYTES:
        raise ValueError("Excessive probe data")
    header, marker, payload = data.partition(b"Binary:\n")
    if not marker or len(header) > 16384:
        raise ValueError("Missing binary probe header")
    fields = {}
    lines = iter(header.decode("ascii").splitlines())
    for line in lines:
        if line == "Variables:":
            break
        name, _, value = line.partition(":")
        if name in ("Plotname", "Flags", "No. Variables", "No. Points"):
            if name in fields:
                raise ValueError("Duplicate probe metadata")
            fields[name] = value.strip()
    if (fields.get("Plotname") != plot or fields.get("Flags") != "real"
            or int(fields.get("No. Variables", "0")) != 1 + len(vectors)):
        raise ValueError("Unexpected probe plot")
    count = int(fields.get("No. Points", "0"))
    if not minimum <= count <= 50000:
        raise ValueError("Incomplete or excessive probe recording")
    labels = []
    for index, line in enumerate(lines):
        number, label, unit = line.lower().split()
        expected = "time" if index == 0 else "current" if label.startswith("i(") else "voltage"
        if int(number) != index or unit != expected:
            raise ValueError("Unexpected probe column")
        labels.append(label)
    if (len(labels) != 1 + len(vectors) or labels[0] != "time" or set(labels[1:]) != vectors
            or len(payload) != count * len(labels) * 8):
        raise ValueError("Incomplete or unexpected probe columns")
    samples = np.frombuffer(payload, dtype="=f8").reshape(count, len(labels))
    if not np.isfinite(samples).all():
        raise ValueError("Nonfinite probe data")
    return dict(zip(labels, samples.T))
