"""Render a standalone HTML report from an audited comparison snapshot."""
from base64 import b64encode
from html import escape
from pathlib import Path

from circuforge.artifacts import write_new_text
from circuforge.evaluation.response_comparison import comparison_report_settings, write_response_comparison


def _range(bounds: dict | None) -> str:
    return f"{bounds['minimum']:.8g}–{bounds['maximum']:.8g} Hz" if bounds is not None else "No shared frequency range"


def _design_row(label: str, design: dict) -> str:
    topology = "Low-pass" if design["topology"] == "rc_lowpass" else "High-pass"
    target = "Target met" if design["measured_status"] == "passed" else "Target missed"
    return (
        f'<tr><th scope="row">{label}</th><td>{topology}</td>'
        f"<td>{design['measured_cutoff_hz']:.8g}</td><td>{design['target_cutoff_hz']:.8g}</td>"
        f"<td>{target}</td><td>{design['samples']}</td></tr>"
    )


def _difference_rows(comparison: dict) -> str:
    assessment = comparison.get("difference_assessment")
    metrics = assessment["metrics"] if assessment else {}
    rows = []
    for key, label, unit in (("gain_db", "Gain", "dB"), ("phase_deg", "Phase", "°")):
        peak = comparison["difference_peaks"][key]
        value = f"{peak['delta']:+.8g} {unit}" if peak is not None else "—"
        frequency = f"{peak['frequency_hz']:.8g} Hz" if peak is not None else "—"
        check = metrics.get(key)
        if check is None:
            limit, status = "—", "No limit"
        else:
            limit = f"{check['limit']:.8g} {unit}"
            status = {True: "Within limit", False: "Outside limit", None: "Unavailable"}[check["within_limit"]]
        rows.append(f'<tr><th scope="row">{label}</th><td>{value}</td><td>{frequency}</td>'
                    f"<td>{limit}</td><td>{status}</td></tr>")
    return "".join(rows)


def write_bundle_response_html(design_a: Path, design_b: Path, output: Path,
                               comparison: dict, bundle_sha256: str) -> None:
    """Write the checked details and plots from the same temporary design archives."""
    band, limits = comparison_report_settings(comparison)
    plots = (
        ("png", "Measured responses", "Comparison of the measured gain and phase of designs A and B"),
        ("difference-png", "Response differences", "Gain and phase differences for design B minus design A"),
    )
    figures = []
    for output_format, caption, alt in plots:
        if output_format == "difference-png" and not comparison["difference_samples"]:
            continue
        path = design_a.parent / f"response-{output_format}.png"
        write_response_comparison(
            design_a, design_b, path, output_format=output_format, frequency_band_hz=band,
            max_gain_difference_db=limits.get("gain_db"), max_phase_difference_deg=limits.get("phase_deg"),
        )
        encoded = b64encode(path.read_bytes()).decode("ascii")
        figures.append(f'<figure><figcaption>{caption}</figcaption>'
                       f'<img src="data:image/png;base64,{encoded}" width="1400" height="980" alt="{alt}"></figure>')

    assessment = comparison.get("difference_assessment")
    verdict = {
        "within_limits": "Within difference limits",
        "outside_limits": "Outside difference limits",
        "no_overlap": "Difference limits could not be checked",
    }[assessment["status"]] if assessment is not None else "No difference limits specified"
    band_line = (f"<dt>Selected band</dt><dd>{_range(comparison['comparison_band_hz'])}</dd>"
                 if band is not None else "")
    designs = _design_row("A", comparison["design_a"]) + _design_row("B", comparison["design_b"])
    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>CircuForge response comparison</title>
<style>
  :root {{ color-scheme: light; background: #edf3f5; color: #152b3c; font: 16px/1.5 system-ui, sans-serif; }}
  body {{ max-width: 66rem; margin: auto; padding: clamp(1rem, 4vw, 3rem); }}
  h1 {{ font-size: clamp(1.8rem, 4vw, 2.75rem); line-height: 1.1; margin-bottom: .5rem; }}
  section, figure {{ margin: 1.5rem 0; }}
  .notice {{ background: #fff; border-inline-start: .25rem solid #087f79; padding: .65rem 1rem; }}
  .table {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff; font-variant-numeric: tabular-nums; }}
  th, td {{ text-align: left; padding: .55rem .65rem; border-bottom: 1px solid #dbe4e8; }}
  thead {{ background: #dbe8ec; }}
  dl {{ display: grid; grid-template-columns: minmax(8rem, auto) 1fr; gap: .35rem 1rem; }}
  dt, figcaption {{ font-weight: 650; }}
  dd {{ margin: 0; }}
  img {{ display: block; background: #fff; width: 100%; height: auto; margin-top: .4rem; }}
  footer {{ color: #435b69; overflow-wrap: anywhere; }}
</style>
</head>
<body>
<main>
<h1>Verified RC response comparison</h1>
<p>Both archived measurements verified. The results were recalculated offline.</p>
<section aria-labelledby="designs">
<h2 id="designs">Measured designs</h2>
<div class="table"><table>
<thead><tr><th scope="col">Design</th><th scope="col">Filter</th><th scope="col">Measured cutoff (Hz)</th>
<th scope="col">Target cutoff (Hz)</th><th scope="col">Result</th><th scope="col">Recorded samples</th></tr></thead>
<tbody>{designs}</tbody>
</table></div>
</section>
<section aria-labelledby="differences">
<h2 id="differences">Differences · B minus A</h2>
<dl>
<dt>Cutoff difference</dt><dd>{comparison['cutoff_delta_hz_b_minus_a']:+.8g} Hz</dd>
<dt>Overlap</dt><dd>{_range(comparison['overlap_hz'])}</dd>
{band_line}
<dt>Aligned samples</dt><dd>{comparison['difference_samples']}</dd>
</dl>
<p class="notice">{verdict}</p>
<div class="table"><table>
<thead><tr><th scope="col">Response</th><th scope="col">Signed peak</th><th scope="col">Frequency</th>
<th scope="col">Absolute limit</th><th scope="col">Result</th></tr></thead>
<tbody>{_difference_rows(comparison)}</tbody>
</table></div>
</section>
{"".join(figures)}
</main>
<footer>Comparison ZIP SHA-256 <code>{escape(bundle_sha256)}</code></footer>
</body>
</html>
"""
    write_new_text(output, document, temporary_prefix=".circuforge-response-html-")
