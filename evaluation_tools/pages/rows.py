"""The rows of a verdict table against our own Zemax run: what one holds, and how it is judged."""

from __future__ import annotations

import math
import re

import numpy as np

from evaluation_tools.differences import (
    largest,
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


def joined(scans: list[dict], key: str) -> np.ndarray:
    """The values under ``key`` of every scan, one after the other, as one array."""
    return np.concatenate([np.asarray(scan[key], dtype=float).ravel() for scan in scans])


def _sentences(*sentences: str) -> str:
    """The non-empty sentences, as one note."""
    return ". ".join(sentence.rstrip(".") for sentence in sentences if sentence)


def spot_row(
    label: str, ours: object, theirs: object, note: str = "", skip_missing: bool = False
) -> dict:
    """An RMS spot row (values in mm): the largest relative difference in percent, but a
    difference under ``tolerances.RMS_SPOT.floor`` is a match whatever its percentage.

    The difference shown is the largest relative one among the points above the floor. The
    note says so where the floor changed the verdict.
    """
    tolerance = tolerances.RMS_SPOT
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


def failed(label: str, what: str, note: str) -> dict:
    """A row for something the tool does not do at all."""
    return {"label": label, "difference": what, "tolerance": "", "note": note, "result": "fail"}


def failure_phrase(difference: str, note: str = "") -> str:
    """How a failing row reads in a "Not working on this page" item: "differs by 3 waves" if the
    row has a number, else "gives no number" with the row's note (the reason) in brackets."""
    if re.match(r"[-−+]?\.?\d", difference):
        return f"differs by {difference}"
    return f"gives no number ({note})" if note else "gives no number"


def largest_of(entries: list[dict], key: str, skip_missing: bool = False) -> float:
    """The largest ``entry[key]`` of the entries that have it; NaN if none has, or if any is NaN
    (unless ``skip_missing``; see ``evaluation_tools.differences``)."""
    return largest((entry[key] for entry in entries if key in entry), skip_missing)
