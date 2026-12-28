"""The verdict rows of a design against our own Zemax run, for each tool.

The tables, figures and the block of the page made from these rows are in ``zemax_run_page.py``.

Reads ``optiland_analysis/zemax_comparison.json`` and ``raycrafter_analysis/zemax_comparison.json``.
What is compared is the same for every design, and the tolerances are in ``tolerances.py``, so
that a verdict means the same on every page. A row appears only where Zemax was asked for that
quantity. Statuses are computed, never typed in; every "largest difference" goes through
``evaluation_tools.differences``, so that a value a tool does not give fails rather than
disappears.
"""

from __future__ import annotations

import math

import numpy as np

from evaluation_tools.differences import largest, worst_absolute, worst_relative_percent
from evaluation_tools.pages import (
    collection_rows,
    definitions,
    same_quantity_rows,
    tolerances,
    zemax_run_cases,
)
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    failed,
    first_order_row,
    joined,
    largest_of,
    row,
    share_row,
    spot_row,
    wavefront_row,
)

COMPARISON = "zemax_comparison.json"
REPOSITORY = "https://github.com/raycrafter-optical-design/evaluation/blob/main"
GALVO_SYSTEMS = ("as_authored", "as_authored_flat_image")
IMPORT_AS_AUTHORED = "Import of the file as authored, with its tilted galvo"
IMPORT_REFUSED = "Import of the file as authored"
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
    "Zemax's RMS operand counts the rays its apertures stop as well; RayCrafter's counts only "
    "the light that gets through (evaluation #72)."
    f"{DETAIL_MARK}From {{first:.4g}} deg, where rays are first stopped (found by {{found_by}}), the "
    "scan is left out and {fields} are compared with Zemax's own {quantity}"
)
SCAN_CUT_WITHOUT_FIELDS = (
    "Zemax's RMS operand counts the rays its apertures stop as well; RayCrafter's counts only "
    "the light that gets through (evaluation #72). From {first:.4g} deg, where rays are first stopped (found by "
    "{found_by}), the scan is left out"
)
FOUND_BY = {"zemax": "Zemax's own rays", "raycrafter": "RayCrafter's vignetting analysis"}
SPOT_OF_OWN_RAYS = "spot of its traced rays that get through (raycrafter #231)"
SPOT_OF_OWN_RAYS_DETAIL = (
    f"{DETAIL_MARK}The rays are in rays_at_image.csv, RayCrafter's launched at the same pupil "
    "points. Not its Spot Diagram, which is cut by the image surface's opening by a rule "
    "that could not be reproduced."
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
    """The verdict rows of Optiland, for whichever systems the design was run as; one Fail row
    alone where Optiland refuses the file, as nothing else can be compared."""
    refused = zemax_run_cases.import_refused_rows(results, IMPORT_REFUSED)
    if refused:
        return refused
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
    rows = zemax_run_cases.vendor_file_rows(results)  # a black-box lens's file as authored
    rows += ray_rows(results, galvo + fields, other_wavelengths)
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
        rows += collection_rows.optiland_collection_rows(field_systems)  # evaluation #225
        rows += same_quantity_rows.optiland_rows(field_systems, rows)  # #225, WP5
    if "own_fields_afocal" in results:
        rows += zemax_run_cases.afocal_rows(results["own_fields_afocal"])
    return definitions.optiland_definitions(rows)


def ray_rows(results: dict, beams: list[dict], other_wavelengths: list[dict]) -> list[dict]:
    """Glass, surfaces and rays: the same rays traced by both, compared one by one.

    ``beams`` are the galvo configurations and the fields of every system.
    """
    all_systems = (*GALVO_SYSTEMS, *FIELD_SYSTEMS)
    glasses = next(results[system]["glasses"] for system in all_systems if system in results)
    rows = []
    if glasses:  # a black-box lens in air has none
        rows.append(
            row(
                "Refractive index of each glass",
                largest(abs(glass["difference"]) for glass in glasses),
                tolerances.GLASS_INDEX,
                glass_note(glasses),
            )
        )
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
    """The share of rays one tool stops and the other does not, scored on every design as
    RayCrafter's ray-fan row is, also where neither stops any (evaluation #225, WP5)."""
    # Optiland's count matters too: on Optiland 0.7.0 US08964096-2's glass LASFN8 becomes n 1.5,
    # and Optiland loses 270 of 331 rays at 0 deg where Zemax loses none.
    if not beams or not all("blocked_differently" in beam for beam in beams):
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
    pairs: dict[str, tuple[list, list]] = {}  # name: (Optiland's values, Zemax's), every system
    set_aside = []
    for system in field_systems:
        for name, entry in system["first_order"].items():
            if isinstance(entry["optiland"], dict):  # a dict is an error Optiland raised
                continue
            why = zemax_run_cases.nothing_to_compare(name, entry["zemax"], entry["optiland"])
            if why:
                set_aside.append(why)
                continue
            ours, theirs = pairs.setdefault(name, ([], []))
            ours.append(entry["optiland"])
            theirs.append(entry["zemax"])
    note = "Sizes; Optiland's signs may differ after a mirror"
    if set_aside:
        note += ". " + "; ".join(dict.fromkeys(set_aside))
    return [first_order_row("Focal length, f-number, exit pupil", pairs, note)]


def optiland_spot_rows(field_systems: list[dict], fields: list[dict]) -> list[dict]:
    """OPD and Zernike of the same rays, and RMS spot against field."""
    rows = []
    # The tolerances of RayCrafter's per-ray OPD and Zernike rows (evaluation #225)
    with_opd = [field for field in fields if "opd_worst_difference_waves" in field]
    with_zernikes = [field for field in fields if "zernike_worst_difference_waves" in field]
    if with_opd:
        rows.append(
            share_row(
                "OPD of every ray",
                [field["opd_worst_difference_waves"] for field in with_opd],
                [field.get("zemax_opd_rms_waves", 0.0) for field in with_opd],
                tolerances.OPD_PER_RAY,
                "Zemax's RMS OPD at the field",
            )
        )
    if with_zernikes:
        rows.append(
            share_row(
                "Zernike coefficients (37 standard)",
                [field["zernike_worst_difference_waves"] for field in with_zernikes],
                [field.get("zemax_largest_zernike_waves", 0.0) for field in with_zernikes],
                tolerances.ZERNIKE,
                "the field's largest Zemax term",
            )
        )
    trusted, gap = zemax_trusted(fields)
    scans = [system["scan"]["rms_spot_mm"] for system in field_systems if "scan" in system]
    if not scans:
        return rows
    if trusted:
        unlit = zemax_run_cases.apodization_ignored_note(field_systems)
        rows += [
            spot_row(
                "RMS spot against field, from Optiland's rays",
                joined(scans, "optiland_rays"),
                joined(scans, "zemax"),
                unlit or "With the pupil averaging Zemax uses (Gaussian quadrature)",
                skip_missing=True,
            ),
            spot_row(
                "RMS spot against field, RmsSpotSizeVsField as it comes",
                joined(scans, "optiland_own"),
                joined(scans, "zemax"),
                unlit
                or "A different meaning: the spot is about the chief ray, not the centroid, its "
                "hexapolar rings count the pupil's edge too much, and rays an aperture stops do "
                "not count (no number where all are stopped). Set as Zemax's, Optiland's spot analysis matches",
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
                "A different meaning: piston and tilt are kept, and the rings of rays are weighted "
                "evenly, which counts the pupil's edge too much",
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
        # An apodized pupil's reference is divided out too (``strehl_apodization_reference``)
        apodized = any("strehl_apodization_reference" in field for field in with_strehl)
        divided_out = "glass absorption and apodization" if apodized else "glass absorption"
        rows += [
            row(
                f"Strehl ratio, FFTPSF, {divided_out} divided out",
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
                "A different meaning: light absorbed by the glass counts as lost"
                + (", and the Strehl ratio is against a uniformly lit pupil" if apodized else ""),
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
    elif all("at_zemax_points" in grid for grid in grids):
        # Like for like: Optiland's distortion at Zemax's grid points (evaluation #232). A
        # result from before then has no such number, and no row (``progress.py``).
        grid_row = row(
            "Grid distortion, largest",
            largest(
                abs(
                    grid["at_zemax_points"]["optiland_largest_percent"]
                    - grid["zemax_largest_percent"]
                )
                for grid in grids
            ),
            tolerances.DISTORTION,
        )
        cause = ""
        if grid_row["result"] != "match":
            cause = (
                zemax_run_cases.HEIGHTS_AS_DEGREES
                if heights
                else zemax_run_cases.grid_distortion_note(field_systems)
            )
        grid_row["note"] = zemax_run_cases.grid_points_note(grids, cause)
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
