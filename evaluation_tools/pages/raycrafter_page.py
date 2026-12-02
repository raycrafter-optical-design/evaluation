"""Build the page of a design made in RayCrafter: RayCrafter against Zemax on its exported file.

Reads ``raycrafter_analysis/zemax_comparison.json`` (``from_raycrafter/compare_zemax.py``),
``design.json`` and ``zmx_export.json``, and writes ``HTML_summary/index.html`` in the shared page
frame. Verdicts are computed here from tolerances, the same for every such design.
"""

from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.export_record import RECORD_FILE
from evaluation_tools.pages.comparison import tally_counts
from evaluation_tools.pages.zemax_run import absolute, figure_html, row, table_html

FRAME_PATH = Path(__file__).with_name("page_wrapper.html")
REPOSITORY = "https://github.com/raycrafter-optical-design/evaluation/blob/main"
RAYCRAFTER = "https://github.com/raycrafter-optical-design/raycrafter"
AFOCAL_RAYS = (
    " With Afocal Image Space ticked Zemax's trace ends on the exit pupil, so its rays are carried"
    " on to the image plane."
)
SPOTS_CAPTION = (
    "Spot diagrams about the chief ray: Zemax's rays (open circles) and RayCrafter's (dots)."
)
RAY_DIFFERENCES_CAPTION = (
    "The rays both programs trace: worst difference at the image, against field."
)
LENS_DATA_HEADINGS = "".join(
    f'<th class="num">{heading}</th>' if numeric else f"<th>{heading}</th>"
    for heading, numeric in (
        ("Zemax #", True),
        ("Type", False),
        ("Radius, RayCrafter (mm)", True),
        ("Radius, Zemax (mm)", True),
        ("Thickness (mm)", True),
        ("Glass", False),
        ("Semi-diameter (mm)", True),
    )
)
TINY_MM = 1e-9  # spots smaller than this are perfect in both programs; their ratio means nothing


def relative_percent(pairs: list[dict]) -> float:
    """Largest relative difference (percent) of ``{"zemax", "raycrafter"}`` pairs."""
    worst = 0.0
    for pair in pairs:
        ours, theirs = abs(pair["raycrafter"]), abs(pair["zemax"])
        if max(ours, theirs) > TINY_MM:
            worst = max(worst, 100 * abs(ours / theirs - 1))
    return worst


def compared(entries: list[dict]) -> tuple[list[dict], list[str]]:
    """The entries both programs give, and the reasons RayCrafter gave for the rest."""
    both = [entry for entry in entries if "raycrafter" in entry and "zemax" in entry]
    reasons = [entry["declined"] for entry in entries if "declined" in entry]
    return both, reasons


def declined_note(reasons: list[str], total: int) -> str:
    """Says how many RayCrafter declined, and why (its own words)."""
    if not reasons:
        return ""
    return f"RayCrafter gives none for {len(reasons)} of {total}: “{reasons[0]}”"


def not_given(label: str, note: str) -> dict:
    """A row for something RayCrafter declines everywhere: no verdict, only the reason."""
    return {"label": label, "difference": "none", "tolerance": "", "note": note, "result": None}


def verdict_rows(results: dict) -> list[dict]:
    """Every verdict row that applies to this design."""
    fields, unit = results["fields"], results["field_unit"]
    prescription = results["prescription"]
    warnings = results["zemax_warnings"]
    explained = []
    if results["afocal"]:
        # With Afocal Image Space ticked, Zemax's ray trace stops on the exit pupil, so the run's
        # check compares the chief ray there with the operand's on the image: not a disagreement.
        explained = [text for text in warnings if "disagree on the chief ray" in text]
    rows = [
        row(
            "Zemax reads the aperture, fields, wavelength and afocal setting that were meant",
            float(len(warnings) - len(explained)),
            0,
            0,
            "warnings",
            "; ".join(warnings)
            + (
                ". Explained: with Afocal Image Space Zemax's ray trace ends on the exit pupil, "
                "not the image; carried on to the image, the rays agree (see Rays)"
                if explained
                else ""
            ),
        ),
        row(
            "Surfaces: thicknesses, gaps and semi-diameters",
            max(
                prescription["thickness_worst_difference_mm"],
                prescription["semi_diameter_worst_difference_mm"],
            ),
            1e-9,
            1e-6,
            "mm",
            "The project file against the lens data Zemax holds"
            + ("" if prescription["glasses_agree"] else ". The glass names differ"),
        ),
        row(
            "Surfaces: curvatures and conics",
            max(
                prescription["curvature_worst_difference_per_mm"],
                prescription["conic_worst_difference"],
            ),
            1e-12,
            1e-9,
            "",
            "Curvature in 1/mm",
        ),
        row(
            "Rays at the image, ray by ray: position",
            max(entry["ray_position_worst_difference_mm"] for entry in fields),
            1e-6,
            1e-3,
            "mm",
            f"The {fields[0]['rays_compared']} rays of each field that both programs trace",
        ),
        row(
            "Rays at the image, ray by ray: slope",
            max(entry["ray_slope_worst_difference"] for entry in fields),
            1e-8,
            1e-5,
            "",
            "dx/dz and dy/dz"
            + (
                ". The design has ideal (paraxial) lenses, which each program bends rays through "
                "in its own way"
                if any(s["type"].upper() == "PARAXIAL" for s in prescription["surfaces"])
                else ""
            ),
        ),
        row(
            "Chief ray at the image, every field",
            absolute(
                [entry["chief_ray_mm"]["raycrafter"] for entry in fields],
                [entry["chief_ray_mm"]["zemax"] for entry in fields],
            ),
            1e-6,
            1e-3,
            "mm",
        ),
    ]
    rows += first_order_rows(results["first_order"])
    rows += spot_rows(results)
    rows += wavefront_rows(results)
    rows += mtf_rows(fields, results["afocal"])
    if "distortion" in results:
        rows += distortion_rows(results["distortion"], unit, results["afocal"])
    if "field_curvature" in results and "declined" not in results["field_curvature"]:
        curvature = [results["field_curvature"][name] for name in ("tangential", "sagittal")]
        angles = results["field_curvature"]["angles_deg"]
        rows += [
            row(
                "Field curvature, change from the axis",
                max(entry["worst_difference_from_axis_mm"] for entry in curvature),
                1e-2,
                0.1,
                "mm",
                f"At {', '.join(f'{angle:g}' for angle in angles)}°, the angles RayCrafter plots",
            ),
            row(
                "Field curvature",
                max(entry["worst_difference_mm"] for entry in curvature),
                1e-2,
                0.1,
                "mm",
                "RayCrafter takes the best focus of a whole fan, Zemax that of rays near the chief "
                "ray, so they differ with spherical aberration",
            ),
        ]
    return rows


def first_order_rows(first: dict) -> list[dict]:
    """Focal length and f-number, or angular magnification."""
    if "angular_magnification" in first:
        pair = first["angular_magnification"]
        return [
            row(
                "Angular magnification (size)",
                relative_percent([pair]),
                1e-4,
                0.1,
                "%",
                "Zemax's from its paraxial pupils, RayCrafter's from real rays; RayCrafter's sign "
                "says whether the image is inverted",
            )
        ]
    return [
        row(
            "Focal length" + (" and f-number" if "f_number" in first else ""),
            relative_percent(list(first.values())),
            1e-4,
            0.1,
            "%",
        )
    ]


def spot_rows(results: dict) -> list[dict]:
    """RMS spot (or divergence), ray fans and through focus."""
    fields = results["fields"]
    if results["afocal"]:
        return [
            row(
                "Divergence of the leaving light, every field",
                relative_percent([entry["divergence_urad"] for entry in fields]),
                0.1,
                2,
                "%",
                "RayCrafter: RMS angle to the mean direction. Zemax: its RMS spot radius, which is "
                "an angle when the image space is afocal",
            )
        ]
    rows = [
        row(
            "RMS spot radius, every field",
            relative_percent([entry["rms_spot_mm"] for entry in fields]),
            0.1,
            2,
            "%",
            "Zemax by Gaussian quadrature, RayCrafter from its spot diagram",
        ),
        row(
            "Ray fans, tangential and sagittal",
            max(entry["ray_fan_worst_difference_mm"] for entry in fields),
            1e-6,
            1e-3,
            "mm",
        ),
    ]
    focus = [entry["through_focus"] for entry in fields if "zemax_mm" in entry["through_focus"]]
    if focus:
        rows.append(
            row(
                "RMS spot against focus",
                max(
                    100
                    * absolute(entry["raycrafter_mm"], entry["zemax_mm"])
                    / max(entry["zemax_mm"])
                    for entry in focus
                ),
                0.1,
                2,
                "% of the largest",
                "Where the two ranges overlap",
            )
        )
    scan = results.get("scan", {}).get("rms_spot_mm")
    if scan:
        pairs = [{"zemax": z, "raycrafter": r} for z, r in zip(scan["zemax"], scan["raycrafter"])]
        rows.append(
            row(
                "RMS spot against field",
                relative_percent(pairs),
                0.1,
                2,
                "%",
                "From the axis to the largest field, 21 angles",
            )
        )
    return rows


def wavefront_rows(results: dict) -> list[dict]:
    """RMS wavefront and Strehl ratio."""
    fields = results["fields"]
    rows = []
    scan = results.get("scan", {}).get("rms_wavefront_waves")
    if scan:
        pairs = [(z, r) for z, r in zip(scan["zemax"], scan["raycrafter"]) if r is not None]
        rows.append(
            row(
                "RMS wavefront against field",
                absolute([r for _, r in pairs], [z for z, _ in pairs]),
                1e-3,
                1e-2,
                "waves",
                f"Piston and tilt removed; at the largest field, Zemax {pairs[-1][0]:.4g} and "
                f"RayCrafter {pairs[-1][1]:.4g} waves"
                + (
                    ". The design has an ideal (paraxial) lens, whose optical path each program "
                    "works out in its own way"
                    if any(
                        s["type"].upper() == "PARAXIAL" for s in results["prescription"]["surfaces"]
                    )
                    else ""
                ),
            )
        )
    else:
        pairs = [entry["rms_wavefront_waves"] for entry in fields if "rms_wavefront_waves" in entry]
        if pairs:
            rows.append(
                row(
                    "RMS wavefront, every field",
                    absolute([p["raycrafter"] for p in pairs], [p["zemax"] for p in pairs]),
                    1e-3,
                    1e-2,
                    "waves",
                )
            )
    strehl = [entry["strehl"] for entry in fields if "not_run" not in entry["strehl"]]
    both, reasons = compared(strehl)
    if both:
        rows.append(
            row(
                "Strehl ratio, every field",
                absolute([s["raycrafter"] for s in both], [s["zemax"] for s in both]),
                5e-3,
                2e-2,
                "",
                " ".join(
                    filter(
                        None,
                        [
                            "Against Zemax's Huygens PSF, which prints three decimals.",
                            declined_note(reasons, len(strehl)),
                        ],
                    )
                ),
            )
        )
    elif reasons:
        rows.append(not_given("Strehl ratio", declined_note(reasons, len(strehl))))
    return rows


def mtf_rows(fields: list[dict], afocal: bool) -> list[dict]:
    """The two MTF plots, each against Zemax's FFT MTF."""
    if afocal:
        return []
    rows = []
    for key, label in (
        ("mtf", "MTF (one wavelength)"),
        ("all_wavelengths_mtf", "MTF (all wavelengths)"),
    ):
        entries = [entry[key] for entry in fields]
        numbers = [e for e in entries if "tangential" in e and e["frequencies_compared"] > 0]
        reasons = [e["declined"] for e in entries if "declined" in e]
        note = declined_note(reasons, len(entries))
        if not numbers:
            rows.append(not_given(label, note or "No frequency inside Zemax's range"))
            continue
        worst = max(max(e["tangential"], e["sagittal"]) for e in numbers)
        rows.append(
            row(
                label + ", every field",
                worst,
                5e-3,
                2e-2,
                "",
                " ".join(filter(None, ["At RayCrafter's own frequencies.", note])),
            )
        )
    return rows


def distortion_rows(distortion: dict, unit: str, afocal: bool) -> list[dict]:
    """Distortion curves and grid."""
    grid = distortion["grid_largest_percent"]
    rows = [
        row(
            "Grid distortion, largest",
            abs(grid["raycrafter"] - grid["zemax"]),
            5e-3,
            5e-2,
            "percentage points",
            f"Zemax {grid['zemax']:.4g} %" + (", on the leaving angles" if afocal else ""),
        )
    ]
    if unit == "mm":
        rows.append(
            row(
                "Distortion against object height",
                distortion["height_worst_difference_percent"],
                5e-3,
                5e-2,
                "percentage points",
            )
        )
        return rows
    for kind, label in (("f_tan", "f-tan"), ("f_theta", "f-theta")):
        edge = distortion[f"{kind}_at_edge_percent"]
        rows.append(
            row(
                f"Distortion, {label}",
                distortion[f"{kind}_worst_difference_percent"],
                5e-3,
                5e-2,
                "percentage points",
                f"At the largest field: Zemax {edge['zemax']:.4g} %, RayCrafter "
                f"{edge['raycrafter']:.4g} %"
                + (
                    ". For collimated output the two programs may define f-theta differently "
                    "(leaving angle or its tangent); not yet resolved"
                    if afocal and kind == "f_theta"
                    else ""
                ),
            )
        )
    return rows


# ------------------------------------------------------------------------- HTML ---
def prescription_html(results: dict) -> str:
    """The lens data, as Zemax holds it, beside the project's."""

    def number(value: float | None, decimals: int = 6) -> str:
        return "∞" if value is None else f"{value:.{decimals}f}".rstrip("0").rstrip(".")

    lines = []
    for surface in results["prescription"]["surfaces"]:
        kind = surface["type"] + (" (stop)" if surface["is_stop"] else "")
        index = surface["zemax_index"]
        glass = html.escape(surface["material"] or "")
        if glass:
            catalogue = (surface["zemax_catalogue"] or "").removesuffix(".AGF")
            glass += f' <span class="src">{html.escape(catalogue)}, n = {index:.6f}</span>'
        lines.append(
            f'      <tr><td class="num">{surface["surface"]}</td><td>{html.escape(kind)}</td>'
            f'<td class="num">{number(surface["radius_mm"])}</td>'
            f'<td class="num">{number(surface["zemax_radius_mm"])}</td>'
            f'<td class="num">{number(surface["thickness_mm"])}</td>'
            f'<td class="mono">{glass}</td>'
            f'<td class="num">{number(surface["semi_diameter_mm"], 3)}</td></tr>'
        )
    return "\n".join(lines)


def figures_html(figures: dict[str, str], field_labels: list[str]) -> str:
    """RayCrafter's plots with Zemax's points, in pairs."""
    folder = "raycrafter_analysis"
    captions = {
        "rms_vs_field": "RMS spot radius against field angle.",
        "wavefront_vs_field": "Strehl ratio and RMS wavefront against field angle.",
        "distortion": "Distortion, f-tan and f-theta.",
        "field_curvature": "Field curvature, tangential and sagittal.",
    }
    for kind, name in (("mtf", "one wavelength"), ("colour_mtf", "all wavelengths")):
        for number, label in enumerate(field_labels, start=1):
            captions[f"{kind}_field_{number}"] = f"MTF ({name}) at {label}."
    shown = [
        figure_html(folder, figures[key], text) for key, text in captions.items() if key in figures
    ]
    if not shown:
        return (
            "  <p>RayCrafter draws none of its plots against field angle or frequency for this "
            "design (one field on the axis, collimated light).</p>"
        )
    return "\n".join(
        '  <div class="pair">\n' + "\n".join(shown[i : i + 2]) + "\n  </div>"
        for i in range(0, len(shown), 2)
    )


def body_html(design_dir: Path, design: dict, results: dict, rows: list[dict]) -> str:
    """Every section of the page."""
    record = load_json(design_dir / RECORD_FILE)
    commit = results["versions"]["raycrafter_commit"]
    export_commit = record["versions"]["raycrafter_commit"]
    folder = f"{REPOSITORY}/designs/from_raycrafter/{design_dir.name}"
    unit = "°" if results["field_unit"] == "deg" else " mm"
    labels = [f"{entry['field']:g}{unit}" for entry in results["fields"]]
    figures = results["figs"]
    scored = [entry for entry in rows if entry["result"]]
    return f"""<section id="verdict">
  <h2>RayCrafter against Zemax</h2>
  <div class="callout warn"><strong class="h">This is RayCrafter's development branch</strong>
  <p>RayCrafter at commit <a href="{RAYCRAFTER}/commit/{commit}">{commit[:8]}</a> of
  <code>dev</code>, not the release on PyPI. The <code>.zmx</code> was exported at
  <a href="{RAYCRAFTER}/commit/{export_commit}">{export_commit[:8]}</a>.</p></div>
  <p>RayCrafter opens the project itself; Zemax (OpticStudio
  {html.escape(results["versions"]["opticstudio"])}) the <code>.zmx</code> RayCrafter exported from it.
  So a difference may be in the export, in a calculation, or in what a quantity means. Each row is
  the largest difference over every field ({", ".join(labels)}).</p>
{table_html(scored)}
{not_given_html([entry for entry in rows if not entry["result"]])}
</section>

<section id="layout">
  <h2>The design</h2>
  <p>{html.escape(design["summary"])}</p>
  <figure><div class="plate"><img src="../raycrafter_analysis/{figures["layout"]}" alt="RayCrafter's ray diagram"></div>
    <figcaption>RayCrafter's own ray diagram.</figcaption></figure>
</section>

<section id="rays">
  <h2>Rays</h2>
  <p>Both programs trace a hexapolar pupil, with the first point of each ring at +x, so the rays
  that both trace can be paired one by one: RayCrafter's spot diagram (6 rings) with Zemax's ray trace
  (10 rings).{AFOCAL_RAYS if results["afocal"] else ""}</p>
  <div class="pair">
{figure_html("raycrafter_analysis", figures["spots"], SPOTS_CAPTION)}
{figure_html("raycrafter_analysis", figures["ray_differences"], RAY_DIFFERENCES_CAPTION)}
  </div>
</section>

<section id="plots">
  <h2>RayCrafter's own plots</h2>
  <p>What RayCrafter's window and report draw, with Zemax's points over them (open markers).</p>
{figures_html(figures, labels)}
</section>

<section id="lens-data">
  <h2>Lens data</h2>
  <p>The radius and thickness in the project file beside the radius Zemax holds, with Zemax's
  catalogue and index for each glass.</p>
  <div class="scroll"><table>
  <thead><tr>{LENS_DATA_HEADINGS}</tr></thead>
  <tbody>
{prescription_html(results)}
  </tbody></table></div>
</section>

<section id="zemax-run">
  <h2>How Zemax was run</h2>
  <p>By <code>make_zemax_reference.py</code>, the same way for every design, on
  {html.escape(results["zemax_run"])}, on <code>{html.escape(record["zmx"])}</code> exactly as
  exported ({len(results["zemax_failed_steps"])} failed steps). <code>zmx_export.json</code> ties
  that file to the project, and the run refuses a file that does not fit it. What is asked for, and
  why: <a href="{folder}/zemax_analyses.md">zemax_analyses.md</a>; every file:
  <a href="{folder}/Zemax_reference_output">Zemax_reference_output</a>.</p>
</section>

<section id="reproduce" style="border-bottom:0">
  <h2>Reproduce</h2>
<pre>export UV_PROJECT_ENVIRONMENT=~/uv_venvs/evaluation_mac
uv run python -m evaluation_tools.from_raycrafter.export_zmx --check {design_dir.name}
uv run python -m evaluation_tools.from_raycrafter.compare_zemax {design_dir.name}
uv run python -m evaluation_tools.build_summary</pre>
  <p>{len(scored)} quantities compared.</p>
</section>
"""


def not_given_html(rows: list[dict]) -> str:
    """What RayCrafter declines to give, with its own reasons."""
    if not rows:
        return ""
    items = "".join(
        f"<p><strong>{html.escape(entry['label'])}</strong>: {html.escape(entry['note'])}</p>"
        for entry in rows
    )
    return f'  <div class="callout info"><strong class="h">Not compared</strong>{items}</div>'


def build_design(design_dir: Path) -> dict:
    """Write ``HTML_summary/index.html`` for one design made in RayCrafter.

    Returns
    -------
    dict
        Its entry for the landing page, with ``raycrafter_counts`` only. A design that Zemax has
        not been run on has no counts and no page.
    """
    design = load_json(design_dir / "design.json")
    entry = {"design": design, "dir_name": design_dir.name}
    path = design_dir / "raycrafter_analysis" / "zemax_comparison.json"
    if not path.exists():
        return entry
    results = load_json(path)
    rows = verdict_rows(results)
    body = body_html(design_dir, design, results, rows)
    versions = results["versions"]
    meta = [
        f"RayCrafter dev <b>{versions['raycrafter_commit'][:8]}</b>",
        f"Zemax <b>{html.escape(versions['opticstudio'])}</b>",
        f"λ <b>{', '.join(f'{w:g}' for w in design['wavelengths_um'])} µm</b>",
        f"Zemax run <b>{html.escape(results['zemax_run'])}</b>",
    ]
    frame = FRAME_PATH.read_text(encoding="utf-8")
    frame = re.sub(
        r"<footer>.*?</footer>",
        "<footer>Generated $GENERATED by <code>evaluation_tools/pages/raycrafter_page.py</code>. "
        "Zemax values come from our own Zemax run in <code>Zemax_reference_output/</code>.</footer>",
        frame,
        flags=re.S,
    )
    navigation = "\n".join(
        f'    <li><a href="#{match[1]}">{match[2]}</a></li>'
        for match in re.finditer(r'<section id="([\w-]+)"[^>]*>\s*<h2>(.*?)</h2>', body)
    )
    page = (
        frame.replace("@@TITLE@@", html.escape(design["title"]))
        .replace("@@TOOLS@@", "RayCrafter (dev)")
        .replace("@@LEDE@@", html.escape(design.get("lede", design["summary"])))
        .replace("@@META@@", "\n".join(f"    <span>{part}</span>" for part in meta))
        .replace("@@NAV@@", navigation)
        .replace("@@NOT_WORKING@@", "")
        .replace("@@BODY@@", body)
    )
    page = re.sub(r"<!--VIEWER-->.*?<!--/VIEWER-->", "", page, flags=re.S)
    page = page.replace("$GENERATED", date.today().isoformat())
    (design_dir / "HTML_summary").mkdir(exist_ok=True)
    (design_dir / "HTML_summary" / "index.html").write_text(page, encoding="utf-8")
    scored = [entry for entry in rows if entry["result"]]
    return entry | {"raycrafter_counts": tally_counts(scored)}
