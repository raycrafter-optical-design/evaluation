"""The spider rows of a design made in RayCrafter: its vanes against Zemax's spider (``SPID``,
raycrafter #393, #418).

``from_raycrafter/spider_comparison.py`` does the comparing, for the designs whose settings have
a ``"spider"`` entry. Until Zemax has been run with that step there is one row, with no verdict,
that gives RayCrafter's number.
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import not_given, row, with_detail

LIGHT = "Spider: share of the light through, on the axis"
PROBES = "Spider: single rays either side of a vane's edge"


def spider_rows(entry: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The rows of ``results["spider"]``; none for a design that has no spider step."""
    if not entry:
        return []
    ours = entry["raycrafter_fraction_through"]
    if "not_run" in entry:
        return [not_given(LIGHT, f"{entry['not_run']}. RayCrafter: {ours:.5f}")]
    counted = entry["zemax_rays"]
    rows = [
        row(
            LIGHT,
            entry["relative_difference_percent"],
            tolerances.SPIDER_LIGHT_THROUGH,
            with_detail(
                f"RayCrafter {ours:.5f}, Zemax {entry['zemax_fraction_through']:.5f}",
                f"Zemax's share is {counted['through']} of {counted['rays']} rays of a fine grid "
                f"over the pupil that reach the image; stopped, by surface: "
                f"{counted['stopped_by_surface']}. RayCrafter's is Bench.psf's fraction_through.",
            ),
        )
    ]
    if "probes" in entry:
        probes = entry["probes"]
        differing = [probe["label"] for probe in probes if not probe["same"]]
        blocked = sum(probe["zemax_blocks"] for probe in probes)
        rows.append(
            row(
                PROBES,
                100 * entry["probes_differing"] / len(probes),
                tolerances.BLOCKED_RAYS,
                with_detail(
                    f"{len(probes)} rays, {blocked} stopped in Zemax; RayCrafter's rule at the "
                    f"same points differs for {len(differing)}"
                    + (f": {', '.join(differing)}" if differing else ""),
                    "Each ray is aimed at a point on the spider's surface, 0.4 mm (inside) or "
                    "0.6 mm (outside) from a vane's centreline, or between the vanes; RayCrafter's "
                    "obstruction is asked whether it blocks the point where Zemax says the ray "
                    f"crossed (largest miss of the aim "
                    f"{max(probe['aim_missed_by_mm'] for probe in probes):.2g} mm).",
                ),
            )
        )
    return rows
