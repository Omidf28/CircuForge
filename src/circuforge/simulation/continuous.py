"""Bounded live transients using one paused ngspice analysis per session."""
from collections import deque
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Event, Lock, Thread
import time

import numpy as np

from circuforge.domain.generator import Generator, validated_generator
from circuforge.domain.schematic import Schematic
from circuforge.simulation.meter import CONTINUOUS_PERIODS, _capture, meter_netlist
from circuforge.simulation.ngspice import MAX_OUTPUT_BYTES, SimulationError, preflight
from circuforge.simulation.probe_trace import read_plot
from circuforge.simulation.transient import check_drive
from circuforge.synthesis.schematic_ac import branches, track_resistances

FRAMES_PER_PERIOD = 10
MAX_FRAMES = CONTINUOUS_PERIODS * FRAMES_PER_PERIOD
WINDOW_FRAMES = 4 * FRAMES_PER_PERIOD
MAX_POINTS = 240_000
MAX_FRAME_POINTS = 5000


def _controls(sheet):
    """Only internal device names and numbers derived from validated parts."""
    result = {}
    for item in branches(sheet, transient=True):
        if item.kind == "W":
            left, right = track_resistances(item.value)
            result[f"r{item.ref}a"] = left
            result[f"r{item.ref}b"] = right
        elif item.kind in "SB":
            result[f"vc{item.ref}"] = int(item.value > 1)
    return result


def _layout(sheet):
    return (sheet.wires, sheet.bias_mv,
            tuple((p.ref, None if p.ref[0] in "WSB" else p.value) for p in sheet.parts))


class ContinuousRun:
    """A single worker owns ngspice. The UI exchanges immutable drawings and traces."""

    def __init__(self, sheet: Schematic, drive: Generator):
        self.sheet = sheet
        self.drive = validated_generator(drive)
        self.stopped = Event()
        self._lock = Lock()
        self._changes = deque(maxlen=16)
        self._latest = None
        self.limit = False

    def update(self, sheet: Schematic):
        """Coalesce dial motion while keeping distinct press and release edges."""
        if _layout(sheet) != _layout(self.sheet):
            self.stopped.set()
            return False
        contacts = tuple(p.value for p in sheet.parts if p.ref[0] in "SB")
        with self._lock:
            if self._changes and self._changes[-1][0] == contacts:
                self._changes.pop()
            self._changes.append((contacts, sheet))
        return True

    def latest(self):
        with self._lock:
            return self._latest

    def run(self, executable):
        drawing = self.sheet
        with open_transient(drawing, self.drive, executable) as session:
            deadline = time.monotonic()
            while not self.stopped.is_set():
                with self._lock:
                    if self._changes:
                        _, drawing = self._changes.popleft()
                capture = session.advance(drawing)
                with self._lock:
                    self._latest = capture
                if session.frame >= MAX_FRAMES or session.count >= MAX_POINTS:
                    self.limit = True
                    break
                # Timer boards run at 1x. Faster inputs use one input period per
                # wall second so even high-frequency traces remain inspectable.
                deadline = max(deadline + 1 / FRAMES_PER_PERIOD, time.monotonic())
                self.stopped.wait(max(0., deadline - time.monotonic()))


class TransientSession:
    """Keep the solver's capacitor, latch and time state between breakpoints."""

    def __init__(self, sheet, drive, directory, process, vectors):
        self.sheet, self.drive = sheet, drive
        self.directory, self.process = directory, process
        self.controls = _controls(sheet)
        self.frame = self.count = 0
        self.elapsed = 0.
        self.log_position = 0
        self.history = []
        self.aliases = {}
        # Leave tran1 intact. Copy only newly accepted samples into a
        # disposable plot, with unit-preserving names for binary export.
        self.export = ["let lastpoint=length(time)-1", "setplot new"]
        for index, label in enumerate(["time", *sorted(vectors)]):
            vector = label
            target = "time"
            if index:
                target = f"c{index}"
                current = label.startswith("i(")
                vector = label[2:-1] + ("#branch" if current else "")
                self.aliases[f"{label[0]}({target})"] = label
            self.export.append(f"let {target}=tran1.{vector}[tran1.firstpoint,tran1.lastpoint]")
        self.export.extend(["setscale time", "write frame.raw all", "destroy $curplot",
                            "setplot tran1", "echo complete > ready"])

    def _read(self, commands):
        raw, ready = self.directory / "frame.raw", self.directory / "ready"
        raw.unlink(missing_ok=True)
        ready.unlink(missing_ok=True)
        try:
            self.process.stdin.write(("\n".join(commands) + "\n").encode("ascii"))
            self.process.stdin.flush()
            while True:
                if self.process.poll() is not None:
                    raise SimulationError("interrupted", "Live simulator stopped before completing a frame")
                if ready.exists() and ready.stat().st_size:
                    break
                time.sleep(.002)
            with (self.directory / "session.log").open("rb") as log:
                log.seek(self.log_position)
                messages = log.read(65537).lower()
                self.log_position = log.tell()
            if len(messages) > 65536 or b"error:" in messages or b"simulation aborted" in messages:
                raise SimulationError("analysis_failed", "ngspice could not continue the transient")
            with raw.open("rb") as stream:
                return read_plot(stream.read(MAX_OUTPUT_BYTES + 1), set(self.aliases), "unknown", 2)
        except OSError as exc:
            raise SimulationError("interrupted", "Could not read a live ngspice frame") from exc

    def advance(self, sheet: Schematic):
        if self.frame >= MAX_FRAMES or self.count >= MAX_POINTS:
            raise SimulationError("limit", "Live session limit reached")
        if sheet is not self.sheet:
            sheet = Schematic.model_validate(sheet.model_dump())
            if _layout(sheet) != _layout(self.sheet):
                raise ValueError("Circuit changed. Stop the live session before rewiring.")
        commands = ["delete all"] if self.frame else ["set nomoremode", "set filetype=binary"]
        controls = self.controls if sheet is self.sheet else _controls(sheet)
        for ref, value in controls.items():
            if value != self.controls[ref]:
                if ref.startswith("vc"):
                    commands.append(f"alter vt{ref[2:]}={self.elapsed:.17g}")
                commands.append(f"alter {ref}={value:.12g}")
        target = (self.frame + 1) * self.drive.period / FRAMES_PER_PERIOD
        commands.extend([f"stop when time ge {target:.16g}", "resume" if self.frame else "run",
                         f"let firstpoint={self.count}", *self.export])
        trace = self._read(commands)
        t = trace.pop("time")
        step = self.drive.period / 500
        if (len(t) > MAX_FRAME_POINTS or (not self.frame and t[0] != 0)
                or (self.frame and not 0 < t[0] - self.elapsed <= 1.01 * step)
                or abs(t[-1] - target) > 1.01 * step
                or np.any(np.diff(t) <= 0) or np.max(np.diff(t)) > 1.01 * step):
            raise ValueError("Discontinuous or excessive live time grid")
        chunk = {self.aliases[name]: values for name, values in trace.items()}
        check_drive(t, chunk["v(in)"], self.drive)
        chunk["time"] = t
        self.count += len(t)
        self.elapsed = float(t[-1])
        self.frame += 1
        self.sheet, self.controls = sheet, controls
        self.history.append(chunk)
        while (len(self.history) > WINDOW_FRAMES or
               sum(len(part["time"]) for part in self.history) > MAX_FRAME_POINTS * 4):
            self.history.pop(0)
        window = {key: np.concatenate([part[key] for part in self.history]) for key in chunk}
        return _capture(sheet, self.drive, window)


@contextmanager
def open_transient(sheet: Schematic, drive: Generator, executable=None):
    """Use a private working directory and a watchdog even if a pipe write blocks."""
    drive = validated_generator(drive)
    sheet = Schematic.model_validate(sheet.model_dump())
    netlist, vectors = meter_netlist(sheet, drive, continuous=True)
    info = preflight(executable)
    with tempfile.TemporaryDirectory(prefix="cf-continuous-") as folder:
        directory = Path(folder)
        (directory / "circuit.cir").write_text(netlist, encoding="ascii")
        log = directory / "session.log"
        with log.open("wb") as output, subprocess.Popen(
            [info.executable, "-n", "-i", "circuit.cir"], cwd=directory, shell=False,
            stdin=subprocess.PIPE, stdout=output, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env={**os.environ, "LC_ALL": "C", "LANG": "C", "TERM": "dumb"},
        ) as process:
            session = TransientSession(sheet, drive, directory, process, vectors)
            done = Event()

            def guard():
                started = changed = time.monotonic()
                previous = 0
                while not done.wait(.05):
                    now = time.monotonic()
                    if session.frame != previous:
                        previous, changed = session.frame, now
                    if (now - changed > 5 or now - started > 360
                            or log.stat().st_size > MAX_OUTPUT_BYTES):
                        process.kill()
                        return

            watcher = Thread(target=guard, name="ngspice-live-watchdog", daemon=True)
            watcher.start()
            try:
                yield session
            finally:
                done.set()
                watcher.join()
                if process.poll() is None:
                    process.kill()
                process.wait()
