"""The rows of RayCrafter's tolerance builds, one error at a time, against Zemax (raycrafter #257,
stage A).

``from_raycrafter/tolerancing_designs.py`` does the comparing, for its ``DESIGNS``. One row for
each kind of error (the design's own file, decentre, tilt, wedge, gap, centre thickness, focal
length): every field's RMS wavefront of every build of that kind at RayCrafter's refocused
plane, on the site's RMS wavefront rule (``rows.wavefront_row``). One row for the refocus of
every build, on ``tolerances.BEST_FOCUS``. Until Zemax has been run with the step there is one
row, with no verdict, that gives RayCrafter's numbers.
"""

from __future__ import annotations

import math
from typing import Any

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import failed, not_given, row, wavefront_row, with_detail

ISSUE = "raycrafter #257"
KIND_WORDS = {
    "design": "the design as built",
    "decentre_y_mm": "a lens decentred",
    "tilt_x_deg": "a lens tilted",
    "wedge_x_deg": "a lens wedged",
    "gap_mm": "a gap longer or shorter",
    "centre_thickness_mm": "a lens thicker or thinner",
    "focal_length_percent": "a lens's focal length off",
}
REFOCUS = "Tolerancing builds: refocus of each build (where the worst field is least bad)"


def _label(kind: str) -> str:
    return f"Tolerancing builds, {KIND_WORDS.get(kind, kind)}: RMS wavefront per field"


def _missing(files: list[dict[str, Any]]) -> list[str]:
    """The files for which Zemax gave no number somewhere (no curve, or RayCrafter's plane or a
    field's best focus outside Zemax's scan): each is a Fail, not left out."""
    return [
        entry["file"]
        for entry in files
        if "missing" in entry
        or not math.isfinite(entry.get("zemax_refocus_mm", math.nan))
        or not all(
            math.isfinite(value) and value > 0.0 for value in entry["zemax_rms_wavefront_waves"]
        )
    ]


def tolerancing_rows(entry: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The rows of ``results["tolerancing"]``; none for a design that has no such step."""
    if not entry:
        return []
    files = entry["files"]
    if "not_run" in entry:
        worst = max(files, key=lambda each: max(each["rms_wavefront_waves"]))
        travel = max(files, key=lambda each: abs(each["refocus_mm"]))
        return [
            not_given(
                "Tolerancing builds: RMS wavefront per field and refocus",
                with_detail(
                    f"{entry['not_run']} ({len(files)} builds, one error each, {ISSUE}). "
                    f"RayCrafter: largest RMS {max(worst['rms_wavefront_waves']):.4f} waves "
                    f"({worst['file']}), largest refocus {travel['refocus_mm']:+.4f} mm "
                    f"({travel['file']})",
                    "Each build's numbers are in tolerancing/raycrafter_predictions.json, "
                    "written before the run.",
                ),
            )
        ]
    missing = _missing(files)
    if missing:
        return [
            failed(
                "Tolerancing builds: RMS wavefront per field and refocus",
                "none",
                f"Zemax gives no number for {len(missing)} of {len(files)} builds "
                f"({', '.join(missing[:3])}{', ...' if len(missing) > 3 else ''}): see "
                "tolerancing_designs.compare",
            )
        ]
    rows = []
    for kind in KIND_WORDS:
        chosen = [each for each in files if each["kind"] == kind]
        if not chosen:
            continue
        ours = [value for each in chosen for value in each["rms_wavefront_waves"]]
        theirs = [value for each in chosen for value in each["zemax_rms_wavefront_waves"]]
        fields = len(chosen[0]["rms_wavefront_waves"])
        rows.append(
            wavefront_row(
                _label(kind),
                ours,
                theirs,
                with_detail(
                    f"{len(chosen)} builds, {fields} fields each, at RayCrafter's refocused plane "
                    f"({ISSUE})",
                    "Zemax's RWCE is read off its curve through focus (a parabola through the "
                    "five nearest steps); RayCrafter's is evaluate_errors', refocus alone.",
                ),
            )
        )
    differences = [abs(each["zemax_refocus_mm"] - each["refocus_mm"]) for each in files]
    worst = files[max(range(len(files)), key=differences.__getitem__)]
    rows.append(
        row(
            REFOCUS,
            max(differences),
            tolerances.BEST_FOCUS,
            with_detail(
                f"{len(files)} builds; the largest difference is {worst['file']}'s: "
                f"Zemax {worst['zemax_refocus_mm']:+.5f} mm, RayCrafter {worst['refocus_mm']:+.5f} mm",
                "Zemax's is where the largest of its 13 fields' curves (each variance fitted by "
                "a parabola) is least; RayCrafter stops refocusing within 1e-3 mm.",
            ),
        )
    )
    return rows
