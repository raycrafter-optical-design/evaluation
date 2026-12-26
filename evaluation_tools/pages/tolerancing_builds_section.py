"""The rows of stage B of the tolerancing comparison (raycrafter #257): whole builds and builds
met on a return pass (``from_raycrafter/tolerancing_builds.py``), and Zemax's own sensitivity
table (``from_raycrafter/tolerancing_sensitivity.py``).

No tolerance is new. RMS wavefront is on ``RMS_WAVEFRONT`` and the refocus on ``BEST_FOCUS``, as in
stage A (``tolerancing_section``): the same quantities of other files. Chief rays are on
``RAY_POSITION``: the same ray through the same surfaces. What Zemax's best gap would gain over the
gap RayCrafter shims to is on ``RMS_WAVEFRONT``: near a least value the gap itself is loosely
fixed, and only what it costs matters. Zemax's sensitivity table is on ``RMS_WAVEFRONT`` too.

Until Zemax has been run with a step there is one row for it, with no verdict.
"""

from __future__ import annotations

import math
from typing import Any

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import failed, not_given, row, wavefront_row, with_detail
from evaluation_tools.pages.tolerancing_section import FIELD_CHECK_LIMIT, ISSUE, missing_files

BUILDS = "Tolerancing, whole builds"
KIND_LABELS = {
    "design": f"{BUILDS}, the design as built: RMS wavefront per field",
    "single": "Tolerancing on a folded return path, one error at a time: RMS wavefront per field",
    "together": "Tolerancing on a folded return path, every error at once: RMS wavefront per field",
    "monte_carlo": "Tolerancing Monte Carlo, build by build: RMS wavefront per field",
    "shim": "Tolerancing builds with a gap shimmed: RMS wavefront per field",
}
CHIEF_RAYS = f"{BUILDS}: chief ray of every field at the image"
CHIEF_RAYS_SOURCE = f"{CHIEF_RAYS}, the source misplaced too"
REFOCUS = f"{BUILDS}: refocus of each build"
SHIM = "Tolerancing, the shimmed gap: RMS wavefront that Zemax's best gap would gain"
SENSITIVITY = "Tolerancing, Zemax's own sensitivity table: RMS wavefront on the axis"
OPERAND_WORDS = {
    "TEDX": "lens decentred in x",
    "TEDY": "lens decentred in y",
    "TETX": "lens tilted about x",
    "TETY": "lens tilted about y",
    "TSTX": "back surface tilted about x",
    "TSTY": "back surface tilted about y",
    "TTHI": "thickness",
}


def _name(entry: dict[str, Any]) -> str:
    """A build's file without its folder and ending."""
    return entry["file"].rsplit("/", 1)[-1].removesuffix(".zmx")


def _worst_field(entry: dict[str, Any], key: str) -> float:
    return max(entry[key])


def percentiles_text(files: list[dict[str, Any]]) -> str:
    """The 10th, 50th and 90th percentiles over the builds of the largest RMS of any field, from
    RayCrafter's numbers and from Zemax's."""
    from evaluation_tools.from_raycrafter.tolerancing_builds import worst_rms_percentiles

    ours = worst_rms_percentiles(files, "rms_wavefront_waves")
    theirs = worst_rms_percentiles(files, "zemax_rms_wavefront_waves")
    shown = "; ".join(f"{a:.4f} and {b:.4f}" for a, b in zip(ours, theirs, strict=True))
    return (
        "The largest RMS of any field, 10th, 50th and 90th percentiles over the builds, "
        f"RayCrafter and Zemax: {shown} waves."
    )


def builds_rows(entry: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The rows of ``results["tolerancing_builds"]``; none for a design without the step."""
    if not entry:
        return []
    files = entry["files"]
    everything = f"{BUILDS}: RMS wavefront, refocus and chief rays"
    if "not_run" in entry:
        worst = max(files, key=lambda each: _worst_field(each, "rms_wavefront_waves"))
        return [
            not_given(
                everything,
                with_detail(
                    f"{entry['not_run']} ({len(files)} files, {ISSUE}). RayCrafter's largest RMS "
                    f"is {_worst_field(worst, 'rms_wavefront_waves'):.4f} waves ({_name(worst)})",
                    "Each build's numbers are in tolerancing_builds/raycrafter_predictions.json, "
                    "written before the run.",
                ),
            )
        ]

    check = entry["field_check"]
    off = check.get("largest_relative_difference", math.nan)
    if "missing" in check or not off <= FIELD_CHECK_LIMIT:
        reason = check.get("missing", f"chief rays at the largest angle off by {off:.2g}")
        return [
            failed(
                everything,
                "none",
                f"Zemax's field points are not shown to be RayCrafter's: {reason}, a fault in the "
                f"request ({ISSUE})",
            )
        ]

    rows = []
    missing = missing_files(files)
    if missing:  # a Fail of its own; the other builds are still compared
        rows.append(
            failed(
                everything,
                "none",
                f"Zemax gives no number for {len(missing)} of {len(files)} files "
                f"({', '.join(missing[:3])}{', ...' if len(missing) > 3 else ''}): see run.log",
            )
        )
        files = [each for each in files if each["file"] not in missing]
        if not files:
            return rows

    for kind, label in KIND_LABELS.items():
        chosen = [each for each in files if each["kind"] == kind]
        if not chosen:
            continue
        counted = f"{len(chosen)} file{'s' if len(chosen) > 1 else ''}"
        fields = len(chosen[0]["rms_wavefront_waves"])
        rows.append(
            wavefront_row(
                label,
                [value for each in chosen for value in each["rms_wavefront_waves"]],
                [value for each in chosen for value in each["zemax_rms_wavefront_waves"]],
                with_detail(
                    f"{counted}, {fields} fields each, at RayCrafter's refocused plane ({ISSUE})",
                    percentiles_text(files) if kind == "monte_carlo" else "",
                ),
            )
        )
    source = "chief_ray_difference_source_as_one_body_mm"  # only where the source has an error
    for label, chosen in (
        (CHIEF_RAYS, [each for each in files if source not in each]),
        (CHIEF_RAYS_SOURCE, [each for each in files if source in each]),
    ):
        if chosen:
            rows.append(_chief_ray_row(label, chosen))
    rows.append(_refocus_row(files, entry["moved_since_prediction"]))
    rows += [_shim_row(each) for each in entry["shims"]]
    return rows


def _chief_ray_row(label: str, files: list[dict[str, Any]]) -> dict[str, Any]:
    worst = max(files, key=lambda each: each["chief_ray_difference_mm"])
    moved = max(files, key=lambda each: math.hypot(*each["axis_chief_ray_mm"]))
    source = ""
    if label == CHIEF_RAYS_SOURCE:
        left = max(each["chief_ray_difference_source_as_one_body_mm"] for each in files)
        source = (
            ". RayCrafter adds a source's tilt to each field's x and y angles; Zemax turns the "
            f"source as one body, and with that allowed for {left:.2g} mm is left ({ISSUE})"
        )
    return row(
        label,
        worst["chief_ray_difference_mm"],
        tolerances.RAY_POSITION,
        with_detail(
            f"{len(files)} files; the largest difference is {_name(worst)}'s. The errors move the "
            f"ray on the axis by up to {math.hypot(*moved['axis_chief_ray_mm']):.3f} mm "
            f"({_name(moved)}){source}",
            "Each at the plane where Zemax's Quick Focus left the image. A wrong sign, or a turn "
            "about another point, shows here first.",
        ),
    )


def _refocus_row(files: list[dict[str, Any]], moved: dict[str, float]) -> dict[str, Any]:
    def difference(each: dict[str, Any]) -> float:
        return abs(each["zemax_refocus_mm"] - each["refocus_fine_mm"])

    worst = max(files, key=difference)
    return row(
        REFOCUS,
        difference(worst),
        tolerances.BEST_FOCUS,
        with_detail(
            f"{len(files)} files; the largest difference is {_name(worst)}'s: Zemax "
            f"{worst['zemax_refocus_mm']:+.5f} mm, RayCrafter {worst['refocus_fine_mm']:+.5f} mm",
            "Where the worst field is least bad, along the light: on Zemax's curves through "
            "focus, and RayCrafter's own refocus run on to 1e-5 mm, as it stops at 1e-3 mm. "
            "RayCrafter's numbers are within "
            f"{moved['refocus_fine_mm']:.1g} mm (refocus) and {moved['rms_wavefront_waves']:.1g} "
            "waves (RMS) of those written down before the Zemax run.",
        ),
    )


def _shim_row(shim: dict[str, Any]) -> dict[str, Any]:
    label = f"{SHIM} ({shim['build'].replace('_', ' ')})"
    if "missing" in shim:
        return failed(label, "none", shim["missing"])
    return row(
        label,
        shim["rms_waves"] - shim["zemax_best_rms_waves"],
        tolerances.RMS_WAVEFRONT,
        with_detail(
            f"RayCrafter changes the gap by {shim['gap_change_mm']:+.4f} mm; on Zemax's numbers "
            f"the best is {shim['zemax_best_gap_change_mm']:+.4f} mm",
            f"The RMS of all fields' mean variance is {shim['rms_waves']:.5f} waves at "
            f"RayCrafter's gap and {shim['zemax_best_rms_waves']:.5f} at the best: a parabola "
            "through Zemax's three files, the gap at RayCrafter's value and to either side.",
        ),
    )


def sensitivity_rows(entry: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The rows of ``results["tolerancing_sensitivity"]``: one for the nominal design and one for
    each operand; none for a design without the step."""
    if not entry:
        return []
    if "not_run" in entry:
        return [
            not_given(
                SENSITIVITY,
                f"{entry['not_run']} ({ISSUE}). RayCrafter's numbers for its "
                f"{len(entry['operands'])} operands are in "
                "zemax_tolerancer/raycrafter_predictions.json",
            )
        ]
    if "missing" in entry:
        return [failed(SENSITIVITY, "none", f"{entry['missing']} ({ISSUE})")]
    rows = [
        wavefront_row(f"{SENSITIVITY}, the design", [entry["nominal"]], [entry["zemax_nominal"]])
    ]
    for operand in entry["operands"]:
        kind, size = operand["type"], operand["size"]
        unit = "deg" if kind.startswith(("TET", "TST")) else "mm"
        ours = [operand["rms_at_min"], operand["rms_at_max"]]
        theirs = [operand["zemax_rms_at_min"], operand["zemax_rms_at_max"]]
        note = f"RayCrafter {ours[1]:.5f}, Zemax {theirs[1]:.5f} waves at +{size:g} {unit}"
        detail = ""
        if "rms_at_max_about_middle" in operand:
            note += "; the lens turned about its front vertex, as Zemax does"
            detail = (
                "RayCrafter turns a lens about the middle of its thickness, which gives "
                f"{operand['rms_at_max_about_middle']:.5f} waves; the middle's own move is added "
                "here as a decentre."
            )
        rows.append(
            wavefront_row(
                f"{SENSITIVITY}, {OPERAND_WORDS[kind]} by ±{size:g} {unit} ({kind})",
                ours,
                theirs,
                with_detail(note, detail),
            )
        )
    return rows
