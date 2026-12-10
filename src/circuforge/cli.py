"""Local RC simulation and bounded optimizer comparison commands."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import platform
import sys

import numpy as np
import pydantic

from circuforge import __version__
from circuforge.domain.specs import CircuitCandidate, DesignSpec
from circuforge.optimization.search import SearchFailure, search
from circuforge.simulation.metrics import analytic_cutoff, cutoff_hz, passband_gain, response_matches_reference
from circuforge.simulation.ngspice import Ngspice, SimulationError, preflight
from circuforge.synthesis.rc import netlist


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ngspice", help="trusted local executable path (also CIRCUFORGE_NGSPICE)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("preflight", help="check actual simulator availability and version")
    comparison_report = sub.add_parser("comparison-report", help="audit a saved comparison and write a local HTML report")
    comparison_report.add_argument("--comparison", type=Path, required=True, help="directory created by compare")
    comparison_report.add_argument("--output", type=Path, required=True, help="new HTML file")
    response_export = sub.add_parser("response-export", help="export measured AC samples from a saved design")
    response_export.add_argument("--design", type=Path, required=True, help="saved design directory or ZIP")
    response_export.add_argument("--output", type=Path, required=True, help="new output file")
    response_export.add_argument("--format", choices=("csv", "png"), default="csv", help="output format (default: csv)")
    response_compare = sub.add_parser("response-compare", help="compare the responses of two saved designs")
    response_compare.add_argument("--design-a", type=Path, required=True, help="design A directory or ZIP")
    response_compare.add_argument("--design-b", type=Path, required=True, help="design B directory or ZIP")
    response_compare.add_argument("--output", type=Path, required=True, help="new output file")
    response_compare.add_argument("--format", choices=("png", "csv", "difference-png", "json"), default="png",
                                  help="output format (default: png overlay)")
    response_compare.add_argument("--max-gain-difference-db", type=float, metavar="DB",
                                  help="inclusive limit for absolute gain difference in the shared range")
    response_compare.add_argument("--max-phase-difference-deg", type=float, metavar="DEG",
                                  help="inclusive limit for absolute phase difference in the shared range")
    response_compare.add_argument("--frequency-band-hz", type=float, nargs=2, metavar=("MIN", "MAX"),
                                  help="compare only within this band, which both sweeps must cover")
    response_compare.add_argument("--require-within-limits", action="store_true",
                                  help="require at least one limit and exit 1 unless all requested limits are met")
    response_verify = sub.add_parser("response-verify", help="check the input response fingerprints in a saved report")
    response_verify.add_argument("--report", type=Path, required=True, help="JSON exported by response-compare")
    response_verify.add_argument("--design-a", type=Path, required=True, help="design A directory or ZIP")
    response_verify.add_argument("--design-b", type=Path, required=True, help="design B directory or ZIP")
    response_verify.add_argument("--recompute", action="store_true",
                                 help="also recalculate and verify the saved report results")
    response_verify.add_argument("--write-recomputed-report", type=Path, metavar="PATH",
                                 help="save a new comparison JSON when both fingerprints match (requires --recompute)")
    response_bundle = sub.add_parser("response-bundle", help="package a verified comparison and both design ZIPs")
    response_bundle.add_argument("--report", type=Path, required=True, help="saved comparison JSON")
    response_bundle.add_argument("--design-a", type=Path, required=True, help="design A ZIP")
    response_bundle.add_argument("--design-b", type=Path, required=True, help="design B ZIP")
    response_bundle.add_argument("--output", type=Path, required=True, help="new comparison bundle ZIP")
    verify_bundle = sub.add_parser("response-verify-bundle", help="verify a portable response comparison ZIP")
    verify_bundle.add_argument("--bundle", type=Path, required=True, help="ZIP created by response-bundle")
    verify_bundle.add_argument("--details", action="store_true", help="include verified comparison results in the receipt")
    extract_design = sub.add_parser("response-bundle-extract", help="save design A or B from a verified comparison ZIP")
    extract_design.add_argument("--bundle", type=Path, required=True, help="ZIP created by response-bundle")
    extract_design.add_argument("--design", choices=("A", "B"), required=True, help="design to extract")
    extract_design.add_argument("--output", type=Path, required=True, help="new measured design ZIP")
    export_bundle = sub.add_parser("response-bundle-export",
                                   help="export a table, plot or original report from a verified comparison ZIP")
    export_bundle.add_argument("--bundle", type=Path, required=True, help="ZIP created by response-bundle")
    export_bundle.add_argument("--format", choices=("png", "csv", "difference-png", "json", "html"), default="png",
                               help="output format (default: png overlay)")
    export_bundle.add_argument("--frequency-band-hz", type=float, nargs=2, metavar=("MIN", "MAX"),
                               help="export a CSV or JSON sub-band within the verified comparison range")
    export_bundle.add_argument("--output", type=Path, required=True, help="new CSV, PNG, JSON or HTML file")
    for command, help_text in (
        ("tolerance-report", "compute the cutoff interval for a saved measured RC design"),
        ("tolerance-budget", "compute component tolerance limits for a saved measured RC design"),
    ):
        tolerance = sub.add_parser(command, help=help_text)
        tolerance.add_argument("--design", type=Path, required=True, help="saved design directory or ZIP")
        tolerance.add_argument("--resistance-percent", type=float, required=True, help="symmetric R tolerance, 0 to 20")
        tolerance.add_argument("--capacitance-percent", type=float, required=True, help="symmetric C tolerance, 0 to 20")
        if command == "tolerance-budget":
            tolerance.add_argument("--equal-limit", action="store_true",
                                   help="include the maximum common percentage limit for R and C")
            tolerance.add_argument("--tradeoff-samples", type=int, metavar="N",
                                   help="sample the feasible R/C tolerance boundary at 2 to 101 points")
            tolerance.add_argument("--tradeoff-csv", type=Path, metavar="FILE",
                                   help="write the tradeoff to a new CSV (defaults to 51 samples)")
    design = sub.add_parser("design", help="shared typed design with JSON/CSV/PNG, raw history and ZIP export")
    design.add_argument("--request", type=Path, required=True, help="bounded structured design request JSON")
    design.add_argument("--output", type=Path, required=True, help="new artifact directory")
    sim = sub.add_parser("simulate", help="run a first-order RC sweep")
    sim.add_argument("--search", action="store_true", help="bounded deterministic R/C search for the spec target")
    sim.add_argument("--spec", type=Path, default=Path("examples/lowpass.json"))
    sim.add_argument("--resistance-ohm", type=float, default=1000.0)
    sim.add_argument("--capacitance-f", type=float, default=100e-9)
    sim.add_argument("--output", type=Path, required=True, help="new artifact directory")
    for command in ("optimize", "compare"):
        opt = sub.add_parser(command, help="run bounded baselines with recorded real SPICE evidence")
        opt.add_argument("--spec", type=Path, default=Path("examples/search.json"))
        opt.add_argument("--output", type=Path, required=True, help="new artifact directory")
        opt.add_argument("--seed", type=int, default=42)
        if command == "optimize":
            opt.add_argument("--method", choices=["random", "grid", "scipy", "analytic_rc"], default="scipy")
        else:
            opt.add_argument("--html", action="store_true", help="save an audited comparison.html in the output directory")
    args = parser.parse_args(argv)
    try:
        if args.command == "preflight":
            print(json.dumps({"status": "available", **asdict(preflight(args.ngspice))}, indent=2))
            return 0
        if args.command == "comparison-report":
            from circuforge.evaluation.comparison_report import write_comparison_report

            write_comparison_report(args.comparison, args.output)
            print(json.dumps({"status": "report_written", "output": str(args.output)}))
            return 0
        if args.command == "response-export":
            from circuforge.application import save_measured_response
            from circuforge.evaluation.design_acceptance import read_measured_design

            measured = read_measured_design(args.design)
            samples = save_measured_response(measured, args.output, output_format=args.format)
            print(json.dumps({"status": "response_written", "output": str(args.output),
                              "samples": samples, "measured_status": measured.status, "new_simulator_calls": 0}))
            return 0
        if args.command == "response-compare":
            from circuforge.evaluation.response_comparison import write_response_comparison

            if args.require_within_limits and args.max_gain_difference_db is None and args.max_phase_difference_deg is None:
                raise ValueError("--require-within-limits requires a gain or phase difference limit")
            report = write_response_comparison(
                args.design_a, args.design_b, args.output, output_format=args.format,
                max_gain_difference_db=args.max_gain_difference_db,
                max_phase_difference_deg=args.max_phase_difference_deg,
                frequency_band_hz=tuple(args.frequency_band_hz) if args.frequency_band_hz is not None else None,
            )
            print(json.dumps(report, indent=2, allow_nan=False))
            if args.require_within_limits and report["difference_assessment"]["status"] != "within_limits":
                return 1
            return 0
        if args.command == "response-verify":
            from circuforge.evaluation.response_comparison import verify_response_fingerprints

            verification = verify_response_fingerprints(args.report, args.design_a, args.design_b,
                                                        recompute=args.recompute,
                                                        recomputed_output=args.write_recomputed_report)
            print(json.dumps(verification, indent=2))
            return 0 if verification["status"] in {"responses_match", "comparison_matches"} else 1
        if args.command in {"response-bundle", "response-verify-bundle", "response-bundle-extract",
                            "response-bundle-export"}:
            from circuforge.evaluation.response_bundle import (
                export_response_bundle_comparison, extract_response_bundle_design, verify_response_bundle,
                write_response_bundle,
            )

            if args.command == "response-bundle":
                receipt = write_response_bundle(args.report, args.design_a, args.design_b, args.output)
            elif args.command == "response-bundle-extract":
                receipt = extract_response_bundle_design(args.bundle, args.design, args.output)
            elif args.command == "response-bundle-export":
                band = tuple(args.frequency_band_hz) if args.frequency_band_hz is not None else None
                receipt = export_response_bundle_comparison(
                    args.bundle, args.output, output_format=args.format, frequency_band_hz=band,
                )
            else:
                receipt = verify_response_bundle(args.bundle, include_comparison=args.details)
            print(json.dumps(receipt, indent=2, allow_nan=False))
            return 0 if receipt["status"] == "comparison_matches" else 1
        if args.command in {"tolerance-report", "tolerance-budget"}:
            from circuforge.domain.tolerance import ComponentTolerances
            from circuforge.evaluation.tolerance_report import format_tradeoff_csv, tolerance_budget, tolerance_report

            tolerances = ComponentTolerances(resistance_fraction=args.resistance_percent / 100,
                                             capacitance_fraction=args.capacitance_percent / 100)
            if args.command == "tolerance-budget":
                samples = args.tradeoff_samples
                if args.tradeoff_csv is not None and samples is None:
                    samples = 51
                report = tolerance_budget(args.design, tolerances, include_equal_limit=args.equal_limit,
                                          tradeoff_samples=samples)
                if args.tradeoff_csv is not None:
                    from circuforge.artifacts import write_new_text

                    points = ((row["resistance_fraction"], row["maximum_capacitance_fraction"])
                              for row in report["component_tolerance_tradeoff"])
                    write_new_text(args.tradeoff_csv, format_tradeoff_csv(points),
                                   temporary_prefix=".circuforge-tolerances-")
            else:
                report = tolerance_report(args.design, tolerances)
            print(json.dumps(report, indent=2, allow_nan=False))
            return 0
        if args.command == "design":
            from circuforge.application import load_request, run_design

            request = load_request(args.request)
            if args.output.exists():
                raise FileExistsError(f"output must be a new directory: {args.output}")
            result = run_design(request, Ngspice(args.ngspice), args.output)
            print(result.model_dump_json(indent=2))
            return 0 if result.status == "passed" else 1 if result.status == "target_missed" else 2
        if args.command in {"optimize", "compare"}:
            from circuforge.optimization.baselines import Options, compare, run_baseline

            spec = DesignSpec.model_validate_json(args.spec.read_text(encoding="utf-8"))
            Options(method=getattr(args, "method", "random"), seed=args.seed)
            if getattr(args, "method", None) != "analytic_rc":
                spec.require_unloaded("Baseline optimization or comparison")
                spec.require_continuous("Baseline optimization or comparison")
            if args.output.exists():
                raise FileExistsError(f"output must be a new directory: {args.output}")
            simulator = Ngspice(args.ngspice)
            results = (compare(spec, simulator, seed=args.seed, output=args.output)
                       if args.command == "compare" else
                       [run_baseline(spec, simulator, args.method, seed=args.seed, output=args.output)])
            summary = {"budget_per_method": spec.max_evaluations, "seed": args.seed,
                       "matched_actual_calls": len({r.simulator_calls for r in results}) == 1,
                       "results": [{"method": r.options.method, "simulator_calls": r.simulator_calls,
                                    "converged": r.converged, "failures": r.failures,
                                    "target_relative_error": r.best.relative_error if r.best else None,
                                    "stop_reason": r.stop_reason,
                                    "candidate": r.best.candidate.model_dump() if r.best else None}
                                   for r in results]}
            if args.command == "compare" and args.html:
                from circuforge.evaluation.comparison_report import write_comparison_report

                report = args.output / "comparison.html"
                write_comparison_report(args.output, report)
                summary["report_html"] = str(report)
            print(json.dumps(summary, indent=2, allow_nan=False))
            if args.command == "compare":
                return 0 if all(r.best is not None for r in results) else 1
            return 0 if results[0].converged else 1
        spec = DesignSpec.model_validate_json(args.spec.read_text(encoding="utf-8"))
        candidate = CircuitCandidate(topology=spec.filter_type, resistance_ohm=args.resistance_ohm, capacitance_f=args.capacitance_f)
        if args.search:
            spec.require_unloaded("Bisection search")
            spec.require_continuous("Bisection search")
        else:
            spec.validate_candidate(candidate)
        args.output.mkdir(parents=True, exist_ok=False)
        simulator = Ngspice(args.ngspice)
        searched = search(spec, simulator) if args.search else None
        if searched:
            candidate, result = searched.candidate, searched.simulation
        else:
            result = simulator.simulate(spec, candidate)
        # Save genuine raw evidence before metric extraction, including on metric failure.
        (args.output / "circuit.cir").write_text(result.netlist, encoding="ascii")
        (args.output / "stdout.log").write_text(result.stdout, encoding="utf-8")
        (args.output / "stderr.log").write_text(result.stderr, encoding="utf-8")
        try:
            measured = cutoff_hz(result.response, candidate.topology, passband=passband_gain(candidate, spec))
        except ValueError as exc:
            raise SimulationError("metric_error", str(exc), stdout=result.stdout,
                                  stderr=result.stderr, returncode=result.returncode) from exc
        analytic = analytic_cutoff(candidate, spec)
        analytic_error = abs(measured / analytic - 1)
        verified = analytic_error <= 0.001
        if verified and spec.has_external_resistance:
            verified = response_matches_reference(result.response, candidate, spec)
        target_error = abs(measured / spec.cutoff_hz - 1)
        report = {
            "status": "success", "spec": spec.model_dump(), "candidate": candidate.model_dump(),
            "measured_cutoff_hz": measured, "analytic_cutoff_hz": analytic,
            "analytic_relative_error": analytic_error, "target_relative_error": target_error,
            "analytic_check_passed": verified,
            "target_passed": target_error <= spec.relative_error_tolerance,
            "simulator_calls": searched.simulator_calls if searched else 1,
            "search_history": searched.history if searched else [],
            "search_method": "log-bounds bisection" if searched else None,
            "elapsed_s": sum(x["elapsed_s"] for x in searched.history) if searched else result.elapsed_s,
            "command": result.command, "returncode": result.returncode,
            "ngspice_version": result.version,
            "environment": {"python": platform.python_version(), "platform": platform.platform(),
                            "circuforge": __version__, "numpy": np.__version__, "pydantic": pydantic.__version__},
            "assumptions": [*spec.boundary_assumptions,
                            "ideal nominal E24 R/C values" if spec.value_policy == "e24" else "ideal continuous R/C values"],
            "cutoff_method": ("linear dB interpolation in log-frequency at half power relative to modeled passband"
                              if spec.has_external_resistance else
                              "linear dB interpolation in log-frequency at -10*log10(2), unity DC gain"),
        }
        (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        from circuforge.evaluation.records import write_response_csv

        response = result.response
        with (args.output / "response.csv").open("w", newline="", encoding="utf-8") as stream:
            write_response_csv(stream, zip(response.frequency_hz, response.transfer.real, response.transfer.imag,
                                           response.gain_db, response.phase_deg))
        print(json.dumps(report, indent=2))
        return 0 if report["analytic_check_passed"] and report["target_passed"] else 1
    except SimulationError as exc:
        error = {"status": exc.status, "error": str(exc), "returncode": exc.returncode,
                 "stdout": exc.stdout, "stderr": exc.stderr}
        if isinstance(exc, SearchFailure):
            error.update(exc.context())
        elif getattr(args, "search", False):
            # Failure during adapter preflight occurs before any AC call.
            error.update(spec=spec.model_dump(), simulator_calls=0, search_history=[],
                         search_method="log-bounds bisection")
        if getattr(args, "output", None) and args.output.is_dir():
            if isinstance(exc, SearchFailure):
                (args.output / "circuit.cir").write_text(netlist(exc.spec, exc.candidate), encoding="ascii")
                (args.output / "stdout.log").write_text(exc.stdout, encoding="utf-8")
                (args.output / "stderr.log").write_text(exc.stderr, encoding="utf-8")
            (args.output / "failure.json").write_text(json.dumps(error, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(error, indent=2), file=sys.stderr)
        return 2
    except (ValueError, OSError, ImportError) as exc:
        print(json.dumps({"status": "invalid_input_or_artifact", "error": str(exc)}), file=sys.stderr)
        return 2
