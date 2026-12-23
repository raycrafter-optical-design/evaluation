"""The severity of a Fail: a Discrepancy or a Failure (evaluation #225, WP4; proposed, pending
Rob).

A Fail 1.5 times the scale S and one 30 times S used to get the same red chip. The severity is a
label on a Fail, worked out from numbers every row already has; it is **never a new verdict**: a
Fail stays a Fail, in every count and in ``verdict_rows.json``.

* **Discrepancy**: the difference is beyond the row's fail limit S but at most
  ``tolerances.SEVERITY_FACTOR`` (10) times it. It takes a careful measurement to see.
* **Failure**: beyond ten times S; or the tool gives no number where Zemax gives one (a refusal
  of the file, a field with no value, a ray blocked in one program only); or the row fails for a
  reason other than the size of its difference.

The ratio of a row (``fail_ratio``) is its difference over its fail limit. Where a row's limit
grows with Zemax's own value (``fail_fraction``: RMS wavefront, Zernike, per-ray OPD), each point
is set against its own limit and the worst is taken (``rows.ratio_by_value``); otherwise it is
``delta / fail_limit`` (``rows.row``). A Fail with no ratio (no number at all) is a Failure, and
so is a Fail whose ratio is at most 1: its difference is within S, so it failed for something
else (a number missing at some points), which is a Failure by the rule above.
"""

from __future__ import annotations

import math

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.comparison import STATUS_CLASS, STATUS_LABEL

DISCREPANCY = "discrepancy"
FAILURE = "failure"
TIERS = (FAILURE, DISCREPANCY)  # the worse first, as the pages list them
TIER_LABEL = {DISCREPANCY: "Discrepancy", FAILURE: "Failure"}
# The chip classes: a Failure keeps the red of a Fail; a Discrepancy has its own colour
TIER_CLASS = {DISCREPANCY: "disc", FAILURE: "bad"}


def fail_ratio(entry: dict) -> float:
    """How many times its fail limit S a row's difference is: ``fail_ratio`` where the row has
    one, else ``delta / fail_limit``; infinite where the row has no number (no ``delta``, or not
    a finite one) or no limit to set it against (a limit of 0 with a difference)."""
    if isinstance(entry.get("fail_ratio"), (int, float)):
        ratio = float(entry["fail_ratio"])
        return ratio if not math.isnan(ratio) else math.inf
    delta, limit = entry.get("delta"), entry.get("fail_limit")
    if not isinstance(delta, (int, float)) or not math.isfinite(delta):
        return math.inf
    if not isinstance(limit, (int, float)) or not math.isfinite(limit):
        return math.inf
    if limit <= 0:
        return math.inf if delta > 0 else 0.0
    return abs(float(delta)) / float(limit)


def tier_of(entry: dict, result_key: str = "result") -> str | None:
    """A Fail's tier, ``DISCREPANCY`` or ``FAILURE``; None for a row that is not a Fail.

    Parameters
    ----------
    entry : dict
        A verdict row (``rows.row``, or one kept by ``comparison.verdicts``).
    result_key : str
        Where the row's verdict is ("result", or "raycrafter_result" for a row of
        ``comparison.json`` that has both tools; such a row keeps no ratio of RayCrafter's,
        so its Fail is a Failure).
    """
    if entry.get(result_key) != "fail":
        return None
    ratio = fail_ratio(entry) if result_key == "result" else math.inf
    if 1.0 < ratio <= tolerances.SEVERITY_FACTOR:
        return DISCREPANCY
    return FAILURE


def tier_counts(entries: list[dict]) -> dict[str, int]:
    """``{"failure": n, "discrepancy": n}`` over the Fails of some rows."""
    counts = dict.fromkeys(TIERS, 0)
    for entry in entries:
        tier = tier_of(entry)
        if tier:
            counts[tier] += 1
    return counts


def ratio_text(entry: dict) -> str:
    """The ratio as a reader sees it: "3.43 × S", "156 × S", "> 1000 × S"; "no number" where the
    row has none, and "any difference fails (S = 0)" where its limit is 0 (a count of Zemax's
    warnings)."""
    ratio = fail_ratio(entry)
    if math.isinf(ratio):
        delta, limit = entry.get("delta"), entry.get("fail_limit")
        has_number = isinstance(delta, (int, float)) and math.isfinite(delta)
        if has_number and limit == 0 and "fail_ratio" not in entry:
            return "any difference fails (S = 0)"
        return "no number"
    if ratio > 1000:
        return "> 1000 × S"
    return f"{ratio:.3g} × S" if ratio < 100 else f"{ratio:.0f} × S"


def chip_html(entry: dict, result_key: str = "result") -> str:
    """A row's verdict as a chip: for a Fail its tier ("Discrepancy", "Failure"), with "Fail"
    and its ratio to S as hover text; for any other verdict the usual chip
    (``comparison.STATUS_LABEL``)."""
    result = entry.get(result_key)
    tier = tier_of(entry, result_key)
    if not tier:
        return f'<span class="chip {STATUS_CLASS[result]}">{STATUS_LABEL[result]}</span>'
    hover = f"Fail, {ratio_text(entry) if result_key == 'result' else 'no number'}"
    return f'<span class="chip {TIER_CLASS[tier]}" title="{hover}">{TIER_LABEL[tier]}</span>'


def split_text(counts: dict[str, int]) -> str:
    """ "3 Failures, 2 Discrepancies" (the tiers that have any), or ""."""
    parts = []
    for tier in TIERS:
        count = counts.get(tier, 0)
        if count:
            name = TIER_LABEL[tier]
            plural = "Discrepancies" if tier == DISCREPANCY else f"{name}s"
            parts.append(f"{count} {name if count == 1 else plural}")
    return ", ".join(parts)


# For "What the verdicts mean" on the landing page (one paragraph, under 400 characters).
MEANING = (
    f"How bad a Fail is: a <b>Discrepancy</b> up to {tolerances.SEVERITY_FACTOR:g} × S takes a "
    "careful measurement to see. Beyond that, or where the tool gives no number (or refuses the "
    "file) where Zemax gives one, it is a <b>Failure</b>, obvious in a real system. Both are "
    "Fails, and counted as Fails: the severity is a label, not another verdict."
)
# The line under the landing page's panel "Why Optiland and RayCrafter differ".
SHORT = (
    f"<i>Failure</i>: beyond {tolerances.SEVERITY_FACTOR:g} × S, or no number where Zemax gives "
    f"one; <i>Discrepancy</i>: between S and {tolerances.SEVERITY_FACTOR:g} × S. Both are Fails."
)
