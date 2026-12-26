"""The verdict rows of a RayCrafter design: spot, wavefront, Strehl, MTF and distortion rows.

The page that shows them is ``raycrafter_page.py``; the other rows are in ``raycrafter_rows.py``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np

from evaluation_tools.differences import largest, worst_absolute
from evaluation_tools.from_raycrafter.mtf_cutoff import ENDS_EARLY
from evaluation_tools.from_zemax.mtf_at_zemax_frequencies import COMPARED_AT, ZEMAX_FREQUENCIES
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.definitions import SAME_RAYS_SUFFIX
from evaluation_tools.pages.diffraction_rows import (
    RAYCRAFTER_STREHL_NOTE,
    huygens_mtf_has_the_wrong_sign,
    mtf_rows_by_field,
    strehl_explanation_html,
    strehl_fails,
    strehl_rows,
)
from evaluation_tools.pages.geometric_mtf_rows import (
    geometric_mtf_rows,
    instead_fields,
    instead_note,
)
from evaluation_tools.pages.mtf_reference import exact_numbers
from evaluation_tools.pages.raycrafter_rows import (
    compared,
    declined_note,
    has_paraxial_lens,
    light_through_rows,
    relative_percent,
    stops_rays,
)
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    WAVEFRONT_MAP_PLANE_NOTE,
    join_notes,
    largest_of,
    node_wavefront_note,
    not_given,
    reported_wavefront_note,
    row,
    spot_row,
    through_focus_row,
    wavefront_row,
)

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


def spot_rows(results: dict) -> list[dict]:
    """RMS spot (or divergence), ray fans and through focus."""
    fields = results["fields"]
    if results["afocal"]:
        return divergence_rows(fields)
    clear = [entry for entry in fields if not stops_rays(entry)]
    stopped = [entry for entry in fields if stops_rays(entry)]
    which = "fields with no ray stopped" if stopped else "every field"
    rows = []
    if clear:
        rows.append(
            spot_row(
                f"RMS spot radius, {which}",
                [entry["rms_spot_mm"]["raycrafter"] for entry in clear],
                [entry["rms_spot_mm"]["zemax"] for entry in clear],
                "Zemax by Gaussian quadrature, RayCrafter from its spot diagram"
                + own_rays_note(clear),
            )
        )
    if stopped:
        rows.append(stopped_spot_row(stopped))
    # A fan along a spider's vane has every ray stopped in both programs: nothing to compare.
    blocked = [
        f"{', '.join(entry['ray_fans_stopped_in_both'])} at {entry['field']:g}"
        for entry in fields
        if entry.get("ray_fans_stopped_in_both")
    ]
    rows.append(
        row(
            "Ray fans, tangential and sagittal",
            largest_of(fields, "ray_fan_worst_difference_mm"),
            tolerances.RAY_POSITION,
            "Fans along a vane, every ray stopped in both programs, are not compared: "
            + "; ".join(blocked)
            if blocked
            else "",
        )
    )
    focus = [
        entry["through_focus"] for entry in clear if "zemax_mm" in entry.get("through_focus", {})
    ]
    if stopped and not clear:
        rows.append(not_given("RMS spot against focus", OPERANDS_IGNORE_APERTURES))
    if focus:
        rows.append(through_focus_row(f"RMS spot against focus, {which}", focus))
    scan = results.get("scan", {}).get("rms_spot_mm")
    if scan and stopped:
        rows.append(not_given("RMS spot against field", OPERANDS_IGNORE_APERTURES))
    elif scan:
        rows.append(
            spot_row(
                "RMS spot against field",
                scan["raycrafter"],
                scan["zemax"],
                "From the axis to the largest field, 21 angles",
            )
        )
    return rows


def divergence_rows(fields: list[dict]) -> list[dict]:
    """Divergence of collimated light: against Zemax's operand where no ray is stopped, and
    against Zemax's own rays that get through where some are (its operand counts those too)."""
    stopped = [entry for entry in fields if "divergence_urad_through" in entry]
    clear = [entry for entry in fields if "divergence_urad_through" not in entry]
    rows = []
    if clear:
        which = "fields with no ray stopped" if stopped else "every field"
        label = f"Divergence of the leaving light, {which}"
        rows.append(divergence_row(label, [entry["divergence_urad"] for entry in clear]))
        rows += same_rays_row(label, clear)
    if stopped:
        pairs = [entry["divergence_urad_through"] for entry in stopped]
        listed = "; ".join(
            f"field {entry['field']:g}: Zemax's rays {pair['zemax']:.4g}, RayCrafter "
            f"{pair['raycrafter']:.4g} (its own {entry['divergence_urad']['raycrafter']:.4g}), "
            f"Zemax's operand {entry['divergence_urad']['zemax']:.4g}"
            for entry, pair in zip(stopped, pairs)
            if pair["raycrafter"] is not None
        )
        scored = [pair for pair in pairs if pair["raycrafter"] is not None]
        rows.append(
            row(
                "Divergence of the leaving light, fields with rays stopped, against Zemax's own rays",
                relative_percent(scored) if scored else float("nan"),
                tolerances.CUT_BEAM_SIZE,
                "Zemax's RMS operand counts the stopped rays too (0 where one cannot be traced), so "
                "its rays that get through are summed, and RayCrafter's at the same pupil points "
                "(or their mirror image where the programs label the pupil the other way round: "
                "the weights are the same there)"
                f"{DETAIL_MARK}In urad, " + listed,
            )
        )
    return rows


DIVERGENCE_NOTE = (
    "RayCrafter: RMS angle to the mean direction. Zemax: its RMS spot radius, which "
    "is an angle when the image space is afocal"
)
SAME_RAYS_NOTE = (
    "RayCrafter's definition (RMS angle to the mean direction) on Zemax's own traced rays, "
    "against RayCrafter's at the same pupil points, summed with the same weights: only the rays "
    "differ (evaluation #270)"
)


def divergence_row(label: str, pairs: list[dict], note: str = DIVERGENCE_NOTE) -> dict:
    """One row comparing divergences (urad): by percentage, and where that does not match by
    the difference itself, as two divergences under 0.1 urad apart match whatever the percentage
    (oap_collimating_90deg: 2e-10 against Zemax's 5e-8 urad, rounding)."""
    found = row(label, relative_percent(pairs), tolerances.RMS_SPOT, note)
    if found["result"] != "match":
        found = spot_row(
            label,
            [pair["raycrafter"] for pair in pairs],
            [pair["zemax"] for pair in pairs],
            note,
            tolerance=tolerances.DIVERGENCE,
            floor_text=f"{tolerances.DIVERGENCE.floor:g} urad",
        )
    return found


def same_rays_row(label: str, entries: list[dict]) -> list[dict]:
    """The like-for-like row of a divergence row (``label``): RayCrafter's definition on Zemax's
    own rays against RayCrafter's at the same pupil points. It is what lets
    ``definitions.divergence_definitions`` set the divergence row aside as a different definition.
    Empty where the analysis has no such numbers (an older one) or RayCrafter gave none.

    The row also carries ``definition_leftover`` (percent, None where the analysis lacks Zemax's
    definition on its rays): how far RayCrafter's own divergence is from Zemax's operand taken over
    to RayCrafter's definition, by the ratio of the two definitions on Zemax's own rays. Near 0,
    the definition is the whole difference; otherwise something else differs as well.
    """
    pairs = [entry.get("divergence_urad_same_rays") for entry in entries]
    if not pairs or any(not pair or pair["raycrafter"] is None for pair in pairs):
        return []
    found = divergence_row(label + SAME_RAYS_SUFFIX, pairs, SAME_RAYS_NOTE)
    return [found | {"definition_leftover": definition_leftover(entries)}]


def definition_leftover(entries: list[dict]) -> float | None:
    """The largest difference (percent) of RayCrafter's divergence from Zemax's operand times the
    ratio of RayCrafter's definition to Zemax's on Zemax's own rays (``same_rays_row``); None
    where an entry lacks Zemax's definition on its rays (an analysis made before it was kept)."""
    pairs = []
    for entry in entries:
        own, same = entry["divergence_urad"], entry["divergence_urad_same_rays"]
        if not same.get("zemax_definition"):
            return None
        pairs.append(
            {
                "raycrafter": own["raycrafter"],
                "zemax": own["zemax"] * same["zemax"] / same["zemax_definition"],
            }
        )
    return relative_percent(pairs)


def own_rays_note(fields: list[dict]) -> str:
    """For the field where they differ most: whether it is the rays that differ, from
    RayCrafter's own rays summed far more finely than its spot diagram."""
    given = [entry for entry in fields if entry.get("raycrafter_fine_rms_spot_mm") is not None]
    if not given:
        return ""
    worst = max(given, key=lambda entry: relative_percent([entry["rms_spot_mm"]]))
    pair = worst["rms_spot_mm"]
    if relative_percent([pair]) <= tolerances.RMS_SPOT.match:
        return ""
    # The patterns of spot_convergence.py. An analysis written before the pattern was recorded
    # does not say which one it used.
    pattern = {
        "quadrature": "by a 30 x 64 quadrature",
        "grid": "on an even grid of 400 points across, the rays that get through",
    }.get(worst.get("raycrafter_fine_rms_pattern"), "finely")
    return (
        f". Furthest apart at field {worst['field']:g}: Zemax {1000 * pair['zemax']:.5g}, "
        f"RayCrafter {1000 * pair['raycrafter']:.5g} um. RayCrafter's own rays, summed over the "
        f"pupil {pattern}, give {1000 * worst['raycrafter_fine_rms_spot_mm']:.5g} um"
    )


def stopped_spot_row(fields: list[dict]) -> dict:
    """RMS spot where rays are stopped, against Zemax's own surviving rays.

    RayCrafter's value is of its own rays launched at Zemax's pupil points, so that both sums are
    of the same rays; where a field has no such number, RayCrafter's spot diagram is used.
    """
    pairs, listed = [], []
    for entry in fields:
        same_points = entry.get("raycrafter_at_zemax_pupil_points")
        ours = entry["rms_spot_mm"]["raycrafter"]
        if same_points and same_points["rms_mm"] is not None:
            ours = same_points["rms_mm"]
        pairs.append({"zemax": entry["zemax_own_rays_rms_spot_mm"], "raycrafter": ours})
        text = (
            f"field {entry['field']:g}: Zemax's rays {1000 * pairs[-1]['zemax']:.4g}, RayCrafter "
            f"{1000 * ours:.4g}"
        )
        if same_points and same_points["rms_mm"] is not None:
            text += (
                f" (launched at Zemax's pupil points; {same_points['disagree']} points through "
                f"in one program only), RayCrafter's spot diagram "
                f"{1000 * entry['rms_spot_mm']['raycrafter']:.4g}"
            )
        text += f", Zemax's operand {1000 * entry['rms_spot_mm']['zemax']:.4g}"
        fine = entry.get("raycrafter_fine_rms_spot_mm")
        if fine is not None:
            text += f", RayCrafter's own rays summed finely {1000 * fine:.4g}"
        listed.append(text + " um")
    return row(
        "RMS spot radius, fields with rays stopped, against Zemax's own rays",
        relative_percent(pairs),
        tolerances.CUT_BEAM_SIZE,
        "Zemax's RMS operand counts the stopped rays too, so its rays that get through are used, "
        "and RayCrafter's rays are launched at the same pupil points"
        f"{DETAIL_MARK}" + "; ".join(listed),
    )


def wavefront_scan_row(scan: dict, paraxial: bool) -> dict:
    """RMS wavefront against field, at the angles where RayCrafter gives one.

    RayCrafter gives none (None) where it cannot, e.g. where no ray gets through; those angles
    are left out of the verdict, and the note says how many there are.
    """
    pairs = [
        (zemax, ours)
        for zemax, ours in zip(scan["zemax"], scan["raycrafter"], strict=True)
        if ours is not None
    ]
    if not pairs:
        reason = scan.get("declined")
        return not_given(
            "RMS wavefront against field",
            "RayCrafter gives none at any angle" + (f". Its reason: “{reason}”" if reason else ""),
        )
    left_out = len(scan["raycrafter"]) - len(pairs)
    zemax_at_edge, ours_at_edge = pairs[-1]
    note = (
        "Piston and tilt removed; at the largest field, Zemax "
        f"{zemax_at_edge:.4g} and RayCrafter {ours_at_edge:.4g} waves"
    )
    if left_out:
        note += f". RayCrafter gives none at {left_out} of {len(scan['raycrafter'])} angles"
    if paraxial:
        note += (
            ". The design has an ideal (paraxial) lens, whose optical path each program works "
            "out in its own way"
        )
    return wavefront_row(
        "RMS wavefront against field",
        [ours for _, ours in pairs],
        [zemax for zemax, _ in pairs],
        note,
    )


HEIGHT_SCAN_NOTE = (
    "Zemax's field scan, as there is no RMS against field for this file (Zemax aborts it where "
    "it cannot trace a ray, evaluation #294, or it was not asked for), compared {where}. {rest}"
)
# Where part of the scan is left out: rays stopped, or the operand failing.
HEIGHT_SCAN_LEFT_OUT_NOTE = (
    "From {first_mm:g} mm rays are stopped and Zemax's operand counts "
    "them (evaluation #72), so {counted} points are not scored; from {invalid} it gives 0, "
    "no value"
    "{detail}Heights turned into angles by the tangent rule from the largest field, and swept on "
    "Zemax's side of the axis. Not scored, Zemax's operand against RayCrafter: {listed}"
)
HEIGHT_SCAN_COMPLETE_NOTE = (
    "Every height is scored"
    f"{DETAIL_MARK}Heights turned into angles by the tangent rule from the largest field, "
    "and swept on Zemax's side of the axis"
)


def height_scan_row(scan: dict) -> dict:
    """RMS wavefront against object height from Zemax's field scan where RMSField cannot run
    (evaluation #294; ``compare_zemax.Comparison.height_scan``), up to the first height where
    either program stops rays, as FTH100-1064's scan is compared; the points left out (Zemax's
    operand counts the stopped rays there, or fails) are listed, not scored."""
    wavefront = scan["rms_wavefront_waves"]
    heights = scan["field_mm"]
    counted = wavefront.get("zemax_operand_counts_stopped_rays", wavefront["zemax"])
    kept = [
        i
        for i, value in enumerate(wavefront["zemax"])
        if np.isfinite(value) and wavefront["raycrafter"][i] is not None
    ]
    if not kept:
        return not_given("RMS wavefront against field", OPERANDS_IGNORE_APERTURES)
    left_out = [i for i in range(len(heights)) if i not in kept and np.isfinite(counted[i])]
    invalid = [i for i in range(len(heights)) if not np.isfinite(counted[i])]
    listed = "; ".join(
        f"{heights[i]:g} mm: {counted[i]:.4f} against {wavefront['raycrafter'][i]:.4f} waves"
        for i in left_out
    )
    last = heights[kept[-1]]
    rest = HEIGHT_SCAN_COMPLETE_NOTE
    if len(kept) < len(heights):
        rest = HEIGHT_SCAN_LEFT_OUT_NOTE.format(
            first_mm=heights[kept[-1] + 1] if kept[-1] + 1 < len(heights) else heights[kept[-1]],
            counted=len(left_out),
            invalid=f"{heights[invalid[0]]:g} mm" if invalid else "no height",
            detail=DETAIL_MARK,
            listed=listed or "none",
        )
    note = HEIGHT_SCAN_NOTE.format(
        where=f"up to {last:g} mm" if last else "on the axis only", rest=rest
    )
    return wavefront_row(
        "RMS wavefront against field",
        [wavefront["raycrafter"][i] for i in kept],
        [wavefront["zemax"][i] for i in kept],
        note,
    )


def stopped_wavefront_rows(fields: list[dict]) -> list[dict]:
    """RMS wavefront of the fields where rays are stopped, against Zemax's Wavefront Map of the
    rays that get through (evaluation #72); none if Zemax made no map at those fields."""
    stopped = [entry for entry in fields if "rms_wavefront_waves_through" in entry]
    if not stopped:
        return []
    pairs = [entry["rms_wavefront_waves_through"] for entry in stopped]
    return [
        wavefront_row(
            "RMS wavefront, fields with rays stopped, against Zemax's Wavefront Map",
            [pair["raycrafter"] for pair in pairs],
            [pair["zemax"] for pair in pairs],
            join_notes(
                WAVEFRONT_MAP_NOTE.format(
                    fields=", ".join(f"{entry['field']:g}" for entry in stopped)
                ),
                WAVEFRONT_MAP_PLANE_NOTE,
                node_wavefront_note(pairs, [f"{entry['field']:g}" for entry in stopped]),
                reported_wavefront_note(pairs, [f"{entry['field']:g}" for entry in stopped]),
            ),
        )
    ]


def wavefront_rows(results: dict) -> list[dict]:
    """RMS wavefront and Strehl ratio."""
    fields = results["fields"]
    rows = []
    scan = results.get("scan", {}).get("rms_wavefront_waves")
    if results.get("scan", {}).get("by_height"):  # RMSField cannot run (evaluation #294)
        rows.append(height_scan_row(results["scan"]))
        scan = None  # the fields themselves are compared as below
    if scan and any(stops_rays(entry) for entry in fields):
        rows.append(not_given("RMS wavefront against field", OPERANDS_IGNORE_APERTURES))
        rows += stopped_wavefront_rows(fields)
    elif scan:
        rows.append(wavefront_scan_row(scan, has_paraxial_lens(results["prescription"])))
    else:
        reasons = [
            entry["rms_wavefront_waves"]["declined"]
            for entry in fields
            if "declined" in entry.get("rms_wavefront_waves", {})
        ]
        given = [
            entry
            for entry in fields
            if "rms_wavefront_waves" in entry and "declined" not in entry["rms_wavefront_waves"]
        ]
        pairs = [
            entry["rms_wavefront_waves_through"]
            if stops_rays(entry) and "rms_wavefront_waves_through" in entry
            else entry["rms_wavefront_waves"]
            for entry in given
        ]
        stopped = [entry for entry in given if stops_rays(entry)]
        mapped = [entry["field"] for entry in stopped if "rms_wavefront_waves_through" in entry]
        unmapped = [
            entry["field"] for entry in stopped if "rms_wavefront_waves_through" not in entry
        ]
        notes = []
        if mapped:
            notes.append(WAVEFRONT_MAP_NOTE.format(fields=", ".join(f"{f:g}" for f in mapped)))
            notes.append(WAVEFRONT_MAP_PLANE_NOTE)
            through_pairs = [
                entry["rms_wavefront_waves_through"]
                for entry in stopped
                if "rms_wavefront_waves_through" in entry
            ]
            notes.append(node_wavefront_note(through_pairs, [f"{f:g}" for f in mapped]))
            reported = reported_wavefront_note(through_pairs, [f"{f:g}" for f in mapped])
            if reported:
                notes.append(reported)
        if unmapped:
            notes.append(
                f"At {', '.join(f'{f:g}' for f in unmapped)}, where rays are stopped too, Zemax "
                "made no Wavefront Map, so its RMS operand, which counts the stopped rays, is used"
            )
        declined_text = declined_note(reasons, len(given) + len(reasons))
        if pairs:
            rows.append(
                wavefront_row(
                    "RMS wavefront, every field",
                    [pair["raycrafter"] for pair in pairs],
                    [pair["zemax"] for pair in pairs],
                    join_notes(*notes, declined_text),
                )
            )
        elif reasons:
            rows.append(not_given("RMS wavefront, every field", declined_text))
    rows += strehl_verdict_rows(fields, results["field_unit"])
    return rows


def extra_field_rows(extras: list[dict], afocal: bool, scan: dict | None = None) -> list[dict]:
    """The fields Zemax was also run at (``extra_fields``, raycrafter #176), scored like the
    file's own: the chief ray, the RMS spot (divergence if afocal), the RMS wavefront and the
    share of the light through. Each row's note names the fields.

    An extra field at an angle of the field scan (``scan``) has, for the RMS spot and the RMS
    wavefront, the very numbers of that scan point in both programs (the same Zemax operand at
    the same angle, the same RayCrafter curve), which the scan's row already scores: those are
    listed, not scored again (keplerian_telescope_no_eye's 0.75 and 1.2 deg, log 2026-12-04).
    """
    if not extras:
        return []
    where = ", ".join(f"{entry['field']:g}" for entry in extras)
    note = f"At the extra fields {where}, which are not in the file"
    rows = [
        row(
            "Extra fields: chief ray at the image",
            worst_absolute(
                [entry["chief_ray_mm"]["raycrafter"] for entry in extras],
                [entry["chief_ray_mm"]["zemax"] for entry in extras],
            ),
            tolerances.RAY_POSITION,
            note,
        )
    ]
    if afocal:
        label = "Extra fields: divergence of the leaving light"
        rows.append(
            row(
                label,
                relative_percent([entry["divergence_urad"] for entry in extras]),
                tolerances.RMS_SPOT,
                note,
            )
        )
        rows += same_rays_row(label, extras)
    else:
        rows.append(
            unless_scanned(
                spot_row,
                "Extra fields: RMS spot radius",
                [entry for entry in extras if "rms_spot_mm" in entry],
                "rms_spot_mm",
                scan or {},
                "RMS spot against field",
            )
        )
    waves = [entry for entry in extras if "rms_wavefront_waves" in entry]
    if waves:
        rows.append(
            unless_scanned(
                wavefront_row,
                "Extra fields: RMS wavefront",
                waves,
                "rms_wavefront_waves",
                scan or {},
                "RMS wavefront against field",
            )
        )
    rows += [
        replace_label(each, "Extra fields: share of the pupil's rays that get through")
        for each in light_through_rows(extras)
    ]
    return rows


def unless_scanned(
    make_row: Callable[..., dict],
    label: str,
    entries: list[dict],
    key: str,
    scan: dict,
    scan_label: str,
) -> dict:
    """A row of ``key`` (``{"zemax", "raycrafter"}`` of each entry) over the extra fields that are
    not points of the field scan; those that are are named in the note, and if every one is, the
    row is "Not compared" with the numbers."""
    scanned_deg = np.asarray(scan.get("field_deg", []) if key in scan else [], dtype=float)
    repeated = [entry for entry in entries if np.isclose(scanned_deg, entry["field"]).any()]
    scored = [entry for entry in entries if entry not in repeated]
    repeat_note = ""
    if repeated:
        angles = ", ".join(f"{entry['field']:g}" for entry in repeated)
        numbers = "; ".join(
            f"{entry['field']:g}: RayCrafter {entry[key]['raycrafter']:.4g}, "
            f"Zemax {entry[key]['zemax']:.4g}"
            for entry in repeated
        )
        repeat_note = (
            f"At {angles} the numbers are those of the field scan's points at the same angles "
            f"(the same Zemax operand, the same RayCrafter curve), scored in the row "
            f'"{scan_label}", so not counted again here ({numbers})'
        )
    if not scored:
        return not_given(label, repeat_note)
    where = ", ".join(f"{entry['field']:g}" for entry in scored)
    return make_row(
        label,
        [entry[key]["raycrafter"] for entry in scored],
        [entry[key]["zemax"] for entry in scored],
        ". ".join(
            filter(None, [f"At the extra fields {where}, which are not in the file", repeat_note])
        ),
    )


def replace_label(entry: dict, label: str) -> dict:
    """A row with another label."""
    return {**entry, "label": label}


def field_names(fields: list[dict], unit: str) -> list[str]:
    """The fields' names for a page: ``2 deg``, ``0.5 mm``."""
    return [f"{entry['field']:g} {unit}" for entry in fields]


def strehl_verdict_rows(fields: list[dict], unit: str) -> list[dict]:
    """The Strehl rows: those fields where Zemax's Huygens PSF is consistent with its own wavefront
    are compared; the others are "not comparable" and explained (``strehl_explanation``)."""
    chosen = [entry for entry in fields if "not_run" not in entry["strehl"]]
    both, reasons = compared([entry["strehl"] for entry in chosen])
    names = field_names(chosen, unit)
    rows = strehl_rows(
        [entry["strehl"] for entry in chosen],
        names,
        join_notes(
            RAYCRAFTER_STREHL_NOTE,
            declined_note(reasons, len(chosen)),
        ),
        "the section “Strehl ratio: Zemax's Huygens PSF disagrees with Zemax's own wavefront map”",
    )
    if not rows and reasons:
        rows.append(not_given("Strehl ratio", declined_note(reasons, len(chosen))))
    return rows


def strehl_explanation(results: dict) -> str:
    """The section that explains the not-comparable Strehl fields; "" if there are none."""
    chosen = [
        entry
        for entry in results["fields"]
        if "not_run" not in entry.get("strehl", {"not_run": ""})
    ]
    unit = results["field_unit"]
    return strehl_explanation_html(
        [
            {**entry["strehl"], "pupil_mapping_residual": entry.get("pupil_mapping_residual")}
            for entry in chosen
        ],
        field_names(chosen, unit),
        unit,
    )


def huygens_numbers(entry: dict, strehl: dict) -> dict:
    """The Huygens MTF entries of one field's ``mtf_row_by_field`` input, if Zemax gave a Huygens
    MTF for it and there is a number: RayCrafter's worst difference from it and how far Zemax's
    own FFT and Huygens MTFs differ. A Huygens MTF whose grid is too coarse or too small
    (``huygens_trust``), or whose PSF has the wrong sign by the field's ``strehl`` entry
    (``huygens_mtf_has_the_wrong_sign``), is not scored: its difference and the reason are kept
    for the note (``huygens_untrusted_difference``, ``huygens_untrusted``). So is one on a curved
    image surface met off its normal (``huygens_trust.huygens_mtf_unexplained_reason``): the same
    in ``huygens_unexplained_difference`` and ``huygens_unexplained``."""
    huygens = entry.get("huygens")
    if huygens is None or "tangential" not in huygens or huygens["frequencies_compared"] <= 0:
        return {}
    numbers = {"fft_vs_huygens": max(entry["zemax_fft_vs_huygens"].values())}
    if "outside_zemax_range" in entry:
        numbers["outside_range"] = max(entry["outside_zemax_range"].values())
    difference = largest([huygens["tangential"], huygens["sagittal"]])
    if entry.get("huygens_unexplained"):  # scored against the FFT MTF (evaluation #264)
        return numbers | {
            "huygens_unexplained_difference": difference,
            "huygens_unexplained": entry["huygens_unexplained"],
        }
    untrusted = entry.get("huygens_untrusted") or huygens_mtf_has_the_wrong_sign(strehl)
    if untrusted:
        return numbers | {
            "huygens_untrusted_difference": difference,
            "huygens_untrusted": untrusted,
        }
    return numbers | {"huygens_difference": difference}


# Where Zemax's MTF is read from its printed table, its cutoff is still read from its plotted
# series (``compare_zemax.Comparison.mtf``).
CUTOFF_READ_NOTE = (
    f"{DETAIL_MARK}Zemax's cutoff is read from its plotted series, at every field "
    "(evaluation #263)."
)


def zemax_curve_read(entry: dict, strehl: dict) -> str | None:
    """Which listing of Zemax's MTF (printed table or plotted series) a field's scored
    comparison read (``zemax_reference.mtf_to_compare``); None for a comparison made before it
    was recorded."""
    return mtf_reference_entry(entry, strehl).get("zemax_curve", {}).get("read")


def frequencies_note(numbers: list[tuple[dict, dict]]) -> str:
    """At which frequencies an MTF row's differences are taken: those Zemax printed where its own
    MTF is the reference, if the comparison was made there (raycrafter #440), else RayCrafter's."""
    against_zemax = [
        entry for _, entry in numbers if "exact_difference" not in exact_numbers(entry.get("exact"))
    ]
    printed = [entry for entry in against_zemax if COMPARED_AT in entry]
    if not printed:
        return "At RayCrafter's own frequencies."
    if len(printed) == len(numbers):
        return f"At {ZEMAX_FREQUENCIES}."
    return f"At {ZEMAX_FREQUENCIES}; against the exact MTF, at RayCrafter's own."


def mtf_reference_entry(entry: dict, strehl: dict) -> dict:
    """The comparison of a field's MTF that is scored: with Zemax's Huygens MTF where there is one
    that can be trusted, else with its FFT MTF (``entry`` itself)."""
    return entry["huygens"] if "huygens_difference" in huygens_numbers(entry, strehl) else entry


def mtf_rows(fields: list[dict], afocal: bool, unit: str = "deg") -> list[dict]:
    """The two MTF plots, each against Zemax's Huygens MTF where there is one that can be trusted
    (evaluation #260), else against its FFT MTF; the cutoff frequency likewise.

    Where the exact MTF of Zemax's own rays is known, the plots are scored against that instead
    (``mtf_reference.py``, evaluation #265); the cutoff is not.

    Without a Huygens MTF, a difference that would Fail where Zemax's own pupil mapping is uneven
    is Partial, unless its Strehl ratio fails too (``diffraction_rows.mtf_row_by_field``).
    """
    if afocal:
        return []
    rows = []
    for key, label in (
        ("mtf", "MTF (one wavelength)"),
        ("all_wavelengths_mtf", "MTF (all wavelengths)"),
    ):
        entries = [entry[key] for entry in fields if "not_run" not in entry[key]]
        if not entries:
            continue
        numbers = [
            (field, field[key])
            for field in fields
            if "not_run" not in field[key]
            and "tangential" in field[key]
            and field[key]["frequencies_compared"] > 0
        ]
        reasons = [entry["declined"] for entry in entries if "declined" in entry]
        unsure = {entry["not_comparable"] for entry in entries if "not_comparable" in entry}
        note = join_notes(declined_note(reasons, len(entries)), *sorted(unsure))
        # Where RayCrafter gave its geometric MTF instead (raycrafter #551): its own rows below.
        instead = instead_fields(
            [(f"{field['field']:g} {unit}", field[key]) for field in fields if key in field]
        )
        note = join_notes(note, instead_note(instead))
        note = join_notes(note, geometric_note(numbers, unit))
        if not numbers:
            rows.append(not_given(label, note or "No frequency inside Zemax's range"))
            continue
        rows += mtf_rows_by_field(
            label + ", every field",
            [
                {
                    "field": f"{field['field']:g} {unit}",
                    "difference": largest([entry["tangential"], entry["sagittal"]]),
                    "residual": field.get("pupil_mapping_residual", float("nan")),
                    "strehl_fails": strehl_fails(field.get("strehl", {})),
                    "density_spread": field.get("pupil_density_spread", float("nan")),
                    "zemax_curve": zemax_curve_read(entry, field.get("strehl", {})),
                    **huygens_numbers(entry, field.get("strehl", {})),
                    **exact_numbers(entry.get("exact")),
                }
                for field, entry in numbers
            ],
            join_notes(f"{DETAIL_MARK}{frequencies_note(numbers)}", note),
        )
        references = [
            mtf_reference_entry(entry, field.get("strehl", {})) for field, entry in numbers
        ]
        cutoffs = [entry["cutoff_per_mm"] for entry in references if "cutoff_per_mm" in entry]
        cutoff_label = label + ", cutoff frequency, every field"
        early = [
            f"{field['field']:g} {unit}"
            for (field, _), entry in zip(numbers, references, strict=True)
            if entry.get("cutoff_not_comparable") == ENDS_EARLY
        ]
        early_note = f"Not compared at {', '.join(early)}: {ENDS_EARLY}" if early else ""
        if early and not cutoffs:
            rows.append(not_given(cutoff_label, early_note))
        if cutoffs:
            rows.append(
                row(
                    cutoff_label,
                    relative_percent(cutoffs),
                    tolerances.MTF_CUTOFF,
                    join_notes(
                        early_note,
                        "Of the fields where Zemax's table reaches beyond the cutoff. "
                        "Cycles/mm, RayCrafter then Zemax: "
                        + "; ".join(f"{c['raycrafter']:.0f} and {c['zemax']:.0f}" for c in cutoffs)
                        + CUTOFF_READ_NOTE,
                    ),
                )
            )
    rows += geometric_mtf_rows(
        [
            (f"{field['field']:g} {unit}", field["geometric_mtf"])
            for field in fields
            if "geometric_mtf" in field
        ]
    )
    return rows


def geometric_note(numbers: list[tuple[dict, dict]], unit: str) -> str:
    """Zemax's Geometric MTF (rays only, no diffraction) against RayCrafter's, at the fields where
    the run has one: stated, not scored (it leaves diffraction out, so is not the MTF RayCrafter
    gives)."""
    found = [
        f"{field['field']:g} {unit}: {max(entry['geometric']['tangential'], entry['geometric']['sagittal']):.3f}"
        for field, entry in numbers
        if "tangential" in entry.get("geometric", {})
    ]
    if not found:
        return ""
    return (
        f"{DETAIL_MARK}Zemax's Geometric MTF (rays only, no diffraction; shown as triangles, "
        "not scored) differs from RayCrafter's by " + "; ".join(found) + "."
    )


def distortion_rows(distortion: dict, unit: str, afocal: bool) -> list[dict]:
    """Distortion curves and grid; a row with no verdict where RayCrafter gives none."""
    if "declined" in distortion:
        return [
            not_given(
                "Distortion", f"RayCrafter gives none. Its reason: “{distortion['declined']}”"
            )
        ]
    grid = distortion["grid_largest_percent"]
    rows = [
        row(
            "Grid distortion, largest",
            abs(grid["raycrafter"] - grid["zemax"]),
            tolerances.DISTORTION,
            f"Zemax {grid['zemax']:.4g} %" + (", on the leaving angles" if afocal else ""),
        )
    ]
    if unit == "mm":
        rows.append(
            row(
                "Distortion against object height",
                distortion["height_worst_difference_percent"],
                tolerances.DISTORTION,
            )
        )
        return rows
    for kind, label in (("f_tan", "f-tan"), ("f_theta", "f-theta")):
        edge = distortion[f"{kind}_at_edge_percent"]
        rows.append(
            row(
                f"Distortion, {label}",
                distortion[f"{kind}_worst_difference_percent"],
                tolerances.DISTORTION,
                f"At the largest field: Zemax {edge['zemax']:.4g} %, RayCrafter "
                f"{edge['raycrafter']:.4g} %"
                + (
                    ". For collimated output the two define f-theta differently: Zemax as "
                    "tan(leaving angle) / (m x entering angle) - 1, RayCrafter as leaving angle / "
                    "(m x entering angle) - 1. Zemax's own rays give both numbers (raycrafter #211)"
                    if afocal and kind == "f_theta"
                    else ""
                ),
            )
        )
    return rows
