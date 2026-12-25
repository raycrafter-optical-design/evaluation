"""The Zernike rows of a design made in RayCrafter: ``Bench.zernike`` against Zemax's Zernike
Standard Coefficients, terms 2 to 21 of every field (raycrafter #504).

``from_raycrafter/zernike_comparison.py`` does the comparing (piston is listed, not scored: see
there). One row scores the largest difference of any term at any field, with
``tolerances.ZERNIKE``: match within 0.001 waves; fail beyond 0.01 waves or, where larger, 1 % of
the largest of Zemax's terms Z2 to Z21 at that field (the RMS wavefront's rule, evaluation #74).
The fields RayCrafter refuses (a pupil that is not a whole disc, a cylindrical lens) get a row
of their own, not compared, with RayCrafter's reason.
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import (
    detail_of,
    join_notes,
    not_given,
    number,
    row,
    score_by_value,
    status_of,
    summary_of,
    with_detail,
)

TERMS = "Zernike terms Z2 to Z21 (Zernike Standard)"
REFUSED = "Zernike terms of fields RayCrafter refuses"


def listed(values: list[float]) -> str:
    """Z1 to Z21 as text, in waves."""
    return ", ".join(f"Z{index} {value:.5f}" for index, value in enumerate(values, start=1))


def largest_zemax_term(entry: dict[str, Any]) -> float:
    """The largest of Zemax's terms Z2 to Z21 at a field, in waves: what 1 % is of."""
    return max(abs(value) for value in entry["zemax_waves"][1:])


def zernike_rows(entries: list[dict[str, Any]] | None, label: str = TERMS) -> list[dict[str, Any]]:
    """The rows of ``results["zernike"]``; none for a design with no Zemax Zernike output.
    ``label`` is the title of the scored row."""
    if not entries:
        return []
    rows = []
    compared = [entry for entry in entries if "declined" not in entry]
    if compared:
        worst = max(compared, key=lambda entry: entry["worst_difference_waves"])
        details = "; ".join(
            f"{entry['field']}: RayCrafter {listed(entry['raycrafter_waves'])}; "
            f"Zemax {listed(entry['zemax_waves'])} ({entry['source']})"
            for entry in compared
        )
        tolerance = tolerances.ZERNIKE
        scored = row(
            label,
            worst["worst_difference_waves"],
            tolerance,
            with_detail(
                f"{len(compared)} fields, the largest difference of any term: "
                f"Z{worst['worst_term']} at {worst['field']}. Piston (Z1) is not scored.",
                details,
            ),
        )
        score_by_value(
            scored,
            [entry["worst_difference_waves"] for entry in compared],
            [largest_zemax_term(entry) for entry in compared],
            tolerance,
        )
        if scored["result"] != status_of(worst["worst_difference_waves"], tolerance):
            scored["note"] = with_detail(
                join_notes(
                    summary_of(scored["note"]),
                    f"Over {number(tolerances.partial_limit(tolerance))} waves but within 1 % of "
                    "the field's largest Zemax term, so not a fail",
                ),
                detail_of(scored["note"]),
            )
        rows.append(scored)
    refused = [entry for entry in entries if "declined" in entry]
    if refused:
        reasons = sorted({entry["declined"] for entry in refused})
        rows.append(
            not_given(
                REFUSED,
                with_detail(
                    f"RayCrafter gives no terms for {len(refused)} of {len(entries)} fields: "
                    + "; ".join(reasons),
                    "Fields: " + ", ".join(entry["field"] for entry in refused),
                ),
            )
        )
    return rows
