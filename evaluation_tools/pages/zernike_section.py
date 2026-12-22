"""The Zernike rows of a design made in RayCrafter: ``Bench.zernike`` against Zemax's Zernike
Standard Coefficients, terms 2 to 21 of every field (raycrafter #504).

``from_raycrafter/zernike_comparison.py`` does the comparing (piston is listed, not scored: see
there). One row scores the largest difference of any term at any field, with ``tolerances.WAVES``
(match within 0.001 waves, partial within 0.01), the tolerance of the other OPD and Zernike rows.
The fields RayCrafter refuses (a pupil that is not a whole disc, a cylindrical lens) get a row
of their own, not compared, with RayCrafter's reason.
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import not_given, row, with_detail

TERMS = "Zernike terms Z2 to Z21 (Zernike Standard)"
REFUSED = "Zernike terms of fields RayCrafter refuses"


def listed(values: list[float]) -> str:
    """Z1 to Z21 as text, in waves."""
    return ", ".join(f"Z{index} {value:.5f}" for index, value in enumerate(values, start=1))


def zernike_rows(entries: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """The rows of ``results["zernike"]``; none for a design with no Zemax Zernike output."""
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
        rows.append(
            row(
                TERMS,
                worst["worst_difference_waves"],
                tolerances.WAVES,
                with_detail(
                    f"{len(compared)} fields, the largest difference of any term: "
                    f"Z{worst['worst_term']} at {worst['field']}. Piston (Z1) is not scored.",
                    details,
                ),
            )
        )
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
