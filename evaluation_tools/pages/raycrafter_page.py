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
from typing import Callable

import numpy as np

from evaluation_tools.designs import load_json
from evaluation_tools.differences import largest, worst_absolute, worst_relative_percent
from evaluation_tools.from_raycrafter.export_record import RECORD_FILE
from evaluation_tools.pages import linear_mapping, tolerances, zemax_spread
from evaluation_tools.pages.comparison import tally_counts, verdicts
from evaluation_tools.pages.cut_beam_rows import cut_beam_rows
from evaluation_tools.pages.design_progress import insert_design_progress
from evaluation_tools.pages.diffraction_rows import (
    RAYCRAFTER_STREHL_NOTE,
    mtf_rows_by_field,
    strehl_explanation_html,
    strehl_fails,
    strehl_rows,
)
from evaluation_tools.pages.evaluation_plane_section import evaluation_plane_rows
from evaluation_tools.pages.footprint_section import footprint_figures_html, footprint_rows
from evaluation_tools.pages.opd_probe_rows import opd_probe_rows
from evaluation_tools.pages.output import write_page
from evaluation_tools.pages.raycrafter_sections import (
    design_layout_html,
    not_working_html,
    numbers_html,
    straight_layout_html,
    tested_html,
    zemax_layouts_html,
)
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    WAVEFRONT_MAP_PLANE_NOTE,
    failed,
    first_order_row,
    join_notes,
    largest_of,
    not_compared_html,
    not_given,
    reported_wavefront_note,
    row,
    spot_row,
    wavefront_row,
)
from evaluation_tools.pages.zemax_run_page import figure_html, run_when, table_html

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


def verdict_rows(results: dict) -> list[dict]:
    """Every verdict row that applies to this design."""
    fields, unit = results["fields"], results["field_unit"]
    prescription = results["prescription"]
    # Zemax's remarks on the accuracy of an analysis are not about how it read the file.
    # Only those of the FFT MTF, which the MTF rows report as not comparable; a warning of
    # any other analysis stays in the row.
    sampling = [text for text in results["zemax_warnings"] if is_mtf_sampling_warning(text)]
    warnings = [text for text in results["zemax_warnings"] if text not in sampling]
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
    rows += wavefront_rows(results)
    rows += mtf_rows(fields, results["afocal"], unit)
    rows += extra_field_rows(
        results.get("extra_fields", []), results["afocal"], results.get("scan", {})
    )
    rows += footprint_rows(results.get("footprints", []))
    if "per_ray_opd" in results:  # the ideal-lens probe (raycrafter #217)
        rows += opd_probe_rows(results["per_ray_opd"])
    if "distortion" in results:
        rows += distortion_rows(results["distortion"], unit, results["afocal"])
    rows += field_curvature_rows(results)
    rows += evaluation_plane_rows(results.get("evaluation_plane"))
    return rows


def field_curvature_rows(results: dict) -> list[dict]:
    """Field curvature, tangential and sagittal; none where RayCrafter gives none."""
    if "field_curvature" not in results or "declined" in results["field_curvature"]:
        return []
    fields = results["fields"]
    curvature = [results["field_curvature"][name] for name in ("tangential", "sagittal")]
    angles = results["field_curvature"]["angles_deg"]
    return [
        row(
            "Field curvature, change from the axis",
            largest_of(curvature, "worst_difference_from_axis_mm"),
            tolerances.FIELD_CURVATURE,
            f"At {', '.join(f'{angle:g}' for angle in angles)}°, the angles RayCrafter plots",
        ),
        row(
            "Field curvature",
            largest_of(curvature, "worst_difference_mm"),
            tolerances.FIELD_CURVATURE,
            "RayCrafter takes the best focus of a whole fan, Zemax that of rays near the chief "
            "ray, so they differ with spherical aberration"
            + (
                ". Where rays are stopped, RayCrafter's fan loses them; Zemax's rays near "
                "the chief ray do not see apertures"
                if any(stops_rays(entry) for entry in fields)
                else ""
            ),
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
            not_given(
                "Fold mirrors: half widths of some outlines",
                "Not compared: Zemax holds no rectangular or circular aperture on surfaces "
                f"{mirrors['outline_no_aperture']}",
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


def stops_rays(entry: dict) -> bool:
    """Whether an aperture stops any of a field's rays."""
    stopped = entry.get("rays_stopped")
    return bool(stopped) and any(stopped[key] for key in ("zemax_all_traced", "raycrafter"))


def stopped_rows(fields: list[dict]) -> list[dict]:
    """Whether the apertures stop the same rays in both programs."""
    stopped = [
        entry["rays_stopped"]
        for entry in fields
        if stops_rays(entry) and "points" in entry["rays_stopped"]  # paired rays only
    ]
    if not stopped:
        return []
    return [
        row(
            "Rays stopped by apertures and mirrors",
            # Points that one program stops and the other lets through; where the file gives only
            # the counts, the difference of the counts.
            largest(
                100 * s.get("differ", abs(s["zemax"] - s["raycrafter"])) / s["points"]
                for s in stopped
            ),
            tolerances.BLOCKED_RAYS,
            "Of the pupil points both trace, Zemax / RayCrafter stop: "
            + ", ".join(f"{s['zemax']} / {s['raycrafter']} of {s['points']}" for s in stopped)
            + ". Counted are points stopped by one program and not the other",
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
            f"The rays that both programs trace and get through: {counts}",
        ),
        row(
            "Rays at the image, ray by ray: slope",
            largest_of(fields, "ray_slope_worst_difference"),
            tolerances.RAY_SLOPE,
            "dx/dz and dy/dz"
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


def spot_rows(results: dict) -> list[dict]:
    """RMS spot (or divergence), ray fans and through focus."""
    fields = results["fields"]
    if results["afocal"]:
        return [
            row(
                "Divergence of the leaving light, every field",
                relative_percent([entry["divergence_urad"] for entry in fields]),
                tolerances.RMS_SPOT,
                "RayCrafter: RMS angle to the mean direction. Zemax: its RMS spot radius, which is "
                "an angle when the image space is afocal",
            )
        ]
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
    rows.append(
        row(
            "Ray fans, tangential and sagittal",
            largest_of(fields, "ray_fan_worst_difference_mm"),
            tolerances.RAY_POSITION,
        )
    )
    focus = [
        entry["through_focus"] for entry in clear if "zemax_mm" in entry.get("through_focus", {})
    ]
    if stopped and not clear:
        rows.append(not_given("RMS spot against focus", OPERANDS_IGNORE_APERTURES))
    if focus:
        rows.append(
            row(
                f"RMS spot against focus, {which}",
                largest(
                    100
                    * worst_absolute(entry["raycrafter_mm"], entry["zemax_mm"])
                    / np.nanmax(entry["zemax_mm"])
                    for entry in focus
                ),
                tolerances.RMS_SPOT_THROUGH_FOCUS,
                "Where the two ranges overlap",
            )
        )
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
        "and RayCrafter's rays are launched at the same pupil points. " + "; ".join(listed),
    )


def has_paraxial_lens(prescription: dict) -> bool:
    """Whether the design has an ideal (paraxial) lens, which each program models its own way."""
    return any(surface["type"].upper() == "PARAXIAL" for surface in prescription["surfaces"])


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
        return not_given("RMS wavefront against field", "RayCrafter gives none at any angle")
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
                reported_wavefront_note(pairs, [f"{entry['field']:g}" for entry in stopped]),
            ),
        )
    ]


def wavefront_rows(results: dict) -> list[dict]:
    """RMS wavefront and Strehl ratio."""
    fields = results["fields"]
    rows = []
    scan = results.get("scan", {}).get("rms_wavefront_waves")
    if scan and any(stops_rays(entry) for entry in fields):
        rows.append(not_given("RMS wavefront against field", OPERANDS_IGNORE_APERTURES))
        rows += stopped_wavefront_rows(fields)
    elif scan:
        rows.append(wavefront_scan_row(scan, has_paraxial_lens(results["prescription"])))
    else:
        pairs = [
            entry["rms_wavefront_waves_through"]
            if stops_rays(entry) and "rms_wavefront_waves_through" in entry
            else entry["rms_wavefront_waves"]
            for entry in fields
            if "rms_wavefront_waves" in entry
        ]
        stopped = [
            entry for entry in fields if stops_rays(entry) and "rms_wavefront_waves" in entry
        ]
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
            reported = reported_wavefront_note(through_pairs, [f"{f:g}" for f in mapped])
            if reported:
                notes.append(reported)
        if unmapped:
            notes.append(
                f"At {', '.join(f'{f:g}' for f in unmapped)}, where rays are stopped too, Zemax "
                "made no Wavefront Map, so its RMS operand, which counts the stopped rays, is used"
            )
        if pairs:
            rows.append(
                wavefront_row(
                    "RMS wavefront, every field",
                    [pair["raycrafter"] for pair in pairs],
                    [pair["zemax"] for pair in pairs],
                    join_notes(*notes),
                )
            )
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
        rows.append(
            row(
                "Extra fields: divergence of the leaving light",
                relative_percent([entry["divergence_urad"] for entry in extras]),
                tolerances.RMS_SPOT,
                note,
            )
        )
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


def huygens_numbers(entry: dict) -> dict:
    """The Huygens MTF entries of one field's ``mtf_row_by_field`` input, if Zemax gave a Huygens
    MTF for it and there is a number: RayCrafter's worst difference from it and how far Zemax's
    own FFT and Huygens MTFs differ. A Huygens MTF whose grid is too coarse or too small
    (``huygens_trust``) is not scored: its difference and the reason are kept for the note
    (``huygens_untrusted_difference``, ``huygens_untrusted``)."""
    huygens = entry.get("huygens")
    if huygens is None or "tangential" not in huygens or huygens["frequencies_compared"] <= 0:
        return {}
    numbers = {"fft_vs_huygens": max(entry["zemax_fft_vs_huygens"].values())}
    if "outside_zemax_range" in entry:
        numbers["outside_range"] = max(entry["outside_zemax_range"].values())
    difference = max(huygens["tangential"], huygens["sagittal"])
    if "huygens_untrusted" in entry:
        return numbers | {
            "huygens_untrusted_difference": difference,
            "huygens_untrusted": entry["huygens_untrusted"],
        }
    return numbers | {"huygens_difference": difference}


def mtf_rows(fields: list[dict], afocal: bool, unit: str = "deg") -> list[dict]:
    """The two MTF plots, each against Zemax's FFT MTF.

    Where Zemax's own pupil mapping is uneven, a field is compared with Zemax's Huygens MTF if
    there is one; else a difference that would Fail is Partial, unless its Strehl ratio fails
    too (``diffraction_rows.mtf_row_by_field``).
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
        note = join_notes(note, geometric_note(numbers, unit))
        if not numbers:
            rows.append(not_given(label, note or "No frequency inside Zemax's range"))
            continue
        rows += mtf_rows_by_field(
            label + ", every field",
            [
                {
                    "field": f"{field['field']:g} {unit}",
                    "difference": max(entry["tangential"], entry["sagittal"]),
                    "residual": field.get("pupil_mapping_residual", float("nan")),
                    "strehl_fails": strehl_fails(field.get("strehl", {})),
                    "density_spread": field.get("pupil_density_spread", float("nan")),
                    **huygens_numbers(entry),
                }
                for field, entry in numbers
            ],
            join_notes("At RayCrafter's own frequencies", note),
        )
        cutoffs = [entry["cutoff_per_mm"] for _, entry in numbers if "cutoff_per_mm" in entry]
        if cutoffs:
            rows.append(
                row(
                    label + ", cutoff frequency, every field",
                    relative_percent(cutoffs),
                    tolerances.MTF_CUTOFF,
                    "Of the fields where Zemax's table reaches beyond the cutoff. "
                    "Cycles/mm, RayCrafter then Zemax: "
                    + "; ".join(f"{c['raycrafter']:.0f} and {c['zemax']:.0f}" for c in cutoffs),
                )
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
    """Distortion curves and grid."""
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


# ------------------------------------------------------------------------- HTML ---
def prescription_html(results: dict) -> str:
    """The lens data, as Zemax holds it, beside the project's."""

    def number(value: float | None, decimals: int = 6) -> str:
        return "∞" if value is None else f"{value:.{decimals}f}".rstrip("0").rstrip(".")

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
            f'<td class="num">{number(surface["semi_diameter_mm"], 3)}</td></tr>'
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
  <p>{where} aperture or rim stops part of the beam. Zemax's dense hexapolar pupil and RayCrafter's
  pattern do not have the same points among those that get through{fitted_note},
  so the rays are not paired. The share of the pupil that gets through is scored
  instead.{AFOCAL_RAYS if results["afocal"] else ""}</p>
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
  that both trace can be paired one by one: RayCrafter's spot diagram (6 rings) with Zemax's ray trace
  ({results["fields"][0].get("zemax_ray_rings", 10)} rings).{partly}{AFOCAL_RAYS if results["afocal"] else ""}</p>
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


def body_html(design_dir: Path, design: dict, results: dict, rows: list[dict]) -> str:
    """Every section of the page."""
    record = load_json(design_dir / RECORD_FILE)
    commit = results["versions"]["raycrafter_commit"]
    export_commit = record["versions"]["raycrafter_commit"]
    folder = f"{REPOSITORY}/designs/from_raycrafter/{design_dir.name}"
    when = run_when(design_dir) or results["zemax_run"]
    unit = "°" if results["field_unit"] == "deg" else " mm"
    labels = [f"{entry['field']:g}{unit}" for entry in results["fields"]]
    figures = results["figs"]
    scored = [entry for entry in rows if entry["result"]]
    return f"""{design_layout_html(design_dir, design, results)}{tested_html(design)}<section id="verdict">
  <h2>RayCrafter against Zemax</h2>
  <div class="callout warn"><strong class="h">This is RayCrafter's development branch</strong>
  <p>RayCrafter at commit <a href="{RAYCRAFTER}/commit/{commit}">{commit[:8]}</a> of
  <code>dev</code>, not the release on PyPI. The <code>.zmx</code> was exported at
  <a href="{RAYCRAFTER}/commit/{export_commit}">{export_commit[:8]}</a>.</p></div>
  <p>RayCrafter opens the project itself; Zemax (OpticStudio
  {html.escape(results["versions"]["opticstudio"])}) the <code>.zmx</code> RayCrafter exported from it.
  So a difference may be in the export, in a calculation, or in what a quantity means. Each row is
  the largest difference over every field ({", ".join(labels)}).</p>
{table_html(scored)}
{not_compared_html([entry for entry in rows if not entry["result"]])}
</section>

{strehl_explanation(results)}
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
  {html.escape(when)}, on <code>{html.escape(record["zmx"])}</code> exactly as
  exported ({len(results["zemax_failed_steps"])} failed steps). <code>zmx_export.json</code> ties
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
    results = load_json(path)
    rows = zemax_spread.annotate_rows(verdict_rows(results), zemax_spread.summarise(results))
    rows = linear_mapping.annotate_rows(rows, design_dir.name, results)
    scored = [row for row in rows if row["result"]]
    entry |= {"raycrafter_counts": tally_counts(scored), "raycrafter_rows": verdicts(scored)}
    spread = zemax_spread.parts_for(results, rows)
    if spread:
        entry["zemax_spread"] = spread["landing"]
    if not write:
        return entry
    body = body_html(design_dir, design, results, rows)
    if spread:
        body = zemax_spread.insert_section(body, spread["section"])
    versions = results["versions"]
    meta = [
        f"RayCrafter dev <b>{versions['raycrafter_commit'][:8]}</b>",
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
        .replace("@@TOOLS@@", "RayCrafter (dev)")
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
    write_page((design_dir / "HTML_summary" / "index.html"), page)
    return entry
