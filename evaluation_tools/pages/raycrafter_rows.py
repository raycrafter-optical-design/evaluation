"""The verdict rows of a RayCrafter design: ray, light-through, glass, mirror and first-order rows.

The page that shows them is ``raycrafter_page.py``; the spot, wavefront, MTF and distortion rows are
in ``raycrafter_image_rows.py``.
"""

from __future__ import annotations

import math
from pathlib import Path

from evaluation_tools.differences import largest, worst_absolute, worst_relative_percent
from evaluation_tools.from_raycrafter.grazing_rays import INSET_FRACTION
from evaluation_tools.from_raycrafter.spot_convergence import is_not_yet_refusal
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    failed,
    first_order_row,
    largest_of,
    not_given,
    row,
    spot_row,
)

FRAME_PATH = Path(__file__).with_name("page_wrapper.html")
AXES = ("chief_x_mm", "chief_y_mm")  # the chief ray's place at the image of a scan position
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


def relative_percent(pairs: list[dict]) -> float:
    """Largest relative difference (percent) of the sizes of ``{"zemax", "raycrafter"}`` pairs."""
    return worst_relative_percent(
        [pair["raycrafter"] for pair in pairs], [pair["zemax"] for pair in pairs]
    )


def compared(entries: list[dict]) -> tuple[list[dict], list[str]]:
    """The entries both programs give, and the reasons RayCrafter gave for the rest."""
    both = [entry for entry in entries if "raycrafter" in entry and "zemax" in entry]
    reasons = [entry["declined"] for entry in entries if "declined" in entry]
    return both, reasons


def declined_note(reasons: list[str], total: int) -> str:
    """Says how many RayCrafter declined, and why (its own words)."""
    if not reasons:
        return ""
    return f"RayCrafter gives none for {len(reasons)} of {total}{DETAIL_MARK}Its reason: “{reasons[0]}”"


def is_mtf_sampling_warning(text: str) -> bool:
    """Whether a Zemax warning is "Sampling too low" from an FFT MTF (a ``.../fft_mtf: ...``
    line of ``run.json``), as ``Comparison.zemax_mtf`` identifies it."""
    return "/fft_mtf:" in text and "Sampling too low" in text


def is_unscored_sampling_warning(text: str, fields: list[dict]) -> bool:
    """Whether a Zemax warning is "Sampling too low" from an analysis no row scores: the FFT
    MTF (the MTF rows say "not comparable" instead), or a Wavefront Map where no field compares
    it (``rms_wavefront_waves_through``), as for a cylindrical lens, whose line focus gives
    Zemax's map more waves than its grid holds and whose wavefront RayCrafter refuses (#400)."""
    if is_mtf_sampling_warning(text):
        return True
    return (
        "/wavefront_map:" in text
        and "Sampling too low" in text
        and not any("rms_wavefront_waves_through" in field for field in fields)
    )


def field_curvature_rows(results: dict) -> list[dict]:
    """Field curvature, tangential and sagittal; none where RayCrafter gives none."""
    if "field_curvature" not in results:
        return []
    if "declined" in results["field_curvature"]:
        reason = results["field_curvature"]["declined"]
        if not is_not_yet_refusal(reason):
            return []
        return [not_given("Field curvature", f"RayCrafter gives none. Its reason: “{reason}”")]
    curvature = [results["field_curvature"][name] for name in ("tangential", "sagittal")]
    angles = results["field_curvature"]["angles_deg"]
    unfocused = [
        name
        for name in ("tangential", "sagittal")
        if results["field_curvature"][name].get("no_focus")
    ]
    curvature = [entry for entry in curvature if not entry.get("no_focus")]
    no_focus_note = (
        f". The {' and '.join(unfocused)} section has no power, so no focus: RayCrafter gives "
        "no curve, Zemax 0"
        if unfocused
        else ""
    )
    return [
        row(
            "Field curvature, change from the axis",
            largest_of(curvature, "worst_difference_from_axis_mm"),
            tolerances.FIELD_CURVATURE,
            f"At {', '.join(f'{angle:g}' for angle in angles)}°, the angles RayCrafter plots"
            + no_focus_note,
        ),
        row(
            "Field curvature",
            largest_of(curvature, "worst_difference_mm"),
            tolerances.FIELD_CURVATURE,
            "Both from rays next to the chief ray (Coddington's focal lines, raycrafter #215), "
            "which neither stops at an aperture" + no_focus_note,
        ),
    ]


def glass_rows(glasses: list[dict]) -> list[dict]:
    """The index of each glass."""
    if not glasses:
        return []
    differ = {
        f"{glass['glass']} (Zemax {glass['zemax']:.7f}, RayCrafter {glass['raycrafter']:.7f})"
        for glass in glasses
        if abs(glass["raycrafter"] - glass["zemax"]) > tolerances.GLASS_INDEX.match
    }
    note = ", ".join(sorted({glass["glass"] for glass in glasses}))
    if differ:
        note += ". Different data: " + "; ".join(sorted(differ))
    return [
        row(
            "Refractive index of each glass",
            largest(abs(glass["raycrafter"] - glass["zemax"]) for glass in glasses),
            tolerances.GLASS_INDEX,
            note,
        )
    ]


def mirror_rows(mirrors: dict | None) -> list[dict]:
    """Where the fold mirrors are, and their outlines."""
    if not mirrors:
        return []
    rows = [
        row(
            f"Fold mirrors ({mirrors['count']}): distance along the light",
            mirrors["position_worst_difference_mm"],
            tolerances.PRESCRIPTION_LENGTH,
        )
    ]
    if "outline_not_compared" in mirrors:
        rows.append(
            not_given(
                "Fold mirrors: half widths of the outline",
                f"Not compared: {mirrors['outline_not_compared']}",
            )
        )
    if mirrors.get("outline_missing_surfaces"):
        rows.append(
            failed(
                "Fold mirrors: half widths of the outline",
                "no aperture recorded",
                f"Surfaces {mirrors['outline_missing_surfaces']} are not in Zemax_layouts/"
                "layouts.json: its surface numbers are not those of the .zmx",
            )
        )
    if mirrors.get("outline_no_aperture"):
        rows.append(
            failed(
                "Fold mirrors: half widths of some outlines",
                "no aperture",
                "The project's mirrors have an edge, but Zemax holds no rectangular or circular "
                f"aperture on surfaces {mirrors['outline_no_aperture']}",
            )
        )
    if "outline_worst_difference_mm" in mirrors:
        rows.append(
            row(
                "Fold mirrors: half widths of the outline",
                mirrors["outline_worst_difference_mm"],
                tolerances.PRESCRIPTION_LENGTH,
                "Against the apertures Zemax holds (Zemax_layouts/layouts.json)",
            )
        )
    return rows


# The cause of the ray-by-ray rows where the pupil is launched mirrored (raycrafter #325).
MIRRORED_PUPIL_NOTE = (
    ". Cause: the pupil is mirrored (raycrafter #325); the differences are the size of the "
    "pupil, yet the divergence of the rays that get through agrees"
)
MIRRORED_PUPIL_POSITION_MM = 1.0  # a ray position difference this large is not a tolerance matter
MIRRORED_PUPIL_DIVERGENCE = 1e-5  # relative: the same rays, only labelled the other way round


def mirrored_pupil(fields: list[dict]) -> bool:
    """Whether the ray-by-ray differences have the signature of a mirrored pupil (raycrafter #325).

    Rays at the image differ by more than a millimetre at some field, yet the divergence of the
    rays that get through, which does not depend on how the pupil is labelled, agrees with
    Zemax's at every field where both give it. Nothing is guessed: no divergence, no signature.
    """
    far_apart = any(
        entry.get("ray_position_worst_difference_mm", 0) > MIRRORED_PUPIL_POSITION_MM
        for entry in fields
    )
    divergences = [
        entry["divergence_urad_through"] for entry in fields if entry.get("divergence_urad_through")
    ]
    agree = bool(divergences) and all(
        abs(each["zemax"] - each["raycrafter"]) <= MIRRORED_PUPIL_DIVERGENCE * abs(each["zemax"])
        for each in divergences
    )
    return far_apart and agree


def stops_rays(entry: dict) -> bool:
    """Whether an aperture stops any of a field's rays."""
    stopped = entry.get("rays_stopped")
    return bool(stopped) and any(stopped[key] for key in ("zemax_all_traced", "raycrafter"))


def stopped_counts(entry: dict) -> dict | None:
    """Zemax's and RayCrafter's stopped rays at one field, over the same pupil points.

    Where the rays pair, they are the counts of ``rays_stopped``. Where they do not (an aperture
    cuts the cone and RayCrafter has refitted its pattern to the opening), they are Zemax's
    stopped rays and RayCrafter's own rays launched at Zemax's pupil points
    (``raycrafter_at_zemax_pupil_points``, raycrafter #231), so that both count the same points.
    None where neither is recorded.
    """
    stopped = entry["rays_stopped"]
    if "points" in stopped:
        return stopped
    same_points = entry.get("raycrafter_at_zemax_pupil_points")
    if not same_points:
        return None
    points = entry["light_through"]["zemax_rays_traced"]
    return {
        "points": points,
        "zemax": stopped["zemax_all_traced"],
        "raycrafter": points - same_points["rays_through"],
        "differ": same_points["disagree"],
        **{k: v for k, v in stopped.items() if k.startswith("grazing_")},
    }


def grazing_note(stopped: list[dict]) -> str:
    """How many points were left out as grazing (``grazing_rays``), and the inset used; empty
    where none were."""
    left_out = sum(s.get("grazing_left_out", 0) for s in stopped)
    if not left_out:
        return ""
    inset = max(s["grazing_inset_mm"] for s in stopped if s.get("grazing_left_out"))
    fraction = f"{INSET_FRACTION:.0e}".replace("e-0", "e-")
    return (
        f"; {left_out} grazing {'point' if left_out == 1 else 'points'} left out (within "
        f"{fraction} of the stop radius, {inset:.3g} mm, of the same rim in both programs)"
    )


def stopped_rows(fields: list[dict]) -> list[dict]:
    """Whether the apertures stop the same rays in both programs."""
    counted = [stops_rays(entry) and stopped_counts(entry) for entry in fields]
    stopped = [counts for counts in counted if counts]
    if not stopped:
        return []
    return [
        row(
            "Rays stopped by apertures and mirrors",
            # Points that one program stops and the other lets through; where the file gives only
            # the counts, the difference of the counts.
            largest(
                100
                * (
                    s.get("differ", abs(s["zemax"] - s["raycrafter"]))
                    - s.get("grazing_left_out", 0)
                )
                / s["points"]
                for s in stopped
            ),
            tolerances.BLOCKED_RAYS,
            "Of the pupil points both trace, Zemax / RayCrafter stop: "
            + ", ".join(f"{s['zemax']} / {s['raycrafter']} of {s['points']}" for s in stopped)
            + ". Counted are points stopped by one program and not the other"
            + grazing_note(stopped)
            + (MIRRORED_PUPIL_NOTE if mirrored_pupil(fields) else ""),
        )
    ]


def light_through_note(entry: dict) -> str:
    """How much light each program gets through at a field, as counts of pupil points."""
    light = entry["light_through"]
    return (
        f"at {entry['field']:g}, Zemax {light['zemax_rays_through']} of "
        f"{light['zemax_rays_traced']} rays through, RayCrafter "
        f"{light['raycrafter_pattern_rays_through']} of {light['raycrafter_pattern_size']}"
    )


def unpaired_rays_row(fields: list[dict]) -> dict:
    """The row that says the rays were not paired, where a rim or aperture cuts the cone."""
    notes = "; ".join(light_through_note(entry) for entry in fields)
    return not_given(
        "Rays at the image, ray by ray",
        "Not compared at these fields: an aperture stops part of the light, so the two pupil "
        "patterns do not have the same points left. The share of light through is scored below."
        f"{DETAIL_MARK}The patterns differ because the apertures cut them differently (or "
        f"RayCrafter has fitted its pattern to the opening): {notes}",
    )


def share_note(entry: dict) -> str:
    """How much light gets through at a field, in both programs: RayCrafter's vignetting
    analysis and the range Zemax's rings of rays allow."""
    light = entry["light_through"]
    bounds = light["zemax_share"]
    return (
        f"at {entry['field']:g}, RayCrafter {100 * light['raycrafter_vignetting_share']:.1f} %, "
        f"Zemax {100 * bounds['low']:.1f} to {100 * bounds['high']:.1f} % "
        f"({light['zemax_rays_through']} of {light['zemax_rays_traced']} rays through)"
    )


def light_through_rows(fields: list[dict]) -> list[dict]:
    """The share of the pupil's light that gets through, in both programs, every field.

    Scored whether or not the rays pair, so that an aperture one program lacks cannot go unseen.
    RayCrafter's share is its own vignetting analysis; Zemax's share is only known to within the
    gap between two rings of its hexapolar pupil, so a share anywhere in that range matches.
    """
    declined = vignetting_declined_rows(fields)
    entries = [
        entry for entry in fields if "raycrafter_vignetting_share" in entry.get("light_through", {})
    ]
    if not entries:
        return declined
    differences = []
    for entry in entries:
        light = entry["light_through"]
        bounds = light["zemax_share"]
        share = light["raycrafter_vignetting_share"]
        differences.append(100 * max(bounds["low"] - share, share - bounds["high"], 0.0))
    note = (
        "RayCrafter's vignetting analysis against the range that Zemax's rings of rays allow: "
        + "; ".join(map(share_note, entries))
    )
    return [
        row(
            "Share of the pupil's rays that get through the apertures",
            largest(differences),
            tolerances.PUPIL_SHARE_OUTSIDE_BOUNDS,
            note,
        )
    ] + declined


def vignetting_declined_rows(fields: list[dict]) -> list[dict]:
    """A row with no verdict for the fields where RayCrafter's vignetting analysis raised
    (``light_through["raycrafter_vignetting_declined"]``): none if it raised nowhere."""
    failed = [
        entry
        for entry in fields
        if "raycrafter_vignetting_declined" in entry.get("light_through", {})
    ]
    if not failed:
        return []
    return [
        not_given(
            "Share of the pupil's rays that get through (RayCrafter's vignetting analysis)",
            "RayCrafter's vignetting analysis fails with the evaluation plane in front of the "
            "stop (raycrafter #263), so its share of light is not compared at "
            + ", ".join(f"{entry['field']:g}" for entry in failed)
            + f"{DETAIL_MARK}"
            + failed[0]["light_through"]["raycrafter_vignetting_declined"],
        )
    ]


def chief_ray_row(fields: list[dict]) -> dict:
    """The chief ray's place at the image, every field."""
    return row(
        "Chief ray at the image, every field",
        worst_absolute(
            [entry["chief_ray_mm"]["raycrafter"] for entry in fields],
            [entry["chief_ray_mm"]["zemax"] for entry in fields],
        ),
        tolerances.RAY_POSITION,
    )


def paired_ray_rows(fields: list[dict], prescription: dict) -> list[dict]:
    """The rays of both programs, paired one by one, at the fields where they pair."""
    counts = ", ".join(f"{entry['rays_compared']} at {entry['field']:g}" for entry in fields)
    return [
        row(
            "Rays at the image, ray by ray: position",
            largest_of(fields, "ray_position_worst_difference_mm"),
            tolerances.RAY_POSITION,
            f"The rays that both programs trace and get through: {counts}"
            + (MIRRORED_PUPIL_NOTE if mirrored_pupil(fields) else ""),
        ),
        row(
            "Rays at the image, ray by ray: slope",
            largest_of(fields, "ray_slope_worst_difference"),
            tolerances.RAY_SLOPE,
            "dx/dz and dy/dz"
            + (MIRRORED_PUPIL_NOTE if mirrored_pupil(fields) else "")
            + (
                ". The design has ideal (paraxial) lenses, which each program bends rays through "
                "in its own way"
                if has_paraxial_lens(prescription)
                else ""
            ),
        ),
    ]


F_NUMBER_EXPLANATION = (
    "Compares Zemax's Image Space F/# (focal length over its paraxial entrance pupil) with "
    "RayCrafter's f-number (focal length over the real beam that gets through). They agree to "
    "rounding unless the pupil is aberrated, as with a stop behind a focus, or a rim clips the "
    "beam (clipped_negative_lens, recorded, not scored)"
    f"{DETAIL_MARK}On evaluation_plane_stop_behind the iris is behind the first lens's focus: "
    "Zemax's paraxial entrance pupil is 12.125 mm across, RayCrafter's real beam 12.097 mm, and "
    "the rays both programs aim at the iris agree at the image to 2e-8 mm, so the 0.23 % is the "
    "definition, as on US02158507-1 (log.md, 2026-12-03)."
)


def first_order_rows(first: dict) -> list[dict]:
    """Focal length and f-number, or angular magnification."""
    if "angular_magnification" in first:
        pair = first["angular_magnification"]
        return [
            row(
                "Angular magnification (size)",
                relative_percent([pair]),
                tolerances.FIRST_ORDER,
                "Zemax's from its paraxial pupils, RayCrafter's from real rays; RayCrafter's sign "
                "says whether the image is inverted",
            )
        ]
    return [
        first_order_row(
            "Focal length" + (" and f-number" if "f_number" in first else ""),
            {name: ([pair["raycrafter"]], [pair["zemax"]]) for name, pair in first.items()},
            F_NUMBER_EXPLANATION if "f_number" in first else "",
        )
    ]


def has_paraxial_lens(prescription: dict) -> bool:
    """Whether the design has an ideal (paraxial) lens, which each program models its own way."""
    return any(surface["type"].upper() == "PARAXIAL" for surface in prescription["surfaces"])


def scan_configuration_rows(entries: list[dict]) -> list[dict]:
    """Each scan position of a scanning mirror part way along the path (raycrafter #387): every
    configuration of Zemax's file against RayCrafter's field at the same scan angles
    (``from_raycrafter/scan_configurations.py``). Empty if Zemax was not run on each. What could
    not be compared (an entry with a ``problem``) is one Fail row that gives the reasons."""
    problems = [entry for entry in entries if "problem" in entry]
    entries = [entry for entry in entries if "problem" not in entry]
    # A scan position where RayCrafter traces no ray at all (its chief ray has no place at the
    # image: e.g. a beam outside the field a black box's surrogate was fitted to, raycrafter
    # #575) is one Fail row that names it; the other rows compare the positions with light, so
    # that one dark position does not hide how the others compare.
    dark = [entry for entry in entries if not is_lit_in_raycrafter(entry)]
    entries = [entry for entry in entries if is_lit_in_raycrafter(entry)]
    rows = (
        [
            failed(
                "Scan positions: compared with RayCrafter",
                "none",
                "; ".join(
                    (
                        f"Configuration {entry['configuration']}: "
                        if "configuration" in entry
                        else ""
                    )
                    + entry["problem"]
                    for entry in problems
                ),
            )
        ]
        if problems
        else []
    )
    if dark:
        rows.append(dark_positions_row(dark))
    if not entries:
        return rows
    note = (
        f"Each of Zemax's {len({entry['configuration'] for entry in entries})} configurations "
        "(scan positions)"
        + (" where RayCrafter has light" if dark else "")
        + " against RayCrafter's field at the same scan angles"
    )
    rows += [
        row(
            "Scan positions: chief ray at the image, x and y",
            worst_absolute(
                [entry[key]["raycrafter"] for entry in entries for key in AXES],
                [entry[key]["zemax"] for entry in entries for key in AXES],
            ),
            tolerances.RAY_POSITION,
            note,
        )
    ]
    afocal = any("divergence_urad" in entry for entry in entries)
    if afocal and any(stops_rays(entry) for entry in entries):
        rows.append(
            not_given("Scan positions: divergence of the leaving light", OPERANDS_IGNORE_APERTURES)
        )
    elif afocal:
        rows.append(
            spot_row(
                "Scan positions: divergence of the leaving light",
                [entry["divergence_urad"]["raycrafter"] for entry in entries],
                [entry["divergence_urad"]["zemax"] for entry in entries],
                note + ". Both: RMS angle to the beam's mean direction. Zemax: its afocal RMS spot "
                "radius, less the stretch of a tilted beam on a flat surface, from its own rays",
                tolerance=tolerances.DIVERGENCE,
                floor_text=f"{tolerances.DIVERGENCE.floor:g} urad",
            )
        )
    elif any(stops_rays(entry) for entry in entries):
        rows.append(not_given("Scan positions: RMS spot radius", OPERANDS_IGNORE_APERTURES))
    else:
        rows.append(
            spot_row(
                "Scan positions: RMS spot radius",
                [entry["rms_spot_mm"]["raycrafter"] for entry in entries],
                [entry["rms_spot_mm"]["zemax"] for entry in entries],
                note,
            )
        )
    paired = [entry for entry in entries if "rays_compared" in entry]
    if len(paired) < len(entries):
        rows.append(
            not_given(
                "Scan positions: rays at the image, ray by ray",
                f"The rays pair at {len(paired)} of {len(entries)} scan positions",
            )
        )
    else:
        rows.append(
            row(
                "Scan positions: rays at the image, ray by ray",
                largest_of(paired, "ray_position_worst_difference_mm"),
                tolerances.RAY_POSITION,
                note,
            )
        )
    return rows


def is_lit_in_raycrafter(entry: dict) -> bool:
    """Whether RayCrafter traces light to the image at a scan position: its chief ray has a
    place there (``scan_configuration_rows``)."""
    return all(math.isfinite(entry[key]["raycrafter"]) for key in AXES)


def dark_positions_row(dark: list[dict]) -> dict:
    """The Fail row of the scan positions where RayCrafter traces no ray to the image, and at
    how many of them Zemax's chief ray gets there."""
    positions = ", ".join(
        f"{entry['configuration']} ({', '.join(f'{angle:g}' for angle in entry['scan_angles_deg'])})"
        for entry in dark
    )
    reaching = sum(all(math.isfinite(entry[key]["zemax"]) for key in AXES) for entry in dark)
    return failed(
        "Scan positions: RayCrafter traces light at every one",
        "none",
        f"RayCrafter traces no ray to the image at configuration{'s' if len(dark) > 1 else ''} "
        f"{positions} (scan angles, deg); "
        f"Zemax's chief ray reaches it at {reaching} of these {len(dark)}. One cause: a beam "
        "outside the field a black box's surrogate was fitted to (raycrafter #575)",
    )
