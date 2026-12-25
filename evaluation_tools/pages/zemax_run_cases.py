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
    infinite_in_both,
    join_notes,
    number,
    reported_wavefront_note,
    row,
    share_row,
    spot_row,
    wavefront_row,
)

HEIGHTS_AS_DEGREES = "Fields given as heights in mm are taken as degrees (issue 27)"


def nothing_to_compare(name: str, zemax_value: float, ours: float) -> str | None:
    """Why a first-order number cannot be compared as a ratio, or None if it can.

    Zemax writes a large number for infinity (3e9, 1e10), and a pupil at the image is a length
    of nearly zero in both tools, whose ratio means nothing.
    """
    if infinite_in_both(ours, zemax_value):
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
    return [entry | {"note": joined(entry["note"], notes.get(entry["label"]))} for entry in rows]


def joined(note: str, design_note: str | None) -> str:
    """A row's note and the design's own note as sentences, with no doubled full stop where the
    row's note (a tool's message, quoted as it is) already ends in one."""
    if not design_note:
        return note
    return f"{note.removesuffix('.')}. {design_note}" if note else design_note


def grid_distortion_note(field_systems: list[dict]) -> str:
    """Why Optiland's grid distortion, read at Zemax's grid points, still differs from Zemax's.

    Behind a fold Optiland's f-tan distortion differs too, and matches with the fold taken out
    (evaluation #231). Without a fold no difference is left on any design (evaluation #232):
    one would be new, so the note says it is not located. A comparison written before
    ``folded`` was recorded is taken to be folded, as before.
    """
    if any(system.get("folded", True) for system in field_systems):
        return (
            "Behind the fold: Optiland's f-tan distortion differs too, and matches unfolded "
            "(evaluation #231)"
        )
    return "No fold here: the cause of this difference is not located (evaluation #232)"


def grid_points_note(grids: list[dict], cause: str = "") -> str:
    """The grid distortion row's note: what is compared, and the cause of what is left.

    Optiland's own ``GridDistortion`` puts its grid's corner inside Zemax's (linear in angle, to
    +-sqrt(2)/2 of the field), so its own largest is that of a smaller field. The row compares
    Optiland's distortion at Zemax's grid points instead (evaluation #232); its own number is
    given behind "More detail".
    """
    own = ", ".join(
        f"{number(grid['optiland_largest_percent'])} % against Zemax's "
        f"{number(grid['zemax_largest_percent'])} %"
        for grid in grids
    )
    summary = "At Zemax's grid points, corner at the largest field (evaluation #232)"
    if cause:
        summary += f". {cause}"
    detail = (
        f"Optiland's own GridDistortion, not scored, gives {own}: its grid is linear in angle "
        "and its corner lies inside Zemax's, so it reads a smaller field."
    )
    return f"{summary}{DETAIL_MARK}{detail}"


def vendor_file_rows(results: dict) -> list[dict]:
    """A failing row for each vendor lens file Optiland refuses: a black-box lens's file as
    authored, which the rest of the table replaces by a surrogate (``blackbox/compare_zemax.py``).
    """
    rows = []
    for record in results.get("vendor_files", []):
        label = "Import of the vendor's file as authored"
        if not record["in_archive"] and not record.get("is_the_design_file"):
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


def import_refused_rows(results: dict, label: str) -> list[dict]:
    """One failing row, called ``label``, with a tool's message where it refuses the file it is
    compared on, the file as authored; none otherwise.

    It is one Fail however much could have been compared: rows for what was never computed would
    count a single refusal many times (evaluation #225).
    """
    if results.get("import_refused"):
        return [failed(label, "refused", results["import_refused"])]
    return []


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
    rows = []
    for key, label, tolerance, reference, of_what in (
        (
            "opd",
            "OPD of every ray",
            tolerances.OPD_PER_RAY,
            "zemax_opd_rms_waves",
            "Zemax's RMS OPD",
        ),
        (
            "zernike",
            "Zernike coefficients",
            tolerances.ZERNIKE,
            "zemax_largest_zernike_waves",
            "Zemax's largest term",
        ),
    ):
        references = [afocal.get(reference, 0.0)]
        rows += [
            share_row(
                f"Afocal: {label}, afocal=True as it comes",
                [afocal[f"{key}_worst_difference_waves"]],
                references,
                tolerance,
                of_what,
                "The sign is opposite to Zemax's (issue 29)",
            ),
            share_row(
                f"Afocal: {label}, sign turned",
                [afocal[f"{key}_sign_turned_worst_difference_waves"]],
                references,
                tolerance,
                of_what,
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
    if sweep.get("seidel_unavailable"):  # a black box: RayCrafter says why not
        rows.append(
            seidel_refusal_row(sweep["seidel_unavailable"], sweep.get("zemax_seidel_warning"))
        )
    return rows


def seidel_refusal_row(message: str, zemax_warning: str | None) -> dict:
    """RayCrafter's refusal of Seidel sums: a Fail, unless Zemax's own table warns that a
    surface it cannot handle may invalidate it. Then there is nothing to compare with, and the
    row has no verdict (review of #139: on a black box Zemax's table gives the box astigmatism
    and nothing else). RayCrafter's Seidel sums are not scored on any other page."""
    if not zemax_warning:
        return failed("Seidel coefficients", "none", message)
    return {
        "label": "Seidel coefficients",
        "difference": "not comparable",
        "tolerance": "",
        "note": f"RayCrafter: {message}. Zemax's own table warns: {zemax_warning}",
        "result": None,
    }


def wavefront_map_rows(sweep: dict) -> list[dict]:
    """RMS wavefront at every field against Zemax's Wavefront Map, for a design where
    RayCrafter gives no PSF or Strehl ratio (an output far from focus, raycrafter #218) and
    Zemax made none either: the wavefront is all there is to compare, and the PSF's refusal
    is said.

    A row only where ``compare_raycrafter`` recorded it (``psf_declined_rms_given``). Fields
    where Zemax's rays are all stopped have no map and are left out. A field whose map is too
    coarse for its own RMS (``wavefront_map_nodes``) is compared node by node
    (``node_by_node_row``); the others by RMS.
    """
    if "psf_declined_rms_given" not in sweep:
        return []
    unit = sweep["field_unit"]
    mapped = [field for field in sweep["fields"] if "rms_wavefront_map_waves" in field]
    coarse = [field for field in mapped if "node_by_node" in field["rms_wavefront_map_waves"]]
    fine = [field for field in mapped if field not in coarse]
    rows = []
    if coarse:
        rows.append(node_by_node_row(coarse, unit, sweep["psf_declined_rms_given"]))
    if fine:
        rows.append(rms_map_row(fine, unit, sweep["psf_declined_rms_given"]))
    return rows


def _fields_text(fields: list[dict], unit: str) -> str:
    return ", ".join(f"{field[f'field_{unit}']:g}" for field in fields) + f" {unit}"


def rms_map_row(mapped: list[dict], unit: str, declined: str) -> dict:
    """RMS wavefront against the RMS of Zemax's Wavefront Map at the ``mapped`` fields."""
    pairs = [field["rms_wavefront_map_waves"] for field in mapped]
    note = join_notes(
        "RayCrafter gives the RMS wavefront but no PSF or Strehl ratio, and Zemax made neither, "
        f"so the RMS is compared with Zemax's Wavefront Map at {_fields_text(mapped, unit)}"
        f"{DETAIL_MARK}Why RayCrafter gives no PSF: {declined}",
        WAVEFRONT_MAP_PLANE_NOTE,
        reported_wavefront_note(pairs, [f"{field[f'field_{unit}']:g} {unit}" for field in mapped]),
    )
    return wavefront_row(
        "RMS wavefront against Zemax's Wavefront Map, every field",
        [pair["raycrafter"] for pair in pairs],
        [pair["zemax"] for pair in pairs],
        note,
    )


def _span(values: list[float], form: str) -> str:
    """``values`` as "a to b", or as one number if they are all the same."""
    low, high = min(values), max(values)
    return (
        format(low, form)
        if format(low, form) == format(high, form)
        else (f"{low:{form}} to {high:{form}}")
    )


def node_by_node_row(coarse: list[dict], unit: str, declined: str) -> dict:
    """The wavefront against Zemax's Wavefront Map node by node, where the map is too coarse
    for its own RMS to be compared (``wavefront_map_nodes``): RayCrafter traced at Zemax's
    nodes, the RMS of the difference after the same piston and tilt, against the per-ray phase
    tolerance (the nodes are rays, as in the per-ray OPD rows)."""
    nodes = [field["rms_wavefront_map_waves"]["node_by_node"] for field in coarse]
    pairs = [field["rms_wavefront_map_waves"] for field in coarse]
    differences = [node["rms_difference_waves"] for node in nodes]
    missing = sum(node["nodes_missing_in_raycrafter"] for node in nodes)
    worst = largest([node["worst_node_waves"] for node in nodes])
    zemax_rms = ", ".join(f"{pair['zemax']:.4g}" for pair in pairs)
    own_map = ", ".join(f"{pair['raycrafter']:.4g}" for pair in pairs)
    step = ", ".join(f"{node['median_step_waves']:.3g}" for node in nodes)
    spacing = ", ".join(f"{node['x_spacing']:.4f}" for node in nodes)
    summary = (
        "RayCrafter traced at the nodes of Zemax's 64 x 64 Wavefront Map, the RMS of the "
        f"difference after the same piston and tilt: {_span(differences, '.2g')} waves at "
        f"{_fields_text(coarse, unit)} (worst node {worst:.2g}), on wavefronts of "
        f"{_span([pair['zemax'] for pair in pairs], '.3g')} waves rms. The map steps by half a "
        "wave or more between nodes, so its own RMS is undersampled (raycrafter #235)"
    )
    detail = (
        f"{DETAIL_MARK}Rule: the median step between neighbouring lit nodes is half a wave or "
        "more (the sampling limit for a phase); every other map is under 0.2. The RMS of "
        f"Zemax's map and of RayCrafter's own map (65 rays across), not scored: {zemax_rms} "
        f"and {own_map} waves; median step (waves): {step}. Zemax's nodes are evenly spaced in "
        "entrance-pupil fractions, 1/31 along y and an x spacing set by the exit pupil's "
        "shape; that x spacing is fitted, one number a field (in units of 1/31: "
        f"{spacing}). On twinkle_collection it is fixed to about 1e-6 (1e-5 off raises the "
        "difference tenfold), agrees with the exit pupil's aspect ratio from RayCrafter's "
        "marginal rays to 0.1 % at 4 to 8 deg (not at 10, where the chief ray is blocked), "
        "and a 0.05-wave error added to RayCrafter's phase survives the fit (97 % or more), "
        "so the fit cannot hide a difference (log, review of round 10). Zemax's map is minus "
        f"RayCrafter's phase, as its per-ray OPD is. Why RayCrafter gives no PSF: {declined}"
    )
    if missing:
        summary += f"; RayCrafter has no number at {missing} of Zemax's nodes"
    return row(
        "Wavefront against Zemax's Wavefront Map, node by node, every field",
        largest(differences),
        tolerances.OPD_PER_RAY,
        join_notes(summary, detail),
    )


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


def apodization_ignored_note(field_systems: list[dict]) -> str:
    """The cause of the RMS spot rows where Zemax's file has a Gaussian beam and Optiland's system,
    read from the file, has none (its reader ignores GFAC); else empty."""
    if any(s.get("zemax_apodized") and not s.get("optiland_apodized") for s in field_systems):
        return (
            "Zemax weights each ray by the file's Gaussian beam (GFAC); Optiland's reader ignores "
            "it and lights the pupil evenly (issue 46)"
        )
    return ""
