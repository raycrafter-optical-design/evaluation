"""The part of a design's page that compares with our own Zemax run: one table for each tool.

Reads ``optiland_analysis/zemax_comparison.json`` and ``raycrafter_analysis/zemax_comparison.json``.
What is compared, and the tolerances, are the same for every design and are here, so that a
verdict means the same on every page. A row appears only where Zemax was asked for that
quantity. Statuses are computed, never typed in.
"""

from __future__ import annotations

import html
import math
from pathlib import Path

import numpy as np

from evaluation_tools.designs import load_json
from evaluation_tools.pages.comparison import STATUS_CLASS, STATUS_LABEL, tally_counts, tally_html

COMPARISON = "zemax_comparison.json"
REPOSITORY = "https://github.com/raycrafter-optical-design/evaluation/blob/main"
GALVO_SYSTEMS = ("as_authored", "as_authored_flat_image")
FIELD_SYSTEMS = ("field_sweep", "field_sweep_flat_image", "own_fields")
SYSTEM_TITLES = {
    "as_authored": ("As authored", "The file untouched, at every galvo angle"),
    "as_authored_flat_image": ("As authored, flat image", "The same with a flat image surface"),
    "field_sweep": (
        "Field sweep, image curved as in the file",
        "Galvo straight, the pupil on it, the beam tilted by Zemax fields",
    ),
    "field_sweep_flat_image": ("Field sweep, flat image", "The same with a flat image surface"),
    "own_fields": ("The file's own fields", "The file untouched, at its own fields"),
}
# Where Zemax's RMS operand and Zemax's own rays differ by more than this, the operand is not
# used to score a tool (see ``zemax_trusted``).
ZEMAX_SELF_TOLERANCE = 0.1
ZEMAX_COUNTS_STOPPED_RAYS = (
    "Zemax's RMS counts the rays the apertures stop as well; RayCrafter's counts the light that "
    "gets through. They differ where the beam is clipped"
)
STREHL_NOTE = (
    "Against Zemax's Huygens PSF, which prints three decimals and is itself a little above what "
    "Zemax's own wavefront gives"
)


def status_of(difference: float, match: float, partial: float) -> str:
    """ "match", "partial" or "fail" for a difference; NaN fails."""
    if difference <= match:
        return "match"
    return "partial" if difference <= partial else "fail"


def number(value: float) -> str:
    """A number of any size, short, with a true minus sign."""
    if isinstance(value, float) and math.isnan(value):
        return "none"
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


def failed(label: str, what: str, note: str) -> dict:
    """A row for something the tool does not do at all."""
    return {"label": label, "difference": what, "tolerance": "", "note": note, "result": "fail"}


def relative(ours: list[float], theirs: list[float]) -> float:
    """Largest relative difference, in percent, NaNs of both left out."""
    ours, theirs = np.abs(np.array(ours, dtype=float)), np.abs(np.array(theirs, dtype=float))
    keep = np.isfinite(ours) & np.isfinite(theirs) & (theirs != 0)
    return float(100 * np.max(np.abs(ours[keep] / theirs[keep] - 1)))


def absolute(ours: list[float], theirs: list[float]) -> float:
    """Largest absolute difference."""
    return float(np.max(np.abs(np.array(ours, dtype=float) - np.array(theirs, dtype=float))))


def glass_note(glasses: list[dict]) -> str:
    """The glasses, and those whose index differs from Zemax's by more than 1e-6."""
    names = ", ".join(dict.fromkeys(g["glass"] for g in glasses))
    differ = sorted({g["glass"] for g in glasses if abs(g["difference"]) > 1e-6})
    if not differ:
        return names
    return f"{names}. Optiland's data for {', '.join(differ)} differ from Zemax's"


def zemax_trusted(fields: list[dict]) -> tuple[bool, float]:
    """Whether Zemax's RMS spot operand agrees with Zemax's own rays, and by how much it differs.

    Both are Zemax's. Where they differ, a tool is scored against the rays, not the operand.
    """
    pairs = [
        (f["zemax_rms_spot_operand_mm"], f["zemax_rms_spot_own_rays_mm"])
        for f in fields
        if "zemax_rms_spot_own_rays_mm" in f and f["zemax_rms_spot_operand_mm"] > 0
    ]
    worst = max((abs(rays / operand - 1) for operand, rays in pairs), default=0.0)
    return worst <= ZEMAX_SELF_TOLERANCE, worst


# ----------------------------------------------------------------------- Optiland ---
def optiland_rows(results: dict) -> list[dict]:
    """The verdict rows of Optiland, for whichever systems the design was run as."""
    galvo = [c for s in GALVO_SYSTEMS if s in results for c in results[s]["configurations"]]
    systems = [results[s] for s in FIELD_SYSTEMS if s in results]
    fields = [f for system in systems for f in system["fields"]]
    beams = galvo + fields
    glasses = next(results[s]["glasses"] for s in (*GALVO_SYSTEMS, *FIELD_SYSTEMS) if s in results)

    def largest(entries: list[dict], key: str) -> float:
        values = [entry[key] for entry in entries if key in entry]
        return max(values) if values else float("nan")

    rows = [
        row(
            "Refractive index of each glass",
            max(abs(g["difference"]) for g in glasses),
            1e-6,
            1e-4,
            "",
            glass_note(glasses),
        )
    ]
    if any("vertex_worst_difference_mm" in b for b in beams):
        rows.append(
            row(
                "Position of every surface",
                largest(beams, "vertex_worst_difference_mm"),
                1e-9,
                1e-6,
                "mm",
            )
        )
    other = [w for s in systems for w in s.get("other_wavelengths", [])]
    worst_ray = max(
        [largest(beams, "position_mm")] + [w["ray_position_worst_difference_mm"] for w in other]
    )
    rows += [
        row(
            "Rays at the image, ray by ray",
            worst_ray,
            1e-6,
            1e-3,
            "mm",
            "The rays Zemax traced, every galvo angle or field"
            + (", every wavelength" if other else ""),
        ),
        row(
            "Ray directions at the image",
            largest(beams, "direction_cosine"),
            1e-9,
            1e-6,
            "",
            "Direction cosines. Zemax's are reversed after an odd number of mirrors",
        ),
    ]
    if any("ray_radius_worst_difference_mm" in b for b in beams):
        rows.append(
            row(
                "Largest ray radius on every surface",
                largest(beams, "ray_radius_worst_difference_mm"),
                1e-6,
                1e-3,
                "mm",
            )
        )
    if any(b.get("blocked_zemax") or b.get("blocked_zemax_image_aperture_counted") for b in beams):
        differently = sum(
            abs(b["blocked_optiland"] - b["blocked_zemax_image_aperture_counted"])
            if "blocked_zemax_image_aperture_counted" in b
            else b["blocked_differently"]
            for b in beams
        )
        total = sum(b["rays"] for b in beams)
        rows.append(
            row(
                "Rays stopped by apertures, ray by ray",
                100 * differently / total,
                0.0,
                1.0,
                "%",
                f"{differently} of {total} rays stopped by one tool and not the other",
            )
        )
    spots = [b for b in beams if not math.isnan(b.get("rms_spot_same_rays_zemax_mm", math.nan))]
    rows.append(
        row(
            "RMS spot of the same rays",
            relative(
                [b["rms_spot_same_rays_optiland_mm"] for b in spots],
                [b["rms_spot_same_rays_zemax_mm"] for b in spots],
            ),
            0.1,
            2,
            "%",
            "The rays that get through, every one counted alike",
        )
    )
    refused = [c for c in galvo if "error" in c.get("wavefront", {})]
    if refused:
        rows.append(
            failed(
                "Wavefront with the galvo tilted",
                "refused",
                f"{len(refused)} of {len(galvo)} configurations: "
                "UnsupportedParaxialGeometryError (issue 8)",
            )
        )
    focus = [c["through_focus"] for c in galvo if "through_focus" in c]
    if focus:
        rows += [
            row(
                "RMS spot through focus, every galvo angle",
                100 * max(f["rms_worst_relative_difference"] for f in focus),
                0.1,
                2,
                "%",
                "Every ray counted, as in Zemax's RMS analyses",
            ),
            row(
                "Best focus, every galvo angle",
                max(abs(f["best_focus_optiland_mm"] - f["best_focus_zemax_mm"]) for f in focus),
                1e-4,
                1e-3,
                "mm",
            ),
        ]
    if systems:
        rows += field_rows(systems, fields, other)
    return rows


def field_rows(systems: list[dict], fields: list[dict], other: list[dict]) -> list[dict]:
    """Optiland's rows for the systems with fields."""

    def largest(key: str) -> float:
        values = [entry[key] for entry in fields if key in entry]
        return max(values) if values else float("nan")

    first = [system["first_order"] for system in systems]
    sizes = [
        relative([abs(entry["optiland"])], [entry["zemax"]])
        for order in first
        for entry in order.values()
        if not isinstance(entry["optiland"], dict)
    ]
    rows = [
        row(
            "Focal length, f-number, exit pupil",
            max(sizes),
            1e-4,
            0.1,
            "%",
            "Sizes; Optiland's signs may differ after a mirror",
        )
    ]
    if any("opd_worst_difference_waves" in f for f in fields):
        rows += [
            row("OPD of every ray", largest("opd_worst_difference_waves"), 1e-3, 1e-2, "waves"),
        ]
    if any("zernike_worst_difference_waves" in f for f in fields):
        rows.append(
            row(
                "Zernike coefficients (37 standard)",
                largest("zernike_worst_difference_waves"),
                1e-3,
                1e-2,
                "waves",
            )
        )
    trusted, gap = zemax_trusted(fields)
    scans = [system["scan"] for system in systems]
    if trusted:
        rows += [
            row(
                "RMS spot against field, from Optiland's rays",
                max(
                    relative(s["rms_spot_mm"]["optiland_rays"], s["rms_spot_mm"]["zemax"])
                    for s in scans
                ),
                0.1,
                2,
                "%",
                "With the pupil averaging Zemax uses (Gaussian quadrature)",
            ),
            row(
                "RMS spot against field, RmsSpotSizeVsField as it comes",
                max(
                    relative(s["rms_spot_mm"]["optiland_own"], s["rms_spot_mm"]["zemax"])
                    for s in scans
                ),
                0.1,
                2,
                "%",
                "Equal weights on hexapolar rings count the pupil's edge too much, and only the "
                "rays that get through count",
            ),
        ]
    else:
        rows.append(
            row(
                "RMS spot of every field, against Zemax's own rays",
                100
                * max(
                    abs(f["rms_spot_same_rays_optiland_mm"] / f["rms_spot_same_rays_zemax_mm"] - 1)
                    for f in fields
                ),
                0.1,
                2,
                "%",
                f"Zemax's RMS operand differs from Zemax's own rays by up to {100 * gap:.0f}% "
                "here, so it is not used",
            )
        )
    wavefront_scans = [s["rms_wavefront_waves"] for s in scans if "rms_wavefront_waves" in s]
    wavefront_scans += [w["rms_wavefront_waves"] for w in other if "rms_wavefront_waves" in w]
    if wavefront_scans:
        rows += [
            row(
                "RMS wavefront against field, from Optiland's OPD",
                max(
                    absolute(s["optiland_piston_and_tilt_removed"], s["zemax"])
                    for s in wavefront_scans
                ),
                1e-3,
                1e-2,
                "waves",
                "Piston and tilt removed, as Zemax does" + (", every wavelength" if other else ""),
            ),
        ]
        own = [s for s in wavefront_scans if "optiland_own" in s]
        rows.append(
            row(
                "RMS wavefront against field, RmsWavefrontErrorVsField as it comes",
                max(absolute(s["optiland_own"], s["zemax"]) for s in own),
                1e-3,
                1e-2,
                "waves",
                "A different meaning: piston and tilt are kept",
            )
        )
    strehls = [f for f in fields if isinstance(f.get("strehl_optiland_fft"), float)]
    if strehls:
        rows += [
            row(
                "Strehl ratio, FFTPSF, glass absorption divided out",
                max(
                    abs(f["strehl_optiland_fft_over_transmission"] - f["strehl_zemax_huygens"])
                    for f in strehls
                ),
                5e-3,
                2e-2,
                "",
                STREHL_NOTE,
            ),
            row(
                "Strehl ratio, FFTPSF as it comes",
                max(abs(f["strehl_optiland_fft"] - f["strehl_zemax_huygens"]) for f in strehls),
                5e-3,
                2e-2,
                "",
                "A different meaning: light absorbed by the glass counts as lost",
            ),
        ]
    if any("mtf_worst_difference" in f for f in fields):
        rows.append(
            row(
                "MTF, tangential and sagittal, every field",
                max(
                    max(f["mtf_worst_difference"].values())
                    for f in fields
                    if "mtf_worst_difference" in f
                ),
                5e-3,
                2e-2,
                "",
            )
        )
    with_distortion = [system for system in systems if "distortion" in system]
    if with_distortion:
        rows += distortion_rows(with_distortion)
    with_seidel = [system for system in systems if "seidel" in system]
    if with_seidel and all(isinstance(s["seidel"]["optiland"], list) for s in with_seidel):
        rows.append(
            row(
                "Seidel coefficients, sizes",
                max(
                    absolute(np.abs(s["seidel"]["optiland"]), np.abs(s["seidel"]["zemax"]))
                    for s in with_seidel
                ),
                1e-6,
                1e-5,
                "mm",
                "Zemax prints six decimals. Optiland's signs may be opposite after a mirror",
            )
        )
    return rows


def distortion_rows(systems: list[dict]) -> list[dict]:
    """Distortion, grid distortion and field curvature of Optiland."""
    curves = [
        system["distortion"][kind]["worst_difference_percent"]
        for system in systems
        for kind in ("f_tan", "f_theta")
    ]
    rows = [
        row(
            "Distortion, f-tan and f-theta",
            float("nan") if any(math.isnan(v) for v in curves) else max(curves),
            5e-3,
            5e-2,
            "percentage points",
            "Optiland gives no number (issue 2)" if any(math.isnan(v) for v in curves) else "",
        )
    ]
    grids = [system["distortion"]["grid"] for system in systems]
    errors = [g["optiland_error"] for g in grids if "optiland_error" in g]
    if errors:
        rows.append(failed("Grid distortion, largest", "fails", f"{errors[0]} (issue 2)"))
    else:
        grid = row(
            "Grid distortion, largest",
            max(abs(g["optiland_largest_percent"] - g["zemax_largest_percent"]) for g in grids),
            5e-3,
            5e-2,
            "percentage points",
        )
        if grid["result"] != "match":
            grid["note"] = "After a fold, x is read in global axes (issue 24)"
        rows.append(grid)
    curvature = [system["field_curvature"] for system in systems]
    own = row(
        "Field curvature, FieldCurvature as it comes",
        max(absolute(c["optiland_own_at_edge_mm"], c["zemax_at_edge_mm"]) for c in curvature),
        1e-2,
        0.1,
        "mm",
        "At the edge of the field",
    )
    if own["result"] != "match":
        own["note"] += ". After a fold, global axes are read (issue 24)"
    rows += [
        own,
        row(
            "Field curvature, from Optiland's rays",
            max(max(c["rays_worst_difference_mm"]) for c in curvature),
            1e-2,
            0.1,
            "mm",
            "Near-axis rays of each beam, in the image surface's own axes",
        ),
    ]
    return rows


# --------------------------------------------------------------------- RayCrafter ---
def raycrafter_rows(results: dict, optiland: dict) -> list[dict]:
    """The verdict rows of RayCrafter, for whichever systems it was compared on."""
    system = next(s for s in ("field_sweep_flat_image", "own_fields") if s in results)
    sweep = results[system]
    fields = optiland[system]["fields"] if system in optiland else []
    trusted, gap = zemax_trusted(fields)
    rows: list[dict] = []
    if "as_authored_flat_image" in results:
        rows += galvo_rows(results["as_authored_flat_image"]["angles"])
    rows += [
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
            max(e["ray_fan_worst_difference_mm"] for e in sweep["fields"]),
            1e-6,
            1e-3,
            "mm",
            "Fields where no ray gets through are left out",
        ),
    ]
    vignetted = "vignetting" in sweep
    spot_scans = [sweep["rms_spot_mm"]] + [
        w["rms_spot_mm"] for w in sweep.get("other_wavelengths", [])
    ]
    note = "Every wavelength" if sweep.get("other_wavelengths") else ""
    if vignetted:
        note = ZEMAX_COUNTS_STOPPED_RAYS
    if trusted:
        rows.append(
            row(
                "RMS spot against field",
                max(relative(s["raycrafter"], s["zemax"]) for s in spot_scans),
                0.1,
                2,
                "%",
                note,
            )
        )
    # Otherwise Zemax's RMS operand disagrees with Zemax's own rays, and there is nothing to
    # score RayCrafter's curve against; the page says so beside the Optiland row.
    if "rms_wavefront_waves" in sweep:
        waves = [sweep["rms_wavefront_waves"]]
        waves += [w["rms_wavefront_waves"] for w in sweep.get("other_wavelengths", [])]
        rows.append(
            row(
                "RMS wavefront against field",
                max(absolute(s["raycrafter"], s["zemax"]) for s in waves),
                1e-3,
                1e-2,
                "waves",
                note,
            )
        )
    with_strehl = [e for e in sweep["fields"] if "strehl" in e]
    if with_strehl:
        rows.append(
            row(
                "Strehl ratio, every field",
                max(
                    abs(e["strehl"]["raycrafter"] - e["strehl"]["zemax_huygens"])
                    for e in with_strehl
                ),
                5e-3,
                2e-2,
                "",
                STREHL_NOTE,
            )
        )
    for key, label, extra in (
        ("mtf_worst_difference", "MTF plot (one wavelength)", "raycrafter #169."),
        ("all_wavelengths_mtf_worst_difference", "MTF plot (all wavelengths)", ""),
    ):
        found = [e[key] for e in sweep["fields"] if key in e]
        if found:
            rows.append(mtf_row(found, label, extra))
    if "distortion_worst_difference_percent" in sweep:
        rows += [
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
                max(e["worst_difference_mm"] for e in sweep["field_curvature"].values()),
                1e-2,
                0.1,
                "mm",
                "RayCrafter takes the best focus of a whole fan, Zemax that of rays near the "
                "chief ray. Signs are opposite by convention",
            ),
            row(
                "Field curvature, change from the axis",
                max(e["worst_difference_from_axis_mm"] for e in sweep["field_curvature"].values()),
                1e-2,
                0.1,
                "mm",
            ),
        ]
    if "vignetting" in sweep:
        rows.append(vignetting_row(sweep["vignetting"]))
    return rows


def galvo_rows(angles: list[dict]) -> list[dict]:
    """RayCrafter's rows for the galvo scan, given equivalent beams."""

    def pair(key: str) -> tuple[list[float], list[float]]:
        return [e[key]["raycrafter"] for e in angles], [e[key]["zemax"] for e in angles]

    return [
        row(
            "Galvo scan: distance of the chief ray from the axis",
            absolute(*pair("chief_distance_from_axis_mm")),
            1e-6,
            1e-3,
            "mm",
            "Beams at the equivalent angles",
        ),
        row("Galvo scan: RMS spot", relative(*pair("rms_spot_mm")), 0.1, 2, "%"),
        row(
            "Galvo scan: RMS wavefront",
            absolute(*pair("rms_wavefront_waves")),
            1e-3,
            1e-2,
            "waves",
        ),
    ]


def mtf_row(found: list[dict], label: str, extra: str) -> dict:
    """One MTF row; failing if some fields have no MTF at all."""
    missing = [entry for entry in found if "none" in entry]
    values = [value for entry in found if "none" not in entry for value in entry.values()]
    note = extra
    if missing:
        note = f"{note} None at all for {len(missing)} of {len(found)} fields.".strip()
    result = row(label, max(values) if values else float("nan"), 5e-3, 2e-2, "", note)
    if missing:
        result["result"] = "fail"
    return result


def vignetting_row(vignetting: dict) -> dict:
    """The share of light through, RayCrafter's against Zemax's at Zemax's fields."""
    angles = np.array(vignetting["angles_deg"])
    ours = np.array(vignetting["transmitted"])
    differences = [
        abs(float(np.interp(float(field), angles, ours)) - share)
        for field, share in vignetting["zemax_share_through"].items()
    ]
    return row(
        "Share of the light that gets through",
        max(differences),
        0.01,
        0.05,
        "",
        "Against Zemax's own rays. RayCrafter leaves out apertures in air, the detector's among "
        "them (raycrafter #22)",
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
    """Optiland's plots: the galvo scan, then each system with fields."""
    folder = "optiland_analysis"
    parts = []
    if "galvo" in figures:
        parts += [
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
                "Spot diagrams about their centroids: Zemax above, Optiland below. Same rays, "
                "so the RMS here counts every ray alike.",
            ),
            "</section>",
        ]
    for system in FIELD_SYSTEMS:
        if f"{system}_fields" not in figures:
            continue
        title = SYSTEM_TITLES[system][0]
        parts += [
            f'<section id="optiland-{system.replace("_", "-")}">\n'
            f"  <h2>Optiland: {title[0].lower()}{title[1:]}</h2>",
            figure_html(
                folder,
                figures[f"{system}_fields"],
                "Against field angle. Blue: from Optiland's rays and OPD with Zemax's meaning. "
                "Orange: Optiland's own analysis as it comes, where it differs.",
            ),
        ]
        if f"{system}_diffraction" in figures:
            parts.append(
                figure_html(
                    folder,
                    figures[f"{system}_diffraction"],
                    "MTF and a section of the Huygens PSF (scaled to its peak) at three fields.",
                )
            )
        parts.append("</section>")
    return "\n".join(parts)


RAYCRAFTER_CAPTIONS = {
    "galvo_scan": "Galvo scan with beams at the equivalent angles.",
    "rms_vs_field": "RMS spot radius against field angle.",
    "wavefront_vs_field": "Strehl ratio and RMS wavefront against field angle.",
    "distortion": "Distortion, f-tan and f-theta.",
    "field_curvature": "Field curvature. Zemax's sign is turned to RayCrafter's convention.",
    "vignetting": "Light through, and relative illumination, against field angle.",
    "mtf_field_1": "MTF (one wavelength), first field.",
    "mtf_field_3": "MTF (one wavelength), middle field.",
    "colour_mtf_field_3": "MTF (all wavelengths), middle field.",
    "colour_mtf_field_5": "MTF (all wavelengths), last field.",
}


def raycrafter_figures_html(figures: dict[str, str], system: str) -> str:
    """RayCrafter's plots with Zemax's points over them."""
    folder = "raycrafter_analysis"
    shown = [
        figure_html(folder, figures[name], text)
        for name, text in RAYCRAFTER_CAPTIONS.items()
        if name in figures
    ]
    pairs = [
        '  <div class="pair">\n' + "\n".join(shown[i : i + 2]) + "\n  </div>"
        for i in range(0, len(shown), 2)
    ]
    where = "flat-image systems" if system == "field_sweep_flat_image" else "file's own fields"
    return (
        '<section id="raycrafter-plots">\n  <h2>RayCrafter: its own plots</h2>\n'
        "  <p>What RayCrafter's window and report draw, with Zemax's points over them (open "
        f"markers), on the {where}.</p>\n" + "\n".join(pairs) + "\n</section>"
    )


def systems_html(systems: list[str], raycrafter: dict) -> str:
    """The table of how Zemax was run: which systems, and which tool each tests."""
    rows = []
    for system in systems:
        title, what = SYSTEM_TITLES[system]
        tools = "Optiland" + (", RayCrafter" if system in raycrafter else "")
        if system == "as_authored_flat_image" and system in raycrafter:
            tools = "Optiland, RayCrafter (equivalent beams)"
        rows.append(f"    <tr><td>{title}</td><td>{what}</td><td>{tools}</td></tr>")
    return (
        '  <div class="scroll"><table>\n'
        "  <thead><tr><th>System</th><th>What it is</th><th>Tests</th></tr></thead>\n  <tbody>\n"
        + "\n".join(rows)
        + "\n  </tbody></table></div>"
    )


def raycrafter_html(raycrafter: dict | None, optiland: dict) -> tuple[str, list[dict]]:
    """RayCrafter's section, and its rows; a short note where it was not compared."""
    if raycrafter is None:
        return (
            '<section id="verdict-raycrafter">\n  <h2>RayCrafter against Zemax</h2>\n'
            "  <p>Not compared: RayCrafter's development branch refuses this file (see the box "
            "at the top of the page).</p>\n</section>",
            [],
        )
    rows = raycrafter_rows(raycrafter, optiland)
    commit = raycrafter["versions"]["raycrafter_commit"]
    link = f"https://github.com/raycrafter-optical-design/raycrafter/commit/{commit}"
    galvo = (
        " Its import refuses a tilted galvo (raycrafter #168), so for the galvo scan it is given "
        "ordinary beams at the equivalent angles."
        if "as_authored_flat_image" in raycrafter
        else ""
    )
    notes = "".join(f"<li>{html.escape(n)}</li>" for n in raycrafter["import_notes"])
    return (
        f"""<section id="verdict-raycrafter">
  <h2>RayCrafter against Zemax</h2>
  <div class="callout warn"><strong class="h">This is RayCrafter's development branch</strong>
  <p>Tested at commit <a href="{link}">{commit[:8]}</a> of <code>dev</code>, not the release on PyPI
  (0.0.7), which has no fold mirrors.</p></div>
  <p>RayCrafter's image plane is flat, so it is compared on a system with a flat image.{galvo}</p>
{table_html(rows)}
  <details><summary>What RayCrafter said when it imported the file</summary><ul>{notes}</ul></details>
</section>""",
        rows,
    )


def build(design_dir: Path) -> dict | None:
    """The block of a page, and the counts for the landing page; None if there is no Zemax run.

    Returns
    -------
    dict or None
        ``html``, ``counts`` (Optiland), ``raycrafter_counts`` (absent if RayCrafter was not
        compared) and ``versions``.
    """
    optiland_path = design_dir / "optiland_analysis" / COMPARISON
    raycrafter_path = design_dir / "raycrafter_analysis" / COMPARISON
    if not optiland_path.exists():
        return None
    optiland = load_json(optiland_path)
    raycrafter = load_json(raycrafter_path) if raycrafter_path.exists() else None
    ours = optiland_rows(optiland)
    theirs_html, theirs = raycrafter_html(raycrafter, optiland)
    systems = [s for s in (*GALVO_SYSTEMS, *FIELD_SYSTEMS) if s in optiland]
    compared = raycrafter or {}
    folder = f"{REPOSITORY}/designs/from_zemax/{design_dir.name}"
    system = next((s for s in ("field_sweep_flat_image", "own_fields") if s in compared), "")
    body = f"""<section id="verdict-optiland">
  <h2>Optiland against Zemax</h2>
  <p>Optiland {html.escape(optiland["versions"]["optiland"])}, as released, with the file
  preparation and patches listed under "Optiland issues found". Nothing here uses RayCrafter. Each
  row is the largest difference from our own Zemax run (OpticStudio
  {html.escape(optiland["versions"]["opticstudio"])}) over every galvo angle or field of every
  system below.</p>
{table_html(ours)}
</section>

{theirs_html}

<section id="zemax-run">
  <h2>How Zemax was run</h2>
  <p>By <code>make_zemax_reference.py</code>, the same way for every design, on {optiland["zemax_run"]}.
  What is asked for, and which tool each result tests, is in
  <a href="{folder}/zemax_analyses.md">zemax_analyses.md</a>; every file is in
  <a href="{folder}/Zemax_reference_output">Zemax_reference_output</a>.</p>
{systems_html(systems, compared)}
</section>

{optiland_figures_html(optiland["figs"])}

{raycrafter_figures_html(raycrafter["figs"], system) if raycrafter else ""}
"""
    result = {
        "html": body,
        "counts": tally_counts(ours),
        "versions": {"opticstudio": optiland["versions"]["opticstudio"]},
    }
    if raycrafter:
        result["raycrafter_counts"] = tally_counts(theirs)
        result["versions"]["raycrafter_commit"] = raycrafter["versions"]["raycrafter_commit"]
    return result
