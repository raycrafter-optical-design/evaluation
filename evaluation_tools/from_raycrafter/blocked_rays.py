"""Pair RayCrafter's rays with Zemax's where apertures stop some of them.

RayCrafter's spot diagram holds only the rays that get through, in the order of its pupil
pattern. Where Zemax's pupil grid holds every point of that pattern, the two programs must stop
the same points, and the survivors pair up in order.
"""

from __future__ import annotations

import numpy as np

# A slope differing by 1 counts as this many mm when the nearest ray has to be looked for.
SLOPE_SCALE_MM = 100.0


def through(rays: dict[str, np.ndarray]) -> np.ndarray:
    """Which of Zemax's rays get through."""
    return rays["vignetteCode"] == 0


def pair_survivors(
    pairs: list[tuple[int, int]],
    pattern_size: int,
    ours: np.ndarray,
    theirs: np.ndarray,
    survive: np.ndarray,
) -> tuple[list[int], list[int], dict[str, int]]:
    """The rays to compare, and how many each program stops.

    Parameters
    ----------
    pairs : list of tuple of int
        (point of RayCrafter's pattern, Zemax's ray) for every point both have.
    pattern_size : int
        The points of RayCrafter's pattern.
    ours, theirs : numpy.ndarray
        ``(n, 4)``: x, y (mm), dx/dz, dy/dz of RayCrafter's surviving rays and of all Zemax's.
    survive : numpy.ndarray of bool
        Which of Zemax's rays get through.

    Returns
    -------
    mine, others : list of int
        Indices into ``ours`` and ``theirs`` of the rays compared.
    counts : dict
        ``points``, and how many of them each program stops (``zemax``, ``raycrafter``).

    Raises
    ------
    ValueError
        If rays are stopped and Zemax's grid lacks some of RayCrafter's points.
    """
    all_through = len(ours) == pattern_size and all(survive[other] for _, other in pairs)
    if all_through:
        counts = {"points": len(pairs), "zemax": 0, "raycrafter": 0}
        return [mine for mine, _ in pairs], [other for _, other in pairs], counts
    if len(pairs) != pattern_size:
        raise ValueError("rays are stopped, and Zemax's grid lacks some of RayCrafter's points")
    kept = [other for _, other in pairs if survive[other]]
    counts = {
        "points": pattern_size,
        "zemax": pattern_size - len(kept),
        "raycrafter": pattern_size - len(ours),
    }
    if len(kept) == len(ours):
        return list(range(len(ours))), kept, counts
    # They stop different numbers: compare each of RayCrafter's with Zemax's nearest survivor.
    scale = np.array([1.0, 1.0, SLOPE_SCALE_MM, SLOPE_SCALE_MM])
    nearest = [kept[int(np.argmin(np.abs((theirs[kept] - ray) * scale).sum(1)))] for ray in ours]
    return list(range(len(ours))), nearest, counts
