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
from evaluation_tools.pages import raycrafter_curved, tolerances, zemax_run_cases
from evaluation_tools.pages.comparison import (
    STATUS_CLASS,
    STATUS_LABEL,
    tally_counts,
    tally_html,
    verdicts,
)
from evaluation_tools.pages.rows import failed, joined, largest_of, row, spot_row, wavefront_row

COMPARISON = "zemax_comparison.json"
REPOSITORY = "https://github.com/raycrafter-optical-design/evaluation/blob/main"
GALVO_SYSTEMS = ("as_authored", "as_authored_flat_image")
IMPORT_AS_AUTHORED = "Import of the file as authored, with its tilted galvo"
CURVED = "field_sweep"  # the system with the file's curved image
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
    "own_fields_afocal": (
        "Afocal image space",
        'The same file with "Afocal Image Space" ticked: a plane reference for the wavefront',
    ),
}
ZEMAX_COUNTS_STOPPED_RAYS_GENERAL = (
    "Zemax's RMS counts the rays the apertures stop as well; RayCrafter's counts the light that "
    "gets through. They differ where the beam is clipped"
)
ZEMAX_COUNTS_STOPPED_RAYS = (
    "Zemax's RMS operand counts the rays its apertures stop as well; RayCrafter's counts the "
    "light that gets through (evaluation #72). From the first field where Zemax stops rays "
    "({first:.4g} deg) the scan is left out, and the fields are compared with Zemax's own "
    "{quantity} of the rays that get through: {fields}"
)
STREHL_NOTE = (
    "Against Zemax's Huygens PSF, which prints three decimals and is itself a little above what "
    "Zemax's own wavefront gives"
)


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
        rows += zemax_run_cases.refused_wavefront_rows(field_systems)
        rows += optiland_spot_rows(field_systems, fields)
        rows += optiland_wavefront_rows(field_systems, other_wavelengths)
        rows += zemax_run_cases.unscanned_field_rows(field_systems)
        rows += optiland_diffraction_rows(fields)
        rows += zemax_run_cases.field_focus_rows(fields)
        with_distortion = [system for system in field_systems if "distortion" in system]
        if with_distortion:
            rows += distortion_rows(with_distortion)
        rows += seidel_rows(field_systems)
    if "own_fields_afocal" in results:
        rows += zemax_run_cases.afocal_rows(results["own_fields_afocal"])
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
        spot_row(
            "RMS spot of the same rays",
            [beam["rms_spot_same_rays_optiland_mm"] for beam in traced],
            [beam["rms_spot_same_rays_zemax_mm"] for beam in traced],
            "The rays that get through, every one counted alike",
            skip_missing=True,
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
    sizes, set_aside = [], []
    for system in field_systems:
        for name, entry in system["first_order"].items():
            if isinstance(entry["optiland"], dict):  # a dict is an error Optiland raised
                continue
            why = zemax_run_cases.nothing_to_compare(name, entry["zemax"], entry["optiland"])
            if why:
                set_aside.append(why)
                continue
            sizes.append(worst_relative_percent([entry["optiland"]], [entry["zemax"]]))
    note = "Sizes; Optiland's signs may differ after a mirror"
    if set_aside:
        note += ". " + "; ".join(dict.fromkeys(set_aside))
    return [row("Focal length, f-number, exit pupil", largest(sizes), tolerances.FIRST_ORDER, note)]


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
    scans = [system["scan"]["rms_spot_mm"] for system in field_systems if "scan" in system]
    if not scans:
        return rows
    if trusted:
        rows += [
            spot_row(
                "RMS spot against field, from Optiland's rays",
                joined(scans, "optiland_rays"),
                joined(scans, "zemax"),
                "With the pupil averaging Zemax uses (Gaussian quadrature)",
                skip_missing=True,
            ),
            spot_row(
                "RMS spot against field, RmsSpotSizeVsField as it comes",
                joined(scans, "optiland_own"),
                joined(scans, "zemax"),
                "Equal weights on hexapolar rings count the pupil's edge too much, and only the "
                "rays that get through count",
                skip_missing=True,
            ),
        ]
    else:
        rows.append(
            spot_row(
                "RMS spot of every field, against Zemax's own rays",
                [field["rms_spot_same_rays_optiland_mm"] for field in fields],
                [field["rms_spot_same_rays_zemax_mm"] for field in fields],
                f"Zemax's RMS operand differs from Zemax's own rays by up to {100 * gap:.0f}% "
                "here, so it is not used",
                skip_missing=True,
            )
        )
    return rows


def optiland_wavefront_rows(field_systems: list[dict], other_wavelengths: list[dict]) -> list[dict]:
    """RMS wavefront against field, with Zemax's meaning and as Optiland gives it."""
    sources = [system["scan"] for system in field_systems if "scan" in system]
    scans = [
        source["rms_wavefront_waves"]
        for source in sources + other_wavelengths
        if "rms_wavefront_waves" in source
    ]
    if not scans:
        return []
    rows = [
        wavefront_row(
            "RMS wavefront against field, from Optiland's OPD",
            joined(scans, "optiland_piston_and_tilt_removed"),
            joined(scans, "zemax"),
            "Piston and tilt removed, as Zemax does"
            + (", every wavelength" if other_wavelengths else ""),
        )
    ]
    refused = [scan["optiland_own_error"] for scan in scans if "optiland_own_error" in scan]
    if refused:
        rows.append(
            failed(
                "RMS wavefront against field, RmsWavefrontErrorVsField as it comes",
                "refused",
                refused[0],
            )
        )
    as_it_comes = [scan for scan in scans if "optiland_own" in scan]
    if as_it_comes:
        rows.append(
            wavefront_row(
                "RMS wavefront against field, RmsWavefrontErrorVsField as it comes",
                joined(as_it_comes, "optiland_own"),
                joined(as_it_comes, "zemax"),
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
    heights = any(system.get("field_unit") == "mm" for system in field_systems)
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
            grid_row["note"] = (
                zemax_run_cases.HEIGHTS_AS_DEGREES
                if heights
                else "After a fold, x is read in global axes (issue 24)"
            )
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
    if heights and rows[0]["result"] != "match":
        rows[0]["note"] = zemax_run_cases.HEIGHTS_AS_DEGREES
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
            "Zemax prints six decimals. Optiland's signs may be opposite",
        )
    ]


# --------------------------------------------------------------------- RayCrafter ---
F_NUMBER_WORKING_NOTE = (
    "Zemax's ray aiming is real, so the fields fill the stop: the f-number is compared with "
    "Zemax's Working F/# (rays traced through the stop), not its Image Space F/# (paraxial "
    "entrance pupil)"
)


def raycrafter_rows(results: dict, optiland: dict, system: str = "") -> list[dict]:
    """The verdict rows of RayCrafter, for whichever systems it was compared on; or, with
    ``system``, for that system with fields alone. The galvo scan of the file as authored is
    not among them: it is shown apart, first (``authored_galvo_rows``)."""
    alone = bool(system)
    system = system or next(
        (name for name in ("field_sweep_flat_image", "own_fields") if name in results), ""
    )
    if not system:  # Zemax was run only as authored: the galvo scan is all there is
        return []
    sweep = results[system]
    rows: list[dict] = []
    if "as_authored_flat_image" in results and not alone:
        rows += galvo_rows(results["as_authored_flat_image"]["angles"])
    rows += [
        row(
            "Focal length and f-number",
            largest(
                worst_relative_percent([sweep[key]["raycrafter"]], [sweep[key]["zemax"]])
                for key in ("effective_focal_length_mm", "f_number")
            ),
            tolerances.FIRST_ORDER,
            F_NUMBER_WORKING_NOTE if sweep["f_number"].get("zemax_basis") == "working" else "",
        ),
        chief_ray_at_image_row(sweep),
        row(
            "Ray fan (tangential), every field",
            largest_of(sweep["fields"], "ray_fan_worst_difference_mm", skip_missing=True),
            tolerances.RAY_POSITION,
            "Fields where no ray gets through are left out",
        ),
    ]
    if any("ray_fan_one_program_percent" in field for field in sweep["fields"]):
        rows.append(
            row(
                "Ray fan: pupil points with a ray in one program only, every field",
                largest_of(sweep["fields"], "ray_fan_one_program_percent"),
                tolerances.BLOCKED_RAYS,
                "Light that one program lets through and the other stops: vignetting that differs",
            )
        )
    if "field_angle_deg" in sweep and sweep.get("field_unit") != "deg":
        angles = sweep["field_angle_deg"]
        rows.append(
            row(
                "Beam angle of each field (fields given as image heights)",
                worst_absolute(angles["raycrafter"], angles["zemax"]),
                tolerances.FIELD_ANGLE,
                "Zemax's is its chief ray's direction in object space",
            )
        )
    optiland_fields = optiland[system]["fields"] if system in optiland else []
    rows += zemax_run_cases.raycrafter_refusal_rows(sweep)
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
        note = ZEMAX_COUNTS_STOPPED_RAYS_GENERAL
    rows = []
    trusted, _ = zemax_trusted(optiland_fields)
    # Otherwise Zemax's RMS operand disagrees with Zemax's own rays, and there is nothing to
    # score RayCrafter's curve against; the page says so beside the Optiland row.
    if trusted and "rms_spot_mm" in sweep:
        spot_scans = [sweep["rms_spot_mm"]] + [w["rms_spot_mm"] for w in other_wavelengths]
        ours, theirs, listing_note = with_stopped_fields(sweep, "rms_spot_mm", spot_scans)
        rows.append(
            spot_row(
                "RMS spot against field",
                ours,
                theirs,
                listing_note or note,
                skip_missing=True,
            )
        )
    if "rms_wavefront_waves" in sweep:
        wavefront_scans = [sweep["rms_wavefront_waves"]]
        wavefront_scans += [w["rms_wavefront_waves"] for w in other_wavelengths]
        ours, theirs, listing_note = with_stopped_fields(
            sweep, "rms_wavefront_waves", wavefront_scans
        )
        rows.append(
            wavefront_row("RMS wavefront against field", ours, theirs, listing_note or note)
        )
    return rows


def with_stopped_fields(
    sweep: dict, key: str, scans: list[dict]
) -> tuple[np.ndarray, np.ndarray, str]:
    """RayCrafter's and Zemax's values of an RMS scan, with the fields where Zemax's apertures
    stop rays added from Zemax's own Spot Diagram or Wavefront Map (evaluation #72).

    Beyond the first such field the scan's Zemax values are already left out (NaN) by
    ``compare_raycrafter.leave_out_stopped``. Returns RayCrafter's values, Zemax's, and the
    note that says so ("" if no field has stopped rays). A stopped field with no listing from
    Zemax is named in the note, and compared on nothing: ``zemax_analyses.json`` has to ask for
    that listing (the note says which).
    """
    ours, theirs = joined(scans, "raycrafter"), joined(scans, "zemax")
    stopped = [field for field in sweep["fields"] if "with_apertures" in field]
    if not stopped:
        return ours, theirs, ""
    unit = sweep["field_unit"]
    named = [f"{field[f'field_{unit}']:g}" for field in stopped]
    pairs = [field["with_apertures"][key] for field in stopped if key in field["with_apertures"]]
    missing = sorted(
        {name for field in stopped for name in field["with_apertures"]["zemax_missing"]}
        & {"rms_spot_mm": {"spot.txt"}, "rms_wavefront_waves": {"wavefront_map_grid.csv"}}[key]
    )
    quantity = "Spot Diagram" if key == "rms_spot_mm" else "Wavefront Map (piston and tilt removed)"
    note = ZEMAX_COUNTS_STOPPED_RAYS.format(
        first=sweep["first_angle_with_stopped_rays_deg"],
        quantity=quantity,
        fields=f"{', '.join(named)} {unit}",
    )
    if missing:
        note += f". Zemax made no {', '.join(missing)} there, so those fields are not compared"
    ours = np.concatenate([ours, [pair["raycrafter"] for pair in pairs]])
    theirs = np.concatenate([theirs, [pair["zemax"] for pair in pairs]])
    return ours, theirs, note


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
        ("mtf_worst_difference", "MTF plot (one wavelength)", ""),
        ("all_wavelengths_mtf_worst_difference", "MTF plot (all wavelengths)", ""),
    ):
        found = [field[key] for field in fields if key in field]
        if found:
            rows.append(mtf_row(found, label, extra))
    return rows


def raycrafter_distortion_rows(sweep: dict) -> list[dict]:
    """Distortion, grid distortion and field curvature of RayCrafter."""
    grid = sweep["grid_distortion_largest_percent"]
    rows = [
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
    ]
    if "field_curvature" not in sweep:  # RayCrafter gave none: a row of its own says why
        return rows
    curvatures = sweep["field_curvature"].values()
    return rows + [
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


def chief_ray_at_image_row(sweep: dict) -> dict:
    """The chief ray's height at the image over a system's fields.

    Fields where both programs block the chief ray are left out, and the note says so. A field
    where only one program blocks it makes the row a Fail.
    """
    unit = sweep.get("field_unit", "deg")
    left_out = sweep.get("chief_ray_left_out_fields", [])
    one_blocks = [
        field
        for field in sweep.get("chief_ray_one_program_blocks_fields", [])
        if field not in left_out
    ]
    note = "Fields where both programs block the chief ray are left out"
    if left_out:
        note = f"{named_angles(left_out, unit)}: both programs block the chief ray; left out"
    verdict = row(
        "Chief ray at the image, every field",
        sweep["chief_ray_height_worst_difference_mm"],
        tolerances.RAY_POSITION,
        note,
    )
    if one_blocks:
        verdict["result"] = "fail"
        verdict["note"] += (
            f". Only one program blocks the chief ray at {named_angles(one_blocks, unit)}: "
            "a failure"
        )
    return verdict


def named_angles(values: list[float], unit: str) -> str:
    """Fields or angles for a note, as ``+-10 deg`` where they come in a pair."""
    suffix = "°" if unit == "deg" else " mm"
    sizes = sorted({abs(value) for value in values})
    return ", ".join(
        f"±{size:g}{suffix}"
        if {size, -size} <= set(values)
        else ", ".join(f"{v:g}{suffix}" for v in values if abs(v) == size)
        for size in sizes
    )


def authored_galvo_rows(results: dict) -> list[dict]:
    """RayCrafter's rows for the galvo scan of the file as authored: failing if its import
    refused the file or its beams could not be paired with the galvo angles; none if the
    design has no such scan."""
    if results.get("as_authored_import_refused"):
        return [failed(IMPORT_AS_AUTHORED, "refused", results["as_authored_import_refused"])]
    authored = results.get("as_authored", {})
    if "not_compared" in authored:
        return [failed(IMPORT_AS_AUTHORED, "not compared", authored["not_compared"])]
    if "angles" not in authored:
        return []
    label = "As authored: galvo scan"
    image = ", on the curved image" if "field_sweep" in results else ""
    angles = authored["angles"]
    # Angles at which RayCrafter gives no chief ray are a failure of their own: the chief-ray rows
    # are scored on the other angles, so that their differences still show, and marked Fail.
    left_out = [angle for angle in angles if is_blocked_in_both(angle)]
    missing = [
        angle for angle in angles if not has_chief_ray(angle) and not is_blocked_in_both(angle)
    ]
    zemax_only = [
        angle
        for angle in angles
        if has_chief_ray(angle) and angle.get("zemax_blocks_chief_ray", False)
    ]
    reached = [angle for angle in angles if has_chief_ray(angle)] or angles
    rows = galvo_rows(
        angles, label, f"The file as authored: each galvo angle imported as a beam{image}"
    )
    rows[0] = galvo_rows(reached, label, rows[0]["note"])[0]
    if all("chief_position_mm" in angle for angle in angles):
        # Where the chief ray lands, x and y, not only how far from the axis: a scan turned
        # about the axis, or a bow of the scan line that is lost, shows here.
        rows.insert(1, chief_position_row(reached, label))
    chief_rows = [row for row in rows if "chief ray" in row["label"]]
    if left_out:
        named = named_angles([angle["galvo_angle_deg"] for angle in left_out], "deg")
        for chief_row in chief_rows:
            chief_row["note"] += (
                f". {named}: both programs block the chief ray (Zemax vignettes it, RayCrafter "
                "gives none); left out"
            )
    if missing:
        named = ", ".join(f"{angle['galvo_angle_deg']:g}" for angle in missing)
        for chief_row in chief_rows:
            chief_row["result"] = "fail"
            chief_row["note"] += (
                f". RayCrafter gives no chief ray at {named} degrees; the difference is over the "
                "other angles"
            )
    if zemax_only:
        named = ", ".join(f"{angle['galvo_angle_deg']:g}" for angle in zemax_only)
        for chief_row in chief_rows:
            chief_row["result"] = "fail"
            chief_row["note"] += (
                f". Zemax blocks the chief ray at {named} degrees and RayCrafter does not"
            )
    zemax_run_cases.note_listing_angles(rows, angles)
    return rows


def left_out_note_html(raycrafter: dict) -> str:
    """A paragraph naming the galvo angles left out of the chief-ray rows because both programs
    block the chief ray there; empty if there are none."""
    angles = raycrafter.get("as_authored", {}).get("angles", [])
    left_out = [angle["galvo_angle_deg"] for angle in angles if is_blocked_in_both(angle)]
    if not left_out:
        return ""
    return (
        f'  <p class="src">{html.escape(named_angles(left_out, "deg"))}: both programs block the '
        "chief ray (Zemax vignettes it, RayCrafter gives none), so those angles are left out of "
        "the chief-ray rows above.</p>\n"
    )


def is_blocked_in_both(angle: dict) -> bool:
    """Whether neither program has a chief ray at this galvo angle: Zemax vignettes it and
    RayCrafter gives none. Such an angle is left out of the chief-ray rows."""
    return angle.get("zemax_blocks_chief_ray", False) and not has_chief_ray(angle)


def has_chief_ray(angle: dict) -> bool:
    """Whether RayCrafter gave a chief ray at this galvo angle (NaN where none reached the
    image)."""
    return not math.isnan(angle["chief_distance_from_axis_mm"]["raycrafter"])


def chief_position_row(angles: list[dict], label: str) -> dict:
    """The largest distance between RayCrafter's and Zemax's chief ray on the image, over the
    galvo angles."""
    distances_mm = [
        math.dist(angle["chief_position_mm"]["raycrafter"], angle["chief_position_mm"]["zemax"])
        for angle in angles
    ]
    return row(
        f"{label}: where the chief ray lands (x and y)",
        largest(distances_mm),
        tolerances.RAY_POSITION,
        "Distance between the two programs' chief rays on the image",
    )


def galvo_rows(
    angles: list[dict],
    label: str = "Galvo scan",
    note: str = "Beams at the equivalent angles",
) -> list[dict]:
    """RayCrafter's rows for a galvo scan, each galvo angle beside Zemax's: by default the
    scan on a flat image, given equivalent beams."""

    def pair(key: str) -> tuple[list[float], list[float]]:
        return [angle[key]["raycrafter"] for angle in angles], [
            angle[key]["zemax"] for angle in angles
        ]

    return [
        row(
            f"{label}: distance of the chief ray from the axis",
            worst_absolute(*pair("chief_distance_from_axis_mm")),
            tolerances.RAY_POSITION,
            note,
        ),
        spot_row(f"{label}: RMS spot", *pair("rms_spot_mm"), skip_missing=True),
        wavefront_row(f"{label}: RMS wavefront", *pair("rms_wavefront_waves")),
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
    """The share of light through, RayCrafter's against Zemax's at Zemax's angles.

    The difference is how far RayCrafter's share lies outside the range that Zemax's rings of rays
    allow (evaluation #59), so any share inside it matches. Zemax's counts the image surface's
    own aperture, which RayCrafter's import drops without a note (raycrafter #225); the note
    gives Zemax's range without it where the two differ.
    """
    ours = vignetting["raycrafter_share_at_zemax_angles"]
    differences, notes = [], []
    for angle_deg, zemax_share in vignetting["zemax_share_through"].items():
        gap = max(zemax_share["low"] - ours[angle_deg], ours[angle_deg] - zemax_share["high"], 0.0)
        differences.append(100 * gap)
        if gap > 0 or zemax_share["image_aperture_radius_mm"]:
            before = vignetting["zemax_share_before_image_aperture"][angle_deg]
            notes.append(
                f"at {float(angle_deg):g} deg RayCrafter {100 * ours[angle_deg]:.1f} %, Zemax "
                f"{100 * zemax_share['low']:.1f} to {100 * zemax_share['high']:.1f} % "
                f"({100 * before['low']:.1f} to {100 * before['high']:.1f} % before the image "
                "surface's aperture)"
            )
    note = (
        "RayCrafter's vignetting analysis against the range that Zemax's rings of rays allow, "
        "its image surface's aperture counted"
    )
    if any(
        share["image_aperture_radius_mm"] for share in vignetting["zemax_share_through"].values()
    ):
        note += (
            ". The file has an aperture on the image surface, which RayCrafter's import drops "
            "without a note (raycrafter #225)"
        )
    return row(
        "Share of the light that gets through",
        largest(differences),
        tolerances.PUPIL_SHARE_OUTSIDE_BOUNDS,
        note + (". Where they differ: " + "; ".join(notes) if notes else ""),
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
    if "own_fields_afocal" in figures:
        parts += [
            '<section id="optiland-afocal">\n  <h2>Optiland: afocal image space</h2>',
            figure_html(
                folder,
                figures["own_fields_afocal"],
                "OPD of Zemax's rays against their distance from the pupil's centre: Optiland's "
                "default reference sphere, and its plane reference with the sign turned.",
            ),
            "</section>",
        ]
    return "\n".join(parts)


RAYCRAFTER_CAPTIONS = {
    "galvo_scan": "Galvo scan with beams at the equivalent angles.",
    "rms_vs_field": "RMS spot radius against field angle.",
    "wavefront_vs_field": "Strehl ratio and RMS wavefront against field angle.",
    "distortion": "Distortion, f-tan and f-theta.",
    "field_curvature": "Field curvature. Zemax's sign is turned to RayCrafter's convention.",
    "vignetting": "Light through, and relative illumination, against field angle.",
    "ray_fan": "Ray fan, last field.",
    "mtf_field_1": "MTF (one wavelength), first field.",
    "mtf_field_2": "MTF (one wavelength), second field.",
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


def raycrafter_html(
    raycrafter: dict | None, optiland: dict, row_notes: dict[str, str] | None = None
) -> tuple[str, list[dict]]:
    """RayCrafter's section, and its rows; a short note where it was not compared."""
    if raycrafter is None:
        return (
            '<section id="verdict-raycrafter">\n  <h2>RayCrafter against Zemax</h2>\n'
            "  <p>Not compared: RayCrafter's development branch refuses this file (see the box "
            "at the top of the page).</p>\n</section>",
            [],
        )
    # The file as authored comes first, apart from any adjusted system: its galvo scan, and
    # its curved image where it has one. Notes are checked against every row at once.
    galvo_count = len(authored_galvo_rows(raycrafter))
    noted = zemax_run_cases.with_notes(
        authored_galvo_rows(raycrafter) + raycrafter_rows(raycrafter, optiland), row_notes or {}
    )
    authored_rows, rows = noted[:galvo_count], noted[galvo_count:]
    curved_rows = (
        raycrafter_curved.labelled(raycrafter_rows(raycrafter, optiland, CURVED))
        if CURVED in raycrafter
        else []
    )
    if curved_rows:
        authored_rows += curved_rows
        authored = raycrafter_curved.section_html(
            raycrafter, authored_rows, table_html(authored_rows), figure_html
        )
    elif authored_rows:
        authored = f"  <h3>The file as authored</h3>\n{table_html(authored_rows)}\n"
    else:
        authored = ""
    authored += left_out_note_html(raycrafter)
    flat_heading = (
        "\n  <h3>With the image made flat (not the file as authored)</h3>" if curved_rows else ""
    )
    commit = raycrafter["versions"]["raycrafter_commit"]
    link = f"https://github.com/raycrafter-optical-design/raycrafter/commit/{commit}"
    galvo = ""
    if "as_authored_flat_image" in raycrafter:
        galvo = (
            " Its import refuses a tilted galvo (raycrafter #168), so for the galvo scan it is "
            "given ordinary beams at the equivalent angles."
            if raycrafter.get("as_authored_import_refused")
            else " Here, as an extra comparison, the galvo scan is given ordinary beams at the "
            "equivalent angles; the scan of the file as authored is above."
        )
    flat_rows = (
        f"  <p>The rows below are on a system with a flat image.{galvo}</p>\n{table_html(rows)}"
        if rows
        else ""
    )
    notes = "".join(f"<li>{html.escape(n)}</li>" for n in raycrafter["import_notes"])
    return (
        f"""<section id="verdict-raycrafter">
  <h2>RayCrafter against Zemax</h2>
  <div class="callout warn"><strong class="h">This is RayCrafter's development branch</strong>
  <p>Tested at commit <a href="{link}">{commit[:8]}</a> of <code>dev</code>, not the release on PyPI.</p></div>
{authored}{flat_heading}
{flat_rows}
  <details><summary>What RayCrafter said when it imported the file</summary><ul>{notes}</ul></details>
</section>""",
        authored_rows + rows,
    )


def build(design_dir: Path) -> dict | None:
    """The block of a page, and the counts for the landing page; None if there is no Zemax run.

    Returns
    -------
    dict or None
        ``html``, ``counts`` (Optiland), ``raycrafter_counts`` (absent if RayCrafter was not
        compared), ``rows`` and ``raycrafter_rows`` (the rows behind the counts, see
        ``comparison.verdicts``) and ``versions``.
    """
    optiland_path = design_dir / "optiland_analysis" / COMPARISON
    raycrafter_path = design_dir / "raycrafter_analysis" / COMPARISON
    if not optiland_path.exists():
        return None
    optiland = load_json(optiland_path)
    raycrafter = load_json(raycrafter_path) if raycrafter_path.exists() else None
    design = load_json(design_dir / "design.json")
    row_notes = design.get("row_notes", {})
    ours = zemax_run_cases.with_notes(optiland_rows(optiland), row_notes.get("optiland", {}))
    theirs_html, theirs = raycrafter_html(raycrafter, optiland, row_notes.get("raycrafter", {}))
    shown = (*GALVO_SYSTEMS, *FIELD_SYSTEMS, "own_fields_afocal")
    systems = [s for s in shown if s in optiland]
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

{raycrafter_figures_html(raycrafter["figs"], system) if raycrafter and raycrafter["figs"] else ""}
"""
    result = {
        "html": body,
        "counts": tally_counts(ours),
        "rows": verdicts(ours),
        "versions": {"opticstudio": optiland["versions"]["opticstudio"]},
    }
    if raycrafter:
        result["raycrafter_counts"] = tally_counts(theirs)
        result["raycrafter_rows"] = verdicts(theirs)
        result["versions"]["raycrafter_commit"] = raycrafter["versions"]["raycrafter_commit"]
    return result
