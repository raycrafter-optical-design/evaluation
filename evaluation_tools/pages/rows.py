"""The rows of a verdict table against our own Zemax run: what one holds, and how it is judged."""

from __future__ import annotations

import math
import re

from evaluation_tools.differences import largest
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
    return {
        "label": label,
        "difference": f"{number(difference)} {unit}".strip(),
        "tolerance": f"{number(tolerance.match)} / {number(tolerance.partial)} {unit}".strip(),
        "note": note,
        "result": status_of(difference, tolerance),
    }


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
