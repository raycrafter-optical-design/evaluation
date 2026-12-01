"""The part of a design's page that compares with our own Zemax run: one table for each tool.

Reads ``optiland_analysis/zemax_comparison.json`` and ``raycrafter_analysis/zemax_comparison.json``.
What is compared, and the tolerances, are the same for every design and are here, so that a
verdict means the same on every page. Statuses are computed, never typed in.
"""

from __future__ import annotations

import html
from pathlib import Path

import numpy as np

from evaluation_tools.designs import load_json
from evaluation_tools.pages.comparison import STATUS_CLASS, STATUS_LABEL, tally_counts, tally_html

COMPARISON = "zemax_comparison.json"
REPOSITORY = "https://github.com/raycrafter-optical-design/evaluation/blob/main"
FIELD_SYSTEMS = ("field_sweep", "field_sweep_flat_image")
FIELD_SYSTEM_TITLES = {
    "field_sweep": "Field sweep, image curved as in the file",
    "field_sweep_flat_image": "Field sweep, flat image",
}


def status_of(difference: float, match: float, partial: float) -> str:
    """ "match", "partial" or "fail" for a difference; NaN fails."""
    if difference <= match:
        return "match"
    return "partial" if difference <= partial else "fail"


def number(value: float) -> str:
    """A number of any size, short, with a true minus sign."""
    text = f"{value:.3g}" if value and not 1e-3 <= abs(value) < 1e4 else f"{value:.4g}"
    return text.replace("-", "−")


def row(
    label: str, difference: float, match: float, partial: float, unit: str, note: str = ""
) -> dict:
    """A verdict row: the worst difference from Zemax, its tolerances, and the status."""
    difference = float(difference)
    return {
        "label": label,
        "difference": f"{number(difference)} {unit}".strip(),
        "tolerance": f"{number(match)} / {number(partial)} {unit}".strip(),
        "note": note,
        "result": status_of(difference, match, partial),
    }


def relative(ours: list[float], theirs: list[float]) -> float:
    """Largest relative difference, in percent."""
    ours, theirs = np.abs(np.array(ours)), np.abs(np.array(theirs))
    return float(100 * np.max(np.abs(ours / theirs - 1)))


def absolute(ours: list[float], theirs: list[float]) -> float:
    """Largest absolute difference."""
    return float(np.max(np.abs(np.array(ours) - np.array(theirs))))


def optiland_rows(results: dict) -> list[dict]:
    """The verdict rows of Optiland."""
    galvo = [*results["as_authored"]["configurations"]]
    galvo += results["as_authored_flat_image"]["configurations"]
    fields = [entry for system in FIELD_SYSTEMS for entry in results[system]["fields"]]
    systems = [results[system] for system in FIELD_SYSTEMS]
    glasses = results["as_authored"]["glasses"]

    def largest(entries: list[dict], key: str) -> float:
        return max(entry[key] for entry in entries)

    rows = [
        row(
            "Refractive index of each glass",
            max(abs(g["difference"]) for g in glasses),
            1e-6,
            1e-4,
            "",
            ", ".join(dict.fromkeys(g["glass"] for g in glasses)),
        ),
        row(
            "Position of every surface, every galvo angle",
            largest(galvo, "vertex_worst_difference_mm"),
            1e-9,
            1e-6,
            "mm",
        ),
        row(
            "Rays at the image, every galvo angle, ray by ray",
            largest(galvo, "position_mm"),
            1e-6,
            1e-3,
            "mm",
            "331 rays per beam, the same ones Zemax traced",
        ),
        row(
            "Ray directions at the image",
            largest(galvo, "direction_cosine"),
            1e-9,
            1e-6,
            "",
            "Direction cosines. Zemax's are reversed after an odd number of mirrors",
        ),
        row(
            "Largest ray radius on every surface",
            largest(galvo, "ray_radius_worst_difference_mm"),
            1e-6,
            1e-3,
            "mm",
        ),
        row(
            "RMS spot of the same rays, every galvo angle",
            relative(
                [entry["rms_spot_same_rays_optiland_mm"] for entry in galvo],
                [entry["rms_spot_same_rays_zemax_mm"] for entry in galvo],
            ),
            0.1,
            2,
            "%",
        ),
    ]
    refused = [entry for entry in galvo if "error" in entry["wavefront"]]
    if refused:
        rows.append(
            {
                "label": "Wavefront with the galvo tilted",
                "difference": "refused",
                "tolerance": "",
                "note": f"{len(refused)} of {len(galvo)} configurations: "
                "UnsupportedParaxialGeometryError (issue 8)",
                "result": "fail",
            }
        )
    first = [system["first_order"] for system in systems]
    rows += [
        row(
            "Focal length, f-number, exit pupil",
            max(
                relative([abs(entry["optiland"])], [entry["zemax"]])
                for order in first
                for entry in order.values()
            ),
            1e-4,
            0.1,
            "%",
            "Sizes. Optiland's focal length and f-number are negative after the mirror",
        ),
        row(
            "OPD of every ray, galvo straight",
            largest(fields, "opd_worst_difference_waves"),
            1e-3,
            1e-2,
            "waves",
            "331 rays, every field",
        ),
        row(
            "Zernike coefficients (37 standard)",
            largest(fields, "zernike_worst_difference_waves"),
            1e-3,
            1e-2,
            "waves",
        ),
        row(
            "RMS spot against field, from Optiland's rays",
            max(
                relative(s["optiland_rays"], s["zemax"])
                for s in (system["scan"]["rms_spot_mm"] for system in systems)
            ),
            0.1,
            2,
            "%",
            "With the pupil averaging Zemax uses (Gaussian quadrature)",
        ),
        row(
            "RMS spot against field, RmsSpotSizeVsField as it comes",
            max(
                relative(s["optiland_own"], s["zemax"])
                for s in (system["scan"]["rms_spot_mm"] for system in systems)
            ),
            0.1,
            2,
            "%",
            "Equal weights on hexapolar rings count the pupil's edge too much; largest where the spot "
            "is tiny",
        ),
    ]
    scans = [system["scan"]["rms_wavefront_waves"] for system in systems]
    rows += [
        row(
            "RMS wavefront against field, from Optiland's OPD",
            max(absolute(s["optiland_piston_and_tilt_removed"], s["zemax"]) for s in scans),
            1e-3,
            1e-2,
            "waves",
            "Piston and tilt removed, as Zemax does",
        ),
        row(
            "RMS wavefront against field, RmsWavefrontErrorVsField as it comes",
            max(absolute(s["optiland_own"], s["zemax"]) for s in scans),
            1e-3,
            1e-2,
            "waves",
            "A different meaning: piston and tilt are kept",
        ),
        row(
            "Strehl ratio, FFTPSF, glass absorption divided out",
            max(
                abs(e["strehl_optiland_fft_over_transmission"] - e["strehl_zemax_huygens"])
                for e in fields
            ),
            5e-3,
            2e-2,
            "",
            "Against Zemax's Huygens PSF, which prints three decimals and is itself a little above "
            "what Zemax's own wavefront gives",
        ),
        row(
            "Strehl ratio, FFTPSF as it comes",
            max(abs(e["strehl_optiland_fft"] - e["strehl_zemax_huygens"]) for e in fields),
            5e-3,
            2e-2,
            "",
            "A different meaning: light absorbed by the glass counts as lost",
        ),
        row(
            "MTF, tangential and sagittal, every field",
            max(max(e["mtf_worst_difference"].values()) for e in fields),
            5e-3,
            2e-2,
            "",
        ),
        row(
            "Distortion, f-tan and f-theta",
            max(
                system["distortion"][kind]["worst_difference_percent"]
                for system in systems
                for kind in ("f_tan", "f_theta")
            ),
            5e-3,
            5e-2,
            "percentage points",
        ),
        row(
            "Grid distortion, largest",
            max(
                abs(g["optiland_largest_percent"] - g["zemax_largest_percent"])
                for g in (system["distortion"]["grid"] for system in systems)
            ),
            5e-3,
            5e-2,
            "percentage points",
            "Flat image: Zemax "
            f"{systems[1]['distortion']['grid']['zemax_largest_percent']:.4f} %, Optiland "
            f"{systems[1]['distortion']['grid']['optiland_largest_percent']:.1f} % (issue 24)",
        ),
        row(
            "Field curvature, FieldCurvature as it comes",
            max(
                absolute(c["optiland_own_at_edge_mm"], c["zemax_at_edge_mm"])
                for c in (system["field_curvature"] for system in systems)
            ),
            1e-2,
            0.1,
            "mm",
            "At the edge of the field. Global axes are read after the fold (issue 24)",
        ),
        row(
            "Field curvature, from Optiland's rays",
            max(max(s["field_curvature"]["rays_worst_difference_mm"]) for s in systems),
            1e-2,
            0.1,
            "mm",
            "Near-axis rays of each beam, in the image surface's own axes",
        ),
        row(
            "Seidel coefficients, sizes",
            max(
                absolute(np.abs(s["seidel"]["optiland"]), np.abs(s["seidel"]["zemax"]))
                for s in systems
            ),
            1e-6,
            1e-5,
            "mm",
            "Zemax prints six decimals. Optiland's signs are opposite after the mirror",
        ),
    ]
    return rows


def raycrafter_rows(results: dict) -> list[dict]:
    """The verdict rows of RayCrafter."""
    sweep = results["field_sweep_flat_image"]
    galvo = results["as_authored_flat_image"]["angles"]

    def pair(key: str, entries: list[dict]) -> tuple[list[float], list[float]]:
        return (
            [entry[key]["raycrafter"] for entry in entries],
            [entry[key]["zemax"] for entry in entries],
        )

    def mtf_row(key: str, label: str, good_note: str) -> dict:
        found = [entry[key] for entry in sweep["fields"]]
        missing = [entry for entry in found if "none" in entry]
        numbers = [value for entry in found if "none" not in entry for value in entry.values()]
        note = good_note
        if missing:
            note += f" None at all for {len(missing)} of {len(found)} fields."
        result = row(label, max(numbers), 5e-3, 2e-2, "", note.strip())
        if missing:
            result["result"] = "fail"
        return result

    curvature = sweep["field_curvature"].values()
    return [
        row(
            "Galvo scan: distance of the chief ray from the axis",
            absolute(*pair("chief_distance_from_axis_mm", galvo)),
            1e-6,
            1e-3,
            "mm",
            "Beams at the equivalent angles",
        ),
        row(
            "Galvo scan: RMS spot",
            relative(*pair("rms_spot_mm", galvo)),
            0.1,
            2,
            "%",
            "Rays weighted by pupil area since raycrafter #170",
        ),
        row(
            "Galvo scan: RMS wavefront",
            absolute(*pair("rms_wavefront_waves", galvo)),
            1e-3,
            1e-2,
            "waves",
        ),
        row(
            "Focal length and f-number",
            max(
                relative([sweep[key]["raycrafter"]], [sweep[key]["zemax"]])
                for key in ("effective_focal_length_mm", "f_number")
            ),
            1e-4,
            0.1,
            "%",
        ),
        row(
            "Chief ray at the image, every field",
            sweep["chief_ray_height_worst_difference_mm"],
            1e-6,
            1e-3,
            "mm",
        ),
        row(
            "Ray fan (tangential), every field",
            max(entry["ray_fan_worst_difference_mm"] for entry in sweep["fields"]),
            1e-6,
            1e-3,
            "mm",
        ),
        row(
            "RMS spot against field",
            relative(sweep["rms_spot_mm"]["raycrafter"], sweep["rms_spot_mm"]["zemax"]),
            0.1,
            2,
            "%",
            "Rays weighted by pupil area since raycrafter #170",
        ),
        row(
            "RMS wavefront against field",
            absolute(
                sweep["rms_wavefront_waves"]["raycrafter"], sweep["rms_wavefront_waves"]["zemax"]
            ),
            1e-3,
            1e-2,
            "waves",
        ),
        row(
            "Strehl ratio, every field",
            absolute(*pair_of_strehl(sweep["fields"])),
            5e-3,
            2e-2,
            "",
            "Against Zemax's Huygens PSF, which prints three decimals and is itself a little above "
            "what Zemax's own wavefront gives",
        ),
        mtf_row(
            "mtf_worst_difference",
            "MTF plot (one wavelength)",
            "The beam is aimed at the first lens (raycrafter #169).",
        ),
        mtf_row("all_wavelengths_mtf_worst_difference", "MTF plot (all wavelengths)", ""),
        row(
            "Distortion, f-tan and f-theta",
            max(sweep["distortion_worst_difference_percent"].values()),
            5e-3,
            5e-2,
            "percentage points",
        ),
        row(
            "Grid distortion, largest",
            abs(
                sweep["grid_distortion_largest_percent"]["raycrafter"]
                - sweep["grid_distortion_largest_percent"]["zemax"]
            ),
            5e-3,
            5e-2,
            "percentage points",
        ),
        row(
            "Field curvature",
            max(entry["worst_difference_mm"] for entry in curvature),
            1e-2,
            0.1,
            "mm",
            "RayCrafter takes the best focus of a whole fan, Zemax that of rays near the chief ray. "
            "Signs are opposite by convention. Compared up to 10°, as far as RayCrafter goes",
        ),
        row(
            "Field curvature, change from the axis",
            max(entry["worst_difference_from_axis_mm"] for entry in curvature),
            1e-2,
            0.1,
            "mm",
        ),
    ]


def pair_of_strehl(fields: list[dict]) -> tuple[list[float], list[float]]:
    """RayCrafter's and Zemax's Strehl ratio of every field."""
    return (
        [entry["strehl"]["raycrafter"] for entry in fields],
        [entry["strehl"]["zemax_huygens"] for entry in fields],
    )


# ------------------------------------------------------------------------- HTML ---
def table_html(rows: list[dict]) -> str:
    """A tool's tally and verdict table."""
    lines = []
    for entry in rows:
        note = f'<span class="src">{html.escape(entry["note"])}</span>' if entry["note"] else ""
        chip = (
            f'<span class="chip {STATUS_CLASS[entry["result"]]}">'
            f"{STATUS_LABEL[entry['result']]}</span>"
        )
        lines.append(
            f'    <tr><td>{html.escape(entry["label"])}{note}</td><td class="num">'
            f'{html.escape(entry["difference"])}</td><td class="num">'
            f"{html.escape(entry['tolerance'])}</td><td>{chip}</td></tr>"
        )
    return (
        f'  <div class="tally">{tally_html(tally_counts(rows))}</div>\n'
        '  <div class="scroll"><table>\n  <thead><tr><th>Quantity</th>'
        '<th class="num">Largest difference from Zemax</th>'
        '<th class="num">Match / partial within</th><th>Result</th></tr></thead>\n  <tbody>\n'
        + "\n".join(lines)
        + "\n  </tbody></table></div>"
    )


def figure_html(folder: str, path: str, caption: str) -> str:
    """One figure on a white plate; the caption says what is drawn."""
    return (
        f'  <figure><div class="plate"><img src="../{folder}/{html.escape(path)}" '
        f'alt="{html.escape(caption)}"></div><figcaption>{html.escape(caption)}</figcaption></figure>'
    )


def optiland_figures_html(figures: dict[str, str]) -> str:
    """Optiland's plots: the galvo scan, then each field sweep."""
    folder = "optiland_analysis"
    parts = [
        '<section id="optiland-galvo">\n  <h2>Optiland: galvo scan</h2>\n'
        "  <p>The file exactly as authored. Open circles and black dots are Zemax, blue is "
        "Optiland.</p>",
        figure_html(
            folder,
            figures["galvo"],
            "Chief-ray position, its departure from a straight line, RMS spot, and the worst "
            "distance of any ray from Zemax's, against galvo angle.",
        ),
        figure_html(
            folder,
            figures["galvo_spots"],
            "Spot diagrams about their centroids: Zemax above, Optiland below. Same rays, so the "
            "RMS here counts every ray alike.",
        ),
        "</section>",
    ]
    for system in FIELD_SYSTEMS:
        parts += [
            f'<section id="optiland-{system.replace("_", "-")}">\n'
            f"  <h2>Optiland: {FIELD_SYSTEM_TITLES[system][0].lower()}"
            f"{FIELD_SYSTEM_TITLES[system][1:]}</h2>",
            figure_html(
                folder,
                figures[f"{system}_fields"],
                "Against field angle. Blue: from Optiland's rays and OPD with Zemax's meaning. "
                "Orange: Optiland's own analysis as it comes, where it differs.",
            ),
            figure_html(
                folder,
                figures[f"{system}_diffraction"],
                "MTF and a section of the Huygens PSF (scaled to its peak) at three fields.",
            ),
            "</section>",
        ]
    return "\n".join(parts)


def raycrafter_figures_html(figures: dict[str, str]) -> str:
    """RayCrafter's plots with Zemax's points over them."""
    folder = "raycrafter_analysis"
    captions = {
        "galvo_scan": "Galvo scan with beams at the equivalent angles.",
        "rms_vs_field": "RMS spot radius against field angle.",
        "wavefront_vs_field": "Strehl ratio and RMS wavefront against field angle.",
        "distortion": "Distortion, f-tan and f-theta.",
        "field_curvature": "Field curvature. Zemax's sign is turned to RayCrafter's convention.",
        "mtf_field_1": "MTF (one wavelength), on axis.",
        "mtf_field_3": "MTF (one wavelength), middle field.",
        "colour_mtf_field_3": "MTF (all wavelengths), middle field.",
        "colour_mtf_field_5": "MTF (all wavelengths), last field.",
    }
    shown = [figure_html(folder, figures[name], text) for name, text in captions.items()]
    wide, others = shown[0], shown[1:]
    pairs = [
        '  <div class="pair">\n' + "\n".join(others[i : i + 2]) + "\n  </div>"
        for i in range(0, len(others), 2)
    ]
    return (
        '<section id="raycrafter-plots">\n  <h2>RayCrafter: its own plots</h2>\n'
        "  <p>What RayCrafter's window and report draw, with Zemax's points over them (open "
        "markers). The systems have a flat image.</p>\n"
        + "\n".join([wide, *pairs])
        + "\n</section>"
    )


def build(design_dir: Path) -> dict | None:
    """The block of a page, and the counts for the landing page; None if there is no Zemax run.

    Returns
    -------
    dict or None
        ``html``, ``counts`` (Optiland), ``raycrafter_counts`` and ``versions``.
    """
    optiland_path = design_dir / "optiland_analysis" / COMPARISON
    raycrafter_path = design_dir / "raycrafter_analysis" / COMPARISON
    if not (optiland_path.exists() and raycrafter_path.exists()):
        return None
    optiland, raycrafter = load_json(optiland_path), load_json(raycrafter_path)
    ours, theirs = optiland_rows(optiland), raycrafter_rows(raycrafter)
    commit = raycrafter["versions"]["raycrafter_commit"]
    link = f"https://github.com/raycrafter-optical-design/raycrafter/commit/{commit}"
    folder = f"{REPOSITORY}/designs/from_zemax/{design_dir.name}"
    body = f"""<section id="verdict-optiland">
  <h2>Optiland against Zemax</h2>
  <p>Optiland {html.escape(optiland["versions"]["optiland"])}, as released, with the file
  preparation and patches listed under "Optiland issues found". Nothing here uses RayCrafter. Each
  row is the largest difference from our own Zemax run (OpticStudio
  {html.escape(optiland["versions"]["opticstudio"])}) over every galvo angle, or every field of both
  field sweeps.</p>
{table_html(ours)}
</section>

<section id="verdict-raycrafter">
  <h2>RayCrafter against Zemax</h2>
  <div class="callout warn"><strong class="h">This is RayCrafter's development branch</strong>
  <p>Tested at commit <a href="{link}">{commit[:8]}</a> of <code>dev</code>, not the release on PyPI
  (0.0.7), which has no fold mirrors and cannot import these files.</p></div>
  <p>RayCrafter's image plane is flat, so it is compared on the flat-image systems only. Its import
  refuses a tilted galvo (raycrafter #168), so for the galvo scan it is given ordinary beams at the
  equivalent angles.</p>
{table_html(theirs)}
</section>

<section id="zemax-run">
  <h2>How Zemax was run</h2>
  <p>By <code>make_zemax_reference.py</code>, the same way for every design, on {optiland["zemax_run"]}.
  What is asked for, and which tool each result tests, is in
  <a href="{folder}/zemax_analyses.md">zemax_analyses.md</a>; every file is in
  <a href="{folder}/Zemax_reference_output">Zemax_reference_output</a>.</p>
  <div class="scroll"><table>
  <thead><tr><th>System</th><th>What it is</th><th>Tests</th></tr></thead>
  <tbody>
    <tr><td>As authored</td><td>The file untouched, at every galvo angle</td>
      <td>Optiland</td></tr>
    <tr><td>As authored, flat image</td><td>The same with a flat image surface</td>
      <td>Optiland, RayCrafter (equivalent beams)</td></tr>
    <tr><td>Field sweep</td>
      <td>Galvo straight, the pupil on it, the beam tilted by Zemax fields</td>
      <td>Optiland</td></tr>
    <tr><td>Field sweep, flat image</td><td>The same with a flat image surface</td>
      <td>Optiland, RayCrafter and its plots</td></tr>
  </tbody></table></div>
</section>

{optiland_figures_html(optiland["figs"])}

{raycrafter_figures_html(raycrafter["figs"])}
"""
    return {
        "html": body,
        "counts": tally_counts(ours),
        "raycrafter_counts": tally_counts(theirs),
        "versions": {
            "opticstudio": optiland["versions"]["opticstudio"],
            "raycrafter_commit": commit,
        },
    }
