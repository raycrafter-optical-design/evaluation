"""The rows of a verdict table against our own Zemax run: what one holds, and how it is judged."""

from __future__ import annotations

import html
import math
import re

import numpy as np

from evaluation_tools.differences import (
    largest,
    missing_in_tool,
    paired_values,
    worst_absolute,
    worst_relative_percent,
)
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.row_links import row_anchor
from evaluation_tools.pages.tolerances import Tolerance

# How bad each status is, to take the worst of several fields. "unsure" (Zemax's own two methods
# differ by more than S, so Zemax cannot referee) replaces a Partial or Fail only at a field where
# the two Zemax methods are apart; so a row with a Partial field and an unsure field is unsure, as
# its largest difference is one Zemax cannot judge, and a Fail where Zemax is clear still fails
# (evaluation #160).
ORDER = {"match": 0, "partial": 1, "unsure": 2, "fail": 3}
# The status of a row whose quantity the tool and Zemax define differently: shown, not counted
# (``pages/definitions.py``, evaluation #225).
DEFINITION = "definition"
# The status of a row that scores again what another row of the same tool already scores (an
# Optiland analysis "as it comes" beside its like-for-like row): shown, not counted
# (``pages/definitions.another_view``, evaluation #225, WP5).
ANOTHER_VIEW = "another view"
NOT_COUNTED = (DEFINITION, ANOTHER_VIEW)


def status_of(difference: float, tolerance: Tolerance) -> str:
    """ "match", "partial" or "fail" for a difference; NaN (no number) fails.

    Match is within S / 100 or within ``tolerance.match`` (the numerical precision); Partial is
    within S, the scale (``tolerances.scale_of``); Fail is beyond (evaluation #160). The route (c)
    match, a verified Zemax approximation, is set on the row (``pages/linear_mapping``).
    """
    if difference <= tolerances.match_limit(tolerance):
        return "match"
    return "partial" if difference <= tolerances.partial_limit(tolerance) else "fail"


def is_improvable(entry: dict) -> bool:
    """Whether a verdict row "can be improved" (counted by the scoreboard, no longer shown on the
    pages, #225): beyond today's Match limit (the numerical precision, ``route_b``), not
    explained by a verified Zemax shortcut, and not one where Zemax cannot referee. A Partial or
    Fail always is; a Match only if it passed by S / 100 and not by precision (evaluation #160)."""
    result = entry.get("result")
    if entry.get("route") == "shortcut" or result in (None, "unsure", *NOT_COUNTED):
        return False
    if result in ("partial", "fail"):
        return True
    delta, precision = entry.get("delta"), entry.get("route_b")
    return (
        isinstance(delta, float)
        and isinstance(precision, float)
        and math.isfinite(delta)
        and delta > precision
    )


def number(value: float) -> str:
    """A number of any size, short, with a true minus sign."""
    if isinstance(value, float) and math.isnan(value):
        return "none"
    text = f"{value:.3g}" if value and not 1e-3 <= abs(value) < 1e4 else f"{value:.4g}"
    return text.replace("-", "−")


# Marks a scale S that grows to a share of Zemax's own value where that is larger.
FRACTION_MARK = "*"


def tolerance_footnote(rows: list[dict]) -> str:
    """The note under a verdict table: what S is and, where a row's S is marked, the share of
    Zemax's value it grows to ("" if no row has a scale)."""
    if not any(entry.get("tolerance") for entry in rows):
        return ""
    text = (
        "S is the smallest difference that matters: Match within S / 100 (or the numerical "
        "precision), Partial within S, Fail beyond: a Discrepancy up to "
        f"{tolerances.SEVERITY_FACTOR:g} × S, a Failure beyond that or with no number. Hover a "
        "scale for its match limit, a Fail for its multiple of S."
    )
    fractions = sorted({entry["fail_fraction"] for entry in rows if entry.get("fail_fraction")})
    if fractions:
        shares = " or ".join(f"{number(100 * fraction)} %" for fraction in fractions)
        text += f" {FRACTION_MARK} S is {shares} of Zemax's own value where that is larger."
    return text


def row(label: str, difference: float, tolerance: Tolerance, note: str = "") -> dict:
    """A verdict row: the largest difference from Zemax, its tolerance, and the status."""
    difference = float(difference)
    unit = tolerance.unit
    # The table shows only the scale S; the match limit is in the cell's hover text and the
    # share-of-Zemax rule in a footnote under the table (``tolerance_footnote``, #225).
    shown = f"S = {number(tolerances.partial_limit(tolerance))} {unit}".strip()
    limits = (
        f"Match within {number(tolerances.match_limit(tolerance))} {unit}".strip()
        + f", partial within {number(tolerances.partial_limit(tolerance))} {unit}".rstrip()
    )
    if tolerance.fail_fraction:
        shown += FRACTION_MARK
        limits += f", or {number(100 * tolerance.fail_fraction)} % of Zemax's value if larger"
    return {
        "label": label,
        "difference": f"{number(difference)} {unit}".strip(),
        "tolerance": shown,
        "tolerance_detail": limits,
        "fail_fraction": tolerance.fail_fraction,
        "note": note,
        "result": status_of(difference, tolerance),
        "delta": difference,
        "route_b": float(tolerance.match),
        # S as a number, the fail limit, for the severity of a Fail (``pages/severity.py``)
        "fail_limit": float(tolerances.partial_limit(tolerance)),
    }


# A row note is short: what is compared, the result and the cause. What does not fit goes after
# ``DETAIL_MARK`` and the page puts it in a collapsed "More detail" (``detail_html``).
DETAIL_MARK = "\n\nMore detail: "


def with_detail(summary: str, detail: str) -> str:
    """A note of a short ``summary`` and, behind a collapsed "More detail", ``detail``."""
    return f"{summary}{DETAIL_MARK}{detail}" if detail else summary


def summary_of(note: str) -> str:
    """The short part of a note (all of it where it has no detail)."""
    return note.split(DETAIL_MARK, 1)[0]


def detail_of(note: str) -> str:
    """The detail part of a note ("" where it has none)."""
    return note.split(DETAIL_MARK, 1)[1] if DETAIL_MARK in note else ""


def node_wavefront_note(pairs: list[dict], labels: list[str]) -> str:
    """How a stopped field's RMS wavefront row is scored (at Zemax's own nodes where they are
    known, ``wavefront_map_nodes.stopped_field_wavefront``), with, as detail, RayCrafter's
    converged value and Zemax's of its whole map by field. "" for pairs that do not say."""
    scored = [
        (name, pair) for name, pair in zip(labels, pairs, strict=True) if "scored_at_nodes" in pair
    ]
    if not scored:
        return ""
    summaries = []
    for chosen, text in ((True, "At Zemax's map nodes"), (False, "Whole map, nodes not found")):
        names = ", ".join(name for name, pair in scored if pair["scored_at_nodes"] is chosen)
        if names:
            summaries.append(f"{text}: {names}")
    listed = "; ".join(
        f"{name}: {pair['raycrafter_converged']:.4g} and {pair['zemax_whole_map']:.4g}"
        for name, pair in scored
    )
    return (
        "; ".join(summaries) + f"{DETAIL_MARK}At the nodes, both RMS are over those both "
        "programs have light at, RayCrafter traced at them: one 64 x 64 map places the edge of "
        "the light only to a node. Where they are not found, Zemax's whole map is set against "
        "RayCrafter's converged RMS. By field, RayCrafter's converged RMS and Zemax's of its "
        f"whole map (waves): {listed}."
    )


def join_notes(*notes: str) -> str:
    """The notes as one: their short parts as sentences, their details together."""
    summary = ". ".join(summary_of(note).rstrip(".") for note in notes if summary_of(note))
    detail = " ".join(detail_of(note) for note in notes if detail_of(note))
    return with_detail(summary, detail)


ISSUE_REFERENCE = re.compile(r"\b(raycrafter|evaluation) #(\d+)")


def linked(text: str) -> str:
    """Some plain text as HTML, escaped, with each "raycrafter #N" and "evaluation #N" a link."""
    return ISSUE_REFERENCE.sub(
        lambda found: (
            f'<a href="https://github.com/raycrafter-optical-design/{found[1]}/issues/{found[2]}">'
            f"{found[0]}</a>"
        ),
        html.escape(text),
    )


def detail_html(note: str) -> str:
    """The collapsed "More detail" of a note, as HTML ("" where it has none)."""
    detail = detail_of(note)
    if not detail:
        return ""
    return f'<details class="more"><summary>More detail</summary>{linked(detail)}</details>'


# What the evaluation does to the two Wavefront Maps (``zemax_reference.map_rms_waves``).
WAVEFRONT_MAP_PLANE_NOTE = (
    "Both numbers have the same plane (piston and tilt) removed (raycrafter #243)"
    f"{DETAIL_MARK}The evaluation takes a least-squares plane out of Zemax's Wavefront Map and "
    "out of RayCrafter's own wavefront map over the pupil, every point that got through alike "
    "(Rob's decision of 2026-12-04). RayCrafter's reported RMS wavefront and Zemax's RMS "
    "operand take the tilt out in direction cosines on a focused image, a different convention "
    "(on the focused designs of #243 a plane in pupil coordinates was 1.5 to 8 % from Zemax's "
    "operand), so they are not what is compared. RayCrafter's map is traced as its "
    "window does, 65 rays across the part of the pupil that gets light with the edge of the "
    "light in its place (raycrafter #261), within 0.3 % of 513 across (without the edge rays "
    "its 65 were 1.6 % low on US005899585 at 15.12 mm). Zemax's map is 64 x 64, and where rays are "
    "stopped on a steep wavefront its RMS depends on where its grid falls: on US005899585 at "
    "15.12 and 21.6 mm a 64 x 64 grid moved by under a step changes the RMS by 0.9 % (one "
    "standard deviation), so differences of that size can be Zemax's sampling."
)
F_NUMBER_NOTE = (
    "f-number: Partial where it differs from Zemax's by under "
    f"{tolerances.F_NUMBER_ABSOLUTE_PARTIAL:g}, a gross statistic (Rob's decision, 2026-12-03)"
)


def infinite_in_both(ours: object, zemax_value: object) -> bool:
    """Whether a first-order number is infinity in both: Zemax writes a large number for it
    (3e9, 1e10). False where either is missing."""
    if ours is None or zemax_value is None:
        return False
    return abs(float(zemax_value)) > tolerances.ZEMAX_INFINITY and math.isinf(float(ours))


def first_order_row(label: str, pairs: dict[str, tuple[object, object]], note: str = "") -> dict:
    """A first-order row from ``{name: (tool's value, Zemax's value)}``: the largest relative
    difference, against ``FIRST_ORDER``, except that the ``"f_number"`` pair is Partial, not Fail,
    where its absolute difference is under ``F_NUMBER_ABSOLUTE_PARTIAL``. The row's verdict is the
    worst of its quantities; the note says so where the absolute rule changed it. A value that
    is infinity in both agrees, and the note says which; infinity in one only fails."""
    tolerance = tolerances.FIRST_ORDER
    percent, infinite = {}, []
    for name, pair in pairs.items():
        values = list(zip(*pair, strict=True))
        finite = [value for value in values if not infinite_in_both(*value)]
        if len(finite) < len(values):
            infinite.append(f"{name.removesuffix('_mm').replace('_', ' ')} is ∞ in both")
        percent[name] = worst_relative_percent(*zip(*finite, strict=True)) if finite else 0.0
    note = _sentences(note, *(text[0].upper() + text[1:] for text in infinite))
    result = row(label, largest(percent.values()), tolerance, note)
    if "f_number" not in pairs:
        return result
    others = [value for name, value in percent.items() if name != "f_number"]
    f_percent = percent["f_number"]
    f_status = status_of(f_percent, tolerance)
    if (
        f_status == "fail"
        and worst_absolute(*pairs["f_number"]) < tolerances.F_NUMBER_ABSOLUTE_PARTIAL
    ):
        f_status = "partial"
    order = {"match": 0, "partial": 1, "fail": 2}
    statuses = [status_of(value, tolerance) for value in others] + [f_status]
    if math.isnan(largest(others + [0.0])):
        statuses.append("fail")
    final = max(statuses, key=order.__getitem__)
    if final != result["result"]:
        result["result"] = final
        result["note"] = _sentences(note, F_NUMBER_NOTE)
    return result


def joined(scans: list[dict], key: str) -> np.ndarray:
    """The values under ``key`` of every scan, one after the other, as one array."""
    return np.concatenate([np.asarray(scan[key], dtype=float).ravel() for scan in scans])


def _sentences(*sentences: str) -> str:
    """The non-empty sentences, as one note."""
    return join_notes(*sentences)


def spot_row(
    label: str,
    ours: object,
    theirs: object,
    note: str = "",
    skip_missing: bool = False,
    tolerance: tolerances.Tolerance = tolerances.RMS_SPOT,
    floor_text: str = "",
) -> dict:
    """An RMS spot row (values in mm): the largest relative difference in percent, but a
    difference under ``tolerance.floor`` is a match whatever its percentage.

    The difference shown is the largest relative one among the points above the floor. The
    note says so where the floor changed the verdict. Another size with a floor (a divergence,
    ``tolerances.DIVERGENCE``) is given its ``tolerance`` and ``floor_text``, the floor in words.
    """
    floor_text = floor_text or f"{1e6 * tolerance.floor:g} nm"
    missing, compared = missing_in_tool(ours, theirs)
    if missing and not skip_missing and missing < compared:
        found = spot_row(label, ours, theirs, note, True, tolerance, floor_text)
        return with_missing_points(found, missing, compared)
    pair = paired_values(ours, theirs, skip_missing)
    if pair is None:
        return row(label, float("nan"), tolerance, note)
    ours_array, theirs_array = pair
    above = np.abs(ours_array - theirs_array) > tolerance.floor
    without_floor = worst_relative_percent(ours_array, theirs_array)
    percent = worst_relative_percent(ours_array[above], theirs_array[above]) if above.any() else 0.0
    result = row(label, percent, tolerance, note)
    if status_of(without_floor, tolerance) != result["result"]:
        result["note"] = _sentences(
            note,
            f"{int((~above).sum())} of {above.size} values differ by under "
            f"{floor_text}, which counts as a match; as a percentage the "
            f"largest difference would be {number(without_floor)} %",
        )
    return result


def through_focus_row(label: str, curves: list[dict]) -> dict:
    """An RMS spot against focus row: for each field's curve (``offset_mm``, ``zemax_mm``,
    ``raycrafter_mm``) the largest difference as a percentage of the largest spot of Zemax's
    curve, so that the focus counts; the row shows the largest over the fields."""
    return row(
        label,
        largest(
            100
            * worst_absolute(curve["raycrafter_mm"], curve["zemax_mm"])
            / np.nanmax(curve["zemax_mm"])
            for curve in curves
            if curve["zemax_mm"]  # a curve with no point where the two ranges overlap
        ),
        tolerances.RMS_SPOT_THROUGH_FOCUS,
        "Where the two ranges overlap",
    )


def wavefront_row(
    label: str, ours: object, theirs: object, note: str = "", skip_missing: bool = False
) -> dict:
    """An RMS wavefront row (waves): fails only where a difference is beyond the larger of
    ``RMS_WAVEFRONT.partial`` and its ``fail_fraction`` of Zemax's value at that point.

    The difference shown is the largest absolute one. The match threshold is unchanged, so a
    point between that and the (larger) fail threshold makes the row Partial.
    """
    tolerance = tolerances.RMS_WAVEFRONT
    missing, compared = missing_in_tool(ours, theirs)
    if missing and not skip_missing and missing < compared:
        found = wavefront_row(label, ours, theirs, note, skip_missing=True)
        return with_missing_points(found, missing, compared)
    difference = worst_absolute(ours, theirs, skip_missing)
    result = row(label, difference, tolerance, note)
    pair = paired_values(ours, theirs, skip_missing)
    if pair is None:
        return result
    ours_array, theirs_array = pair
    differences = np.abs(ours_array - theirs_array)
    score_by_value(result, differences, theirs_array, tolerance)
    if status_of(difference, tolerance) != result["result"]:
        result["note"] = _sentences(
            note,
            f"The difference is over {number(tolerances.partial_limit(tolerance))} waves but within "
            f"{number(100 * tolerance.fail_fraction)} % of Zemax's value, so it is not a fail",
        )
    return result


def share_row(
    label: str,
    differences: list[float],
    references: list[float],
    tolerance: Tolerance,
    of_what: str,
    note: str = "",
) -> dict:
    """A row of one difference per field, each failing only beyond the larger of S and the
    tolerance's ``fail_fraction`` of that field's own Zemax value (``status_by_value``).

    ``of_what`` names that value, for the note of a row it keeps from failing.
    """
    difference = largest(differences)
    result = row(label, difference, tolerance, note)
    score_by_value(result, differences, references, tolerance)
    if result["result"] != status_of(difference, tolerance):
        result["note"] = join_notes(
            note,
            f"Over {number(tolerances.partial_limit(tolerance))} waves but within "
            f"{number(100 * tolerance.fail_fraction)} % of {of_what}, so not a fail",
        )
    return result


def status_by_value(differences: object, references: object, tolerance: Tolerance) -> str:
    """The worst status of some differences, each against S or ``fail_fraction`` of its own
    reference value (Zemax's), whichever is larger: "match", "partial" or "fail". A difference
    that is not a number fails. For quantities of tens of waves, whose size gives no diffraction
    image, a share of the value is the scale (evaluation #74, #160)."""
    differences = np.abs(np.asarray(differences, dtype=float))
    allowed = np.maximum(
        tolerances.partial_limit(tolerance),
        tolerance.fail_fraction * np.abs(np.asarray(references, dtype=float)),
    )
    if not np.isfinite(differences).all() or (differences > allowed).any():
        return "fail"
    if (differences > tolerances.match_limit(tolerance)).any():
        return "partial"
    return "match"


def ratio_by_value(differences: object, references: object, tolerance: Tolerance) -> float:
    """The largest of the differences, each over its own fail limit (S or ``fail_fraction`` of
    its reference value, whichever is larger, as ``status_by_value``): how far past its limit
    the worst point is. Infinite where a difference is not a number."""
    differences = np.abs(np.asarray(differences, dtype=float))
    allowed = np.maximum(
        tolerances.partial_limit(tolerance),
        tolerance.fail_fraction * np.abs(np.asarray(references, dtype=float)),
    )
    if not differences.size:
        return 0.0
    if not np.isfinite(differences).all():
        return math.inf
    with np.errstate(divide="ignore", invalid="ignore"):
        ratios = np.where(allowed > 0, differences / allowed, np.where(differences > 0, np.inf, 0))
    return float(np.max(ratios))


def score_by_value(
    entry: dict, differences: object, references: object, tolerance: Tolerance
) -> dict:
    """Set a row's ``result`` by ``status_by_value`` and its ``fail_ratio`` by
    ``ratio_by_value`` (each point against its own fail limit), and return the row."""
    entry["result"] = status_by_value(differences, references, tolerance)
    entry["fail_ratio"] = ratio_by_value(differences, references, tolerance)
    return entry


def fails_outright(entry: dict) -> dict:
    """Make a row a Fail whatever the size of its difference: the tool gives no number (or a ray
    is blocked in one program only) where Zemax gives one. Its severity is a Failure
    (``pages/severity.py``), as its ``fail_ratio`` is infinite. Returns the row."""
    entry["result"] = "fail"
    entry["fail_ratio"] = math.inf
    return entry


def with_missing_points(found: dict, missing: int, compared: int) -> dict:
    """A row worked out on the points where the tool has a number, now a Fail because it has
    none at ``missing`` of the ``compared`` points Zemax has: the difference it shows is that at
    the other points, and says so."""
    result = fails_outright(dict(found))
    result["difference"] = (
        f"{found['difference']} at the other points; none at {missing} of {compared}"
    )
    result["note"] = _sentences(
        found["note"],
        f"The tool gives no number at {missing} of {compared} points Zemax has, which fails the "
        "row; the difference shown is the largest at the other points",
    )
    return result


def failed(label: str, what: str, note: str) -> dict:
    """A row for something the tool does not do at all."""
    return {"label": label, "difference": what, "tolerance": "", "note": note, "result": "fail"}


def failure_phrase(difference: str, note: str = "") -> str:
    """How a failing row reads in a "Not working on this page" item: "differs by 3 waves" if the
    row has a number, else "gives no number" with the row's note (the reason) in brackets. A
    row that fails because the tool gives no number at some points ("0.01 at 0 deg; none at
    1 deg") says that first, as it is the reason for the Fail."""
    partly = re.match(r"([-−+]?\.?\d.*?) at (.+?); none at (.+)$", difference)
    if partly:
        return f"gives no number at {partly[3]}; differs by {partly[1]} at {partly[2]}"
    if re.match(r"[-−+]?\.?\d", difference):
        return f"differs by {difference}"
    note = summary_of(note)
    return f"gives no number ({note})" if note else "gives no number"


def largest_of(entries: list[dict], key: str, skip_missing: bool = False) -> float:
    """The largest ``entry[key]`` of the entries that have it; NaN if none has, or if any is NaN
    (unless ``skip_missing``; see ``evaluation_tools.differences``)."""
    return largest((entry[key] for entry in entries if key in entry), skip_missing)


def not_compared_html(rows: list[dict], tool: str = "") -> str:
    """A callout for the rows that have no verdict (``result`` None), with their notes: what a
    tool declines to give, or what cannot be compared. With a ``tool``, each row has the id a
    side-by-side table links to (``row_links.row_anchor``)."""
    if not rows:
        return ""

    def anchor(label: str) -> str:
        return f' id="{row_anchor(tool, label)}"' if tool else ""

    items = "".join(
        f"<p{anchor(entry['label'])}><strong>{html.escape(entry['label'])}</strong>: "
        f"{linked(summary_of(entry['note']))}{detail_html(entry['note'])}</p>"
        for entry in rows
    )
    return f'  <div class="callout info"><strong class="h">Not compared</strong>{items}</div>'


def not_given(label: str, note: str) -> dict:
    """A row for something that gets no verdict, only the reason or the numbers: shown as "Not
    compared" and not counted."""
    return {"label": label, "difference": "none", "tolerance": "", "note": note, "result": None}


def reported_wavefront_note(pairs: list[dict], labels: list[str] | None = None) -> str:
    """For information, RayCrafter's own reported RMS wavefront (its tilt convention) beside the
    fitted number a row scores, from the pairs' ``raycrafter_reported``, as a note that is all
    detail; "" where none has it."""
    reported = [pair.get("raycrafter_reported") for pair in pairs]
    if not any(value is not None and math.isfinite(value) for value in reported):
        return ""
    names = labels or [f"{index + 1}" for index in range(len(pairs))]
    listed = ", ".join(
        f"{name}: {value:.4g} (fitted {pair['raycrafter']:.4g})"
        for name, value, pair in zip(names, reported, pairs)
        if value is not None and math.isfinite(value)
    )
    return (
        f"{DETAIL_MARK}RayCrafter's own reported RMS wavefront, for information (waves): {listed}"
    )
