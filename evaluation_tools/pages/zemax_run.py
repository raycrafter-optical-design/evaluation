"""The part of a design's page that compares with our own Zemax run: one table for each tool.

Reads ``optiland_analysis/zemax_comparison.json`` and ``raycrafter_analysis/zemax_comparison.json``.
What is compared is the same for every design, and the tolerances are in ``tolerances.py``, so
that a verdict means the same on every page. A row appears only where Zemax was asked for that
quantity. Statuses are computed, never typed in; every "largest difference" goes through
``evaluation_tools.differences``, so that a value a tool does not give fails rather than
disappears.
"""

from __future__ import annotations

import html
import math
from pathlib import Path

import numpy as np

from evaluation_tools.designs import load_json
from evaluation_tools.differences import largest, worst_absolute, worst_relative_percent
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.comparison import STATUS_CLASS, STATUS_LABEL, tally_counts, tally_html
from evaluation_tools.pages.tolerances import Tolerance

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
ZEMAX_COUNTS_STOPPED_RAYS = (
    "Zemax's RMS counts the rays the apertures stop as well; RayCrafter's counts the light that "
    "gets through. They differ where the beam is clipped"
)
STREHL_NOTE = (
    "Against Zemax's Huygens PSF, which prints three decimals and is itself a little above what "
    "Zemax's own wavefront gives"
)


# ------------------------------------------------------------------------ rows ---
def status_of(difference: float, tolerance: Tolerance) -> str:
    """ "match", "partial" or "fail" for a difference; NaN (no number) fails."""
    if difference <= tolerance.match:
        return "match"
    return "partial" if difference <= tolerance.partial else "fail"


def number(value: float) -> str:
    """A number of any size, short, with a true minus sign."""
    if isinstance(value, float) and math.isnan(value):
        return "none"
    text = f"{value:.3g}" if value and not 1e-3 <= abs(value) < 1e4 else f"{value:.4g}"
    return text.replace("-", "−")


def row(label: str, difference: float, tolerance: Tolerance, note: str = "") -> dict:
    """A verdict row: the largest difference from Zemax, its tolerance, and the status."""
    difference = float(difference)
    unit = tolerance.unit
    return {
        "label": label,
        "difference": f"{number(difference)} {unit}".strip(),
        "tolerance": f"{number(tolerance.match)} / {number(tolerance.partial)} {unit}".strip(),
        "note": note,
        "result": status_of(difference, tolerance),
    }


def failed(label: str, what: str, note: str) -> dict:
    """A row for something the tool does not do at all."""
    return {"label": label, "difference": what, "tolerance": "", "note": note, "result": "fail"}


def largest_of(entries: list[dict], key: str, skip_missing: bool = False) -> float:
    """The largest ``entry[key]`` of the entries that have it; NaN if none has, or if any is NaN
    (unless ``skip_missing``; see ``evaluation_tools.differences``)."""
    return largest((entry[key] for entry in entries if key in entry), skip_missing)


def glass_note(glasses: list[dict]) -> str:
    """The glasses, and those whose index differs from Zemax's by more than a match."""
    names = ", ".join(dict.fromkeys(glass["glass"] for glass in glasses))
    differ = sorted(
        {
            glass["glass"]
            for glass in glasses
            if abs(glass["difference"]) > tolerances.GLASS_INDEX.match
        }
    )
    if not differ:
        return names
    return f"{names}. Optiland's data for {', '.join(differ)} differ from Zemax's"


def zemax_trusted(fields: list[dict]) -> tuple[bool, float]:
    """Whether Zemax's RMS spot operand agrees with Zemax's own rays, and by how much it differs.

    Both are Zemax's. Where they differ, a tool is scored against the rays, not the operand.
    """
    with_rays = [
        field
        for field in fields
        if "zemax_rms_spot_own_rays_mm" in field and field["zemax_rms_spot_operand_mm"] > 0
    ]
    if not with_rays:
        return True, 0.0
    gap = worst_relative_percent(
        [field["zemax_rms_spot_own_rays_mm"] for field in with_rays],
        [field["zemax_rms_spot_operand_mm"] for field in with_rays],
    )
    gap /= 100
    return gap <= tolerances.ZEMAX_SELF_AGREEMENT, gap


# ----------------------------------------------------------------------- Optiland ---
def optiland_rows(results: dict) -> list[dict]:
    """The verdict rows of Optiland, for whichever systems the design was run as."""
    galvo = [
        configuration
        for system in GALVO_SYSTEMS
        if system in results
        for configuration in results[system]["configurations"]
    ]
    field_systems = [results[system] for system in FIELD_SYSTEMS if system in results]
    fields = [field for system in field_systems for field in system["fields"]]
    other_wavelengths = [
        wavelength for system in field_systems for wavelength in system.get("other_wavelengths", [])
    ]
    rows = ray_rows(results, galvo + fields, other_wavelengths)
    rows += galvo_focus_rows(galvo)
    if field_systems:
        rows += first_order_rows(field_systems)
        rows += optiland_spot_rows(field_systems, fields)
        rows += optiland_wavefront_rows(field_systems, other_wavelengths)
        rows += optiland_diffraction_rows(fields)
        with_distortion = [system for system in field_systems if "distortion" in system]
        if with_distortion:
            rows += distortion_rows(with_distortion)
        rows += seidel_rows(field_systems)
    return rows


def ray_rows(results: dict, beams: list[dict], other_wavelengths: list[dict]) -> list[dict]:
    """Glass, surfaces and rays: the same rays traced by both, compared one by one.

    ``beams`` are the galvo configurations and the fields of every system.
    """
    all_systems = (*GALVO_SYSTEMS, *FIELD_SYSTEMS)
    glasses = next(results[system]["glasses"] for system in all_systems if system in results)
    rows = [
        row(
            "Refractive index of each glass",
            largest(abs(glass["difference"]) for glass in glasses),
            tolerances.GLASS_INDEX,
            glass_note(glasses),
        )
    ]
    if any("vertex_worst_difference_mm" in beam for beam in beams):
        rows.append(
            row(
                "Position of every surface",
                largest_of(beams, "vertex_worst_difference_mm"),
                tolerances.SURFACE_POSITION,
            )
        )
    worst_ray = largest(
        [largest_of(beams, "position_mm")]
        + [wavelength["ray_position_worst_difference_mm"] for wavelength in other_wavelengths]
    )
    rows += [
        row(
            "Rays at the image, ray by ray",
            worst_ray,
            tolerances.RAY_POSITION,
            "The rays Zemax traced, every galvo angle or field"
            + (", every wavelength" if other_wavelengths else ""),
        ),
        row(
            "Ray directions at the image",
            largest_of(beams, "direction_cosine"),
            tolerances.RAY_DIRECTION,
            "Direction cosines. Zemax's are reversed after an odd number of mirrors",
        ),
    ]
    if any("ray_radius_worst_difference_mm" in beam for beam in beams):
        rows.append(
            row(
                "Largest ray radius on every surface",
                largest_of(beams, "ray_radius_worst_difference_mm"),
                tolerances.RAY_POSITION,
            )
        )
    rows += blocked_rays_rows(beams)
    traced = [
        beam for beam in beams if not math.isnan(beam.get("rms_spot_same_rays_zemax_mm", math.nan))
    ]
    rows.append(
        row(
            "RMS spot of the same rays",
            worst_relative_percent(
                [beam["rms_spot_same_rays_optiland_mm"] for beam in traced],
                [beam["rms_spot_same_rays_zemax_mm"] for beam in traced],
                skip_missing=True,
            ),
            tolerances.RMS_SPOT,
            "The rays that get through, every one counted alike",
        )
    )
    return rows


def blocked_rays_rows(beams: list[dict]) -> list[dict]:
    """The share of rays one tool stops and the other does not; none if neither stops any."""
    if not any(
        beam.get("blocked_zemax") or beam.get("blocked_zemax_image_aperture_counted")
        for beam in beams
    ):
        return []
    # Where Zemax's count includes the image aperture, only the totals can be compared.
    stopped_differently = sum(
        abs(beam["blocked_optiland"] - beam["blocked_zemax_image_aperture_counted"])
        if "blocked_zemax_image_aperture_counted" in beam
        else beam["blocked_differently"]
        for beam in beams
    )
    total = sum(beam["rays"] for beam in beams)
    return [
        row(
            "Rays stopped by apertures, ray by ray",
            100 * stopped_differently / total,
            tolerances.BLOCKED_RAYS,
            f"{stopped_differently} of {total} rays stopped by one tool and not the other",
        )
    ]


def galvo_focus_rows(galvo: list[dict]) -> list[dict]:
    """Optiland's wavefront refusals and through-focus rows for the galvo configurations."""
    rows = []
    refused = [
        configuration for configuration in galvo if "error" in configuration.get("wavefront", {})
    ]
    if refused:
        rows.append(
            failed(
                "Wavefront with the galvo tilted",
                "refused",
                f"{len(refused)} of {len(galvo)} configurations: "
                "UnsupportedParaxialGeometryError (issue 8)",
            )
        )
    focus = [
        configuration["through_focus"]
        for configuration in galvo
        if "through_focus" in configuration
    ]
    if focus:
        rows += [
            row(
                "RMS spot through focus, every galvo angle",
                100 * largest(scan["rms_worst_relative_difference"] for scan in focus),
                tolerances.RMS_SPOT,
                "Every ray counted, as in Zemax's RMS analyses",
            ),
            row(
                "Best focus, every galvo angle",
                largest(
                    abs(scan["best_focus_optiland_mm"] - scan["best_focus_zemax_mm"])
                    for scan in focus
                ),
                tolerances.BEST_FOCUS,
            ),
        ]
    return rows


def first_order_rows(field_systems: list[dict]) -> list[dict]:
    """Focal length, f-number and exit pupil, by size."""
    sizes = [
        worst_relative_percent([entry["optiland"]], [entry["zemax"]])
        for system in field_systems
        for entry in system["first_order"].values()
        if not isinstance(entry["optiland"], dict)  # a dict is an error Optiland raised
    ]
    return [
        row(
            "Focal length, f-number, exit pupil",
            largest(sizes),
            tolerances.FIRST_ORDER,
            "Sizes; Optiland's signs may differ after a mirror",
        )
    ]


def optiland_spot_rows(field_systems: list[dict], fields: list[dict]) -> list[dict]:
    """OPD and Zernike of the same rays, and RMS spot against field."""
    rows = []
    if any("opd_worst_difference_waves" in field for field in fields):
        rows.append(
            row(
                "OPD of every ray",
                largest_of(fields, "opd_worst_difference_waves"),
                tolerances.WAVES,
            )
        )
    if any("zernike_worst_difference_waves" in field for field in fields):
        rows.append(
            row(
                "Zernike coefficients (37 standard)",
                largest_of(fields, "zernike_worst_difference_waves"),
                tolerances.WAVES,
            )
        )
    trusted, gap = zemax_trusted(fields)
    scans = [system["scan"]["rms_spot_mm"] for system in field_systems]
    if trusted:
        rows += [
            row(
                "RMS spot against field, from Optiland's rays",
                largest(
                    worst_relative_percent(scan["optiland_rays"], scan["zemax"], skip_missing=True)
                    for scan in scans
                ),
                tolerances.RMS_SPOT,
                "With the pupil averaging Zemax uses (Gaussian quadrature)",
            ),
            row(
                "RMS spot against field, RmsSpotSizeVsField as it comes",
                largest(
                    worst_relative_percent(scan["optiland_own"], scan["zemax"], skip_missing=True)
                    for scan in scans
                ),
                tolerances.RMS_SPOT,
                "Equal weights on hexapolar rings count the pupil's edge too much, and only the "
                "rays that get through count",
            ),
        ]
    else:
        rows.append(
            row(
                "RMS spot of every field, against Zemax's own rays",
                worst_relative_percent(
                    [field["rms_spot_same_rays_optiland_mm"] for field in fields],
                    [field["rms_spot_same_rays_zemax_mm"] for field in fields],
                    skip_missing=True,
                ),
                tolerances.RMS_SPOT,
                f"Zemax's RMS operand differs from Zemax's own rays by up to {100 * gap:.0f}% "
                "here, so it is not used",
            )
        )
    return rows


def optiland_wavefront_rows(field_systems: list[dict], other_wavelengths: list[dict]) -> list[dict]:
    """RMS wavefront against field, with Zemax's meaning and as Optiland gives it."""
    scans = [
        source["rms_wavefront_waves"]
        for source in [system["scan"] for system in field_systems] + other_wavelengths
        if "rms_wavefront_waves" in source
    ]
    if not scans:
        return []
    rows = [
        row(
            "RMS wavefront against field, from Optiland's OPD",
            largest(
                worst_absolute(scan["optiland_piston_and_tilt_removed"], scan["zemax"])
                for scan in scans
            ),
            tolerances.WAVES,
            "Piston and tilt removed, as Zemax does"
            + (", every wavelength" if other_wavelengths else ""),
        )
    ]
    as_it_comes = [scan for scan in scans if "optiland_own" in scan]
    if as_it_comes:
        rows.append(
            row(
                "RMS wavefront against field, RmsWavefrontErrorVsField as it comes",
                largest(
                    worst_absolute(scan["optiland_own"], scan["zemax"]) for scan in as_it_comes
                ),
                tolerances.WAVES,
                "A different meaning: piston and tilt are kept",
            )
        )
    return rows


def optiland_diffraction_rows(fields: list[dict]) -> list[dict]:
    """Strehl ratio and MTF of every field."""
    rows = []
    # A Strehl ratio Optiland refused is a dict with its error, not a number.
    with_strehl = [field for field in fields if isinstance(field.get("strehl_optiland_fft"), float)]
    if with_strehl:
        zemax_strehl = [field["strehl_zemax_huygens"] for field in with_strehl]
        rows += [
            row(
                "Strehl ratio, FFTPSF, glass absorption divided out",
                worst_absolute(
                    [field["strehl_optiland_fft_over_transmission"] for field in with_strehl],
                    zemax_strehl,
                ),
                tolerances.STREHL,
                STREHL_NOTE,
            ),
            row(
                "Strehl ratio, FFTPSF as it comes",
                worst_absolute(
                    [field["strehl_optiland_fft"] for field in with_strehl], zemax_strehl
                ),
                tolerances.STREHL,
                "A different meaning: light absorbed by the glass counts as lost",
            ),
        ]
    with_mtf = [field for field in fields if "mtf_worst_difference" in field]
    if with_mtf:
        rows.append(
            row(
                "MTF, tangential and sagittal, every field",
                largest(
                    difference
                    for field in with_mtf
                    for difference in field["mtf_worst_difference"].values()
                ),
                tolerances.MTF,
            )
        )
    return rows


def distortion_rows(field_systems: list[dict]) -> list[dict]:
    """Distortion, grid distortion and field curvature of Optiland."""
    curves = [
        system["distortion"][kind]["worst_difference_percent"]
        for system in field_systems
        for kind in ("f_tan", "f_theta")
    ]
    no_number = any(math.isnan(value) for value in curves)
    rows = [
        row(
            "Distortion, f-tan and f-theta",
            largest(curves),
            tolerances.DISTORTION,
            "Optiland gives no number (issue 2)" if no_number else "",
        )
    ]
    grids = [system["distortion"]["grid"] for system in field_systems]
    errors = [grid["optiland_error"] for grid in grids if "optiland_error" in grid]
    if errors:
        rows.append(failed("Grid distortion, largest", "fails", f"{errors[0]} (issue 2)"))
    else:
        grid_row = row(
            "Grid distortion, largest",
            largest(
                abs(grid["optiland_largest_percent"] - grid["zemax_largest_percent"])
                for grid in grids
            ),
            tolerances.DISTORTION,
        )
        if grid_row["result"] != "match":
            grid_row["note"] = "After a fold, x is read in global axes (issue 24)"
        rows.append(grid_row)
    curvatures = [system["field_curvature"] for system in field_systems]
    as_it_comes = row(
        "Field curvature, FieldCurvature as it comes",
        largest(
            worst_absolute(curvature["optiland_own_at_edge_mm"], curvature["zemax_at_edge_mm"])
            for curvature in curvatures
        ),
        tolerances.FIELD_CURVATURE,
        "At the edge of the field",
    )
    if as_it_comes["result"] != "match":
        as_it_comes["note"] += ". After a fold, global axes are read (issue 24)"
    rows += [
        as_it_comes,
        row(
            "Field curvature, from Optiland's rays",
            largest(
                difference
                for curvature in curvatures
                for difference in curvature["rays_worst_difference_mm"]
            ),
            tolerances.FIELD_CURVATURE,
            "Near-axis rays of each beam, in the image surface's own axes",
        ),
    ]
    return rows


def seidel_rows(field_systems: list[dict]) -> list[dict]:
    """Seidel coefficients, by size; none where Optiland refused them for any system."""
    with_seidel = [system["seidel"] for system in field_systems if "seidel" in system]
    if not with_seidel or not all(isinstance(seidel["optiland"], list) for seidel in with_seidel):
        return []
    return [
        row(
            "Seidel coefficients, sizes",
            largest(
                worst_absolute(np.abs(seidel["optiland"]), np.abs(seidel["zemax"]))
                for seidel in with_seidel
            ),
            tolerances.SEIDEL,
            "Zemax prints six decimals. Optiland's signs may be opposite after a mirror",
        )
    ]


# --------------------------------------------------------------------- RayCrafter ---
def raycrafter_rows(results: dict, optiland: dict) -> list[dict]:
    """The verdict rows of RayCrafter, for whichever systems it was compared on."""
    system = next(name for name in ("field_sweep_flat_image", "own_fields") if name in results)
    sweep = results[system]
    rows: list[dict] = []
    if "as_authored_flat_image" in results:
        rows += galvo_rows(results["as_authored_flat_image"]["angles"])
    rows += [
        row(
            "Focal length and f-number",
            largest(
                worst_relative_percent([sweep[key]["raycrafter"]], [sweep[key]["zemax"]])
                for key in ("effective_focal_length_mm", "f_number")
            ),
            tolerances.FIRST_ORDER,
        ),
        row(
            "Chief ray at the image, every field",
            sweep["chief_ray_height_worst_difference_mm"],
            tolerances.RAY_POSITION,
            "Fields where no ray gets through are left out",
        ),
        row(
            "Ray fan (tangential), every field",
            largest_of(sweep["fields"], "ray_fan_worst_difference_mm", skip_missing=True),
            tolerances.RAY_POSITION,
            "Fields where no ray gets through are left out",
        ),
    ]
    optiland_fields = optiland[system]["fields"] if system in optiland else []
    rows += raycrafter_spot_and_wavefront_rows(sweep, optiland_fields)
    rows += raycrafter_diffraction_rows(sweep["fields"])
    if "distortion_worst_difference_percent" in sweep:
        rows += raycrafter_distortion_rows(sweep)
    if "vignetting" in sweep:
        rows.append(vignetting_row(sweep["vignetting"]))
    return rows


def raycrafter_spot_and_wavefront_rows(sweep: dict, optiland_fields: list[dict]) -> list[dict]:
    """RMS spot and wavefront against field, at every wavelength compared."""
    other_wavelengths = sweep.get("other_wavelengths", [])
    note = "Every wavelength" if other_wavelengths else ""
    if "vignetting" in sweep:
        note = ZEMAX_COUNTS_STOPPED_RAYS
    rows = []
    trusted, _ = zemax_trusted(optiland_fields)
    # Otherwise Zemax's RMS operand disagrees with Zemax's own rays, and there is nothing to
    # score RayCrafter's curve against; the page says so beside the Optiland row.
    if trusted:
        spot_scans = [sweep["rms_spot_mm"]] + [w["rms_spot_mm"] for w in other_wavelengths]
        rows.append(
            row(
                "RMS spot against field",
                largest(
                    worst_relative_percent(scan["raycrafter"], scan["zemax"], skip_missing=True)
                    for scan in spot_scans
                ),
                tolerances.RMS_SPOT,
                note,
            )
        )
    if "rms_wavefront_waves" in sweep:
        wavefront_scans = [sweep["rms_wavefront_waves"]]
        wavefront_scans += [w["rms_wavefront_waves"] for w in other_wavelengths]
        rows.append(
            row(
                "RMS wavefront against field",
                largest(
                    worst_absolute(scan["raycrafter"], scan["zemax"]) for scan in wavefront_scans
                ),
                tolerances.WAVES,
                note,
            )
        )
    return rows


def raycrafter_diffraction_rows(fields: list[dict]) -> list[dict]:
    """Strehl ratio and the two MTF plots, every field."""
    rows = []
    with_strehl = [field["strehl"] for field in fields if "strehl" in field]
    if with_strehl:
        rows.append(
            row(
                "Strehl ratio, every field",
                worst_absolute(
                    [strehl["raycrafter"] for strehl in with_strehl],
                    [strehl["zemax_huygens"] for strehl in with_strehl],
                ),
                tolerances.STREHL,
                STREHL_NOTE,
            )
        )
    for key, label, extra in (
        ("mtf_worst_difference", "MTF plot (one wavelength)", "raycrafter #169."),
        ("all_wavelengths_mtf_worst_difference", "MTF plot (all wavelengths)", ""),
    ):
        found = [field[key] for field in fields if key in field]
        if found:
            rows.append(mtf_row(found, label, extra))
    return rows


def raycrafter_distortion_rows(sweep: dict) -> list[dict]:
    """Distortion, grid distortion and field curvature of RayCrafter."""
    grid = sweep["grid_distortion_largest_percent"]
    curvatures = sweep["field_curvature"].values()
    return [
        row(
            "Distortion, f-tan and f-theta",
            largest(sweep["distortion_worst_difference_percent"].values()),
            tolerances.DISTORTION,
        ),
        row(
            "Grid distortion, largest",
            abs(grid["raycrafter"] - grid["zemax"]),
            tolerances.DISTORTION,
        ),
        row(
            "Field curvature",
            largest(curvature["worst_difference_mm"] for curvature in curvatures),
            tolerances.FIELD_CURVATURE,
            "RayCrafter takes the best focus of a whole fan, Zemax that of rays near the "
            "chief ray. Signs are opposite by convention",
        ),
        row(
            "Field curvature, change from the axis",
            largest(curvature["worst_difference_from_axis_mm"] for curvature in curvatures),
            tolerances.FIELD_CURVATURE,
        ),
    ]


def galvo_rows(angles: list[dict]) -> list[dict]:
    """RayCrafter's rows for the galvo scan, given equivalent beams."""

    def pair(key: str) -> tuple[list[float], list[float]]:
        return [angle[key]["raycrafter"] for angle in angles], [
            angle[key]["zemax"] for angle in angles
        ]

    return [
        row(
            "Galvo scan: distance of the chief ray from the axis",
            worst_absolute(*pair("chief_distance_from_axis_mm")),
            tolerances.RAY_POSITION,
            "Beams at the equivalent angles",
        ),
        row(
            "Galvo scan: RMS spot",
            worst_relative_percent(*pair("rms_spot_mm"), skip_missing=True),
            tolerances.RMS_SPOT,
        ),
        row(
            "Galvo scan: RMS wavefront",
            worst_absolute(*pair("rms_wavefront_waves")),
            tolerances.WAVES,
        ),
    ]


def mtf_row(found: list[dict], label: str, extra: str) -> dict:
    """One MTF row; failing if some fields have no MTF at all (their entry says why, as "none")."""
    missing = [entry for entry in found if "none" in entry]
    differences = [value for entry in found if "none" not in entry for value in entry.values()]
    note = extra
    if missing:
        note = f"{note} None at all for {len(missing)} of {len(found)} fields.".strip()
    result = row(label, largest(differences), tolerances.MTF, note)
    if missing:
        result["result"] = "fail"
    return result


def vignetting_row(vignetting: dict) -> dict:
    """The share of light through, RayCrafter's against Zemax's at Zemax's fields."""
    angles_deg = np.array(vignetting["angles_deg"])
    transmitted = np.array(vignetting["transmitted"])
    differences = [
        abs(float(np.interp(float(field_deg), angles_deg, transmitted)) - zemax_share)
        for field_deg, zemax_share in vignetting["zemax_share_through"].items()
    ]
    return row(
        "Share of the light that gets through",
        largest(differences),
        tolerances.LIGHT_THROUGH,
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
