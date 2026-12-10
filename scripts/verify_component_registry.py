"""Verify ideal passive registry entries against measured ngspice AC responses."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from circuforge.artifacts import require_new_path, write_new_text
from circuforge.domain.component_registry import PassiveComponent, read_passive_registry
from circuforge.simulation.ngspice import SimulationError, _execute, parse_ac, preflight

_ELEMENTS = {"resistor": "R", "capacitor": "C", "inductor": "L"}
_NODES = {"terminal_a": "in", "terminal_b": "out"}
_LOAD_OHM = 1000
_START_HZ, _STOP_HZ, _POINTS_PER_DECADE, _POINTS = 100, 100000, 10, 31
_TIMEOUT_S = 5.0
_MAX_COMPLEX_ERROR = 2e-6
_COMMAND = ["-n", "-b", "probe.cir"]
_KNOWN_DIAGNOSTICS = {
    "Warning: can't find the initialization file spinit.",
    "Warning: can't parse 'out#branch': ignored",
}


def _netlist(component: PassiveComponent) -> str:
    pin_1 = _NODES[component.pin_map.pin_1]
    pin_2 = _NODES[component.pin_map.pin_2]
    return (
        "CircuForge ideal passive registry verification\n"
        "V1 in 0 DC 0 AC 1\n"
        f"{_ELEMENTS[component.kind]}1 {pin_1} {pin_2} {component.nominal:.17g}\n"
        f"RLOAD out 0 {_LOAD_OHM}\n"
        ".options numdgt=15 width=200\n"
        f".ac dec {_POINTS_PER_DECADE} {_START_HZ} {_STOP_HZ}\n"
        ".print ac vr(out) vi(out)\n"
        ".end\n"
    )


def _expected(component: PassiveComponent, frequency: float) -> complex:
    omega = math.tau * frequency
    impedance = {
        "resistor": component.nominal,
        "capacitor": 1 / (1j * omega * component.nominal),
        "inductor": 1j * omega * component.nominal,
    }[component.kind]
    return _LOAD_OHM / (_LOAD_OHM + impedance)


def _probe(component: PassiveComponent, executable: str) -> dict:
    text = _netlist(component)
    result = {"component": component.model_dump(), "netlist": text, "status": "failed"}
    try:
        with TemporaryDirectory(prefix="circuforge-passive-") as workdir:
            (Path(workdir) / "probe.cir").write_text(text, encoding="ascii")
            stdout, stderr, code, elapsed = _execute(executable, _COMMAND, workdir, _TIMEOUT_S)
        result.update(stdout=stdout, stderr=stderr, return_code=code, elapsed_s=elapsed)
        response = parse_ac(stdout, 1.0, _POINTS)
        if not all(math.isclose(float(frequency), _START_HZ * 10 ** (index / _POINTS_PER_DECADE),
                                rel_tol=1e-6)
                   for index, frequency in enumerate(response.frequency_hz)):
            raise ValueError("Measured frequencies differ from the requested AC grid")
        error = max(abs(complex(measured) - _expected(component, float(frequency)))
                    for frequency, measured in zip(response.frequency_hz, response.transfer, strict=True))
        result.update(sample_count=_POINTS, maximum_complex_error=error)
        diagnostics = {line.strip() for line in stderr.splitlines() if line.strip()}
        unexpected = sorted(diagnostics - _KNOWN_DIAGNOSTICS)
        if unexpected:
            raise ValueError("Unexpected simulator diagnostics: " + "; ".join(unexpected))
        if error > _MAX_COMPLEX_ERROR:
            raise ValueError("AC error exceeded the acceptance threshold")
        result["status"] = "passed"
    except SimulationError as exc:
        result.update(error=str(exc), simulator_status=exc.status, stdout=exc.stdout,
                      stderr=exc.stderr, return_code=exc.returncode)
    except (OSError, ValueError) as exc:
        result["error"] = str(exc)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new JSON report path")
    parser.add_argument("--ngspice", help="trusted executable override")
    args = parser.parse_args(argv)
    try:
        args.output = args.output.resolve()
        require_new_path(args.output)
        registry, data = read_passive_registry(args.registry)
        report = {"policy": "ideal-passive-ac-v1", "registry_sha256": sha256(data).hexdigest(),
                  "schema_version": registry.schema_version, "ngspice_args": _COMMAND,
                  "load_ohm": _LOAD_OHM, "maximum_allowed_complex_error": _MAX_COMPLEX_ERROR,
                  "timeout_s_per_probe": _TIMEOUT_S, "probe_attempts": 0, "cases": []}
        try:
            info = preflight(args.ngspice)
        except SimulationError as exc:
            report.update(status="blocked", reason=exc.status, error=str(exc))
        else:
            cases = [_probe(component, info.executable) for component in registry.components]
            passed = sum(case["status"] == "passed" for case in cases)
            report.update(status="passed" if passed == len(cases) else "failed",
                          ngspice_executable=info.executable, ngspice_version=info.version,
                          probe_attempts=len(cases), passed=passed, cases=cases)
        write_new_text(args.output, json.dumps(report, indent=2, allow_nan=False) + "\n",
                       temporary_prefix=".circuforge-passive-registry-")
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(f"{report['status']}: {report.get('passed', 0)}/{report['probe_attempts']} passive AC probes")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
