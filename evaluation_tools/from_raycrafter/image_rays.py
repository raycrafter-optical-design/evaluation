"""RayCrafter's rays and its RMS spot against focus, set beside Zemax's, for every kind of design.

Shared by the designs made in RayCrafter (``compare_zemax.py``) and those made in Zemax or built
from a vendor's black box (``from_zemax/compare_raycrafter.py``), so that both pair the rays and
the focus curves the same way.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from raycrafter import Bench

from evaluation_tools.from_raycrafter.blocked_rays import (
    can_pair,
    obvious_placing,
    pair_survivors,
)
from evaluation_tools.from_raycrafter.spot_convergence import declined, rms_spot_at_offsets
from evaluation_tools.from_zemax import zemax_reference as zemax

# Placing RayCrafter's survivors among Zemax's points costs the product of the two counts.
MAX_PLACING = 50_000_000


def drawn_rays(spot: Any) -> np.ndarray:
    """``(n, 4)``: x, y (mm), dx/dz, dy/dz at the image of the rays of RayCrafter's spot diagram.

    Its ray arrays also hold the quadrature rays its numbers come from (raycrafter #170), which
    are at none of the pattern's points.
    """
    every = np.column_stack([spot.position_x, spot.position_y, spot.slope_x, spot.slope_y])
    return every[spot.drawn]


def pair_ray_differences(
    spot: Any, theirs: np.ndarray, survive: np.ndarray, rings: int
) -> dict[str, Any]:
    """RayCrafter's rays against Zemax's, one by one, at the points both programs trace.

    RayCrafter's spot is drawn with as many hexapolar rings as Zemax's, so its pattern point
    ``i`` is Zemax's ray ``i``; where an aperture stops rays, the survivors are placed among the
    points (``blocked_rays``). Rays that get through in one program only are counted, not
    compared.

    Parameters
    ----------
    spot : raycrafter SpotResult
        One field's spot, from ``Bench.spots(rings=rings)``.
    theirs : numpy.ndarray
        ``(n, 4)``: x, y (mm), dx/dz, dy/dz of every one of Zemax's rays (in RayCrafter's sense
        of the slope's sign).
    survive : numpy.ndarray of bool
        Which of Zemax's rays get through.
    rings : int
        The hexapolar rings of both patterns.

    Returns
    -------
    dict
        ``paired`` (bool), ``stopped`` (counts of rays one program stops), ``reason`` where the
        rays could not be paired for a reason other than an aperture, and, where rays were
        paired, ``compared`` (their number), ``position_worst_mm`` and ``slope_worst``
        (the largest distance between a pair's positions, and between its slopes).
    """
    pattern_size = 1 + 3 * rings * (rings + 1)
    stopped_by_raycrafter = {"raycrafter": pattern_size - spot.pattern_rays_through}
    if len(theirs) != pattern_size:  # Zemax's grid must be the pattern, so ray i is point i
        return {
            "paired": False,
            "stopped": stopped_by_raycrafter,
            "reason": f"Zemax traced {len(theirs)} rays, not the {pattern_size} of the pattern",
        }
    pairs = [(point, point) for point in range(pattern_size)]
    paired = can_pair(pairs, pattern_size, len(spot.x), spot.pattern_rays_through, survive)
    if not paired:
        return {"paired": False, "stopped": stopped_by_raycrafter}
    ours = drawn_rays(spot)
    placed = obvious_placing(pattern_size, ours, theirs, survive)
    if placed is None and pattern_size * len(ours) > MAX_PLACING:  # the search: minutes, GBs
        return {
            "paired": False,
            "stopped": stopped_by_raycrafter,
            "reason": f"too many rays to place ({len(ours)} among {pattern_size} points)",
        }
    mine, others, counts = pair_survivors(pairs, pattern_size, ours, theirs, survive, placed)
    result: dict[str, Any] = {"paired": True, "stopped": counts, "compared": len(mine)}
    if mine:  # a field where no ray gets through in both has none to score
        result["position_worst_mm"] = float(
            np.hypot(ours[mine, 0] - theirs[others, 0], ours[mine, 1] - theirs[others, 1]).max()
        )
        result["slope_worst"] = float(
            np.hypot(ours[mine, 2] - theirs[others, 2], ours[mine, 3] - theirs[others, 3]).max()
        )
    return result


def through_focus_against_curve(
    bench: Bench, field_index: int, curves_path: Any, curve: str, parity: int = 1
) -> dict[str, Any]:
    """RMS spot against focus of one field, where RayCrafter's range and Zemax's overlap.

    Zemax's curve (µm, ``rms_spot_vs_focus_curves.csv``) is read at its own focus offsets and
    RayCrafter's own curve evaluated at the same ones, not interpolated (evaluation #141).

    Parameters
    ----------
    bench : Bench
        RayCrafter with the design loaded.
    field_index : int
        The field.
    curves_path : pathlib.Path
        Zemax's ``rms_spot_vs_focus_curves.csv``.
    curve : str
        The curve of the field in that file (``"Field  1"``).
    parity : int
        -1 after an odd number of mirrors, where Zemax's z runs against the light.

    Returns
    -------
    dict
        ``offset_mm``, ``zemax_mm`` and ``raycrafter_mm`` (lists), or ``declined`` with
        RayCrafter's reason, or ``no_overlap`` where Zemax's offsets are all outside RayCrafter's
        range.
    """
    ours = bench.through_focus(field_index)
    if not len(ours.offsets):
        return declined(ours.unavailable_reason)
    focus, values = zemax.curves(curves_path)[curve]
    order = np.argsort(parity * focus)  # along the light
    focus, values = (parity * focus)[order], values[order]
    inside = (focus >= ours.offsets[0]) & (focus <= ours.offsets[-1])
    if not inside.any():
        return {
            "no_overlap": f"Zemax's focus offsets ({focus[0]:g} to {focus[-1]:g} mm) are outside "
            f"RayCrafter's ({ours.offsets[0]:g} to {ours.offsets[-1]:g} mm)"
        }
    mine = rms_spot_at_offsets(bench, field_index, focus[inside])
    return {
        "offset_mm": focus[inside].tolist(),
        "zemax_mm": (values[inside] / 1000).tolist(),
        "raycrafter_mm": mine.tolist(),
    }
