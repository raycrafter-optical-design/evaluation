"""The rows of RayCrafter's import of the exported file against Zemax (raycrafter #552).

``from_raycrafter/zmx_round_trip.py`` does the comparing, for the designs whose ``design.json``
asks for it (``"compare_zmx_round_trip"``). The chief ray and the rays' positions use
``tolerances.RAY_POSITION``, and the rays that get through in one program only
``tolerances.BLOCKED_RAYS``, as the bench's own rows do.
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import row, with_detail

CHIEF_RAY = "Round trip: chief ray at the image, every field"
STOPPED = "Round trip: rays stopped, every field"
POSITION = "Round trip: rays at the image, ray by ray: position"
WHAT = "RayCrafter's import of the exported .zmx (Bench.from_zmx), traced at Zemax's pupil points"


def counts_text(fields: list[dict[str, Any]]) -> str:
    """Each field's rays through in Zemax and in the round trip, as text."""
    return ", ".join(
        f"field {entry['field']}: {entry['zemax']['through']} / "
        f"{entry['round_trip']['through']} of {entry['points']}"
        for entry in fields
    )


def zmx_round_trip_rows(entry: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The rows of ``results["zmx_round_trip"]``; none for a design that does not ask for them."""
    if not entry:
        return []
    fields = entry["fields"]
    bench_moved_mm = max((each["bench"]["farthest_from_round_trip_mm"] or 0.0) for each in fields)
    bench_differ = sum(each["bench"]["differ_from_round_trip"] for each in fields)
    on_rim = sum(
        each["round_trip"]["differ_from_zemax"] - each["round_trip"]["differ_from_zemax_inside_rim"]
        for each in fields
    )
    chief = "; ".join(
        f"field {each['field']}: RayCrafter ({each['round_trip']['chief_ray_mm'][0]:.6f}, "
        f"{each['round_trip']['chief_ray_mm'][1]:.6f}), Zemax ({each['zemax']['chief_ray_mm'][0]:.6f}, "
        f"{each['zemax']['chief_ray_mm'][1]:.6f}) mm"
        for each in fields
    )
    return [
        row(
            CHIEF_RAY,
            entry["chief_ray_worst_mm"],
            tolerances.RAY_POSITION,
            with_detail(f"{WHAT}: the chief ray of each field (raycrafter #552).", chief + "."),
        ),
        row(
            STOPPED,
            entry["rays_differ_worst_percent"],
            tolerances.BLOCKED_RAYS,
            with_detail(
                f"Rays through, Zemax / round trip: {counts_text(fields)}. Counted are points "
                "one program stops and the other does not.",
                f"{on_rim} more differ on the pupil's rim, where a filled stop's edge lies and "
                "rounding decides; they are not counted. Against the bench itself, the round "
                f"trip lets {bench_differ} other rays through and moves the rest by at most "
                f"{bench_moved_mm:.1e} mm.",
            ),
        ),
        row(
            POSITION,
            entry["position_worst_mm"],
            tolerances.RAY_POSITION,
            "The rays both programs get through.",
        ),
    ]
