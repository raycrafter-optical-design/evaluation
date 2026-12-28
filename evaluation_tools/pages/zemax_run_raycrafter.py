"""The verdict rows of a design against our own Zemax run, for RayCrafter.

The Optiland rows and the shared notes are in ``zemax_run.py``; the rows only some designs have are
in ``zemax_run_cases.py``. Statuses are computed, never typed in.
"""

from __future__ import annotations

import math

import numpy as np

from evaluation_tools.differences import largest, worst_absolute
from evaluation_tools.from_raycrafter.geometric_mtf import GEOMETRIC_INSTEAD
from evaluation_tools.pages import (
    collection_rows,
    definitions,
    same_quantity_rows,
    tolerances,
    zemax_run_cases,
)
from evaluation_tools.pages.diffraction_rows import (
    RAYCRAFTER_STREHL_NOTE,
    huygens_mtf_has_the_wrong_sign,
    mtf_rows_by_field,
    strehl_fails,
    strehl_rows,
    weights_the_pupil_differently,
)
from evaluation_tools.pages.geometric_mtf_rows import (
    geometric_mtf_rows,
    instead_fields,
    instead_note,
)
from evaluation_tools.pages.mtf_reference import exact_numbers
from evaluation_tools.pages.parallel_light_rows import parallel_light_rows
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    WAVEFRONT_MAP_PLANE_NOTE,
    failed,
    fails_outright,
    first_order_row,
    join_notes,
    joined,
    largest_of,
    not_given,
    reported_wavefront_note,
    row,
    spot_row,
    wavefront_row,
)
from evaluation_tools.pages.zemax_run import (
    FOUND_BY,
    IMPORT_AS_AUTHORED,
    IMPORT_REFUSED,
    SCAN_CUT_WITHOUT_FIELDS,
    SPOT_OF_OWN_RAYS,
    SPOT_OF_OWN_RAYS_DETAIL,
    ZEMAX_COUNTS_STOPPED_RAYS,
    ZEMAX_COUNTS_STOPPED_RAYS_GENERAL,
    zemax_trusted,
)
from evaluation_tools.pages.zemax_run_ray_rows import focus_rows, ray_by_ray_rows

F_NUMBER_WORKING_NOTE = (
    "Compared with Zemax's Working F/# (from the real marginal ray at the image), not its "
    "paraxial Image Space F/#, because Zemax's ray aiming is real and the fields fill the stop. "
    "The two definitions differ by a few thousandths when the pupil is aberrated"
    f"{DETAIL_MARK}RayCrafter's f-number is the focal length over the real beam it traces "
    "through the stop; Zemax's own trace of that beam gives the same (3.4568 against "
    "RayCrafter's 3.4568 on US005899585_Example01P)."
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
    rows += ray_by_ray_rows(sweep)
    optiland_fields = optiland[system]["fields"] if system in optiland else []
    rows += zemax_run_cases.raycrafter_refusal_rows(sweep)
    rows += raycrafter_spot_and_wavefront_rows(sweep, optiland_fields)
    rows += focus_rows(sweep)
    rows += zemax_run_cases.wavefront_map_rows(sweep)
    rows += parallel_light_rows(sweep)
    rows += raycrafter_diffraction_rows(sweep["fields"], sweep["field_unit"])
    if "distortion_worst_difference_percent" in sweep:
        rows += raycrafter_distortion_rows(sweep)
    if "vignetting" in sweep:
        rows.append(vignetting_row(sweep["vignetting"]))
    rows += collection_rows.raycrafter_collection_rows(sweep)  # evaluation #225, WP3d
    rows += same_quantity_rows.raycrafter_rows(sweep)  # Optiland's quantities too (#225, WP5)
    if "extra_fields" in sweep:
        rows.append(
            extra_fields_row(
                sweep["extra_fields"],
                sweep["field_unit"],
                sweep.get("first_angle_with_stopped_rays_deg"),
            )
        )
    return definitions.another_view(rows, definitions.RAYCRAFTER_VIEWS)  # #225, WP5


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
    rows += geometric_mtf_rows(
        [
            (f"{field[f'field_{unit}']:g} {unit}", field["geometric_mtf_worst_difference"])
            for field in fields
            if "geometric_mtf_worst_difference" in field
        ]
    )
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
            "Both from rays next to the chief ray (raycrafter #215). Signs are opposite by "
            "convention",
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
        fails_outright(verdict)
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


def import_refused_rows(results: dict) -> list[dict]:
    """A failing row with RayCrafter's message where it refuses the file it is compared on, the
    file as authored (``compare_raycrafter.refusal_of_file_as_authored``); none otherwise."""
    return zemax_run_cases.import_refused_rows(results, IMPORT_REFUSED)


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
    label = AUTHORED_GALVO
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
            fails_outright(chief_row)
            chief_row["note"] += (
                f". RayCrafter gives no chief ray at {named} degrees; the difference is over the "
                "other angles"
            )
    if zemax_only:
        named = ", ".join(f"{angle['galvo_angle_deg']:g}" for angle in zemax_only)
        for chief_row in chief_rows:
            fails_outright(chief_row)
            chief_row["note"] += (
                f". Zemax blocks the chief ray at {named} degrees and RayCrafter does not"
            )
    zemax_run_cases.note_listing_angles(rows, angles)
    return definitions.another_view(rows + placed_as_in_zemax_rows(authored), PLACED_VIEWS)


# The keys of ``from_zemax/tilted_plate_axis.py``'s numbers (which imports RayCrafter; pages do not)
PLACED_KEY = "placed_as_in_zemax"
PLACED_OFFSET_KEY = "zemax_axis_offset_mm"
AUTHORED_GALVO = "As authored: galvo scan"
PLACED_CHIEF = "Galvo scan, parts behind the tilted plate placed as in Zemax"
PLACED_WAVEFRONT = "Galvo scan, parts placed and ideal lens's phase as in Zemax"
# Each of these rows, and the as-authored row whose difference it explains. That one is counted,
# this one is not (``definitions.another_view``): leaving the file's side step out is a shortcoming
# of the import, and an adjusted system does not replace its Fail.
PLACED_VIEWS = {
    f"{placed}: {quantity}": f"{AUTHORED_GALVO}: {quantity}"
    for quantity, placed in (
        ("distance of the chief ray from the axis", PLACED_CHIEF),
        ("where the chief ray lands (x and y)", PLACED_CHIEF),
        ("RMS wavefront", PLACED_WAVEFRONT),
    )
}
PLACED_CHIEF_NOTE = (
    "Not the file as RayCrafter imports it: its lens and image behind the tilted plate are moved "
    "{offset} mm sideways, to where Zemax's list of surfaces has them (raycrafter #425)"
    f"{DETAIL_MARK}The chief ray is measured from Zemax's axis there"
)
PLACED_WAVEFRONT_NOTE = (
    "Not RayCrafter's own result: the ideal lens adds Zemax's phase (raycrafter #510), and the lens "
    "and image are moved to Zemax's place (raycrafter #425). With that phase alone {phase_alone} "
    "waves are left, with the move alone {place_alone}"
    f"{DETAIL_MARK}Compared at {{count}} angles, those with a Wavefront Map from Zemax. The rule is "
    "applied to RayCrafter's own rays (from_raycrafter/zemax_ideal_lens_phase.py). It was found on "
    "other designs (raycrafter #511)"
)


def placed_as_in_zemax_rows(authored: dict) -> list[dict]:
    """The rows that show where the differences of a galvo scan behind a tilted plate come from:
    RayCrafter's bench with the parts behind the plate where Zemax has them
    (``from_zemax/tilted_plate_axis.py``); none where the analysis has no such numbers."""
    if PLACED_OFFSET_KEY not in authored:
        return []
    angles = [
        angle | angle[PLACED_KEY] for angle in authored["angles"] if not is_blocked_in_both(angle)
    ]
    offset = f"{math.hypot(*authored[PLACED_OFFSET_KEY]):.3f}"
    note = PLACED_CHIEF_NOTE.format(offset=offset)
    pairs = [angle["chief_distance_from_axis_mm"] for angle in angles]
    rows = [
        row(
            f"{PLACED_CHIEF}: distance of the chief ray from the axis",
            worst_absolute([p["raycrafter"] for p in pairs], [p["zemax"] for p in pairs]),
            tolerances.RAY_POSITION,
            note,
        ),
        chief_position_row(angles, PLACED_CHIEF) | {"note": note},
    ]
    waves = [
        angle[PLACED_KEY]["rms_wavefront_waves"]
        for angle in authored["angles"]
        if "rms_wavefront_waves" in angle[PLACED_KEY]
    ]
    waves = [pair for pair in waves if not math.isnan(pair["zemax"])]
    if waves:
        theirs = [pair["zemax"] for pair in waves]

        def left_with(key: str) -> str:
            return f"{worst_absolute([pair[key] for pair in waves], theirs):.2g}"

        rows.append(
            wavefront_row(
                f"{PLACED_WAVEFRONT}: RMS wavefront",
                [pair["raycrafter"] for pair in waves],
                theirs,
                PLACED_WAVEFRONT_NOTE.format(
                    count=len(waves),
                    phase_alone=left_with("raycrafter_own_place"),
                    place_alone=left_with("raycrafter_own_lens_phase"),
                ),
            )
        )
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


# The like-for-like row of the galvo scan's wavefront: Zemax's galvo file with its stop moved
# from the last lens surface onto the galvo, where the beam pivots (evaluation #269).
STOP_ON_GALVO_KEY = "rms_wavefront_stop_on_galvo_waves"
STOP_ON_GALVO_LABEL = definitions.STOP_ON_GALVO_LABEL
STOP_ON_GALVO_NOTE = (
    "Not the file as authored: Zemax's galvo scan with its stop moved from the last lens "
    "surface to the galvo, where the beam pivots, so that both reference spheres are about the "
    'same stop (<a href="https://github.com/raycrafter-optical-design/evaluation/issues/269">'
    "evaluation #269</a>)"
)


def galvo_rows(
    angles: list[dict],
    label: str = "Galvo scan",
    note: str = "Beams at the equivalent angles",
) -> list[dict]:
    """RayCrafter's rows for a galvo scan, each galvo angle beside Zemax's: by default the
    scan on a flat image, given equivalent beams. Where every angle also has Zemax's wavefront
    with its stop on the galvo, a row compares RayCrafter's with it (``STOP_ON_GALVO_LABEL``):
    the like-for-like row of the wavefront (``definitions.galvo_wavefront``, evaluation #269)."""

    def pair(key: str) -> tuple[list[float], list[float]]:
        return [angle[key]["raycrafter"] for angle in angles], [
            angle[key]["zemax"] for angle in angles
        ]

    rows = [
        row(
            f"{label}: distance of the chief ray from the axis",
            worst_absolute(*pair("chief_distance_from_axis_mm")),
            tolerances.RAY_POSITION,
            note,
        ),
        spot_row(f"{label}: RMS spot", *pair("rms_spot_mm"), skip_missing=True),
        wavefront_row(f"{label}: RMS wavefront", *pair("rms_wavefront_waves")),
    ]
    if angles and all(STOP_ON_GALVO_KEY in angle for angle in angles):
        rows.append(
            wavefront_row(STOP_ON_GALVO_LABEL, *pair(STOP_ON_GALVO_KEY), STOP_ON_GALVO_NOTE)
        )
    return rows


def huygens_numbers(field: dict, key: str) -> dict:
    """The Huygens MTF entries of one field's ``mtf_row_by_field`` input, if Zemax gave a Huygens
    MTF for it: RayCrafter's worst difference from it (the ``key`` with ``huygens_`` before it)
    and how far Zemax's own FFT and Huygens MTFs differ. A Huygens MTF whose grid is too coarse
    or too small (``huygens_trust``), or whose PSF has the wrong sign
    (``huygens_mtf_has_the_wrong_sign``), is not scored: its difference and the reason are kept for
    the note (``huygens_untrusted_difference``, ``huygens_untrusted``)."""
    huygens = field.get(f"huygens_{key}")
    if huygens is None or "none" in huygens:
        return {}
    numbers = {"fft_vs_huygens": largest(field["zemax_fft_vs_huygens_mtf"].values())}
    if "huygens_mtf_outside_zemax_range" in field:
        numbers["outside_range"] = largest(field["huygens_mtf_outside_zemax_range"].values())
    difference = largest(huygens.values())
    untrusted = field.get("huygens_mtf_untrusted") or huygens_mtf_has_the_wrong_sign(
        field.get("strehl", {})
    )
    if untrusted:
        return numbers | {
            "huygens_untrusted_difference": difference,
            "huygens_untrusted": untrusted,
        }
    return numbers | {"huygens_difference": difference}


def zemax_curve_read(field: dict, key: str) -> str | None:
    """Which listing of Zemax's MTF (printed table or plotted series) the field's scored
    comparison read: the Huygens MTF's where that is scored (``huygens_numbers``), else the FFT
    MTF's (``zemax_reference.mtf_to_compare``). None for a comparison made before it was
    recorded."""
    scored = "huygens_difference" in huygens_numbers(field, key)
    return field.get("huygens_mtf_zemax_curve" if scored else "mtf_zemax_curve", {}).get("read")


def mtf_rows(found: list[dict], key: str, label: str, extra: str, unit: str = "deg") -> list[dict]:
    """The MTF rows from the fields that have ``key``; failing if some fields have no MTF at all
    (their entry says why, as "none"). A field is compared with the exact MTF of Zemax's own rays
    where that is known (``mtf_reference.py``, evaluation #265), else with Zemax's Huygens MTF if
    there is one that can be trusted (evaluation #260), else a difference that would Fail where
    Zemax's own pupil mapping is uneven is Partial unless its Strehl ratio fails too, and a field
    where Zemax's FFT and Huygens MTFs
    weight the pupil differently is "not comparable" in a row of its own
    (``diffraction_rows.mtf_rows_by_field``)."""
    # Where RayCrafter gave its geometric MTF instead (raycrafter #551): not a refusal, and not
    # compared with Zemax's FFT or Huygens MTF; its own rows (``geometric_mtf_rows``).
    instead = instead_fields(
        [(f"{field[f'field_{unit}']:g} {unit}", field[key]) for field in found]
    )
    found = [field for field in found if GEOMETRIC_INSTEAD not in field[key]]
    extra = join_notes(extra, instead_note(instead))
    if not found:
        return [not_given(label, extra)]
    missing = [field for field in found if "none" in field[key]]
    per_field = [
        {
            "field": f"{field[f'field_{unit}']:g} {unit}",
            "difference": largest(field[key].values()),
            "residual": field.get("pupil_mapping_residual", float("nan")),
            "strehl_fails": strehl_fails(field.get("strehl", {})),
            "density_spread": field.get("pupil_density_spread", float("nan")),
            "zemax_curve": zemax_curve_read(field, key),
            **huygens_numbers(field, key),
            **exact_numbers(field.get(f"exact_{key}")),
        }
        for field in found
        if "none" not in field[key]
    ]
    note = extra
    if missing:
        # The Fail is RayCrafter giving no MTF where Zemax gives one, not the size of the
        # difference at the other fields: the difference cell and the note say so first
        missing_fields = ", ".join(f"{field[f'field_{unit}']:g} {unit}" for field in missing)
        reason = missing[0][key]["none"].rstrip(".")
        note = (
            f"RayCrafter gives no MTF at {missing_fields}, where Zemax gives one, which fails "
            f"the row (RayCrafter: “{reason}”). {note}"
        ).strip()
    if not per_field:  # no field has an MTF: the refusal is the row
        return [failed(label, "none", note)]
    rows = mtf_rows_by_field(label, per_field, note)
    if missing:
        fails_outright(rows[0])
        # The fields of the scored row: those not left to the "not comparable" row
        compared = ", ".join(
            entry["field"] for entry in per_field if not weights_the_pupil_differently(entry)
        )
        if compared and "delta" in rows[0]:  # a scored row, not the "not comparable" one
            rows[0]["difference"] = (
                f"{rows[0]['difference']} at {compared}; none at {missing_fields}"
            )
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
