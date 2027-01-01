"""Non-loading voltage and current probes for the bounded schematic generator."""
from dataclasses import asdict, dataclass, replace
from functools import cached_property
import json
from pathlib import Path
import tempfile

import numpy as np

from circuforge.domain.generator import Generator, validated_generator
from circuforge.domain.schematic import Schematic
from circuforge.simulation.ngspice import SimulationError, _execute, preflight
from circuforge.simulation.probe_trace import read_trace
from circuforge.simulation.resistance import Resistance, resistance_table
from circuforge.simulation.thermal import thermal_report
from circuforge.simulation.transient import _source, channel_metrics
from circuforge.synthesis.schematic_ac import branches, component_lines


def _sensor(pin: str) -> str:
    return "vs" + pin.replace(".", "x").lower()


def _voltage(net: str) -> str:
    return "v(" + {"VIN": "in", "VOUT": "out"}.get(net, net.lower()) + ")"


CONTINUOUS_PERIODS = 300


def meter_netlist(sheet: Schematic, drive: Generator | str, *, continuous=False) -> tuple[str, set[str]]:
    g = validated_generator(drive)
    elements = branches(sheet, transient=True)
    vectors = {_voltage(net) for net in sheet.nets().values() if net != "GND"}
    vectors.add("i(v1)")
    lines = ["CircuForge probes", f"V1 in 0 {_source(g, continuous=continuous)}"]
    instrumented = []
    for part in elements:
        terminals = []
        for index, node in enumerate(part.nodes, 1):
            sensor = _sensor(f"{part.ref}.{index}")
            internal = "n" + sensor
            # Positive branch current flows from the external net into the pin.
            lines.append(f"{sensor} {node} {internal} 0")
            vectors.add(f"i({sensor})")
            terminals.append(internal)
        instrumented.append(replace(part, nodes=tuple(terminals)))
    lines.extend(component_lines(tuple(instrumented), contact_ramp=.005*g.period if continuous else None))
    step = g.period / 500
    periods = CONTINUOUS_PERIODS + 1 if continuous else g.cycles
    lines.append(f".tran {step:.15g} {periods*g.period:.15g} 0 {step:.15g}")
    lines.extend(".save " + name for name in sorted(vectors))
    return "\n".join([*lines, ".end", ""]), vectors


def _average(t: np.ndarray, signal: np.ndarray) -> float:
    return float(np.dot(np.diff(t), signal[:-1] + signal[1:]) / (2 * (t[-1] - t[0])))


def _mean_product(t: np.ndarray, v: np.ndarray, i: np.ndarray) -> float:
    """Integrate the quadratic product of two linearly interpolated traces."""
    # Simpson's rule is exact on each interval, including fast generator ramps.
    weighted = (v[:-1] * i[:-1] + v[1:] * i[1:]
                + (v[:-1] + v[1:]) * (i[:-1] + i[1:]))
    return float(np.dot(np.diff(t), weighted) / (6 * (t[-1] - t[0])))


@dataclass(frozen=True)
class MeterCapture:
    sheet: Schematic
    generator: Generator
    time_s: np.ndarray
    nets: dict[str, str]
    volts: dict[str, np.ndarray]
    amps: dict[str, np.ndarray]
    watts: dict[str, np.ndarray]

    @cached_property
    def dc_pairs(self) -> dict[tuple[str, str], Resistance]:
        return resistance_table(self.sheet)

    def resistance(self, positive: str, negative: str = "J1.3") -> Resistance:
        a, b = sorted((self.nets[positive], self.nets[negative]))
        return self.dc_pairs[a, b]

    def voltage(self, positive: str, negative: str = "J1.3") -> np.ndarray:
        return self.volts[self.nets[positive]] - self.volts[self.nets[negative]]

    def current(self, location: str | tuple[str, str]) -> np.ndarray:
        """Into a terminal, or from the first endpoint to the second along a wire."""
        if isinstance(location, str):
            return self.amps[location]
        a, b = location
        if location not in self.sheet.wires and (b, a) not in self.sheet.wires:
            raise ValueError("Select a wire in the captured schematic")
        # A bridge carries the sum of the currents drawn on the far side.
        links = {pin: set() for pin in self.nets}
        for left, right in self.sheet.wires:
            if {left, right} != {a, b}:
                links[left].add(right)
                links[right].add(left)
        seen, todo = set(), {b}
        while todo:
            pin = todo.pop()
            seen.add(pin)
            todo.update(links[pin] - seen)
        if a in seen:
            raise ValueError("Parallel ideal wires have no unique current. Pick a pin instead.")
        return np.sum([self.amps[p] for p in sorted(seen)], axis=0)

    def readings(self, signal: np.ndarray) -> dict[str, float]:
        dc = _average(self.time_s, signal)
        return {"dc": dc, "rms": channel_metrics(self.time_s, signal)["rms_v"],
                "ac_rms": channel_metrics(self.time_s, signal - dc)["rms_v"],
                "min": float(signal.min()), "max": float(signal.max())}

    @property
    def power(self) -> dict[str, float]:
        return {part.ref: sum(_mean_product(self.time_s, self.volts[self.nets[p]], self.amps[p])
                              for p in part.pins)
                for part in sorted(self.sheet.parts, key=lambda p: p.ref)}

    def save(self, output: Path, version: str) -> None:
        columns = {"time_s": self.time_s}
        for unit, signals in (("V", self.volts), ("A", self.amps), ("W", self.watts)):
            columns.update({f"{name}_{unit}": signal for name, signal in signals.items()})
        np.savetxt(output / "probes.csv", np.column_stack(tuple(columns.values())), delimiter=",",
                   header=",".join(columns), comments="", fmt="%.16g")
        power = self.power
        report = {
            "analysis": "meter", "ngspice": version, "generator": self.generator.model_dump(),
            "samples": len(self.time_s), "stop_s": float(self.time_s[-1]), "input_checked": True,
            "pins": self.nets, "net_v": {n: self.readings(v) for n, v in self.volts.items()},
            "pin_a": {pin: self.readings(i) for pin, i in self.amps.items()},
            "mean_w": power, "sum_w": sum(power.values()),
            "resistance": {
                "mode": "DC network with external sources unplugged, open C and shorted L",
                "pairs": [{"nets": [a, b], **asdict(result)}
                          for (a, b), result in self.dc_pairs.items()]},
            "thermal": thermal_report(self).summary(),
            "integration": "Full capture. Linear voltage and current between samples.",
            "convention": "Current into pin. Positive terminal power absorbed. J1 represents VIN "
                          "and the common ground return. Five-pin U includes load current at the "
                          "rails and excludes quiescent draw. Three-pin U omits supply currents.",
        }
        (output / "measurement.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _capture(sheet: Schematic, g: Generator, trace: dict[str, np.ndarray]) -> MeterCapture:
    t = trace["time"]
    nets = dict(sorted(sheet.nets().items()))
    volts = {"GND": np.zeros_like(t)}
    for net in sorted(set(nets.values()) - {"GND"}):
        volts[net] = trace[_voltage(net)]
    amps = {pin: trace[f"i({_sensor(pin)})"] for pin in nets if not pin.startswith("J1.")}
    amps.update({"J1.1": trace["i(v1)"], "J1.2": np.zeros_like(t)})
    # The implicit P1 and ideal op-amp returns also meet at J1 ground.
    amps["J1.3"] = -sum((i for p, i in amps.items() if nets[p] == "GND"), np.zeros_like(t))
    watts = {part.ref: sum(volts[nets[p]] * amps[p] for p in part.pins)
             for part in sorted(sheet.parts, key=lambda p: p.ref)}
    if any(not np.isfinite(p).all() for p in watts.values()):
        raise ValueError("Power exceeds measurement range")
    return MeterCapture(sheet, g, t, nets, volts, amps, watts)


def measure_meter(sheet: Schematic, output: Path, executable: str | None = None,
                  *, drive: Generator | str) -> MeterCapture:
    g = validated_generator(drive)
    circuit, vectors = meter_netlist(sheet, g)
    info = preflight(executable)
    output.mkdir(parents=True, exist_ok=False)
    sheet.save(output / "schematic.json")
    (output / "circuit.cir").write_text(circuit, encoding="ascii")
    with tempfile.TemporaryDirectory(prefix="cf-probes-") as work:
        raw = Path(work) / "trace.raw"
        (Path(work) / "circuit.cir").write_text(circuit, encoding="ascii")
        stdout, stderr, _, _ = _execute(info.executable, ["-n", "-b", "-r", raw.name, "circuit.cir"],
                                         work, 10., extra_output=raw)
        (output / "stdout.log").write_text(stdout, encoding="utf-8")
        (output / "stderr.log").write_text(stderr, encoding="utf-8")
        try:
            result = _capture(sheet, g, read_trace(raw.read_bytes(), vectors, g))
        except (OSError, ValueError) as exc:
            raise SimulationError("parse_error", str(exc), stdout=stdout, stderr=stderr) from exc
    result.save(output, info.version)
    return result
