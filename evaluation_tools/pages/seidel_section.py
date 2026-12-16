"""The Seidel rows of a design made in RayCrafter: ``Bench.seidel`` against Zemax's Seidel
Coefficients, surface by surface and summed (raycrafter #381).

``from_raycrafter/seidel_comparison.py`` does the comparing, for the designs whose ``design.json``
asks for it (``"compare_seidel"``). Both rows use ``tolerances.SEIDEL`` (match within 1e-6 mm, the precision
asked of a check; Zemax's waves table gives the terms to about 1e-9 mm).
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.from_zemax.zemax_seidel import TERMS
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import failed, not_given, row, with_detail

SURFACES = "Seidel coefficients S1 to S5, surface by surface"
SUMS = "Seidel sums S1 to S5"


def listed(values: list[float]) -> str:
    """S1 to S5 as text, in mm."""
    return ", ".join(f"{term} {value:.7f}" for term, value in zip(TERMS, values))


def seidel_rows(entry: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The rows of ``results["seidel"]``; none for a design that does not ask for them."""
    if not entry:
        return []
    if "declined" in entry:
        return [failed(SUMS, "none", f"RayCrafter gives no Seidel sums: {entry['declined']}")]
    if "not_run" in entry:
        return [not_given(SUMS, entry["not_run"])]
    signs = (
        f" Sign slips (a term that matches with its sign turned over): "
        f"{', '.join(entry['opposite_signs'])}."
        if entry["opposite_signs"]
        else ""
    )
    source = f"Zemax's numbers are from {entry['source']} (its waves table, in mm)."
    rows = []
    if entry["paired"]:
        details = "; ".join(
            f"{surface['raycrafter_label']} (Zemax surface {surface['zemax_surface']}): "
            f"RayCrafter {listed(surface['raycrafter_mm'])}; Zemax {listed(surface['zemax_mm'])}"
            for surface in entry["surfaces"]
        )
        rows.append(
            row(
                SURFACES,
                entry["worst_surface_difference_mm"],
                tolerances.SEIDEL,
                with_detail(
                    f"{len(entry['surfaces'])} surfaces paired, the largest difference of any "
                    f"term.{signs}",
                    f"{source} {details}",
                ),
            )
        )
    else:
        rows.append(failed(SURFACES, "not paired", entry["pairing"]))
    totals = entry["totals"]
    rows.append(
        row(
            SUMS,
            entry["worst_total_difference_mm"],
            tolerances.SEIDEL,
            with_detail(
                f"RayCrafter {listed(totals['raycrafter_mm'])}.{signs}",
                f"{source} Zemax {listed(totals['zemax_mm'])}.",
            ),
        )
    )
    return rows
