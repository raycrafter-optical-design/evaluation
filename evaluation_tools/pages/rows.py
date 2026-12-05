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
from evaluation_tools.pages.tolerances import Tolerance


def status_of(difference: float, tolerance: Tolerance) -> str:
    """ "match", "partial" or "fail" for a difference; NaN (no number) fails."""
    if difference <= tolerance.match:
        return "match"
    return "partial" if difference <= tolerance.partial else "fail"


def number(value: float) -> str:
    """A number of any size, short, with a true minus sign."""
    if isinstance(value, float) and math.isnan(value):
        return "none"
    text = f"{value:.3g}" if value and not 1e-3 <= abs(value) < 1e4 else f"{value:.4g}"
    return text.replace("-", "−")


def row(label: str, difference: float, tolerance: Tolerance, note: str = "") -> dict:
    """A verdict row: the largest difference from Zemax, its tolerance, and the status."""
    difference = float(difference)
    unit = tolerance.unit
    shown = f"{number(tolerance.match)} / {number(tolerance.partial)} {unit}".strip()
    if tolerance.fail_fraction:
        shown += f", or {number(100 * tolerance.fail_fraction)} % of Zemax's if larger, to fail"
    return {
        "label": label,
        "difference": f"{number(difference)} {unit}".strip(),
        "tolerance": shown,
        "note": note,
        "result": status_of(difference, tolerance),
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


def first_order_row(label: str, pairs: dict[str, tuple[object, object]], note: str = "") -> dict:
    """A first-order row from ``{name: (tool's value, Zemax's value)}``: the largest relative
    difference, against ``FIRST_ORDER``, except that the ``"f_number"`` pair is Partial, not Fail,
    where its absolute difference is under ``F_NUMBER_ABSOLUTE_PARTIAL``. The row's verdict is the
    worst of its quantities; the note says so where the absolute rule changed it."""
    tolerance = tolerances.FIRST_ORDER
    percent = {name: worst_relative_percent(*pair) for name, pair in pairs.items()}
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
    label: str, ours: object, theirs: object, note: str = "", skip_missing: bool = False
) -> dict:
    """An RMS spot row (values in mm): the largest relative difference in percent, but a
    difference under ``tolerances.RMS_SPOT.floor`` is a match whatever its percentage.

    The difference shown is the largest relative one among the points above the floor. The
    note says so where the floor changed the verdict.
    """
    tolerance = tolerances.RMS_SPOT
    missing, compared = missing_in_tool(ours, theirs)
    if missing and not skip_missing and missing < compared:
        found = spot_row(label, ours, theirs, note, skip_missing=True)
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
            f"{1e6 * tolerance.floor:g} nm, which counts as a match; as a percentage the "
            f"largest difference would be {number(without_floor)} %",
        )
    return result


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
    allowed = np.maximum(tolerance.partial, tolerance.fail_fraction * np.abs(theirs_array))
    if (differences > allowed).any():
        result["result"] = "fail"
    elif (differences > tolerance.match).any():
        result["result"] = "partial"
    else:
        result["result"] = "match"
    if status_of(difference, tolerance) != result["result"]:
        result["note"] = _sentences(
            note,
            f"The difference is over {number(tolerance.partial)} waves but within "
            f"{number(100 * tolerance.fail_fraction)} % of Zemax's value, so it is not a fail",
        )
    return result


def with_missing_points(found: dict, missing: int, compared: int) -> dict:
    """A row worked out on the points where the tool has a number, now a Fail because it has
    none at ``missing`` of the ``compared`` points Zemax has: the difference it shows is that at
    the other points, and says so."""
    result = dict(found)
    result["result"] = "fail"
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
    row has a number, else "gives no number" with the row's note (the reason) in brackets."""
    if re.match(r"[-−+]?\.?\d", difference):
        return f"differs by {difference}"
    note = summary_of(note)
    return f"gives no number ({note})" if note else "gives no number"


def largest_of(entries: list[dict], key: str, skip_missing: bool = False) -> float:
    """The largest ``entry[key]`` of the entries that have it; NaN if none has, or if any is NaN
    (unless ``skip_missing``; see ``evaluation_tools.differences``)."""
    return largest((entry[key] for entry in entries if key in entry), skip_missing)


def not_compared_html(rows: list[dict]) -> str:
    """A callout for the rows that have no verdict (``result`` None), with their notes: what a
    tool declines to give, or what cannot be compared."""
    if not rows:
        return ""
    items = "".join(
        f"<p><strong>{html.escape(entry['label'])}</strong>: "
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
