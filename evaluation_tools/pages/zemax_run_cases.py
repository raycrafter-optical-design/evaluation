"""Verdict rows against our own Zemax run for the cases only some designs have.

A tool that refuses an analysis, a design with no scan against field, an afocal image space,
focus scans field by field, and first-order numbers that cannot be compared as a ratio.
"""

from __future__ import annotations

import math

from evaluation_tools.differences import largest
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    WAVEFRONT_MAP_PLANE_NOTE,
    failed,
    join_notes,
    largest_of,
    number,
    reported_wavefront_note,
    row,
    spot_row,
    wavefront_row,
)

HEIGHTS_AS_DEGREES = "Fields given as heights in mm are taken as degrees (issue 27)"


def nothing_to_compare(name: str, zemax_value: float, ours: float) -> str | None:
    """Why a first-order number cannot be compared as a ratio, or None if it can.

    Zemax writes a large number for infinity (3e9, 1e10), and a pupil at the image is a length
    of nearly zero in both tools, whose ratio means nothing.
    """
    if abs(zemax_value) > tolerances.ZEMAX_INFINITY and math.isinf(ours):
        return "The exit pupil is at infinity in both"
    nearly_zero = max(abs(zemax_value), abs(ours)) < tolerances.PUPIL_AT_IMAGE_MM
    if name == "exit_pupil_position_mm" and nearly_zero:
        return "Both put the exit pupil within 1 µm of the image"
    return None


def with_notes(rows: list[dict], notes: dict[str, str]) -> list[dict]:
    """The rows, with a design's own note (``design.json``, by row label) added to some.

    A label that no row has is an error, so that a note cannot silently go missing.
    """
    unknown = set(notes) - {entry["label"] for entry in rows}
    if unknown:
        raise ValueError(f"design.json has notes for rows that do not exist: {sorted(unknown)}")
    return [
        entry | {"note": ". ".join(filter(None, [entry["note"], notes.get(entry["label"])]))}
        for entry in rows
    ]


def grid_distortion_note(field_systems: list[dict]) -> str:
    """Why Optiland's grid distortion differs from Zemax's, where its f-tan curve need not.

    Issue 24 (global axes read after a fold) explains it only where the light meets a mirror. A
    comparison written before ``folded`` was recorded is taken to be folded, as before.
    """
    if any(system.get("folded", True) for system in field_systems):
        return "After a fold, x is read in global axes (issue 24)"
    return (
        "No fold here, so not issue 24. Optiland's f-tan distortion of the same rays is the row "
        "above; the cause of this difference is not located"
    )


def vendor_file_rows(results: dict) -> list[dict]:
    """A failing row for each vendor lens file Optiland refuses: a black-box lens's file as
    authored, which the rest of the table replaces by a surrogate (``blackbox/compare_zemax.py``).
    """
    rows = []
    for record in results.get("vendor_files", []):
        label = "Import of the vendor's file as authored"
        if not record["in_archive"]:
            label += f" ({record['file']}, the vendor's loose download)"
        if "not_checked" in record:
            note = (
                f"Not checked on this run: {record['not_checked']}. Optiland has no black-box "
                "surface, so every row below is of the surrogate, not of this file"
            )
            rows.append(failed(label, "not checked", note))
        elif "refused" in record:
            note = (
                f"{record['refused']}. Optiland has no black-box surface, so every row below is "
                "of the surrogate, not of this file"
            )
            rows.append(failed(label, "refused", note))
        else:
            rows.append(
                failed(label, "loaded", "Loaded without the box it cannot trace: not compared")
            )
    return rows


def refused_wavefront_rows(field_systems: list[dict]) -> list[dict]:
    """A failing row where Optiland's default wavefront reference refuses a system."""
    refused = [s for s in field_systems if "wavefront_default_refused" in s]
    if not refused:
        return []
    on_axis = refused[0]["fields"][0]
    note = (
        f"{refused[0]['wavefront_default_refused']} The wavefront, PSF and MTF rows below are "
        f"with strategy='{refused[0]['wavefront_strategy']}', and OPD and Zernikes without "
        "piston and tilt"
    )
    if "opd_worst_difference_waves" in on_axis:
        note += f"; on the axis the OPD is then {number(on_axis['opd_worst_difference_waves'])}"
        note += " waves from Zemax's"
    return [failed("Wavefront, PSF and MTF as they come", "refused", note)]


def unscanned_field_rows(field_systems: list[dict]) -> list[dict]:
    """RMS spot and wavefront field by field, for systems Zemax was not asked to scan."""
    fields = [f for s in field_systems if "scan" not in s for f in s["fields"]]
    if not fields:
        return []
    rows = [
        spot_row(
            "RMS spot of every field, from Optiland's rays",
            [field["rms_spot_optiland_mm"] for field in fields],
            [field["zemax_rms_spot_operand_mm"] for field in fields],
            "With the pupil averaging Zemax uses (Gaussian quadrature)",
        )
    ]
    if any("rms_wavefront_optiland_opd_waves" in field for field in fields):
        rows.append(
            wavefront_row(
                "RMS wavefront of every field, from Optiland's OPD",
                [field["rms_wavefront_optiland_opd_waves"] for field in fields],
                [field["rms_wavefront_zemax_waves"] for field in fields],
                "Piston and tilt removed, as Zemax does",
            )
        )
    return rows


def field_focus_rows(fields: list[dict]) -> list[dict]:
    """RMS spot through focus and best focus, for fields Zemax was asked to scan through focus."""
    scans = [field["through_focus"] for field in fields if "through_focus" in field]
    if not scans:
        return []
    return [
        row(
            "RMS spot through focus, every field",
            100 * largest(scan["rms_worst_relative_difference"] for scan in scans),
            tolerances.RMS_SPOT,
        ),
        row(
            "Best focus, every field",
            largest(
                abs(scan["best_focus_optiland_mm"] - scan["best_focus_zemax_mm"]) for scan in scans
            ),
            tolerances.BEST_FOCUS,
        ),
    ]


def afocal_rows(afocal: dict) -> list[dict]:
    """Optiland's plane-reference wavefront against Zemax's afocal image space."""
    results = [afocal]
    rows = []
    for key, label in (("opd", "OPD of every ray"), ("zernike", "Zernike coefficients")):
        rows += [
            row(
                f"Afocal: {label}, afocal=True as it comes",
                largest_of(results, f"{key}_worst_difference_waves"),
                tolerances.WAVES,
                "The sign is opposite to Zemax's (issue 29)",
            ),
            row(
                f"Afocal: {label}, sign turned",
                largest_of(results, f"{key}_sign_turned_worst_difference_waves"),
                tolerances.WAVES,
            ),
        ]
    rows.append(
        wavefront_row(
            "Afocal: RMS wavefront, from Optiland's OPD",
            [afocal["rms_wavefront_optiland_waves"]],
            [afocal["rms_wavefront_zemax_waves"]],
            "Piston and tilt removed",
        )
    )
    return rows


def raycrafter_refusal_rows(sweep: dict) -> list[dict]:
    """A failing row for each thing Zemax gives and RayCrafter says it cannot."""
    rows = []
    if "wavefront_unavailable" in sweep:
        rows.append(failed("Wavefront, PSF and Strehl", "none", sweep["wavefront_unavailable"]))
    if "field_curvature_unavailable" in sweep:
        rows.append(failed("Field curvature", "none", sweep["field_curvature_unavailable"]))
    return rows


def wavefront_map_rows(sweep: dict) -> list[dict]:
    """RMS wavefront at every field against the RMS of Zemax's Wavefront Map, for a design where
    RayCrafter gives no PSF or Strehl ratio (an output far from focus, raycrafter #218) and
    Zemax made none either: the RMS is all there is to compare, and the PSF's refusal is said.

    A row only where ``compare_raycrafter`` recorded it (``psf_declined_rms_given``). Fields
    where Zemax's rays are all stopped have no map and are left out.
    """
    if "psf_declined_rms_given" not in sweep:
        return []
    unit = sweep["field_unit"]
    mapped = [field for field in sweep["fields"] if "rms_wavefront_map_waves" in field]
    if not mapped:
        return []
    pairs = [field["rms_wavefront_map_waves"] for field in mapped]
    note = join_notes(
        "RayCrafter gives the RMS wavefront but no PSF or Strehl ratio, and Zemax made neither, "
        "so the RMS is compared with Zemax's Wavefront Map at "
        + ", ".join(f"{field[f'field_{unit}']:g}" for field in mapped)
        + f" {unit}"
        f"{DETAIL_MARK}Why RayCrafter gives no PSF: {sweep['psf_declined_rms_given']}",
        WAVEFRONT_MAP_PLANE_NOTE,
        reported_wavefront_note(pairs, [f"{field[f'field_{unit}']:g} {unit}" for field in mapped]),
    )
    return [
        wavefront_row(
            "RMS wavefront against Zemax's Wavefront Map, every field",
            [pair["raycrafter"] for pair in pairs],
            [pair["zemax"] for pair in pairs],
            note,
        )
    ]


def note_listing_angles(rows: list[dict], angles: list[dict]) -> None:
    """Say on the RMS rows of a galvo scan where Zemax's numbers come from, if they come from
    its Spot Diagram and Wavefront Map at each angle (``compare_raycrafter.with_apertures``).

    Those count only the light through the apertures, as RayCrafter does, where Zemax's RMS
    operands count stopped rays too; but Zemax makes them only at the detailed angles, so the
    others are left out of these rows, and the note says how many.
    """
    listed = [angle for angle in angles if angle.get("zemax_from_listings")]
    if not listed:
        return
    for key, word in (("rms_spot_mm", "RMS spot"), ("rms_wavefront_waves", "RMS wavefront")):
        compared = sum(not math.isnan(angle[key]["zemax"]) for angle in angles)
        source = (
            "Spot Diagram" if key == "rms_spot_mm" else "Wavefront Map (piston and tilt removed)"
        )
        wavefront_notes = []
        if key == "rms_wavefront_waves":
            shown = [angle for angle in listed if not math.isnan(angle[key]["zemax"])]
            wavefront_notes = [
                WAVEFRONT_MAP_PLANE_NOTE,
                reported_wavefront_note(
                    [angle[key] for angle in shown],
                    [f"{angle['galvo_angle_deg']:g} deg" for angle in shown],
                ),
            ]
        note = join_notes(
            f"Zemax's {source} at each angle, where its apertures stop rays: it counts only "
            "the light that gets through, as RayCrafter does, which its RMS operand does not "
            f"(evaluation #70). Compared at {compared} of {len(angles)} angles: Zemax makes it "
            "only at the detailed ones",
            *wavefront_notes,
        )
        for verdict in rows:
            if verdict["label"].endswith(f": {word}"):
                verdict["note"] = join_notes(verdict["note"], note)
