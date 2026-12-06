"""The MTF rows whose difference from Zemax is mostly Zemax's own approximation (evaluation #141).

Zemax's FFT MTF takes the direction cosine as linear in the pupil coordinate. RayCrafter uses the
real cosines. Where Zemax's own rays depart from a linear mapping, the RayCrafter minus Zemax MTF
difference follows that departure (r = 0.98 over 58 fields), and forcing RayCrafter onto a
least-squares plane of (L, M) on (px, py) brings most of these rows within the match limit.

Rob's decision (2026-12-06): RayCrafter, the verdicts and the thresholds do not change. These rows
stay Partial; this module only adds a highlighted note to them, which ``failure_causes`` reads as
the cause "Zemax's FFT MTF: linear pupil mapping".

What is read from the data: the departure from a linear mapping (``pupil_mapping_residual``) and
the difference, at each field. What is quoted from evaluation #141 (a scratch run that is not kept
in the comparison data): the largest difference before and after RayCrafter is forced onto the
linear mapping (``FORCED_MAPPING``).
"""

from __future__ import annotations

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import DETAIL_MARK, join_notes

ISSUE_URL = "https://github.com/raycrafter-optical-design/evaluation/issues/141"
FLAG = "Zemax's FFT approximation, not a pass"
# The phrase ``failure_causes`` looks for.
CAUSE_PHRASE = "linear pupil mapping"

# Design -> (largest difference before, after; what remains). Evaluation #141, section C.
# "closed": the test brings every field within the match limit; "rim": a rim cuts the pupil, so it
# is much smaller but still Partial; "null": the field with the largest difference is a sampling
# artefact at an MTF null, the others are as the test says (before, after at the other fields).
FORCED_MAPPING: dict[str, dict] = {
    "100mm_TL_asphere_obj_at_infinity": {"before": 0.0147, "after": 0.0039, "kind": "closed"},
    "250mm_TL_achro_obj_at_infinity": {"before": 0.0078, "after": 0.0038, "kind": "closed"},
    "asphere_AL2550G": {"before": 0.0083, "after": 0.0029, "kind": "closed"},
    "evaluation_plane_stop_behind": {"before": 0.0056, "after": 0.0023, "kind": "closed"},
    "keplerian_telescope": {"before": 0.0057, "after": 0.0022, "kind": "closed"},
    "fold_one_away": {"before": 0.0101, "after": 0.0039, "kind": "closed"},
    "fold_one_up": {"before": 0.0101, "after": 0.0039, "kind": "closed"},
    "fold_out_of_plane": {"before": 0.0101, "after": 0.0039, "kind": "closed"},
    "fold_periscope": {"before": 0.0101, "after": 0.0039, "kind": "closed"},
    "fold_clipping_mirror": {"before": 0.0156, "after": 0.0069, "kind": "rim"},
    "fold_periscope_clipping_mirror": {"before": 0.0156, "after": 0.0069, "kind": "rim"},
    "cut_cone_object_point": {"before": 0.0067, "after": 0.0054, "kind": "rim"},
    "finite_object_distortion": {"before": 0.0097, "after": 0.0040, "kind": "null"},
}
OUTCOME = {
    "closed": "from {before:.4f} to {after:.4f}, so it would match",
    "rim": "from {before:.4f} to {after:.4f}, still Partial (a rim cuts the pupil)",
    "null": (
        "at the other fields from {before:.4f} to {after:.4f} (4 mm: sampling at an MTF null)"
    ),
}


def is_target_row(entry: dict) -> bool:
    """Whether a verdict row is an MTF "every field" row that does not match."""
    label = entry["label"]
    return (
        label.startswith("MTF (")
        and label.endswith(", every field")
        and "cutoff" not in label
        and entry.get("result") in ("partial", "fail")
    )


def worst_field(fields: list[dict]) -> dict | None:
    """The field with the largest MTF difference from Zemax's FFT MTF, with its residual."""
    found = [
        (max(field["mtf"]["tangential"], field["mtf"]["sagittal"]), field)
        for field in fields
        if "tangential" in field.get("mtf", {})
    ]
    return max(found, key=lambda pair: pair[0])[1] if found else None


def note_for(design: str, results: dict) -> str:
    """The note to add to the design's MTF rows ("" if the design is not one of evaluation #141's).

    The short part gives the cause and the size of Zemax's own departure from a linear mapping;
    the number from #141 is that of the same row set forced onto the linear mapping.
    """
    forced = FORCED_MAPPING.get(design)
    field = worst_field(results["fields"]) if forced else None
    if forced is None or field is None:
        return ""
    unit = results["field_unit"]
    residual = field["pupil_mapping_residual"]
    summary = (
        f"Zemax's FFT MTF assumes a {CAUSE_PHRASE}; its own rays depart from it by "
        f"{residual:.4f} at {field['field']:g} {unit} (limit "
        f"{tolerances.PUPIL_MAPPING_UNEVEN:g}) (evaluation #141). "
        f"With RayCrafter forced onto that mapping the largest difference falls "
        f"{OUTCOME[forced['kind']].format(**forced)}. "
        "RayCrafter and the verdict are unchanged"
    )
    residuals = ", ".join(
        f"{f['field']:g} {unit}: {f['pupil_mapping_residual']:.4f}"
        for f in results["fields"]
        if "tangential" in f.get("mtf", {})
    )
    detail = (
        "The FFT MTF takes the direction cosine as linear in the pupil coordinate, and a "
        "constant pupil weight. RayCrafter uses the real cosines. In evaluation #141 the "
        "RayCrafter minus Zemax difference correlates 0.98 with Zemax's own departure from "
        "linear (a plane fit of L, M on px, py) over 58 fields. In a scratch run RayCrafter's "
        "MTF used the least-squares plane instead of the real cosines; the largest difference "
        f"from Zemax's FFT MTF at any field of this design went {forced['before']:.4f} to "
        f"{forced['after']:.4f}. Changing only the pupil weight, or tracing more rays, did not "
        f"help. Departure of Zemax's rays from linear, by field: {residuals}. "
        "No tolerance or verdict was changed and RayCrafter was not changed; the scratch "
        "numbers are quoted from the issue, not kept in the comparison data."
    )
    return summary + DETAIL_MARK + detail


def annotate_rows(rows: list[dict], design: str, results: dict) -> list[dict]:
    """The verdict rows with, on each MTF "every field" row of one of evaluation #141's designs
    that does not match, a highlighted note (``flag``). Verdicts and differences are untouched."""
    note = note_for(design, results)
    if not note:
        return rows
    return [
        entry | {"note": join_notes(note, entry["note"]), "flag": FLAG}
        if is_target_row(entry)
        else entry
        for entry in rows
    ]
