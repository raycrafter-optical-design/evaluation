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
from evaluation_tools.pages import tolerances, zemax_run_cases
from evaluation_tools.pages.diffraction_rows import (
    RAYCRAFTER_STREHL_NOTE,
    mtf_rows_by_field,
    strehl_fails,
    strehl_rows,
)
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    WAVEFRONT_MAP_PLANE_NOTE,
    failed,
    first_order_row,
    join_notes,
    joined,
    largest_of,
    reported_wavefront_note,
    row,
    spot_row,
    wavefront_row,
)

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
    "points. Not its Spot Diagram, which is cut by the image surface's opening by a rule we "
    "cannot reproduce."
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
    if "own_fields_afocal" in results:
        rows += zemax_run_cases.afocal_rows(results["own_fields_afocal"])
    return rows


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
                or zemax_run_cases.apodization_unweighted_note(field_systems)
                or "Equal weights on hexapolar rings count the pupil's edge too much, and only the "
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
                else zemax_run_cases.grid_distortion_note(field_systems)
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
    "Compared with Zemax's Working F/# (from the real marginal ray at the image), not its "
    "paraxial Image Space F/#, because Zemax's ray aiming is real and the fields fill the stop. "
    "The two definitions differ by a few thousandths when the pupil is aberrated"
    f"{DETAIL_MARK}RayCrafter's f-number is the focal length over the real beam it traces "
    "through the stop; Zemax's own trace of that beam gives the same (3.4568 against "
    "RayCrafter's 3.4569 on US005899585_Example01P)."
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
        first_order_row(
            "Focal length and f-number",
            {
                key: ([sweep[key]["raycrafter"]], [sweep[key]["zemax"]])
                for key in ("effective_focal_length_mm", "f_number")
            },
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
                "Light that one program lets through and the other stops: vignetting that differs. "
                "Zemax draws a tangential fan point only if the ray one step lower in the pupil "
                "also gets through, so its window really starts one to two steps below its "
                "first point and ends up to one step above its last; a point where the edge may "
                "be is undecided and not counted (raycrafter #258); the sagittal fan is not compared "
                "(no vignetted sagittal reference to show Zemax does the same)",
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
    rows += zemax_run_cases.wavefront_map_rows(sweep)
    rows += raycrafter_diffraction_rows(sweep["fields"], sweep["field_unit"])
    if "distortion_worst_difference_percent" in sweep:
        rows += raycrafter_distortion_rows(sweep)
    if "vignetting" in sweep:
        rows.append(vignetting_row(sweep["vignetting"]))
    if "extra_fields" in sweep:
        rows.append(
            extra_fields_row(
                sweep["extra_fields"],
                sweep["field_unit"],
                sweep.get("first_angle_with_stopped_rays_deg"),
            )
        )
    return rows


def zemax_onset_of_stopping(extras: list[dict], cut_deg: float | None) -> str:
    """Where Zemax starts stopping rays, from the extra fields in order of angle: between the
    last field with none stopped and the first with some; whether RayCrafter, traced at Zemax's
    own pupil points, stops the same rays; and where the scans are cut."""
    ordered = sorted(extras, key=lambda entry: entry["angle_deg"])
    first = next((i for i, entry in enumerate(ordered) if entry["zemax_rays_stopped"]), None)
    if first is None:
        return ""
    stopped_entry = ordered[first]
    text = (
        f"Zemax stops its first rays at {stopped_entry['angle_deg']:.2f} deg "
        f"({stopped_entry['zemax_rays_stopped']} of {stopped_entry['zemax_rays_traced']})"
    )
    if first:
        clear = ordered[first - 1]
        text += f", none at {clear['angle_deg']:.2f} deg ({clear['zemax_rays_traced']} traced)"
    one_program = [entry.get("rays_stopped_in_one_program_only") for entry in ordered]
    if None not in one_program:
        text += (
            ". RayCrafter, traced at Zemax's own pupil points at each of these angles, stops "
            + (
                "the very same rays at every one"
                if not any(one_program)
                else f"{sum(one_program)} rays that Zemax does not, or the reverse"
            )
        )
    if cut_deg is not None:
        text += f". The scans are compared below {cut_deg:.2f} deg"
    return text + ". "


def extra_fields_row(extras: list[dict], unit: str, cut_deg: float | None = None) -> dict:
    """The share of light through at the extra detailed fields Zemax was also run at
    (raycrafter #176), RayCrafter's vignetting analysis at the same angle against the range that
    Zemax's rings of rays allow, as for the fields of the file. The rays' own listing, so an
    aperture on the image surface (not flagged on its rays) is not counted here."""
    differences, listed = [], []
    for entry in extras:
        share = entry["zemax_share"]
        ours = entry["raycrafter_vignetting_share"]
        differences.append(100 * max(share["low"] - ours, ours - share["high"], 0.0))
        listed.append(
            f"{entry[f'field_{unit}']:g} {unit} ({entry['angle_deg']:.2f} deg): RayCrafter "
            f"{100 * ours:.1f} %, Zemax {100 * share['low']:.1f} to {100 * share['high']:.1f} % "
            f"({entry['zemax_rays_stopped']} of {entry['zemax_rays_traced']} rays stopped)"
        )
    return row(
        "Extra fields: share of the light that gets through",
        largest(differences),
        tolerances.PUPIL_SHARE_OUTSIDE_BOUNDS,
        "Fields Zemax was also run at, which are not in the file. "
        + zemax_onset_of_stopping(extras, cut_deg)
        + "; ".join(listed),
    )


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
    found_by = FOUND_BY[sweep.get("first_angle_with_stopped_rays_found_by", "zemax")]
    if not stopped:
        if "first_angle_with_stopped_rays_deg" not in sweep:
            return ours, theirs, ""
        first = sweep["first_angle_with_stopped_rays_deg"]
        return ours, theirs, SCAN_CUT_WITHOUT_FIELDS.format(first=first, found_by=found_by)
    unit = sweep["field_unit"]
    named = [f"{field[f'field_{unit}']:g}" for field in stopped]
    pairs = [field["with_apertures"][key] for field in stopped if key in field["with_apertures"]]
    missing = sorted(
        {name for field in stopped for name in field["with_apertures"]["zemax_missing"]}
        & {"rms_spot_mm": {"spot.txt"}, "rms_wavefront_waves": {"wavefront_map_grid.csv"}}[key]
    )
    quantity = (
        SPOT_OF_OWN_RAYS if key == "rms_spot_mm" else "Wavefront Map of the rays that get through"
    )
    note = ZEMAX_COUNTS_STOPPED_RAYS.format(
        first=sweep["first_angle_with_stopped_rays_deg"],
        found_by=found_by,
        quantity=quantity,
        fields=f"{', '.join(named)} {unit}",
    )
    if key == "rms_spot_mm":
        note = join_notes(note, SPOT_OF_OWN_RAYS_DETAIL)
    if key == "rms_wavefront_waves":
        note = join_notes(
            note,
            WAVEFRONT_MAP_PLANE_NOTE,
            reported_wavefront_note(
                pairs,
                [
                    f"{field[f'field_{unit}']:g} {unit}"
                    for field in stopped
                    if key in field["with_apertures"]
                ],
            ),
        )
    if missing:
        note = join_notes(
            note, f"Zemax made no {', '.join(missing)} there, so those fields are not compared"
        )
    stopped_found = [(field[f"field_{unit}"], field["with_apertures"]) for field in stopped]
    dark = [f"{value:g}" for value, found in stopped_found if found.get("no_light_in_zemax")]
    if dark:
        note = join_notes(
            note, f"No ray gets through in Zemax at {', '.join(dark)} {unit}: not compared"
        )
    if key == "rms_spot_mm":
        diagrams = [
            f"{value:g} {unit}: Zemax {1000 * found['zemax_spot_diagram_mm']:.4g}, "
            f"RayCrafter {1000 * found['rms_spot_mm']['raycrafter_spot_diagram']:.4g}"
            for value, found in stopped_found
            if "zemax_spot_diagram_mm" in found
        ]
        if diagrams:
            note = join_notes(
                note, f"{DETAIL_MARK}The Spot Diagrams (um) for reference: " + "; ".join(diagrams)
            )
    ours = np.concatenate([ours, [pair["raycrafter"] for pair in pairs]])
    theirs = np.concatenate([theirs, [pair["zemax"] for pair in pairs]])
    return ours, theirs, note


def raycrafter_diffraction_rows(fields: list[dict], unit: str = "deg") -> list[dict]:
    """Strehl ratio and the two MTF plots, every field.

    The Strehl ratio is RayCrafter's on Zemax's pixel grid; a field where Zemax's Huygens PSF
    disagrees with its own wavefront map is "not comparable" (``diffraction_rows``). An MTF
    difference that would Fail where Zemax's own pupil mapping is uneven is Partial.
    """
    rows = []
    with_strehl = [field for field in fields if "strehl" in field]
    if with_strehl:
        rows += strehl_rows(
            [field["strehl"] for field in with_strehl],
            [f"{field[f'field_{unit}']:g} {unit}" for field in with_strehl],
            RAYCRAFTER_STREHL_NOTE,
            "the section “Strehl ratio: Zemax's Huygens PSF disagrees with Zemax's own "
            "wavefront map”",
            declined_fails=True,
        )
    for key, label, extra in (
        ("mtf_worst_difference", "MTF plot (one wavelength)", ""),
        ("all_wavelengths_mtf_worst_difference", "MTF plot (all wavelengths)", ""),
    ):
        found = [field for field in fields if key in field]
        if found:
            rows += mtf_rows(found, key, label, extra, unit)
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


def huygens_numbers(field: dict, key: str) -> dict:
    """The Huygens MTF entries of one field's ``mtf_row_by_field`` input, if Zemax gave a Huygens
    MTF for it: RayCrafter's worst difference from it (the ``key`` with ``huygens_`` before it)
    and how far Zemax's own FFT and Huygens MTFs differ. A Huygens MTF whose grid is too coarse
    or too small (``huygens_trust``) is not scored: its difference and the reason are kept for
    the note (``huygens_untrusted_difference``, ``huygens_untrusted``)."""
    huygens = field.get(f"huygens_{key}")
    if huygens is None or "none" in huygens:
        return {}
    numbers = {"fft_vs_huygens": largest(field["zemax_fft_vs_huygens_mtf"].values())}
    if "huygens_mtf_outside_zemax_range" in field:
        numbers["outside_range"] = largest(field["huygens_mtf_outside_zemax_range"].values())
    difference = largest(huygens.values())
    if "huygens_mtf_untrusted" in field:
        return numbers | {
            "huygens_untrusted_difference": difference,
            "huygens_untrusted": field["huygens_mtf_untrusted"],
        }
    return numbers | {"huygens_difference": difference}


def mtf_rows(found: list[dict], key: str, label: str, extra: str, unit: str = "deg") -> list[dict]:
    """The MTF rows from the fields that have ``key``; failing if some fields have no MTF at all
    (their entry says why, as "none"). Where Zemax's own pupil mapping is uneven, the field is
    compared with Zemax's Huygens MTF if there is one, else a difference that would Fail is
    Partial unless its Strehl ratio fails too, and a field where Zemax's FFT and Huygens MTFs
    weight the pupil differently is "not comparable" in a row of its own
    (``diffraction_rows.mtf_rows_by_field``)."""
    missing = [field for field in found if "none" in field[key]]
    per_field = [
        {
            "field": f"{field[f'field_{unit}']:g} {unit}",
            "difference": largest(field[key].values()),
            "residual": field.get("pupil_mapping_residual", float("nan")),
            "strehl_fails": strehl_fails(field.get("strehl", {})),
            "density_spread": field.get("pupil_density_spread", float("nan")),
            **huygens_numbers(field, key),
        }
        for field in found
        if "none" not in field[key]
    ]
    note = extra
    if missing:
        note = f"{note} None at all for {len(missing)} of {len(found)} fields.".strip()
    rows = mtf_rows_by_field(label, per_field, note)
    if missing:
        rows[0]["result"] = "fail"
    return rows


def vignetting_row(vignetting: dict) -> dict:
    """The share of light through, RayCrafter's against Zemax's at Zemax's angles.

    The difference is how far RayCrafter's share lies outside the range that Zemax's rings of rays
    allow (evaluation #59), so any share inside it matches. Zemax's counts the image surface's
    own aperture, which RayCrafter imports as the image's clear opening where it is round and
    centred (raycrafter #225; its import notes say so); the note gives Zemax's range without it.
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
            ". The file has an aperture on the image surface; RayCrafter's share counts it where "
            "its import took it as the image's clear opening (the import notes say whether it "
            "did; raycrafter #225)"
        )
    return row(
        "Share of the light that gets through",
        largest(differences),
        tolerances.PUPIL_SHARE_OUTSIDE_BOUNDS,
        note
        + (
            ". Where they differ, or the image surface's aperture stops light: " + "; ".join(notes)
            if notes
            else ""
        ),
    )
