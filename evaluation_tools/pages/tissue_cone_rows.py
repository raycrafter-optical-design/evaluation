"""RayCrafter's rows of a tissue phantom's cones, with its rays launched at Zemax's own angles.

They score like for like what ``definitions.telecentric_cones`` may set aside as a different
definition (``from_raycrafter/tissue_cones.py`` says how the two programs fill the cone).
"""

from __future__ import annotations

import numpy as np

from evaluation_tools.differences import largest
from evaluation_tools.from_raycrafter.tissue_cones import SAME_RAYS
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.definitions import SAME_CONE_SUFFIX
from evaluation_tools.pages.rows import largest_of, number, row, status_of, through_focus_row


def why_not_explained(differ: int, reported: float | None, tolerance: tolerances.Tolerance) -> str:
    """Why a like-for-like row, though a match, does not account for its row of RayCrafter's own
    numbers; "" if it does.

    Parameters
    ----------
    differ : int
        Rays at Zemax's angles that get through in one program only.
    reported : float, optional
        How far RayCrafter's own numbers are from those of the same launch, spread as RayCrafter
        spreads them; None for the ray fans, which both rows trace with the same function.
    tolerance : Tolerance
        The row's.
    """
    if differ:
        return f"at Zemax's angles {differ} of the rays get through in one program only"
    if reported is not None and status_of(reported, tolerance) != "match":
        shown = f"{number(reported)} {tolerance.unit}".strip()
        return f"RayCrafter's own numbers are {shown} from those of the rays launched here"
    return ""


def tissue_cone_rows(fields: list[dict]) -> list[dict]:
    """The rays, ray fans and RMS spot against focus of every field whose light starts in a
    tissue phantom; no rows for any other design. The rays are of all fields, those where an
    aperture stops some included."""
    entries = [entry[SAME_RAYS] for entry in fields if SAME_RAYS in entry]
    if not entries:
        return []
    compared = ", ".join(
        f"{entry[SAME_RAYS]['rays_compared']} at {entry['field']:g}"
        for entry in fields
        if SAME_RAYS in entry
    )
    differ = sum(entry["rays_differ"] for entry in entries)
    rows = [
        row(
            "Rays at the image, ray by ray: position" + SAME_CONE_SUFFIX,
            largest_of(entries, "position_worst_mm"),
            tolerances.RAY_POSITION,
            f"The rays that get through in both programs: {compared}. "
            f"{differ or 'None'} get{'s' if differ == 1 else ''} through in one program only",
        ),
        row(
            "Rays at the image, ray by ray: slope" + SAME_CONE_SUFFIX,
            largest_of(entries, "slope_worst"),
            tolerances.RAY_SLOPE,
            "dx/dz and dy/dz",
        ),
        row(
            "Ray fans, tangential and sagittal" + SAME_CONE_SUFFIX,
            largest_of(entries, "ray_fan_worst_mm"),
            tolerances.RAY_POSITION,
        ),
    ]
    reported: list[tuple[float | None, tolerances.Tolerance]] = [
        (largest_of(entries, "reported_position_worst_mm"), tolerances.RAY_POSITION),
        (largest_of(entries, "reported_slope_worst"), tolerances.RAY_SLOPE),
        (None, tolerances.RAY_POSITION),
    ]
    curves = [entry["through_focus"] for entry in entries if "through_focus" in entry]
    if curves:
        which = "every field" if len(curves) == len(fields) else "fields with no ray stopped"
        rows.append(through_focus_row(f"RMS spot against focus, {which}{SAME_CONE_SUFFIX}", curves))
        percent = largest(
            100 * curve.get("reported_worst_mm", np.nan) / np.nanmax(curve["zemax_mm"])
            for curve in curves
        )
        reported.append((percent, tolerances.RMS_SPOT_THROUGH_FOCUS))
    return [
        entry | {"not_explained": why_not_explained(differ, *own)}
        for entry, own in zip(rows, reported, strict=True)
    ]
