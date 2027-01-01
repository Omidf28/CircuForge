"""Typed desktop input and a single background job, independent of Tk widgets."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import math
from pathlib import Path
from queue import Empty, Queue
from tempfile import TemporaryDirectory
from threading import Thread
from typing import TYPE_CHECKING, Callable, Literal
from uuid import uuid4

from pydantic import TypeAdapter

from circuforge.application import load_request, run_design
from circuforge.artifacts import write_new_text
from circuforge.contracts import DesignRequest, DesignResult
from circuforge.domain.rc import rc_shape
from circuforge.domain.specs import CircuitCandidate, DesignSpec, Termination, validate_source_resistance
from circuforge.simulation.ngspice import Ngspice

if TYPE_CHECKING:
    from circuforge.domain.generator import Generator
    from circuforge.domain.schematic import Schematic
    from circuforge.simulation.schematic import SheetMeasurement
    from circuforge.simulation.transient import Capture
    from circuforge.simulation.meter import MeterCapture
    from circuforge.evaluation.response_comparison import ResponseComparisonPlot

TOPOLOGIES = {"Low-pass": "rc_lowpass", "High-pass": "rc_highpass"}
MODES = ("Analytic design", "Simulate R/C")
VALUE_POLICIES = {"Continuous": "continuous", "E24": "e24"}
LOAD_RESISTANCE = TypeAdapter(Termination)


@dataclass(frozen=True)
class FormValues:
    topology: str = "Low-pass"
    mode: str = MODES[0]
    target_hz: str = "2300"
    tolerance_pct: str = "0.1"
    r_min_ohm: str = "100"
    r_max_ohm: str = "10000"
    c_min_nf: str = "10"
    c_max_nf: str = "1000"
    resistance_ohm: str = "1000"
    capacitance_nf: str = "100"
    value_policy: str = "Continuous"
    source_impedance_ohm: str = "0"
    load_ohm: str = ""


def number(value: str, label: str) -> float:
    try:
        result = float(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{label}: enter a positive number (scientific notation is supported)") from exc
    if not math.isfinite(result) or result <= 0:
        raise ValueError(f"{label}: enter a finite number greater than zero")
    return result


def build_request(values: FormValues) -> DesignRequest:
    """Convert explicitly labeled ohm/nF/percent fields to the existing SI contract."""
    if values.topology not in TOPOLOGIES or values.mode not in MODES:
        raise ValueError("Choose a supported RC filter and design mode")
    if values.value_policy not in VALUE_POLICIES:
        raise ValueError("Choose a supported component value policy")
    policy = VALUE_POLICIES[values.value_policy]

    def capacitance_f(text: str, label: str) -> float:
        nanofarads = number(text, label)
        if policy == "e24":
            # Convert nominal decimal input without stepping across an exact E24 bound.
            return float(Decimal(str(nanofarads)).scaleb(-9))
        return nanofarads * 1e-9

    target = number(values.target_hz, "Target cutoff")
    topology = TOPOLOGIES[values.topology]
    candidate = None
    source = validate_source_resistance(float(values.source_impedance_ohm))
    load: float | Literal["infinite"] = "infinite"
    if values.load_ohm.strip():
        load = LOAD_RESISTANCE.validate_python(number(values.load_ohm, "Load resistance"))
    if values.mode == "Simulate R/C":
        candidate = CircuitCandidate(topology=topology,
                                     resistance_ohm=number(values.resistance_ohm, "Resistance"),
                                     capacitance_f=capacitance_f(values.capacitance_nf, "Capacitance"))
        # The chosen candidate may miss the target; broad physical bounds permit
        # measuring that miss without relabeling it as an infeasible search.
        resistance = {"minimum": 1e-3, "maximum": 1e12}
        capacitance = {"minimum": 1e-15, "maximum": 1.0}
        reference = rc_shape(topology, candidate.resistance_ohm, source, load).cutoff_hz(candidate.capacitance_f)
    else:
        resistance = {"minimum": number(values.r_min_ohm, "Minimum resistance"),
                      "maximum": number(values.r_max_ohm, "Maximum resistance")}
        capacitance = {"minimum": capacitance_f(values.c_min_nf, "Minimum capacitance"),
                       "maximum": capacitance_f(values.c_max_nf, "Maximum capacitance")}
        reference = target
    start = max(1e-9, min(target, reference) / 100)
    stop = min(1e15, max(target, reference) * 100)
    if not start < target < stop:
        raise ValueError("Target cutoff must lie strictly between 1e-9 and 1e15 Hz")
    density = max(10, min(100, math.floor(1000 / math.log10(stop / start))))
    spec = DesignSpec(filter_type=topology, cutoff_hz=target, value_policy=policy,
                      source_impedance_ohm=source, load=load,
                      resistance_ohm=resistance, capacitance_f=capacitance,
                      relative_error_tolerance=number(values.tolerance_pct, "Allowed error (%)") / 100,
                      max_evaluations=1, timeout_s=2.0,
                      sweep={"start_hz": start, "stop_hz": stop, "points_per_decade": density})
    return DesignRequest(spec=spec, method="simulate" if candidate else "analytic_rc", candidate=candidate)


def validate_desktop_request(request: DesignRequest) -> DesignRequest:
    request = DesignRequest.model_validate(request.model_dump())
    if (request.method not in {"simulate", "analytic_rc"} or request.spec.max_evaluations != 1 or
            request.spec.timeout_s > 2 or request.spec.sweep.expected_points > 1001):
        raise ValueError("Desktop runs require simulate/analytic_rc, one call, <=2 seconds/call and <=1001 AC samples")
    return request


def load_form_request(path: Path) -> tuple[DesignRequest, FormValues]:
    if not path.is_file():
        raise ValueError("Choose a saved design request file")
    return prepare_form_request(load_request(path))


def prepare_form_request(request: DesignRequest) -> tuple[DesignRequest, FormValues]:
    """Keep the original typed settings alongside their editable form representation."""
    request = validate_desktop_request(request)
    spec = request.spec
    candidate = request.candidate or CircuitCandidate(topology=spec.filter_type)
    topology = next(label for label, value in TOPOLOGIES.items() if value == spec.filter_type)
    policy = next(label for label, value in VALUE_POLICIES.items() if value == spec.value_policy)
    values = FormValues(
        topology=topology,
        mode="Simulate R/C" if request.method == "simulate" else "Analytic design",
        target_hz=f"{spec.cutoff_hz:.15g}",
        tolerance_pct=f"{100 * spec.relative_error_tolerance:.15g}",
        r_min_ohm=f"{spec.resistance_ohm.minimum:.15g}",
        r_max_ohm=f"{spec.resistance_ohm.maximum:.15g}",
        c_min_nf=f"{1e9 * spec.capacitance_f.minimum:.15g}",
        c_max_nf=f"{1e9 * spec.capacitance_f.maximum:.15g}",
        resistance_ohm=f"{candidate.resistance_ohm:.15g}",
        capacitance_nf=f"{1e9 * candidate.capacitance_f:.15g}",
        value_policy=policy,
        source_impedance_ohm=f"{spec.source_impedance_ohm:.15g}",
        load_ohm="" if spec.load == "infinite" else f"{spec.load:.15g}",
    )
    return request, values


def save_form_request(request: DesignRequest, path: Path) -> None:
    if path.suffix.lower() != ".json":
        raise ValueError("Choose a new .json file")
    data = validate_desktop_request(request).model_dump_json(indent=2) + "\n"
    write_new_text(path, data, temporary_prefix=".circuforge-request-")


def execute_run(request: DesignRequest, output: Path, executable: str | None) -> DesignResult:
    request = validate_desktop_request(request)
    simulator = Ngspice(executable)
    output.parent.mkdir(parents=True, exist_ok=True)
    return run_design(request, simulator, output)


RunKind = Literal["design", "schematic", "comparison", "response_comparison", "response_verification",
                  "response_bundle_verification", "response_bundle_export", "response_bundle_design_export",
                  "response_bundle_comparison_export", "saved_design", "saved_zip", "saved_bundle_design"]


@dataclass(frozen=True)
class RunEvent:
    output: Path
    result: DesignResult | None = None
    error: str | None = None
    kind: RunKind = "design"
    difference_assessment: dict | None = None
    frequency_band_hz: tuple[float, float] | None = None
    response_verification: dict | None = None
    bundle_design: Literal["A", "B"] | None = None
    response_plot: ResponseComparisonPlot | None = None
    measurement: SheetMeasurement | Capture | MeterCapture | None = None


class RunController:
    """One job at a time; the worker never reads or writes a Tk object.

    start/poll belong to the UI thread. Busy stays true until the UI consumes the
    completion, even if the worker has already stopped. Design and offline
    jobs share the slot, and closing waits for the current job.
    """
    def __init__(self, runner: Callable = execute_run):
        self._runner = runner
        self._events: Queue[RunEvent] = Queue(maxsize=1)
        self.busy = False

    def start(self, request: DesignRequest, root: Path, executable: str | None = None) -> Path:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        request = validate_desktop_request(request)
        root = root.expanduser().resolve()
        output = root / f"run-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:10]}"
        self._launch(output, lambda: RunEvent(output, result=self._runner(request, output, executable)), "design")
        return output

    def start_continuous(self, stream, executable: str | None = None):
        if self.busy:
            raise RuntimeError("A desktop job is already running")

        def run():
            stream.run(executable)
            return RunEvent(Path(), kind="schematic")

        self._launch(Path(), run, "schematic")

    def start_schematic(self, sheet: Schematic, root: Path, executable: str | None = None,
                        *, drive: Generator | str | None = None, meter: bool = False,
                        preview: bool = False) -> Path:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        from circuforge.simulation.meter import measure_meter, meter_netlist
        from circuforge.simulation.schematic import measure_sheet
        from circuforge.simulation.transient import measure_transient, transient_netlist
        from circuforge.synthesis.schematic_ac import branches

        if preview and drive is None:
            raise ValueError("A live preview requires a transient drive")
        if meter:
            if drive is None:
                raise ValueError("Select a generator waveform for the meter")
            meter_netlist(sheet, drive)
        elif drive is None:
            branches(sheet)
        else:
            transient_netlist(sheet, drive)
        output = root.expanduser().resolve() / f"schematic-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:10]}"

        def run():
            if preview:
                with TemporaryDirectory(prefix="cf-preview-") as folder:
                    measure = measure_meter if meter else measure_transient
                    result = measure(sheet, Path(folder) / "trace", executable, drive=drive)
            elif drive is None:
                result = measure_sheet(sheet, output, executable)
            else:
                measure = measure_meter if meter else measure_transient
                result = measure(sheet, output, executable, drive=drive)
            return RunEvent(output, kind="schematic", measurement=result)

        self._launch(output, run, "schematic")
        return output

    def start_comparison(self, comparison: Path, output: Path) -> Path:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        comparison = comparison.expanduser().resolve()
        output = output.expanduser().absolute()

        def render():
            from circuforge.evaluation.comparison_report import write_comparison_report

            write_comparison_report(comparison, output)
            return RunEvent(output, kind="comparison")

        self._launch(output, render, "comparison")
        return output

    def start_saved_design(self, path: Path, *, archive: bool = False) -> None:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        from circuforge.evaluation.design_acceptance import read_saved_design, read_saved_design_zip

        path = path.expanduser().resolve()
        reader = read_saved_design_zip if archive else read_saved_design
        kind: RunKind = "saved_zip" if archive else "saved_design"
        self._launch(path, lambda: RunEvent(path, result=reader(path), kind=kind), kind)

    def start_response_comparison(self, displayed: DesignResult, comparison: Path, output: Path,
                                  *, output_format: Literal["png", "csv", "difference-png", "json"] = "png",
                                  max_gain_difference_db: float | None = None,
                                  max_phase_difference_deg: float | None = None,
                                  frequency_band_hz: tuple[float, float] | None = None) -> None:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        comparison = comparison.expanduser().resolve()
        output = output.expanduser().absolute()

        def render():
            from circuforge.evaluation.response_comparison import write_response_comparison

            report = write_response_comparison(
                displayed, comparison, output, output_format=output_format,
                max_gain_difference_db=max_gain_difference_db, max_phase_difference_deg=max_phase_difference_deg,
                frequency_band_hz=frequency_band_hz,
            )
            return RunEvent(output, kind="response_comparison", difference_assessment=report.get("difference_assessment"),
                            frequency_band_hz=frequency_band_hz)

        self._launch(output, render, "response_comparison")

    def start_response_verification(self, displayed: DesignResult, report: Path, comparison: Path,
                                    *, recompute: bool = False, recomputed_output: Path | None = None) -> None:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        report = report.expanduser().resolve()
        comparison = comparison.expanduser().resolve()
        if recomputed_output is not None:
            chosen_output = recomputed_output.expanduser()
            recomputed_output = chosen_output.parent.resolve() / chosen_output.name

        def verify():
            from circuforge.evaluation.response_comparison import verify_response_fingerprints

            result = verify_response_fingerprints(report, displayed, comparison, recompute=recompute,
                                                  recomputed_output=recomputed_output)
            return RunEvent(report, kind="response_verification", response_verification=result)

        self._launch(report, verify, "response_verification")

    def start_response_bundle_verification(self, bundle: Path, *,
                                           mode: Literal["verify", "inspect", "plot"] = "verify") -> None:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        bundle = bundle.expanduser().resolve()

        def verify():
            from circuforge.evaluation.response_bundle import load_response_bundle_plot, verify_response_bundle

            if mode == "plot":
                result, plot = load_response_bundle_plot(bundle)
            else:
                result = verify_response_bundle(bundle, include_comparison=mode == "inspect")
                plot = None
            return RunEvent(bundle, kind="response_bundle_verification", response_verification=result, response_plot=plot)

        self._launch(bundle, verify, "response_bundle_verification")

    def start_response_bundle_export(self, report: Path, design_a: Path, design_b: Path, output: Path) -> None:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        report, design_a, design_b = (path.expanduser().resolve() for path in (report, design_a, design_b))
        output = output.expanduser()
        output = output.parent.resolve() / output.name

        def pack():
            from circuforge.evaluation.response_bundle import write_response_bundle

            result = write_response_bundle(report, design_a, design_b, output)
            return RunEvent(output, kind="response_bundle_export", response_verification=result)

        self._launch(output, pack, "response_bundle_export")

    def start_response_bundle_design(self, bundle: Path, design: Literal["A", "B"]) -> None:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        bundle = bundle.expanduser().resolve()

        def reopen():
            from circuforge.evaluation.response_bundle import read_response_bundle_design

            result = read_response_bundle_design(bundle, design)
            return RunEvent(bundle, result=result, kind="saved_bundle_design", bundle_design=design)

        self._launch(bundle, reopen, "saved_bundle_design")

    def start_response_bundle_design_export(self, bundle: Path, design: Literal["A", "B"], output: Path) -> None:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        bundle = bundle.expanduser().resolve()
        output = output.expanduser()
        output = output.parent.resolve() / output.name

        def export():
            from circuforge.evaluation.response_bundle import extract_response_bundle_design

            receipt = extract_response_bundle_design(bundle, design, output)
            return RunEvent(output, kind="response_bundle_design_export", response_verification=receipt,
                            bundle_design=design)

        self._launch(output, export, "response_bundle_design_export")

    def start_response_bundle_comparison_export(self, bundle: Path, output: Path,
                                                output_format: Literal["png", "csv", "difference-png", "json", "html"]) -> None:
        if self.busy:
            raise RuntimeError("A desktop job is already running")
        bundle = bundle.expanduser().resolve()
        output = output.expanduser()
        output = output.parent.resolve() / output.name

        def export():
            from circuforge.evaluation.response_bundle import export_response_bundle_comparison

            receipt = export_response_bundle_comparison(bundle, output, output_format=output_format)
            return RunEvent(output, kind="response_bundle_comparison_export", response_verification=receipt)

        self._launch(output, export, "response_bundle_comparison_export")

    def _launch(self, output: Path, run: Callable[[], RunEvent], kind: RunKind) -> None:
        self.busy = True

        def work():
            try:
                event = run()
            except Exception as exc:
                event = RunEvent(output, error=f"{type(exc).__name__}: {exc}", kind=kind)
            self._events.put(event)

        try:
            Thread(target=work, name=f"circuforge-desktop-{kind}", daemon=True).start()
        except RuntimeError:
            self.busy = False
            raise

    def poll(self) -> RunEvent | None:
        try:
            event = self._events.get_nowait()
        except Empty:
            return None
        self.busy = False
        return event
