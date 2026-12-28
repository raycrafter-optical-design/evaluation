"""The MTF rows whose difference from Zemax is mostly Zemax's own approximation (evaluation #263).

Zemax's FFT MTF takes the direction cosine as linear in the pupil coordinate. RayCrafter uses the
real cosines. Where Zemax's own rays depart from a linear mapping, the RayCrafter minus Zemax MTF
difference follows that departure (r = 0.98 over 58 fields), and forcing RayCrafter onto a
least-squares plane of (L, M) on (px, py) brings most of these rows within the match limit.

Rob's decision (2026-12-06, evaluation #160): a row whose difference is fully explained by a
verified Zemax approximation is a Match, route (c) of the verdicts. Verified means that forcing
RayCrafter onto the shortcut brings the design's largest difference within the match limit
(``FORCED_MAPPING``, kind "closed"). Such a row is tagged "Zemax shortcut" so that it stays visible,
and is not flagged "can be improved". A design whose forced difference is still above the limit
(kind "rim") keeps its Partial and a note that says what the shortcut explains.
RayCrafter is unchanged: it keeps the real cosines, as the more exact of the two. ``failure_causes``
reads the note's phrase as the cause "Zemax's FFT MTF: linear pupil mapping".

What is read from the data: the departure from a linear mapping (``pupil_mapping_residual``) and
the difference, at each field. What is quoted from evaluation #263 (a scratch run that is not kept
in the comparison data): the largest difference before and after RayCrafter is forced onto the
linear mapping (``FORCED_MAPPING``).
"""

from __future__ import annotations

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import DETAIL_MARK, join_notes

ISSUE_URL = "https://github.com/raycrafter-optical-design/evaluation/issues/263"
FLAG = "Zemax shortcut"
# The phrase ``failure_causes`` looks for.
CAUSE_PHRASE = "linear pupil mapping"

# Design -> (largest difference before, after; what remains). Evaluation #263 (section C of #141).
# "closed": the test brings every field within the match limit (``tolerances.MTF.match``), so the
# difference is fully explained, route (c); "rim": a rim cuts the pupil, so it is much smaller but
# not within the limit, and the row stays as the scale S makes it.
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
    # Close to the limit, so checked in a second way: see ``REMOTE_FOCUSING_CONTROLS``.
    "remote_focusing_mirror_0p60mm": {"before": 0.0096, "after": 0.0047, "kind": "closed"},
    "cut_cone_object_point": {"before": 0.0067, "after": 0.0054, "kind": "rim"},
}
# What else was tried, for the note's detail: on most designs, and on one with its own controls.
CONTROLS = "Changing only the pupil weight, or tracing more rays, did not help. "
REMOTE_FOCUSING_CONTROLS = (
    "A constant pupil weight alone, with the real cosines, brings it to 0.0033. A model from "
    "Zemax's own rays, with one linear mapping and a constant weight, gives Zemax's FFT MTF to "
    "0.0004 on all three remote focusing designs; the mapping's slope was fitted, and is 0.995 of "
    "the edge ray's in each. "
)
OWN_CONTROLS = {"remote_focusing_mirror_0p60mm": REMOTE_FOCUSING_CONTROLS}
OUTCOME = {
    "closed": "from {before:.4f} to {after:.4f}, within the match limit",
    "rim": "from {before:.4f} to {after:.4f}, not within the match limit (a rim cuts the pupil)",
}


# The numbers of FORCED_MAPPING are quoted to 4 decimals. A row whose difference today is more than
# that rounding above the "before" that was forced is not the row that was verified (a later
# RayCrafter or Zemax run moved it), so route (c) no longer applies to it.
QUOTED_ROUNDING = 1e-4


def is_explained(design: str, difference: float | None = None) -> bool:
    """Whether the shortcut fully explains the design's MTF rows (route c): forced onto it,
    RayCrafter is within the match limit at every field, and the row's ``difference`` (if given)
    is still the one that was forced (within ``QUOTED_ROUNDING`` of ``before``)."""
    forced = FORCED_MAPPING.get(design)
    if not forced or forced["kind"] != "closed" or forced["after"] > tolerances.MTF.match:
        return False
    return difference is None or difference <= forced["before"] + QUOTED_ROUNDING


def is_target_row(entry: dict) -> bool:
    """Whether a verdict row is an MTF "every field" row that does not match against Zemax's own
    MTF. One that does not match against the exact MTF of Zemax's rays (``exact_unmatched``,
    ``mtf_reference.py``) is not: the shortcut is Zemax's FFT MTF's, not its rays'."""
    label = entry["label"]
    return (
        label.startswith("MTF (")
        and label.endswith(", every field")
        and "cutoff" not in label
        and entry.get("result") in ("partial", "fail")
        and not entry.get("exact_unmatched", False)
    )


def worst_field(fields: list[dict]) -> dict | None:
    """The field with the largest MTF difference from Zemax's FFT MTF, with its residual, of
    those not scored against the exact MTF of Zemax's rays."""
    found = [
        (max(field["mtf"]["tangential"], field["mtf"]["sagittal"]), field)
        for field in fields
        if "tangential" in field.get("mtf", {})
        and "tangential" not in field["mtf"].get("exact", {})
    ]
    return max(found, key=lambda pair: pair[0])[1] if found else None


def note_for(design: str, results: dict, explained: bool | None = None) -> str:
    """The note to add to the design's MTF rows ("" if the design is not one of evaluation #263's,
    or if the difference is now above the one that was forced: the test was of another row).

    The short part gives the cause and the size of Zemax's own departure from a linear mapping;
    the number from #263 is that of the same row set forced onto the linear mapping. ``explained``
    says whether the row is a Match by route (c) (default: ``is_explained(design)``).
    """
    if explained is None:
        explained = is_explained(design)
    forced = FORCED_MAPPING.get(design)
    field = worst_field(results["fields"]) if forced else None
    if forced is None or field is None:
        return ""
    difference = max(field["mtf"]["tangential"], field["mtf"]["sagittal"])
    if difference > forced["before"] + QUOTED_ROUNDING:
        # RayCrafter's MTF has moved since the test of evaluation #263 (raycrafter #558 laid the
        # pupil on the reference sphere, evaluation #260), so its numbers are not of this row.
        return ""
    unit = results["field_unit"]
    residual = field["pupil_mapping_residual"]
    summary = (
        f"Zemax's FFT MTF assumes a {CAUSE_PHRASE}; its own rays depart from it by "
        f"{residual:.4f} at {field['field']:g} {unit} (limit "
        f"{tolerances.PUPIL_MAPPING_UNEVEN:g}) (evaluation #263). "
        f"With RayCrafter forced onto that mapping the largest difference falls "
        f"{OUTCOME[forced['kind']].format(**forced)}"
        + (
            ", so the row is a Match, tagged Zemax shortcut (route c of evaluation #160)"
            if explained
            else ", so the row keeps its verdict"
        )
    )
    residuals = ", ".join(
        f"{f['field']:g} {unit}: {f['pupil_mapping_residual']:.4f}"
        for f in results["fields"]
        if "tangential" in f.get("mtf", {})
    )
    detail = (
        "The FFT MTF takes the direction cosine as linear in the pupil coordinate, and a "
        "constant pupil weight. RayCrafter uses the real cosines. In evaluation #263 the "
        "RayCrafter minus Zemax difference correlates 0.98 with Zemax's own departure from "
        "linear (a plane fit of L, M on px, py) over 58 fields. In a scratch run RayCrafter's "
        "MTF used the least-squares plane instead of the real cosines; the largest difference "
        f"from Zemax's FFT MTF at any field of this design went {forced['before']:.4f} to "
        f"{forced['after']:.4f}. {OWN_CONTROLS.get(design, CONTROLS)}"
        f"Departure of Zemax's rays from linear, by field: {residuals}. "
        "RayCrafter is not changed: it keeps the real cosines. The scratch numbers are quoted "
        "from the issue, not kept in the comparison data."
    )
    return summary + DETAIL_MARK + detail


def annotate_rows(rows: list[dict], design: str, results: dict) -> list[dict]:
    """The verdict rows with, on each MTF "every field" row of one of evaluation #263's designs
    that does not match, a note about the shortcut. Where the shortcut fully explains the design's
    difference (``is_explained``) the row is a Match by route (c): ``route`` "shortcut", the
    ``flag`` "Zemax shortcut", and its ``delta`` is kept. Differences are untouched."""
    if not note_for(design, results):
        return rows
    annotated = []
    for entry in rows:
        if not is_target_row(entry):
            annotated.append(entry)
            continue
        delta = entry.get("delta")
        # a row with no number cannot be shown to be the one that was verified
        explained = isinstance(delta, float) and is_explained(design, delta)
        note = note_for(design, results, explained)
        entry = entry | {"note": join_notes(note, entry["note"])}
        if explained:
            entry |= {"result": "match", "route": "shortcut", "flag": FLAG}
        annotated.append(entry)
    return annotated
