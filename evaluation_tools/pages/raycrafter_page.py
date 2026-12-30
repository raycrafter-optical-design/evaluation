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

from evaluation_tools import retired
from evaluation_tools.designs import load_json
from evaluation_tools.differences import largest
from evaluation_tools.from_raycrafter.export_record import RECORD_FILE
from evaluation_tools.from_zemax import black_box_splice
from evaluation_tools.from_zemax.zemax_settings import POLARISATION
from evaluation_tools.pages import definitions, linear_mapping, tolerances, zemax_spread
from evaluation_tools.pages.comparison import tally_counts, verdicts
from evaluation_tools.pages.cut_beam_rows import cut_beam_rows
from evaluation_tools.pages.downloads import insert_downloads
from evaluation_tools.pages.evaluation_plane_section import evaluation_plane_rows
from evaluation_tools.pages.footprint_section import footprint_figures_html, footprint_rows
from evaluation_tools.pages.light_guide_rows import light_guide_rows, losses_html, method_html
from evaluation_tools.pages.opd_probe_rows import opd_probe_rows
from evaluation_tools.pages.output import write_page
from evaluation_tools.pages.plate_tilt_section import plate_tilt_rows
from evaluation_tools.pages.predictions_section import predictions_html
from evaluation_tools.pages.progress_section import insert_design_progress
from evaluation_tools.pages.raycrafter_image_rows import (
    distortion_rows,
    extra_field_rows,
    mtf_rows,
    spot_rows,
    strehl_explanation,
    wavefront_rows,
)
from evaluation_tools.pages.raycrafter_rows import (
    chief_ray_row,
    field_curvature_rows,
    first_order_rows,
    glass_rows,
    is_unscored_sampling_warning,
    light_through_rows,
    mirror_rows,
    mirrored_pupil,
    paired_ray_rows,
    scan_configuration_rows,
    stopped_rows,
    stops_rays,
    unpaired_rays_row,
)
from evaluation_tools.pages.raycrafter_sections import (
    design_layout_html,
    not_working_html,
    numbers_html,
    straight_layout_html,
    tested_html,
    zemax_layouts_html,
)
from evaluation_tools.pages.refused_export_page import (
    is_refused,
    refused_body_html,
    refused_rows,
)
from evaluation_tools.pages.rows import (
    not_compared_html,
    row,
)
from evaluation_tools.pages.seidel_ideal_section import seidel_ideal_rows
from evaluation_tools.pages.seidel_section import seidel_rows
from evaluation_tools.pages.spider_section import spider_rows
from evaluation_tools.pages.tissue_cone_rows import tissue_cone_rows
from evaluation_tools.pages.tolerancing_builds_section import (
    builds_rows,
    sensitivity_rows,
)
from evaluation_tools.pages.tolerancing_section import tolerancing_rows
from evaluation_tools.pages.working_conditions import conditions_of
from evaluation_tools.pages.zemax_run_page import (
    IMAGE_SIMULATION_WINDOW,
    figure_html,
    run_when,
    table_html,
)
from evaluation_tools.pages.zernike_section import zernike_rows
from evaluation_tools.pages.zmx_round_trip_rows import zmx_round_trip_rows
from evaluation_tools.raycrafter_label import raycrafter_label, version_callout

FRAME_PATH = Path(__file__).with_name("page_wrapper.html")
REPOSITORY = "https://github.com/raycrafter-optical-design/evaluation/blob/main"
RAYCRAFTER = "https://github.com/raycrafter-optical-design/raycrafter"
OPERANDS_IGNORE_APERTURES = (
    "Some rays are stopped, and Zemax's RMS operands count them all the same, so there is no "
    "number of Zemax's to compare with"
)
WAVEFRONT_MAP_NOTE = (
    "At fields {fields}, where Zemax's apertures stop rays, Zemax's Wavefront Map of the rays "
    "that get through; its RMS operand counts the stopped rays too (evaluation #72)"
)
AFOCAL_RAYS = (
    " With Afocal Image Space ticked Zemax's trace ends on the exit pupil, so its rays are carried"
    " on to the image plane."
)
SPOTS_CAPTION = (
    "Spot diagrams about the chief ray: Zemax's rays (red rings) and RayCrafter's (blue dots); "
    "where they agree each dot sits in a ring."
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


def verdict_rows(results: dict) -> list[dict]:
    """Every verdict row that applies to this design."""
    fields, unit = results["fields"], results["field_unit"]
    prescription = results["prescription"]
    # Zemax's remarks on the accuracy of an analysis are not about how it read the file.
    # Only those of an analysis no row scores (the FFT MTF, which the MTF rows report as not
    # comparable; a Wavefront Map no row compares); a warning of any other stays in the row.
    sampling = [
        text for text in results["zemax_warnings"] if is_unscored_sampling_warning(text, fields)
    ]
    # Nor is a printout Zemax did not write (raycrafter #623), with which nothing is compared.
    printout = f"{POLARISATION}/ray_trace_"
    warnings = [
        text
        for text in results["zemax_warnings"]
        if text not in sampling and not text.startswith(printout)
    ]
    explained = []
    if results["afocal"]:
        # With Afocal Image Space ticked, Zemax's ray trace stops on the exit pupil, so the run's
        # check compares the chief ray there with the operand's on the image: not a disagreement.
        explained = [text for text in warnings if "disagree on the chief ray" in text]
    rows = [
        row(
            "Zemax reads the aperture, fields, wavelength and afocal setting that were meant",
            float(len(warnings) - len(explained)),
            tolerances.ZEMAX_WARNINGS,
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
            largest(
                [
                    prescription["thickness_worst_difference_mm"],
                    prescription["semi_diameter_worst_difference_mm"],
                ]
            ),
            tolerances.PRESCRIPTION_LENGTH,
            "The project file against the lens data Zemax holds"
            + ("" if prescription["glasses_agree"] else ". The glass names differ"),
        ),
        row(
            "Surfaces: curvatures and conics",
            largest(
                [
                    prescription["curvature_worst_difference_per_mm"],
                    prescription["conic_worst_difference"],
                ]
            ),
            tolerances.PRESCRIPTION_CURVATURE,
            "Curvature in 1/mm",
        ),
    ]
    rows += glass_rows(results.get("glasses", []))
    rows += mirror_rows(results.get("mirrors"))
    if "light_guide" in results:  # a fibre end: its throughput, not the field analyses
        return rows + light_guide_rows(results["light_guide"])
    if "cut_beam" in results:  # its rays cannot be paired one by one with Zemax's
        return rows + first_order_rows(results["first_order"]) + cut_beam_rows(results["cut_beam"])
    # Rays are scored at the fields where they pair, and the others say they are not compared.
    unpaired = [entry for entry in fields if not entry.get("rays_paired", True)]
    scored = [entry for entry in fields if "rays_compared" in entry]
    if scored:
        rows += paired_ray_rows(scored, prescription)
    if unpaired:
        rows.append(unpaired_rays_row(unpaired))
    rows += light_through_rows(fields)
    rows.append(chief_ray_row(fields))
    rows += stopped_rows(fields)
    rows += first_order_rows(results["first_order"])
    rows += spot_rows(results)
    rows += tissue_cone_rows(fields)
    rows += wavefront_rows(results)
    rows += mtf_rows(fields, results["afocal"], unit)
    rows += extra_field_rows(
        results.get("extra_fields", []), results["afocal"], results.get("scan", {})
    )
    rows += scan_configuration_rows(results.get("scan_configurations", []))
    rows += footprint_rows(results.get("footprints", []), mirrored_pupil(fields))
    rows += seidel_rows(results.get("seidel"))
    rows += seidel_ideal_rows(results.get("seidel_ideal"))
    rows += zernike_rows(results.get("zernike"))
    rows += plate_tilt_rows(results.get("plate_tilt"))
    rows += zmx_round_trip_rows(results.get("zmx_round_trip"))
    rows += spider_rows(results.get("spider"))
    rows += tolerancing_rows(results.get("tolerancing"))
    rows += builds_rows(results.get("tolerancing_builds"))
    rows += sensitivity_rows(results.get("tolerancing_sensitivity"))
    if "per_ray_opd" in results:  # the ideal-lens probe (raycrafter #217)
        rows += opd_probe_rows(results["per_ray_opd"])
    if "distortion" in results:
        rows += distortion_rows(results["distortion"], unit, results["afocal"])
    rows += field_curvature_rows(results)
    rows += evaluation_plane_rows(results.get("evaluation_plane"))
    return rows


# ------------------------------------------------------------------------- HTML ---
def prescription_html(results: dict) -> str:
    """The lens data, as Zemax holds it, beside the project's."""

    def number(value: float | None, decimals: int = 6) -> str:
        return "∞" if value is None else f"{value:.{decimals}f}".rstrip("0").rstrip(".")

    def number_or_dash(value: float | None, decimals: int = 6) -> str:
        # RayCrafter has no size for the planes of a black box
        return "–" if value is None else number(value, decimals)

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
            f'<td class="num">{number_or_dash(surface["semi_diameter_mm"], 3)}</td></tr>'
        )
    return "\n".join(lines)


def figures_html(figures: dict[str, str], field_labels: list[str]) -> str:
    """RayCrafter's plots with Zemax's points, in pairs."""
    folder = "raycrafter_analysis"
    captions = {
        "stopped_rays": "The pupil of each field: the rays Zemax lets through and those it stops.",
        "height_distortion": "Distortion against object height.",
        "rms_vs_field": "RMS spot radius against field angle.",
        "wavefront_vs_field": "Strehl ratio and RMS wavefront against field angle.",
        "distortion": "Distortion, f-tan and f-theta.",
        "image_simulation": (
            "A chessboard imaged by RayCrafter (geometric, one wavelength) and by Zemax: Geometric "
            "Image Analysis (its picture even in field angle, so straighter through a scan lens), "
            "and Image Simulation geometric and with diffraction. Each panel is "
            "scaled to its own brightest. Not scored. " + IMAGE_SIMULATION_WINDOW
        ),
        "grid_distortion": (
            "Grid distortion: the image of a square grid of field points in both programs (offsets "
            "from the ideal grid magnified as stated), and RayCrafter's distortion minus Zemax's at "
            "each of Zemax's points. Not scored."
        ),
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
    return '  <div class="pair">\n' + "\n".join(shown) + "\n  </div>"


def rays_html(results: dict) -> str:
    """The section on the rays: paired one by one, or for a stopped-down design only shown."""
    figures = results["figs"]
    spots = figure_html("raycrafter_analysis", figures["spots"], SPOTS_CAPTION, wide=True)
    if "cut_beam" in results:
        ours = (
            "RayCrafter fits its pattern to the opening when few of its rays get through"
            if results["cut_beam"]["solve"] == "none"
            else "RayCrafter fits its pattern to the opening"
        )
        return f"""<section id="rays">
  <h2>Rays</h2>
  <p>An aperture stops all but a small part of the beam. Zemax traces a dense hexapolar pupil, of
  which only the middle gets through; {ours}. The rays are therefore not
  paired.{AFOCAL_RAYS if results["afocal"] else ""}</p>
{spots}
</section>
"""
    unpaired = [entry for entry in results["fields"] if not entry.get("rays_paired", True)]
    fitted = any(
        entry.get("light_through", {}).get("raycrafter_pattern_refitted") for entry in unpaired
    )
    fitted_note = ", and RayCrafter has fitted its pattern to the opening" if fitted else ""
    if "ray_differences" not in figures:  # no field where the rays pair
        where = "At every field an" if len(unpaired) == len(results["fields"]) else "An"
        return f"""<section id="rays">
  <h2>Rays</h2>
  <p>{where} aperture or rim stops part of the beam, and the pupil points that get through
  differ between the programs{fitted_note}, so the rays are not paired: the share of the pupil
  that gets through is scored instead.{AFOCAL_RAYS if results["afocal"] else ""}</p>
{spots}
</section>
"""
    partly = ""
    if unpaired:
        fields = ", ".join(f"{entry['field']:g}" for entry in unpaired)
        partly = (
            f" At field {fields} an aperture stops part of the beam and the points that get "
            "through differ, so the rays there are not paired (the share of the pupil that gets "
            "through is scored instead)."
        )
    differences = figure_html(
        "raycrafter_analysis", figures["ray_differences"], RAY_DIFFERENCES_CAPTION
    )
    return f"""<section id="rays">
  <h2>Rays</h2>
  <p>Both programs trace a hexapolar pupil, with the first point of each ring at +x, so the rays
  that both trace can be paired one by one: RayCrafter's rays are launched at the
  points of Zemax's {results["fields"][0].get("zemax_ray_rings", 10)}
  rings.{partly}{AFOCAL_RAYS if results["afocal"] else ""}</p>
  <div class="pair">
{spots}
{differences}
  </div>
</section>
"""


def stopped_overlay_note(fields: list[dict]) -> str:
    """A warning for plots against field where apertures stop rays."""
    if not any(stops_rays(entry) for entry in fields):
        return ""
    return (
        "  <p>Some rays are stopped. Zemax's RMS spot and RMS wavefront against field count them "
        "all the same, so those two plots do not compare like with like where they are.</p>\n"
    )


def plots_html(results: dict, labels: list[str]) -> str:
    """RayCrafter's own plots; a stopped-down design has only the pupil that Zemax's rays cross."""
    if "cut_beam" in results:
        if "stopped_rays" not in results["figs"]:
            return ""
        caption = (
            "The entrance pupil: the rays Zemax lets through and those it stops, "
            "and the edge of the light RayCrafter lets through."
        )
        return f"""<section id="plots">
  <h2>The entrance pupil</h2>
{figure_html("raycrafter_analysis", results["figs"]["stopped_rays"], caption)}
</section>
"""
    return f"""<section id="plots">
  <h2>RayCrafter's own plots</h2>
  <p>What RayCrafter's window and report draw, with Zemax's points over them (open markers).</p>
{stopped_overlay_note(results["fields"])}{figures_html(results["figs"], labels)}
</section>
"""


def merged_fields_html(results: dict) -> str:
    """A sentence on the bench's beams that Zemax has only as another field (the export writes
    each pair of absolute angles once), or "" if there are none."""
    merged = results.get("fields_merged_by_the_export", [])
    if not merged:
        return ""

    def angles(y_deg: float, x_deg: float) -> str:
        return f"{y_deg:g}°" if x_deg == 0 else f"{y_deg:g}° (x {x_deg:g}°)"

    beams = ", ".join(angles(each["angle_deg"], each["angle_x_deg"]) for each in merged)
    kept = ", ".join(
        angles(each["same_as_angle_deg"], each["same_as_angle_x_deg"]) for each in merged
    )
    return (
        f"  <p>The bench's beam at {beams} is not compared: RayCrafter's export writes each pair "
        f"of absolute angles once (for round parts the sign makes no difference), so Zemax "
        f"traces it as its {kept} field.</p>\n"
    )


def zemax_source_html(design_dir: Path, zmx_name: str) -> str:
    """What Zemax was given: the export exactly as written, or with a vendor's black box put in
    place of its placeholder (``from_zemax/black_box_splice.py``)."""
    name = f"<code>{html.escape(zmx_name)}</code>"
    text = black_box_splice.read_zmx_text(design_dir / zmx_name)
    if black_box_splice.has_placeholder(text):
        return f"{name} as exported, with the vendor's black box put in place of its placeholder"
    return f"{name} exactly as exported"


def light_guide_body_html(design_dir: Path, design: dict, results: dict, rows: list[dict]) -> str:
    """Every section of the page of a light guide: the design, the throughput rows, where the
    light goes, the rays, the lens data and how Zemax was run (``from_raycrafter/
    light_guide_throughput.py``)."""
    record = load_json(design_dir / RECORD_FILE)
    export_commit = record["versions"]["raycrafter_commit"]
    folder = f"{REPOSITORY}/designs/from_raycrafter/{design_dir.name}"
    when = run_when(design_dir) or results["zemax_run"]
    guide = results["light_guide"]
    scored = [entry for entry in rows if entry["result"]]
    image = figure_html(
        "raycrafter_analysis",
        results["figs"]["light_guide_image"],
        "Where a sample of the rays land on the image surface in each program: dots on the "
        "detector (black ring) are filled, those beside it open.",
    )
    return f"""{design_layout_html(design_dir, design, results)}{tested_html(design)}<section id="verdict">
  <h2>RayCrafter against Zemax</h2>
  {version_callout(results["versions"])}
  <p>The <code>.zmx</code> was exported at
  <a href="{RAYCRAFTER}/commit/{export_commit}">{export_commit[:8]}</a>. It holds neither the
  detector nor the guide's light, so Zemax's number is a count of its own rays.</p>
{table_html(scored)}
{not_compared_html([entry for entry in rows if not entry["result"]])}
</section>

<section id="losses">
  <h2>Where the light goes</h2>
  <p>Shares of all the light the fibre emits, lost at each place. No verdict: RayCrafter's are from
  its Light delivered, Zemax's from the surface that first stopped each ray.</p>
{losses_html(guide)}
</section>

<section id="rays">
  <h2>The rays</h2>
{method_html(guide)}
{image}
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
  {html.escape(when)}, on {zemax_source_html(design_dir, record["zmx"])}
  ({len(results["zemax_failed_steps"])} failed steps). <code>zmx_export.json</code> ties
  that file to the project. What is asked for, and why:
  <a href="{folder}/zemax_analyses.md">zemax_analyses.md</a>; every file:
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


def body_html(design_dir: Path, design: dict, results: dict, rows: list[dict]) -> str:
    """Every section of the page."""
    if "light_guide" in results:
        return light_guide_body_html(design_dir, design, results, rows)
    record = load_json(design_dir / RECORD_FILE)
    export_commit = record["versions"]["raycrafter_commit"]
    folder = f"{REPOSITORY}/designs/from_raycrafter/{design_dir.name}"
    when = run_when(design_dir) or results["zemax_run"]
    unit = "°" if results["field_unit"] == "deg" else " mm"
    labels = [f"{entry['field']:g}{unit}" for entry in results["fields"]]
    figures = results["figs"]
    scored = [entry for entry in rows if entry["result"]]
    return f"""{design_layout_html(design_dir, design, results)}{tested_html(design)}<section id="verdict">
  <h2>RayCrafter against Zemax</h2>
  {version_callout(results["versions"])}
  <p>The <code>.zmx</code> was exported at
  <a href="{RAYCRAFTER}/commit/{export_commit}">{export_commit[:8]}</a>.</p>
  <p>RayCrafter opens the project itself; Zemax (OpticStudio
  {html.escape(results["versions"]["opticstudio"])}) the <code>.zmx</code> RayCrafter exported from it.
  So a difference may be in the export, in a calculation, or in what a quantity means. Each row is
  the largest difference over every field ({", ".join(labels)}).</p>
{merged_fields_html(results)}{table_html(scored)}
{not_compared_html([entry for entry in rows if not entry["result"]])}
{retired.note_html(design_dir)}
</section>

{predictions_html(design_dir)}{strehl_explanation(results)}
{"" if "layout_3d" in figures else straight_layout_html(design_dir)}{rays_html(results)}
{plots_html(results, labels)}
{footprint_figures_html(results.get("footprints", []), figures)}{zemax_layouts_html(design_dir, results)}
{numbers_html(results)}<section id="lens-data">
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
  {html.escape(when)}, on {zemax_source_html(design_dir, record["zmx"])}
  ({len(results["zemax_failed_steps"])} failed steps). <code>zmx_export.json</code> ties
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


def annotated_rows(design_dir: Path, design: dict, results: dict) -> list[dict]:
    """The verdict rows, with the definitions, spreads and notes that apply to this design."""
    conditions = conditions_of(
        design, results, reference=design_dir / "Zemax_reference_output" / "as_exported"
    )
    with tolerances.working_conditions(conditions):
        rows = zemax_spread.annotate_rows(verdict_rows(results), zemax_spread.summarise(results))
        rows = definitions.raycrafter_definitions(
            rows,
            results.get("first_order", {}),
            design_dir / "Zemax_reference_output" / "as_exported",
        )
        rows = definitions.f_number_definition(
            rows,
            results.get("first_order", {}),
            design_dir / "Zemax_reference_output" / "as_exported",
        )
        rows = definitions.divergence_definitions(rows)
        rows = definitions.telecentric_cones(rows)
        rows = definitions.gaussian_zernike(
            rows, results.get("zernike"), design_dir / "Zemax_reference_output"
        )
    return linear_mapping.annotate_rows(rows, design_dir.name, results)


def build_design(design_dir: Path, write: bool = True) -> dict:
    """Write ``HTML_summary/index.html`` for one design made in RayCrafter.

    With ``write=False`` nothing is written: only the entry is returned (``scoreboard.py``).

    Returns
    -------
    dict
        Its entry for the landing page, with ``raycrafter_counts`` and ``raycrafter_rows`` only.
        A design that Zemax has not been run on has no counts and no page.
    """
    design = load_json(design_dir / "design.json")
    entry = {"design": design, "dir_name": design_dir.name}
    path = design_dir / "raycrafter_analysis" / "zemax_comparison.json"
    if not path.exists():
        # an older export was run, and moved to superseded/ when RayCrafter wrote a new one
        return entry | {"new_export": (design_dir / "superseded").is_dir()}
    results = retired.load_results(path, design_dir)  # progress/retired.json, at every date
    if retired.export_retired(results, design_dir):
        # an export replaced by a realistic one: not scored at any date, as if never run
        return entry | {"new_export": True}
    refused = is_refused(results)  # Zemax does not open the file: one Fail row, no other
    rows = refused_rows(results) if refused else annotated_rows(design_dir, design, results)
    scored = [row for row in rows if row["result"]]
    entry |= {"raycrafter_counts": tally_counts(scored), "raycrafter_rows": verdicts(scored)}
    pop = design_dir / "Zemax_reference_output" / "pop"
    spread = None if refused else zemax_spread.parts_for(results, rows, pop)
    if spread:
        entry["zemax_spread"] = spread["landing"]
    if not write:
        return entry
    page_body = refused_body_html if refused else body_html
    body = page_body(design_dir, design, results, rows)
    if spread:
        body = zemax_spread.insert_section(body, spread["section"])
    versions = results["versions"]
    meta = [
        raycrafter_label(versions),
        f"Zemax <b>{html.escape(versions['opticstudio'])}</b>",
        f"λ <b>{', '.join(f'{w:g}' for w in design['wavelengths_um'])} µm</b>",
        f"Zemax run <b>{html.escape(run_when(design_dir) or results['zemax_run'])}</b>",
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
        .replace("@@KIND@@", "Made in RayCrafter")
        # The lede is the design's own HTML (links to issues), as on the pages of designs made
        # in Zemax (``generic_page``).
        .replace("@@LEDE@@", design.get("lede", design["summary"]))
        .replace("@@META@@", "\n".join(f"    <span>{part}</span>" for part in meta))
        .replace("@@NAV@@", navigation)
        .replace("@@NOT_WORKING@@", not_working_html(design, rows))
        .replace("@@BODY@@", body)
    )
    page = re.sub(r"<!--VIEWER-->.*?<!--/VIEWER-->", "", page, flags=re.S)
    if spread:
        page = zemax_spread.insert_callout(page, spread["callout"])
    page = page.replace("$GENERATED", date.today().isoformat())
    (design_dir / "HTML_summary").mkdir(exist_ok=True)
    page = insert_design_progress(page, design_dir)
    page = insert_downloads(page, design_dir)
    write_page((design_dir / "HTML_summary" / "index.html"), page)
    return entry
